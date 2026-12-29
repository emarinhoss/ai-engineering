"""Case parameter schema (pydantic v2), the table in docs/specs/01_interfaces.md.

validate(dict) never raises: it returns (model or None, errors, warnings).
to_params(model) returns the complete parameter dict (defaults filled in) that is handed to the
mesher, the physics gates and worker.make_case.case_id. Because case_id is computed on that
complete dict, it depends on the defaults: adding a default later changes every case_id.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

# Bounds that depend on the family: (low, high) inclusive.
THETA1_BOUNDS = {"inlet2r": (5.0, 12.0), "wedge": (2.0, 20.0), "inlet3r": (3.0, 10.0)}
THETA2_BOUNDS = {"inlet2r": (5.0, 14.0), "inlet3r": (3.0, 10.0)}
THETA3_BOUNDS = (3.0, 10.0)                       # inlet3r only (Task 9)
ALTITUDE_BOUNDS = {"inlet3r": (28.0, 35.0)}       # other families: 30 km only
MACH_BOUNDS = {"inlet3r": (3.5, 4.5)}
T_WALL_BOUNDS = {"inlet3r": (300.0, 600.0)}
RADIUS_BOUNDS = (0.002, 0.05)
# airfoil2d (Task 10, task10_tasks.md): the SU2 section family of the drone study's high level.
AIRFOIL_BOUNDS = {"camber_pct": (0.0, 6.0), "thickness_pct": (8.0, 15.0),
                  "reynolds": (8.0e4, 5.0e5), "alpha_deg": (-4.0, 16.0)}
AIRFOIL_FIELDS = (*AIRFOIL_BOUNDS, "transition")
# airfoil2d, high Reynolds numbers (Task 12 owner item O-1, ruling of 2026-11-30 "widen + validate first";
# docs/specs/task12_o1_su2_polars.md). A second range beside the first, not a wider first one: a chord Reynolds
# number above the first range must lie in this one, and between the two nothing was meshed or validated. Here the
# mesh follows geometry/airfoil2d.py's high-Reynolds rule, the flow is fully turbulent (transition NONE, given
# explicitly: BCM and LM were only run at low Reynolds number) and the coarse level is not offered. The angles are
# those of the measured sets of NACA Report 824. Whether this range is VALIDATED is not a property of the schema:
# it is the verdict of the validation batch (runs/task12/o1/validation/verdict.json, written by
# analysis/task12_polar_validation.py), and designs/make_task12_polars.py stages the polars only on a pass.
AIRFOIL_HIGH_RE_BOUNDS = {"reynolds": (1.6e6, 6.0e6), "alpha_deg": (-12.0, 20.0)}
AIRFOIL_HIGH_RE_LEVELS = ("medium", "fine")
# drone (Task 10): the sizing study's low-level family; camber_pct and thickness_pct are shared with airfoil2d.
DRONE_BOUNDS = {"span_m": (1.2, 3.0), "aspect_ratio": (6.0, 16.0), "taper_ratio": (0.3, 1.0),
                "battery_fraction": (0.20, 0.45), "camber_pct": (0.0, 6.0), "thickness_pct": (8.0, 15.0)}
# Fields of the supersonic families, not allowed for airfoil2d; filled with these defaults otherwise.
SUPERSONIC_DEFAULTS = {"mach": 4.0, "altitude_km": 30, "T_wall_K": 300.0, "solver": "NAVIER_STOKES"}
MAX_ITER_DEFAULT = {"airfoil2d": 6000}            # all families 6000; airfoil2d was 3000 until decision 6 (2026-11-08)

FAMILIES = ("inlet2r", "inlet3r", "wedge", "cylinder", "airfoil2d", "drone")


def _check_bounds(name, value, bounds, fam, errs):
    if value is None:
        errs.append(f"{name}: required for family {fam}")
    elif not bounds[0] <= value <= bounds[1]:
        errs.append(f"{name}: {value:g} outside [{bounds[0]:g}, {bounds[1]:g}] for family {fam}")


class _BaseCase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    tag: str = Field(pattern=r"^[a-z0-9_-]{1,32}$")
    save_volume: bool = False


class _SupersonicCase(_BaseCase):
    # Defaults to None-tolerant fields filled by _apply_supersonic_defaults so altitude_km
    # preserves integer 30 in to_params() (case_id hashes the exact JSON types).
    mach: float | None = Field(SUPERSONIC_DEFAULTS["mach"], ge=3.0, le=5.0, allow_inf_nan=False)
    altitude_km: int | float | None = Field(SUPERSONIC_DEFAULTS["altitude_km"], allow_inf_nan=False)
    T_wall_K: float | None = Field(SUPERSONIC_DEFAULTS["T_wall_K"], ge=250.0, le=1200.0, allow_inf_nan=False)
    solver: Literal["NAVIER_STOKES", "EULER", "RANS_SA"] | None = SUPERSONIC_DEFAULTS["solver"]
    mesh_level: Literal["coarse", "medium", "fine"] | None = "medium"
    max_iter: int | None = Field(6000, ge=100, le=20000)

    def _apply_supersonic_defaults(self):
        for name, value in SUPERSONIC_DEFAULTS.items():
            if getattr(self, name) is None:
                setattr(self, name, value)
        if self.mesh_level is None:
            self.mesh_level = "medium"
        if self.max_iter is None:
            self.max_iter = MAX_ITER_DEFAULT.get(self.family, 6000)


class Inlet2RParams(_SupersonicCase):
    family: Literal["inlet2r"]
    theta1_deg: float = Field(allow_inf_nan=False)
    theta2_deg: float = Field(allow_inf_nan=False)

    @model_validator(mode="after")
    def _validate_inlet2r(self):
        self._apply_supersonic_defaults()
        errs = []
        _check_bounds("theta1_deg", self.theta1_deg, THETA1_BOUNDS["inlet2r"], self.family, errs)
        _check_bounds("theta2_deg", self.theta2_deg, THETA2_BOUNDS["inlet2r"], self.family, errs)
        if self.altitude_km != 30:
            errs.append(f"altitude_km: {self.altitude_km:g} not allowed for family {self.family} (30 km only)")
        if errs:
            raise ValueError("\n".join(errs))
        return self


class Inlet3RParams(_SupersonicCase):
    family: Literal["inlet3r"]
    theta1_deg: float = Field(allow_inf_nan=False)
    theta2_deg: float = Field(allow_inf_nan=False)
    theta3_deg: float = Field(allow_inf_nan=False)

    @model_validator(mode="after")
    def _validate_inlet3r(self):
        self._apply_supersonic_defaults()
        errs = []
        _check_bounds("theta1_deg", self.theta1_deg, THETA1_BOUNDS["inlet3r"], self.family, errs)
        _check_bounds("theta2_deg", self.theta2_deg, THETA2_BOUNDS["inlet3r"], self.family, errs)
        _check_bounds("theta3_deg", self.theta3_deg, THETA3_BOUNDS, self.family, errs)
        for name, bounds in (("altitude_km", ALTITUDE_BOUNDS), ("mach", MACH_BOUNDS), ("T_wall_K", T_WALL_BOUNDS)):
            _check_bounds(name, getattr(self, name), bounds["inlet3r"], self.family, errs)
        if errs:
            raise ValueError("\n".join(errs))
        return self


class WedgeParams(_SupersonicCase):
    family: Literal["wedge"]
    theta1_deg: float = Field(allow_inf_nan=False)

    @model_validator(mode="after")
    def _validate_wedge(self):
        self._apply_supersonic_defaults()
        errs = []
        _check_bounds("theta1_deg", self.theta1_deg, THETA1_BOUNDS["wedge"], self.family, errs)
        if self.altitude_km != 30:
            errs.append(f"altitude_km: {self.altitude_km:g} not allowed for family {self.family} (30 km only)")
        if errs:
            raise ValueError("\n".join(errs))
        return self


class CylinderParams(_SupersonicCase):
    family: Literal["cylinder"]
    radius_m: float | None = Field(0.010, allow_inf_nan=False)

    @model_validator(mode="after")
    def _validate_cylinder(self):
        self._apply_supersonic_defaults()
        if self.radius_m is None:
            self.radius_m = 0.010
        errs = []
        _check_bounds("radius_m", self.radius_m, RADIUS_BOUNDS, self.family, errs)
        if self.altitude_km != 30:
            errs.append(f"altitude_km: {self.altitude_km:g} not allowed for family {self.family} (30 km only)")
        if errs:
            raise ValueError("\n".join(errs))
        return self


class Airfoil2DParams(_BaseCase):
    family: Literal["airfoil2d"]
    camber_pct: float | None = Field(None, allow_inf_nan=False)
    thickness_pct: float | None = Field(None, allow_inf_nan=False)
    airfoil: str | None = Field(None, pattern=r"^[a-z0-9_-]{1,32}$")
    reynolds: float = Field(allow_inf_nan=False)
    alpha_deg: float = Field(allow_inf_nan=False)
    transition: Literal["BCM", "LM", "NONE"] | None = None
    save_restart: bool | None = None
    restart_from: str | None = Field(None, pattern=r"^airfoil2d-[0-9a-f]{10}$")
    start_file: str | None = Field(None, pattern=r"^[a-z0-9_.-]{1,64}\.csv$")
    cfl_max: float | None = Field(None, ge=1.0, le=1000.0, allow_inf_nan=False)
    cfl_adapt_down: float | None = Field(None, ge=0.1, le=0.95, allow_inf_nan=False)
    cfl_adapt_up: float | None = Field(None, ge=1.01, le=2.0, allow_inf_nan=False)
    cfl_adapt_min: float | None = Field(None, ge=0.1, le=50.0, allow_inf_nan=False)
    linear_tol: float | None = Field(None, ge=1e-8, le=1e-1, allow_inf_nan=False)
    linear_solver_iter: int | None = Field(None, ge=5, le=200)
    cauchy_elems: int | None = Field(None, ge=50, le=2000)
    cauchy_eps: float | None = Field(None, ge=1e-9, le=1e-3, allow_inf_nan=False)
    turb_model: Literal["SA", "SST"] | None = None
    muscl_turb: bool | None = None
    conv_residual_minval: float | None = Field(default=None, ge=-15.0, le=-2.0, allow_inf_nan=False)
    n_normal: int | None = Field(None, ge=65, le=257)
    mesh_level: Literal["coarse", "medium", "fine"] | None = "medium"
    max_iter: int | None = Field(MAX_ITER_DEFAULT["airfoil2d"], ge=100, le=20000)

    @model_validator(mode="after")
    def _validate_airfoil2d(self):
        errs = []
        if self.mesh_level is None:
            self.mesh_level = "medium"
        if self.max_iter is None:
            self.max_iter = MAX_ITER_DEFAULT["airfoil2d"]
        if self.airfoil is not None:
            if self.camber_pct is not None or self.thickness_pct is not None:
                errs.append("airfoil: give either airfoil or camber_pct and thickness_pct, not both")
            bounds_now = {k: v for k, v in AIRFOIL_BOUNDS.items()
                          if k not in ("camber_pct", "thickness_pct")}
        else:
            bounds_now = AIRFOIL_BOUNDS
        low, high = AIRFOIL_BOUNDS["reynolds"], AIRFOIL_HIGH_RE_BOUNDS["reynolds"]
        if self.reynolds > low[1]:
            bounds_now = {k: v for k, v in bounds_now.items() if k != "reynolds"}
            bounds_now["alpha_deg"] = AIRFOIL_HIGH_RE_BOUNDS["alpha_deg"]
            if not high[0] <= self.reynolds <= high[1]:
                errs.append(f"reynolds: {self.reynolds:g} outside [{low[0]:g}, {low[1]:g}] and "
                            f"[{high[0]:g}, {high[1]:g}] for family {self.family}")
            if self.transition != "NONE":
                errs.append(f"transition: must be given as NONE (fully turbulent) for reynolds above {low[1]:g}")
            if self.mesh_level not in AIRFOIL_HIGH_RE_LEVELS:
                errs.append(f"mesh_level: {self.mesh_level} not allowed for reynolds above {low[1]:g} "
                            "(medium or fine)")
        for name, bounds in bounds_now.items():
            _check_bounds(name, getattr(self, name), bounds, self.family, errs)
        if self.transition is None:
            self.transition = "BCM"
        if self.turb_model == "SST" and self.transition == "BCM":
            errs.append("turb_model: SST is incompatible with transition BCM")
        if self.turb_model == "SA" and self.transition == "LM":
            errs.append("turb_model: SA is incompatible with transition LM")
        if self.n_normal is not None and self.n_normal % 2 == 0:
            errs.append(f"n_normal: must be an odd integer, got {self.n_normal}")
        if self.cfl_adapt_min is not None:
            eff_max = self.cfl_max if self.cfl_max is not None else 20.0
            if self.cfl_adapt_min > eff_max:
                errs.append(f"cfl_adapt_min: {self.cfl_adapt_min} exceeds cfl_max {eff_max}")
        if self.restart_from is not None and self.start_file is not None:
            errs.append("start_file: give either restart_from or start_file, not both")
        if errs:
            raise ValueError("\n".join(errs))
        return self


class DroneParams(_BaseCase):
    family: Literal["drone"]
    camber_pct: float = Field(allow_inf_nan=False)
    thickness_pct: float = Field(allow_inf_nan=False)
    span_m: float = Field(allow_inf_nan=False)
    aspect_ratio: float = Field(allow_inf_nan=False)
    taper_ratio: float = Field(allow_inf_nan=False)
    battery_fraction: float = Field(allow_inf_nan=False)
    fidelity: Literal["low", "high"] | None = "low"

    @model_validator(mode="after")
    def _validate_drone(self):
        errs = []
        for name, bounds in DRONE_BOUNDS.items():
            _check_bounds(name, getattr(self, name), bounds, self.family, errs)
        if self.fidelity is None:
            self.fidelity = "low"
        if errs:
            raise ValueError("\n".join(errs))
        return self


CaseParamsUnion = Annotated[
    Inlet2RParams | Inlet3RParams | WedgeParams | CylinderParams | Airfoil2DParams | DroneParams,
    Field(discriminator="family"),
]
CASE_ADAPTER = TypeAdapter(CaseParamsUnion)


class _CaseParamsMeta(type):
    def __instancecheck__(cls, instance):
        return isinstance(instance, _BaseCase)


class CaseParams(metaclass=_CaseParamsMeta):
    """Compatibility wrapper over the discriminated union for direct CaseParams(**d) callers."""

    def __new__(cls, **kwargs):
        return CASE_ADAPTER.validate_python(kwargs)

    @classmethod
    def model_validate(cls, data):
        return CASE_ADAPTER.validate_python(data)

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type, handler):
        return handler.generate_schema(CaseParamsUnion)


def validate(params):
    """(model | None, errors, warnings). Never raises."""
    if not isinstance(params, dict):
        return None, ["params must be a JSON object"], []
    fam = params.get("family")
    try:
        model = CASE_ADAPTER.validate_python(params)
    except ValidationError as exc:
        errors = []
        for e in exc.errors():
            loc = e["loc"]
            if loc and loc[0] in FAMILIES:
                loc = loc[1:]
            where = ".".join(str(x) for x in loc)
            if e["type"] == "extra_forbidden" and where and isinstance(fam, str):
                errors.append(f"{where}: not allowed for family {fam}")
                continue
            msg = e["msg"].removeprefix("Value error, ")
            for line in msg.split("\n"):
                errors.append(f"{where}: {line}" if where else line)
        return None, errors, []
    except Exception as exc:  # noqa: BLE001  (validate must never raise)
        return None, [f"unexpected error while validating: {exc!r}"], []
    warnings = []
    if hasattr(model, "mach") and model.mach != 4.0 and model.family != "inlet3r":
        warnings.append(f"mach = {model.mach:g}: the design table and validation are for Mach 4.0")
    return model, [], warnings


def to_params(model):
    """Plain dict of JSON types, defaults filled in, fields that do not apply left out."""
    return model.model_dump(exclude_none=True)
