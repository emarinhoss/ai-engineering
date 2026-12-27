"""Single-source immutable aircraft state and YAML artifact manifest for Task 12.

Replaces hardcoded date paths and split-brain geometry assumptions with:
1. ``AircraftState``: frozen snapshot from ``design_pusher.json`` and optional
   ``loft.json`` / ``reruns.json``, catching Gate C N-2 and N-3 discrepancies.
2. ``DesignManifest``: YAML manifest mapping logical keys to repo-relative paths
   and optional SHA-256 digests verified on ``resolve()``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from prelim.record import REPO


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve_input(path: str | Path, repo_root: Path = REPO) -> Path:
    p = Path(path)
    return p if (p.is_absolute() or p.exists()) else repo_root / p


def _repo_rel(path: Path, repo_root: Path = REPO) -> str:
    resolved, root = path.resolve(), repo_root.resolve()
    return resolved.relative_to(root).as_posix() if resolved.is_relative_to(root) else str(path)


def _to_pairs(raw: Mapping[str, float] | tuple[tuple[str, float], ...]) -> tuple[tuple[str, float], ...]:
    items = raw.items() if isinstance(raw, Mapping) else raw
    return tuple((str(k), float(v)) for k, v in items)


def _extract_vc_eas_kt(design: Mapping[str, Any]) -> float | None:
    placard = design.get("vc_placard")
    if isinstance(placard, Mapping) and placard.get("used_kt") is not None:
        return float(placard["used_kt"])
    vc = design.get("V_c_eas_kt")
    if isinstance(vc, (int, float)):
        return float(vc)
    if isinstance(vc, Mapping) and vc:
        for k in ("mission_altitude", "sea_level"):
            if vc.get(k) is not None:
                return float(vc[k])
        return float(next(iter(vc.values())))
    return None


def _extract_wetted_areas(design: Mapping[str, Any]) -> tuple[tuple[str, float], ...]:
    if isinstance(s_wet := design.get("s_wet_drag_ft2"), Mapping):
        return _to_pairs(s_wet)
    if isinstance(fus := design.get("fuselage"), Mapping) and fus.get("s_wet") is not None:
        return (("fuselage", float(fus["s_wet"])),)
    return ()


def _extract_loft_info(
    data: Mapping[str, Any],
) -> tuple[tuple[tuple[str, float], ...] | None, float | None]:
    loft_areas: tuple[tuple[str, float], ...] | None = None
    p4_x_le: float | None = None
    wetted = data.get("wetted_check")
    if isinstance(wetted, Mapping) and isinstance(wetted.get("components"), Mapping):
        loft_areas = tuple(
            (str(c), float(v["wetted_ft2"]))
            for c, v in wetted["components"].items()
            if isinstance(v, Mapping) and v.get("wetted_ft2") is not None
        )
    else:
        p3 = data.get("p3")
        gates = p3.get("gates", {}) if isinstance(p3, Mapping) else data.get("gates", {})
        comps = gates.get("3", {}).get("components", {}) if isinstance(gates, Mapping) else {}
        if isinstance(comps, Mapping) and comps:
            loft_areas = tuple(
                (str(c), float(v["loft_wetted_ft2"]))
                for c, v in comps.items()
                if isinstance(v, Mapping) and v.get("loft_wetted_ft2") is not None
            )
    if isinstance(p4 := data.get("p4"), Mapping):
        layout = p4.get("layout", {})
        x_le = p4.get("x_le_p4_ft") or (layout.get("x_le") if isinstance(layout, Mapping) else None)
        if x_le is not None:
            p4_x_le = float(x_le)
    return loft_areas, p4_x_le


@dataclass(frozen=True)
class AircraftState:
    """Single-source immutable snapshot of a Task 12 aircraft design."""

    name: str
    w0_lb: float
    fuel_lb: float
    empty_lb: float
    bhp_sl: float
    w_s_psf: float
    aspect_ratio: float
    wing_area_ft2: float
    span_ft: float
    mac_ft: float
    wing_le_ft: float | None
    vc_eas_kt: float | None
    wetted_areas_ft2: tuple[tuple[str, float], ...]
    loft_wetted_areas_ft2: tuple[tuple[str, float], ...] | None = None
    p4_wing_le_ft: float | None = None
    source_record: str = ""
    record_sha256: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "wetted_areas_ft2", _to_pairs(self.wetted_areas_ft2))
        if self.loft_wetted_areas_ft2 is not None:
            object.__setattr__(self, "loft_wetted_areas_ft2", _to_pairs(self.loft_wetted_areas_ft2))

    @property
    def wetted_areas(self) -> dict[str, float]:
        """Mutable dict copy of design wetted areas (ft^2)."""
        return dict(self.wetted_areas_ft2)

    @property
    def loft_wetted_areas(self) -> dict[str, float] | None:
        """Mutable dict copy of loft wetted areas (ft^2), or None."""
        return None if self.loft_wetted_areas_ft2 is None else dict(self.loft_wetted_areas_ft2)

    @classmethod
    def from_records(
        cls,
        design_path: str | Path,
        loft_path: str | Path | None = None,
        p4_wing_le_ft: float | None = None,
        name: str | None = None,
    ) -> AircraftState:
        """Load an ``AircraftState`` from ``design_pusher.json`` and optional loft/reruns JSON."""
        d_path = _resolve_input(design_path)
        d = json.loads(d_path.read_text(encoding="utf-8"))
        wing, x_le = d["wing"], d.get("layout", {}).get("x_le")
        loft_areas, inferred_p4_le = (None, None)
        if loft_path is not None:
            l_path = _resolve_input(loft_path)
            loft_areas, inferred_p4_le = _extract_loft_info(json.loads(l_path.read_text(encoding="utf-8")))
        p4_le = p4_wing_le_ft if p4_wing_le_ft is not None else inferred_p4_le
        return cls(
            name=name or d_path.parent.name or str(d.get("concept", "aircraft")),
            w0_lb=float(d["W0_lb"]), fuel_lb=float(d["fuel_lb"]), empty_lb=float(d["We_lb"]),
            bhp_sl=float(d["bhp_sl"]), w_s_psf=float(d["W_S"]),
            aspect_ratio=float(d.get("A", wing["aspect_ratio"])),
            wing_area_ft2=float(wing["area"]), span_ft=float(wing["span"]), mac_ft=float(wing["mac"]),
            wing_le_ft=float(x_le) if x_le is not None else None,
            vc_eas_kt=_extract_vc_eas_kt(d), wetted_areas_ft2=_extract_wetted_areas(d),
            loft_wetted_areas_ft2=loft_areas,
            p4_wing_le_ft=float(p4_le) if p4_le is not None else None,
            source_record=_repo_rel(d_path), record_sha256=_sha256_file(d_path),
        )

    def consistency_warnings(self, area_tol_pct: float = 2.0, wing_le_tol_ft: float = 0.05) -> list[str]:
        """Flag Stage 1 vs loft wetted-area gaps (N-3) and wing LE split-brain (N-2)."""
        warnings: list[str] = []
        if self.loft_wetted_areas_ft2 is not None:
            design_areas = self.wetted_areas
            for comp, loft_area in self.loft_wetted_areas_ft2:
                if comp not in design_areas:
                    continue
                s1 = design_areas[comp]
                pct = abs(s1 - loft_area) / loft_area * 100.0 if loft_area > 0 else 100.0
                if pct > area_tol_pct:
                    warnings.append(
                        f"Wetted area mismatch for {comp}: design={s1:.2f} ft^2 "
                        f"vs loft={loft_area:.2f} ft^2 ({pct:.2f}% > {area_tol_pct:.2f}%)"
                    )
        if self.wing_le_ft is not None and self.p4_wing_le_ft is not None:
            delta = abs(self.wing_le_ft - self.p4_wing_le_ft)
            if delta > wing_le_tol_ft:
                warnings.append(
                    f"Wing LE placement mismatch: design={self.wing_le_ft:.3f} ft "
                    f"vs p4={self.p4_wing_le_ft:.3f} ft (delta={delta:.3f} ft > {wing_le_tol_ft:.3f} ft)"
                )
        return warnings

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dict representation."""
        return {
            "name": self.name, "w0_lb": self.w0_lb, "fuel_lb": self.fuel_lb, "empty_lb": self.empty_lb,
            "bhp_sl": self.bhp_sl, "w_s_psf": self.w_s_psf, "aspect_ratio": self.aspect_ratio,
            "wing_area_ft2": self.wing_area_ft2, "span_ft": self.span_ft, "mac_ft": self.mac_ft,
            "wing_le_ft": self.wing_le_ft, "vc_eas_kt": self.vc_eas_kt,
            "wetted_areas_ft2": self.wetted_areas, "loft_wetted_areas_ft2": self.loft_wetted_areas,
            "p4_wing_le_ft": self.p4_wing_le_ft, "source_record": self.source_record,
            "record_sha256": self.record_sha256,
        }


