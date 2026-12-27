"""A fixed engine described by a table: full-throttle shaft power and part-power SFC against
altitude, true airspeed and power fraction. The tables are generated from the Mattingly App. K cycle
(TP100: python -m measurement.tp100_engine data/task12/tp100_table.json; M250-B17F:
python -m measurement.m250_engine data/task12/m250_table.json) so the sizing loop does not run the
cycle itself. Linear interpolation; inputs are clamped to the table.
"""
import contextlib
import contextvars
import copy
import json
from pathlib import Path

import numpy as np

TP100_TABLE = Path(__file__).resolve().parents[1] / "data" / "task12" / "tp100_table.json"
M250_TABLE = Path(__file__).resolve().parents[1] / "data" / "task12" / "m250_table.json"
# engine name (engines.yaml) -> (short name used in file names, its table)
ENGINE_TABLES = {"PBS_TP100": ("tp100", TP100_TABLE), "RR_M250_B17F": ("m250", M250_TABLE)}
# engine name -> form of the power band (info-gap power multiplier): the TP100 records rescale the power and the
# fraction axis together; the M250 records cap the available power only (owner ruling R-c, review M-2, MD-5)
ENGINE_POWER_BAND = {"PBS_TP100": "rescale", "RR_M250_B17F": "cap"}

_THROTTLE_OBSERVER = contextvars.ContextVar("table_engine_throttle_observer", default=None)


def table_for_run(run_dir):
    """Path of the engine table a Stage 1 run used: the copy in the run folder (`<short>_table.json`,
    tp100 or m250), else the committed table at the run's recorded commit if its hash differs from the
    current file (read with `git show`), else the current file. Raises if the recorded hash cannot be
    matched. Runs before the M250 record the TP100 hash as `tp100_table_sha256`; later ones record
    `engine_table_file` and `engine_table_sha256`."""
    import hashlib
    import subprocess
    import tempfile
    run_dir = Path(run_dir)
    for short, current in ENGINE_TABLES.values():
        if (run_dir / f"{short}_table.json").exists():
            return run_dir / f"{short}_table.json"
    inp = json.loads((run_dir / "inputs.json").read_text())
    short = inp.get("engine_table_file", "tp100_table.json").removesuffix("_table.json")
    current = next(t for s_, t in ENGINE_TABLES.values() if s_ == short)
    want = inp.get("engine_table_sha256", inp.get("tp100_table_sha256"))
    if want is None or hashlib.sha256(current.read_bytes()).hexdigest() == want:
        return current
    repo = current.parents[2]
    blob = subprocess.run(["git", "show", f"{inp['commit']}:data/task12/{short}_table.json"], cwd=repo,
                          capture_output=True, check=True).stdout
    if hashlib.sha256(blob).hexdigest() != want:
        raise ValueError(f"no engine table with the recorded hash for {run_dir}")
    out = Path(tempfile.mkdtemp()) / f"{short}_table.json"
    out.write_bytes(blob)
    return out


def _locate(axis, x):
    """Index i and weight t with x = axis[i] + t (axis[i+1] - axis[i]), clamped."""
    x = min(max(x, axis[0]), axis[-1])
    i = min(int(np.searchsorted(axis, x, side="right")) - 1, len(axis) - 2)
    return i, (x - axis[i]) / (axis[i + 1] - axis[i])