@dataclass(frozen=True)
class ManifestEntry:
    """Single artifact entry inside a ``DesignManifest``."""

    path: str
    sha256: str | None = None


class DesignManifest:
    """YAML manifest mapping logical keys to repo-relative paths and optional SHA-256 digests."""

    def __init__(self, entries: Mapping[str, ManifestEntry], repo_root: Path = REPO) -> None:
        self.entries: dict[str, ManifestEntry] = dict(entries)
        self.repo_root: Path = Path(repo_root).resolve()

    @classmethod
    def from_paths(
        cls, mapping: Mapping[str, str | Path], repo_root: Path = REPO, compute_hashes: bool = True
    ) -> DesignManifest:
        """Build a manifest from logical key -> path mappings, optionally hashing each file."""
        root, entries = Path(repo_root).resolve(), {}
        for key, raw_path in mapping.items():
            p = Path(raw_path)
            full = p if p.is_absolute() else (root / p)
            if compute_hashes and not full.is_file():
                raise FileNotFoundError(f"Cannot hash missing artifact {key!r}: {full}")
            digest = _sha256_file(full) if compute_hashes else None
            entries[str(key)] = ManifestEntry(_repo_rel(full, root) if full.exists() else p.as_posix(), digest)
        return cls(entries, repo_root=root)

    def resolve(self, key: str) -> Path:
        """Resolve ``key`` to an existing file path and verify its SHA-256 if recorded."""
        if key not in self.entries:
            raise KeyError(f"Unknown manifest key: {key!r}")
        entry = self.entries[key]
        raw = Path(entry.path)
        target = raw if raw.is_absolute() else (self.repo_root / raw)
        if not target.is_file():
            raise FileNotFoundError(f"Manifest artifact {key!r} not found: {target}")
        if entry.sha256 is not None and (actual := _sha256_file(target)) != entry.sha256:
            raise ValueError(f"SHA-256 mismatch for {key!r} ({entry.path}): expected {entry.sha256}, got {actual}")
        return target

    def save(self, path: str | Path) -> Path:
        """Write the manifest to ``path`` as YAML."""
        out = Path(path)
        payload = {
            "artifacts": {
                k: ({"path": e.path, "sha256": e.sha256} if e.sha256 else {"path": e.path})
                for k, e in self.entries.items()
            }
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        return out

    @classmethod
    def load(cls, path: str | Path, repo_root: Path = REPO) -> DesignManifest:
        """Load a YAML manifest from ``path``."""
        src = _resolve_input(path, repo_root=Path(repo_root))
        raw = yaml.safe_load(src.read_text(encoding="utf-8")) or {}
        if not isinstance(raw, Mapping):
            raise TypeError(f"Invalid manifest YAML root in {src}: expected mapping")
        body = raw.get("artifacts", raw)
        if not isinstance(body, Mapping):
            raise TypeError(f"Invalid manifest 'artifacts' in {src}: expected mapping")
        entries: dict[str, ManifestEntry] = {}
        for key, item in body.items():
            if isinstance(item, str):
                entries[str(key)] = ManifestEntry(path=item)
            elif isinstance(item, Mapping) and "path" in item:
                digest = item.get("sha256")
                entries[str(key)] = ManifestEntry(str(item["path"]), str(digest) if digest is not None else None)
            else:
                raise ValueError(f"Invalid manifest entry for {key!r} in {src}")
        return cls(entries, repo_root=repo_root)