class TableEngine:
    def __init__(self, path=TP100_TABLE, throttle_observer=None):
        t = json.loads(Path(path).read_text())
        self.h = np.array(t["h_ft"])
        self.v = np.array(t["V_kt"])
        self.f = np.array(t["power_fraction"])
        self.p_full = np.array(t["full_throttle_shp"])
        self.sfc = np.array(t["bsfc"])
        self.rated = t["rated_shp"]
        self.engine = t.get("engine", "PBS_TP100")      # the TP100 table predates the key
        self.meta = {k: t[k] for k in ("member", "calibration_bsfc", "control_law")}
        self.sfc_scale, self.power_scale, self.power_cap = 1.0, 1.0, 1.0
        self.lp_ratio = np.array(t["lp_turbine_pressure_ratio"])
        self.crit = t["critical_pressure_ratio"]
        self.hp_ratio = t["hp_turbine_pressure_ratio"]
        self.throttle_observer = throttle_observer

    @classmethod
    @contextlib.contextmanager
    def observe_throttle(cls, callback):
        """Observe `_full_throttle(engine, h_ft, V_kt)` calls within the current context."""
        token = _THROTTLE_OBSERVER.set(callback)
        try:
            yield
        finally:
            _THROTTLE_OBSERVER.reset(token)

    def scaled(self, sfc=1.0, power=1.0, rerate=False, power_cap=1.0):
        """A copy with every SFC and every full-throttle power multiplied. rerate=False (band-end
        trades): the engine keeps its rating, so the lapse moves with the power. rerate=True
        (photo-scaled engine of another size): the rating scales with the power, so the lapse and
        the part-power SFC curve are unchanged; the engine's bhp must then be the scaled rating.
        power_cap multiplies only the available power: the power fraction (the SFC table's axis) is
        still shaft power over the uncapped table value, so SFC at a given shaft power does not
        change. It is how an uncertain power limit (a control-limit uncertainty) is carried, against
        `power`, which also rescales the fraction axis (review M-2, ruling R-c)."""
        out = copy.copy(self)
        out.sfc_scale, out.power_scale = self.sfc_scale * sfc, self.power_scale * power
        out.power_cap = self.power_cap * power_cap
        out.rating_scale = getattr(self, "rating_scale", 1.0) * (power if rerate else 1.0)
        out.throttle_observer = getattr(self, "throttle_observer", None)
        return out

    def power_available(self, h_ft, V_kt):
        """Full-throttle shaft hp (bilinear in altitude and speed), capped at the rated power: the
        brochure gives 241 hp as the maximum output, so ram recovery above it (the cycle reaches
        about 250 hp at 140 kt at sea level) is not credited (Gate A round 4, R4-1). The rated power
        is the engine's own (241 for the TP100, 450 for the M250-B17F).

        The power cap (an uncertain control limit, ruling R-c) can lower the available power, but
        it cannot raise it above the rating: the rating is a gearbox and torque limit, not a thermal
        one (owner ruling R-e, review MD-4). So the capped value is clipped at rated x power_scale.
        For power_cap = 1 (every TP100 record) the clip never acts and the value is as before."""
        capped = min(self.rated, self._full_throttle(h_ft, V_kt)) * self.power_scale * self.power_cap
        return min(self.rated * self.power_scale, capped)

    def _full_throttle(self, h_ft, V_kt):
        """Uncapped full-throttle shaft hp of the cycle: the reference for the table's fractions."""
        i, a = _locate(self.h, h_ft)
        j, b = _locate(self.v, V_kt)
        p = self.p_full
        val = float((1 - a) * ((1 - b) * p[i, j] + b * p[i, j + 1])
                    + a * ((1 - b) * p[i + 1, j] + b * p[i + 1, j + 1]))
        if self.throttle_observer is not None:
            self.throttle_observer(self, h_ft, V_kt)
        ctx_observer = _THROTTLE_OBSERVER.get()
        if ctx_observer is not None:
            ctx_observer(self, h_ft, V_kt)
        return val

    def lapse(self, h_ft, V_kt):
        """Full-throttle power over the rated sea-level value."""
        return self.power_available(h_ft, V_kt) / (self.rated * getattr(self, "rating_scale", 1.0))

    def bsfc(self, h_ft, V_kt, shp):
        """Shaft SFC, lb/(hp h), at a shaft power. Raises ValueError above full throttle; below the
        table's lowest fraction (0.10) the lowest fraction's value is used (optimistic)."""
        avail = self.power_available(h_ft, V_kt)
        if shp > avail * (1.0 + 1e-6):
            raise ValueError(f"{shp:.1f} hp exceeds the {avail:.1f} hp available")
        frac = shp / (self._full_throttle(h_ft, V_kt) * self.power_scale)
        i, a = _locate(self.h, h_ft)
        j, b = _locate(self.v, V_kt)
        k, c = _locate(self.f, frac)
        s = self.sfc
        out = 0.0
        for di, wi in ((0, 1 - a), (1, a)):
            for dj, wj in ((0, 1 - b), (1, b)):
                for dk, wk in ((0, 1 - c), (1, c)):
                    out += wi * wj * wk * s[i + di, j + dj, k + dk]
        return float(out) * self.sfc_scale

    def turbine_choked(self, h_ft, V_kt, shp):
        """Whether the App. K choked-turbine assumption holds at this point: the LP turbine pressure
        ratio (nearest table cell) at or above the critical ratio (Gate A round 4, R4-4)."""
        i = int(np.abs(self.h - h_ft).argmin())
        j = int(np.abs(self.v - V_kt).argmin())
        k = int(np.abs(self.f - shp / (self._full_throttle(h_ft, V_kt) * self.power_scale)).argmin())
        return bool(self.lp_ratio[i, j, k] >= self.crit), float(self.lp_ratio[i, j, k])
