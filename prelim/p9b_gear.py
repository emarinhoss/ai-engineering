"""Preliminary design P9b: where the main gear stows (owner ruling PD-28; decision PD-29 supersedes PD-27).

Not yet Fable-reviewed (rulings PD-22, PD-25 and PD-28).

    python -m prelim.p9b_gear study --out runs/task12/pd/2026-11-29/p9b/study     # the candidates, their fit and cost
    python -m prelim.p9b_gear inputs --out runs/task12/pd/2026-11-29/p9b/pass0    # r1's loft inputs, chosen stowage
    python -m prelim.p9b_gear ledger --inputs runs/task12/pd/2026-11-29/p9b/pass0/inputs.json   # data/task12/ledger_r1b.yaml
    python -m prelim.p9b_gear size --out runs/task12/pd/2026-11-29/p9b/pass1      # r1 sized, its inputs measured again

What it does. P9 found that the sponson of PD-27 (P3's ellipsoid scaled as a whole until it holds the folded main gear)
costs so much weight and drag that the lightest W/S 13, A 8 design cannot climb to 20,000 ft at the sizing's cliff
corner C2 inside the guarantee horizon. `study` defines the other places the main gear can go, checks each against
P3's gear boxes on the loft of r0's sizes with the PD-21 layout (the reference of P9's pass 0), and costs each through
the routes P9 used: the loft's wetted areas into the drag build-up, Stage 1's weight equations, no band added. Each is
evaluated on r0 as built with every P9 finding (P9's "r0 with findings", the stowage changed) and on the lightest
design (Stage 1 at 8 h with the candidate's ledger): W0, CD0, hours on station, the largest h at which the corner C2
still climbs to 20,000 ft, and P4's ground rows (overturn, tipback, propeller clearance). The choice follows the rule
in CRITERION, fixed before the run. `inputs`, `ledger` and `size` then do what prelim/p9_r1.py does for PD-27, with the
chosen stowage. Units: ft, lb, in where a name says so.
"""
import argparse
import copy
import json
import math
import time
from pathlib import Path

import numpy as np
import yaml
from scipy.optimize import brentq

from conceptual import stage1
from conceptual import uav
from geometry3d import aircraft as ac
from geometry3d.surfaces import Ellipsoid
from measurement import info_gap
from measurement import robust_sizing as rs
from prelim import p9_r1 as p9
from prelim import p9_study as st

REPO = p9.REPO
REVIEW = "Not yet Fable-reviewed (rulings PD-22, PD-25 and PD-28)"
LEDGER_R1B = REPO / "data/task12/ledger_r1b.yaml"
P9_PASS1 = REPO / "runs/task12/pd/2026-11-28/p9/pass1/pass.json"
CORNER = "C2"                                   # the cliff corner that failed in P9 (its label starts with this)
# Raymer Table 12.5 (p. 287): wheel and tyre with a fairing, D/q per ft^2 of frontal area; p. 286-288: x 1.2 for mutual
# interference, the 7 % for open wells only for a retractable gear (Alexandria notes, Raymer ch. 12, "Landing gear")
FAIRED_TYRE_DQ, FIXED_INTERFERENCE = 0.13, 1.2
SPECK = 1e-3                                    # a sponson this small (ft) stands for "no sponson" on the loft
# the reshaped sponson's search grid: centre ahead of the main wheel (share of length; behind it, negative, for an aft
# fold), width and depth over r0's depth
GRID_AHEAD = tuple(round(0.25 + 0.05 * i, 2) for i in range(9))          # 0.25 to 0.65
GRID_WIDTH = tuple(round(0.60 + 0.05 * i, 2) for i in range(17))         # 0.60 to 1.40
GRID_DEPTH = tuple(round(1.00 + 0.05 * i, 2) for i in range(17))         # 1.00 to 1.80
GRID_FOLDS = ("forward", "aft")
LENGTH_LO, LENGTH_HI, LENGTH_STEP = 0.5, 3.0, 0.05   # the sponson lengths tried, over Stage 1's length
FUSELAGE_PIVOT_Y = tuple(round(0.2 + 0.1 * i, 1) for i in range(15))      # 0.2 to 1.6 ft off the centre line
FUSELAGE_PIVOT_Z = tuple(round(-1.7 + 0.1 * i, 1) for i in range(15))     # -1.7 to -0.3 ft from the reference line
CRITERION = ("A candidate is eligible if (1) its stowed gear fits (P3's boxes inside their body with P3's 1.0 in "
             "clearance, clear of every other box) on the reference loft and on its last lightest design, (2) it meets R8 "
             "(a retractable tricycle gear) and (3) its last lightest design passes P4's ground rows: overturn at most 63 deg "
             "over the payload-on loadings, tipback at least 15 deg at nominal empty weight, propeller ground clearance at "
             "rotation at least 9 in. A row that one of the candidate's measured rules places at its limit (the track by "
             "the overturn rule, shorter legs by the clearance rule, the sponson length by the fit) also passes 'at its "
             "limit' when the design converged under PD-26 item 2's tolerances. Among the eligible, the one whose last "
             "lightest design climbs to 20,000 ft at corner C2 up to the largest h is chosen; within 0.001 in h, the "
             "lighter design. If that h is below h_T 1.05, nothing is chosen (brief).")


def log_none(*a, **k):
    pass


# ---- the reference and its sponson ---------------------------------------------------------------------------------
def reference():
    """P9's pass-0 reference: r0's sizes with the PD-21 layout, r0's ledger with P9's fixed entries, the extension and
    Multhopp's ratio from P4b's record, P3's arrangement file."""
    d, L0, ext, mult, _ = p9.reference_record()
    L = dict(L0, **{k: v["value"] for k, v in p9.fixed_entries().items()})
    return d, L, yaml.safe_load(p9.ARRANGEMENT.read_text()), ext, mult


def stage1_sponson(d, L):
    """Stage 1's own sponson of a record (length and depth at factor 1): the record's divided by its ledger's factors."""
    gt = d["layout"]["gear_track"]
    k = L.get("sponson_size_factor", 1.0)
    return (gt["sponson_length_ft"] / L.get("sponson_length_factor", k),
            gt["sponson_depth_ft"] / L.get("sponson_depth_factor", k))


def shaped(d, L, kL, kW, kD):
    """The record with its sponson length kL, width kW and depth kD times Stage 1's own sponson (width over its depth)."""
    sl0, sd0 = stage1_sponson(d, L)
    d1 = copy.deepcopy(d)
    gt = d1["layout"]["gear_track"]
    gt["sponson_length_ft"], gt["sponson_width_ft"], gt["sponson_depth_ft"] = kL * sl0, kW * sd0, kD * sd0
    return d1


def with_placement(L, shape):
    """Ledger values with the sponson centre placement and the fold direction of a shape."""
    return dict(L, sponson_centre_ahead_of_main_wheel_over_length=shape["ahead"], main_gear_fold=shape["fold"])


def clearance(d, L, A, ext, shape):
    """Least clearance (in) of P3's main-gear boxes to their sponson for a shape {kL, kW, kD, ahead, fold}."""
    return p9.gear_clearance_in(shaped(d, L, shape["kL"], shape["kW"], shape["kD"]), with_placement(L, shape), A, ext)


def least_length(d, L, A, ext, kW, kD, ahead, fold, tol=p9.SPONSON_TOL):
    """The least length factor (to tol) at which the gear boxes fit a sponson of width kW, depth kD and the placement
    and fold given; None if no length up to LENGTH_HI holds them. The clearance is not monotonic in the length (the
    centre moves with it), so the lengths are first stepped by LENGTH_STEP from LENGTH_LO to the first that holds the
    gear, then bisected between it and the step before (a window of fit narrower than a step can be missed)."""
    need = ac.val(A["arrangement"]["box_clearance_in"])
    ok = lambda k: clearance(d, L, A, ext, {"kL": k, "kW": kW, "kD": kD, "ahead": ahead, "fold": fold}) >= need - 1e-9
    n = round((LENGTH_HI - LENGTH_LO) / LENGTH_STEP)
    steps = [LENGTH_LO + LENGTH_STEP * i for i in range(n + 1)]
    first = next((i for i, k in enumerate(steps) if ok(k)), None)
    if first is None:
        return None
    if first == 0:
        return steps[0]
    lo, hi = steps[first - 1], steps[first]
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return hi


def wetted_index(s):
    """Stage 1's (7.12) wetted area of a shaped sponson over r0's: length times the mean of width and depth."""
    return s["kL"] * 0.5 * (s["kW"] + s["kD"])


def frontal_index(s):
    """Frontal area of a shaped sponson over r0's (an ellipse of width times depth)."""
    return s["kW"] * s["kD"]


def reshape_search(d, L, A, ext, folds=GRID_FOLDS, log=log_none):
    """Every shape of the grid that holds the gear with its least length; the shapes of least wetted area and of
    least frontal area (ties to the smaller wetted area), per fold and over both."""
    rows = []
    for fold in folds:
        # an aft fold stows the gear behind the pivot, so its sponson centre is behind the wheel (a negative share)
        for ahead in (GRID_AHEAD if fold == "forward" else tuple(-x for x in GRID_AHEAD)):
            for kW in GRID_WIDTH:
                for kD in GRID_DEPTH:
                    kL = least_length(d, L, A, ext, kW, kD, ahead, fold)
                    if kL is not None:
                        s = {"kL": kL, "kW": kW, "kD": kD, "ahead": ahead, "fold": fold}
                        rows.append(dict(s, wetted_index=wetted_index(s), frontal_index=frontal_index(s)))
            log(f"reshape grid: fold {fold}, centre {ahead:g}: {len(rows)} shapes hold the gear so far")
    best = lambda rs_, key: min(rs_, key=lambda r: (r[key], r["wetted_index"])) if rs_ else None
    out = {"n_tried": len(folds) * len(GRID_AHEAD) * len(GRID_WIDTH) * len(GRID_DEPTH), "n_fit": len(rows),
           "least_wetted": best(rows, "wetted_index"), "least_frontal": best(rows, "frontal_index"),
           "per_fold": {f: best([r for r in rows if r["fold"] == f], "wetted_index") for f in folds},
           "grid": {"ahead": GRID_AHEAD, "width": GRID_WIDTH, "depth": GRID_DEPTH, "length_hi": LENGTH_HI}}
    out["top_least_wetted"] = sorted(rows, key=lambda r: r["wetted_index"])[:20]
    out["all"] = rows                                   # not written to the record (the Pareto step reads it)
    return out


def uniform(d, L, A, ext, ahead):
    """PD-27's rule (prelim/p9_r1.sponson_scale: one factor on length and depth, the least to SPONSON_TOL between 1 and
    2) on Stage 1's own sponson of the record, with the centre `ahead` of its length ahead of the wheel."""
    need = ac.val(A["arrangement"]["box_clearance_in"])
    s = lambda k: {"kL": k, "kW": k, "kD": k, "ahead": ahead, "fold": "forward"}
    ok = lambda k: clearance(d, L, A, ext, s(k)) >= need - 1e-9
    lo, hi = 1.0, 2.0
    if ok(lo):
        return s(lo)
    if not ok(hi):
        raise ValueError(f"no sponson up to {hi} times Stage 1's holds the gear")
    while hi - lo > p9.SPONSON_TOL:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return s(hi)


# ---- (a) the main gear in the fuselage -----------------------------------------------------------------------------
def fuselage_fit(d, L, A, ext):
    """Candidate (a): each main leg pivots inside the fuselage at the main-wheel station and folds forward or aft
    along the body (P3's convention for the boxes: leg, leg, wheel, P3's gaps); the leg runs from the pivot to the
    wheel on the ground at Stage 1's half track, so it is longer than in a sponson. Every pivot of a grid across the
    lower body is tried. A pivot fits when the three boxes of both sides are inside the fuselage skin with P3's
    clearance and overlap none of the other boxes (engine, payload bays, avionics, nose gear, wing carry-through,
    turret) nor each other. An inward fold (Raymer Fig. 11.13a) needs a leg no longer than the body's half width."""
    model = p9.loft(d, L, A, ext)
    boxes, _ = ac.arrangement(model, p9.loft_record(d, L), L, A)
    others = {n: b for n, b in boxes.items() if not n.startswith("main_gear_")}
    a = A["arrangement"]
    need = ac.val(a["box_clearance_in"])
    gap, strut = a["gear_bay_gap_in"] / 12.0, L["strut_width_in"] / 12.0
    tyre = model["tyre_main"]
    axle = model["ground_z"] + 0.5 * tyre["diameter"]
    half = d["layout"]["gear_track"]["half_track_ft"]
    x = d["layout"]["x_main"]
    rows = []
    for fold, direction in (("forward", -1), ("aft", +1)):
        for y in FUSELAGE_PIVOT_Y:
            for z in FUSELAGE_PIVOT_Z:
                leg = math.hypot(half - y, z - axle)
                side = {}
                for sign, tag in ((-1.0, "left"), (1.0, "right")):
                    _, _, mb = ac.stowed_gear((x, sign * y, z), z - leg, tyre, strut, gap, direction)
                    side.update({f"{tag}_{k}": b for k, b in mb.items()})
                skin = min(12.0 * ac.clearance_margin(model["fuselage"], b) for b in side.values())
                hits = sorted({o for n, b in side.items() for o, ob in others.items() if ac.overlap_volume(b, ob) > 0.0})
                own = sum(ac.overlap_volume(side[f"left_{k}"], side[f"right_{k2}"]) for k in ("leg_1", "leg_2", "wheel")
                          for k2 in ("leg_1", "leg_2", "wheel"))
                rows.append({"fold": fold, "pivot_y_ft": y, "pivot_z_ft": z, "leg_ft": leg, "skin_clearance_in": skin,
                             "overlaps": hits, "left_right_overlap_ft3": own,
                             "fits": skin >= need - 1e-9 and not hits and own == 0.0})
    fits = [r for r in rows if r["fits"]]
    best_skin = max(rows, key=lambda r: r["skin_clearance_in"])
    clear = [r for r in rows if not r["overlaps"] and r["left_right_overlap_ft3"] == 0.0]
    leg_in = math.hypot(half - 0.5 * model["D_f"], axle)
    return {"fits": bool(fits), "n_pivots": len(rows), "n_fit": len(fits), "best": max(fits, key=lambda r: r["skin_clearance_in"]) if fits else None,
            "best_skin_clearance": best_skin,
            "best_skin_clearance_without_overlap": max(clear, key=lambda r: r["skin_clearance_in"]) if clear else None,
            "required_in": need, "half_track_ft": half, "fuselage_half_width_ft": 0.5 * model["D_f"],
            "inward_fold": {"leg_from_body_side_ft": leg_in, "body_half_width_ft": 0.5 * model["D_f"],
                            "fits": leg_in <= 0.5 * model["D_f"] - need / 12.0}}


# ---- (d) the main gear in the wing ---------------------------------------------------------------------------------
def wing_fit(d, L, A, ext):
    """Candidate (d, wing): the wheel stows in the wing at the half track (Raymer Fig. 11.12). The loft's wing depth
    at the half track, the deepest point between the spars, against the tyre with P3's gap and clearance both sides;
    and an inward fold of the leg against the distance from the half track to the body side. Stage 1's own check
    (gear_track.fits_wing) is reported with it."""
    model = p9.loft(d, L, A, ext)
    gt = d["layout"]["gear_track"]
    a = A["arrangement"]
    f0 = ac.val(a["front_spar_chord_fraction"])
    zl, zu = model["wing"].depth_at(gt["half_track_ft"], np.linspace(f0, f0 + L["wing_tank_chord_fraction"], 50))
    depth_in = 12.0 * float(np.max(zu - zl))
    need_in = model["tyre_main"]["diameter"] * 12.0 + 2.0 * (a["gear_bay_gap_in"] + ac.val(a["box_clearance_in"]))
    axle = model["ground_z"] + 0.5 * model["tyre_main"]["diameter"]
    leg = model["wing"].z0 - axle
    room = gt["half_track_ft"] - 0.5 * model["D_f"]
    return {"fits": depth_in >= need_in and leg <= room, "wing_depth_at_half_track_in": depth_in, "needed_in": need_in,
            "leg_from_wing_ft": leg, "half_track_to_body_side_ft": room,
            "stage1_fits_wing": gt["fits_wing"], "stage1_wing_depth_at_wheel_in": gt["wing_depth_at_wheel_in"],
            "stage1_tyre_diameter_in": gt["tyre_diameter_in"]}


# ---- (b) a fixed main gear with wheel fairings ---------------------------------------------------------------------
def fairing_factor(d, L, A):
    """Candidate (b): the least scale of r0's sponson ellipsoid (P3's semi-axes over size) that, centred on the axle of
    the wheel on the ground, holds P3's wheel box with P3's clearance: the closed wheel fairing whose skin is costed
    at the sponson's weight per ft^2 (a judgement: a real fairing is open below the tyre, so this skin is an upper
    value). Its drag is Table 12.5's faired-wheel value, not its wetted area."""
    model = ac.build(p9.loft_record(d, L), L, A)
    sl0, sd0 = stage1_sponson(d, L)
    fa, fb, fc = A["loft"]["sponson_semi_axes_over_size"]
    tyre, gap = model["tyre_main"], A["arrangement"]["gear_bay_gap_in"] / 12.0
    need = ac.val(A["arrangement"]["box_clearance_in"]) / 12.0
    r, hw = 0.5 * tyre["diameter"] + gap, 0.5 * tyre["width"] + gap
    pts = ac.box_points(ac.box(-r, r, -hw, hw, -r, r))
    ok = lambda k: Ellipsoid((0.0, 0.0, 0.0), fa * k * sl0, fb * k * sd0, fc * k * sd0).inside(pts, need).all()
    lo, hi = 0.05, 2.0
    while hi - lo > p9.SPONSON_TOL:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return {"scale": hi, "length_ft": hi * sl0, "depth_ft": hi * sd0, "wheel_box_half_ft": [r, hw, r]}


# ---- (d) shorter legs ----------------------------------------------------------------------------------------------
def shorter(d, factor):
    """The record with its main gear `factor` times as long and Stage 1's centre-of-gravity height to match
    (uav.layout: gear length plus half the fuselage diameter)."""
    d1 = copy.deepcopy(d)
    d1["gear_length_in"] = factor * d["gear_length_in"]
    d1["layout"]["h_cg"] = d1["gear_length_in"] / 12.0 + 0.5 * d["fuselage"]["diameter"]
    return d1


def p4_clearance_in(d, L, A, ext, multhopp):
    """P4's propeller ground clearance at rotation on a record (P4's route: the wing placed, the wheels by tipback)."""
    L4 = dict(L, fuselage_cm_alpha_factor=multhopp)
    return p9.p4_route(d, L4, A, ext, log_none)["evaluation"]["ground"]["propeller_clearance_in"]


def gear_length_factor(d, L, A, ext, multhopp):
    """Candidate (d, shorter legs): the main gear shortened until P4's route gives Raymer's 9 in of propeller clearance
    at rotation (p. 222), the wheel moving forward by the tipback rule as the centre of gravity drops."""
    need = L["prop_clearance_in"]
    at = lambda f: p4_clearance_in(shorter(d, f), L, A, ext, multhopp) - need
    f = brentq(at, 0.8, 1.0, xtol=1e-5)
    return {"factor": f, "clearance_in": at(f) + need, "clearance_at_1_in": at(1.0) + need, "required_in": need,
            "gear_in": f * d["gear_length_in"]}


# ---- the track (P4's ground row 'overturn') ------------------------------------------------------------------------
def track_factor(d, L, lay, overturn_max_deg):
    """Stage 1 sizes the half track by Raymer's 63 deg overturn rule (p. 232; uav.overturn_track) at its own centre of
    gravity and wheel positions. P4's route places the wing and the main wheels again, so the same rule at P4's
    positions asks for another track. From the largest overturn angle of P4's payload-on loadings, the distance of
    that loading's centre of gravity behind the nose wheel follows; the half track that gives it 63 deg, over Stage
    1's own half track (the record's divided by its factor), is the factor Stage 1 then carries."""
    t = d["layout"]["gear_track"]["half_track_ft"]
    h, dx = d["layout"]["h_cg"], lay["x_main"] - lay["x_nose"]
    arm = h / (math.tan(math.radians(overturn_max_deg)) * math.sin(math.atan(t / dx)))
    need = uav.overturn_track(lay["x_main"], lay["x_nose"], lay["x_nose"] + arm, h, L["overturn_max_deg"])
    return need / (t / L.get("main_gear_half_track_factor", 1.0))


# ---- the candidates: each a rule that measures its ledger entries on a record -----------------------------------
def sponson_entries(s):
    return {"main_gear_stowage": "sponsons", "sponson_length_factor": s["kL"], "sponson_width_factor": s["kW"],
            "sponson_depth_factor": s["kD"], "sponson_centre_ahead_of_main_wheel_over_length": s["ahead"],
            "main_gear_fold": s["fold"]}


def shape_of(entries):
    return {"kL": entries["sponson_length_factor"], "kW": entries["sponson_width_factor"],
            "kD": entries["sponson_depth_factor"], "ahead": entries["sponson_centre_ahead_of_main_wheel_over_length"],
            "fold": entries["main_gear_fold"]}


def lofted(d, L, entries):
    """The record and ledger values the loft of a candidate is built from: its sponson (a speck if it has none)."""
    if entries["main_gear_stowage"] == "sponsons":
        s = shape_of(entries)
        return shaped(d, L, s["kL"], s["kW"], s["kD"]), with_placement(L, s)
    d1 = copy.deepcopy(d)                                   # a speck of SPECK ft each way (P4 and the gates need a body)
    gt = d1["layout"]["gear_track"]
    gt["sponson_length_ft"] = gt["sponson_width_ft"] = gt["sponson_depth_ft"] = SPECK
    return d1, L


def loft_factors(d, L, A, ext, entries):
    """The loft's wetted areas over Stage 1's and the tank factor (P9's area_and_tank_factors) with the candidate's
    sponson; with no sponson the loft carries a speck and the sponson factor is 1 (Stage 1's area is 0 or, for the
    fixed gear's fairings, not a drag area)."""
    d1, L1 = lofted(d, L, entries)
    f, _ = p9.area_and_tank_factors(d1, L1, A, ext)
    if entries["main_gear_stowage"] != "sponsons":
        f["loft_wetted_factor_sponsons"] = 1.0
    return f


def measure(d, L, A, ext, multhopp, rule):
    """A candidate's ledger entries measured on a record (d, its ledger values L): rule {"stowage": "sponsons",
    "fuselage" or "fixed"; for sponsons either "uniform": the centre placement of PD-27's one-factor rule, or "shape":
    {kW, kD, ahead, fold} with the least length; "shorter": legs to P4's 9 in}. In order: the gear length, the sponson
    (or the fairing), the loft factors, the track by the overturn rule at P4's positions."""
    entries, detail, dd = {}, {}, d
    if rule.get("shorter"):
        base = shorter(d, 1.0 / L.get("main_gear_length_factor", 1.0))         # the gear of Stage 1's own rule
        g = gear_length_factor(base, L, A, ext, multhopp)
        entries["main_gear_length_factor"], detail["shorter_legs"] = g["factor"], g
        dd = shorter(base, g["factor"])
    if rule["stowage"] == "sponsons":
        if "uniform" in rule:
            s = uniform(dd, L, A, ext, rule["uniform"])
        else:
            sh = rule["shape"]
            kL = least_length(dd, L, A, ext, sh["kW"], sh["kD"], sh["ahead"], sh["fold"])
            if kL is None:
                raise ValueError(f"no sponson of the shape {sh} up to LENGTH_HI holds the gear")
            s = dict(sh, kL=kL)
        entries.update(sponson_entries(s))
        detail["clearance_in"] = clearance(dd, L, A, ext, s)
    elif rule["stowage"] == "fixed":
        fair = fairing_factor(dd, L, A)
        detail["fairing"] = fair
        entries.update(main_gear_stowage="fixed", sponson_length_factor=fair["scale"], sponson_width_factor=fair["scale"],
                       sponson_depth_factor=fair["scale"], fixed_gear_tyre_drag_per_area=FAIRED_TYRE_DQ,
                       fixed_gear_interference=FIXED_INTERFERENCE)
    else:
        entries["main_gear_stowage"] = "fuselage"
    entries.update(loft_factors(dd, L, A, ext, entries))
    d1, L1 = lofted(dd, L, entries)
    route = p9.p4_route(d1, dict(L1, fuselage_cm_alpha_factor=multhopp), A, ext, log_none)
    ov = route["evaluation"]["envelope"]["payload_on"]["overturn_max_deg"]
    entries["main_gear_half_track_factor"] = track_factor(dd, L, route["layout"], ov)
    detail["track"] = {"overturn_max_deg_before": ov, "factor": entries["main_gear_half_track_factor"],
                       "half_track_ft_before": dd["layout"]["gear_track"]["half_track_ft"]}
    return entries, detail


def drag_index(s, d, L):
    """Stage 1's parasite drag area of the two sponsons of a shape, ft^2, without the loft factor and Q: Cf at the
    sponson's length, FF (12.31) on its equivalent diameter, the (7.12) area; at 20,000 ft and 250 ft/s, the speed of
    Stage 1's CD0 at the mission altitude."""
    from conceptual import raymer_aero as aero
    sl0, sd0 = stage1_sponson(d, L)
    l, w, h = s["kL"] * sl0, s["kW"] * sd0, s["kD"] * sd0
    atm, V = uav.isa(L["mission_altitude_ft"]), 250.0
    cf = aero.cf_component(atm["rho"], V, l, atm["mu"], V / atm["a"], L["roughness_k_ft"], 0.0)
    return cf * aero.form_factor_fuselage(l / math.sqrt(w * h)) * 2.0 * 3.4 * L["fuselage_fill"] * l * 0.5 * (w + h)


def pareto(rows):
    """The shapes no other shape beats on both the wetted area (weight) and the drag index (drag)."""
    return [r for r in rows if not any(o["wetted_index"] <= r["wetted_index"] and o["drag_index"] <= r["drag_index"]
                                       and (o["wetted_index"], o["drag_index"]) != (r["wetted_index"], r["drag_index"])
                                       for o in rows)]


def best_climbing_shape(grid, d, L, A, ext, multhopp, b0, base, corner, shorter_legs, log=log_none):
    """Candidate (c, best climbing): of the forward-folding shapes of the grid, those on the Pareto front of wetted
    area and drag index are each measured as candidates and flown at corner C2 on r0 as built with every finding;
    the one that climbs to the highest h is kept (ties within 0.001 to the lighter r0 with findings)."""
    rows = [dict(r, drag_index=drag_index(r, d, L)) for r in grid["all"] if r["fold"] == "forward"]
    front = sorted(pareto(rows), key=lambda r: r["wetted_index"])
    flown = []
    for r in front:
        rule = {"stowage": "sponsons", "shape": {k: r[k] for k in ("kW", "kD", "ahead", "fold")}, "shorter": shorter_legs}
        ent, _ = measure(d, L, A, ext, multhopp, rule)
        e = dict(base, **ent)
        v = st.built_values(b0, e)
        h = st.climb_limit_h(b0, corner["moved"], e, p9.LEDGER_R1)
        flown.append(dict(r, climb_limit_h=h, W0_lb=v["W0_lb"], CD0_mission_altitude=v["CD0"]["mission_altitude"]))
        log(f"  front shape W {r['kW']:g} D {r['kD']:g} centre {r['ahead']:g} L {r['kL']:.3f}: wetted {r['wetted_index']:.3f}, "
            f"drag {r['drag_index']:.4f}, r0+findings W0 {v['W0_lb']:.1f} lb, climb h {h:.3f}")
    top = max(f["climb_limit_h"] for f in flown)
    best = min((f for f in flown if f["climb_limit_h"] >= top - 1e-3), key=lambda f: f["W0_lb"])
    return {"front": flown, "best": best}


def rules(detail):
    """The candidates as measuring rules (PD-28: a to d), with what each is and why it can or cannot stow the gear."""
    keep = lambda s: {k: s[k] for k in ("kW", "kD", "ahead", "fold")}
    rs_ = detail["reshape"]
    out = {
        "PD-27": ("PD-27 (P9 as recorded): r0's sponson scaled as a whole, centre 0.3 of its length ahead of the wheel",
                  {"stowage": "sponsons", "uniform": 0.3}),
        "a_fuselage": ("main gear retracting into the fuselage (pivot inside the body at the wheel station, folding along it); no sponsons",
                       {"stowage": "fuselage"}),
        "b_fixed_faired": ("fixed main gear with closed wheel fairings (Raymer Table 12.5 faired wheel, streamlined strut, x 1.2); no sponsons",
                           {"stowage": "fixed"}),
        "c0_uniform_0.4": ("PD-27's rule with the centre 0.4 of its length ahead of the wheel (P9's sensitivity)",
                           {"stowage": "sponsons", "uniform": 0.4}),
        "c1_least_wetted": ("sponson re-shaped (length, width and depth apart, centre placed): least wetted area of the grid",
                            {"stowage": "sponsons", "shape": keep(rs_["least_wetted"])}),
        "c2_least_frontal": ("sponson re-shaped: least frontal area of the grid",
                             {"stowage": "sponsons", "shape": keep(rs_["least_frontal"])}),
        "c3_best_climbing": ("sponson re-shaped: of the grid's Pareto front of wetted area and drag index, the shape that climbs highest at C2",
                             {"stowage": "sponsons", "shape": keep(detail["best_climbing"]["best"])}),
        "d1_shorter_legs": ("legs shortened to P4's 9 in propeller clearance, PD-27's sponson rule",
                            {"stowage": "sponsons", "uniform": 0.3, "shorter": True}),
        "d2_shorter_legs_reshaped": ("legs shortened to P4's 9 in propeller clearance, sponson re-shaped (best climbing of the shortened grid's front)",
                                     {"stowage": "sponsons", "shape": keep(detail["best_climbing_shorter_legs"]["best"]), "shorter": True}),
        "d3_wing": ("main gear retracting into the wing at the half track; no sponsons (costed as (a): the wing's cut-outs are not in Stage 1's weight route)",
                    {"stowage": "fuselage"}),
        "d4_fold_aft": ("the main gear folding aft into a re-shaped sponson (the least wetted area of the aft folds; the mirror of c1)",
                        {"stowage": "sponsons", "shape": keep(rs_["per_fold"]["aft"])}),
    }
    return {k: {"what": w, "rule": r} for k, (w, r) in out.items()}


def fits_on(name, c, d, L, A, ext, entries, detail):
    """The geometric check of a candidate on a record: a sponson's least clearance, the fuselage and wing checks of the
    reference, nothing for the fixed gear."""
    need = ac.val(A["arrangement"]["box_clearance_in"])
    if c["rule"]["stowage"] == "sponsons":
        dd = shorter(d, entries["main_gear_length_factor"] / L.get("main_gear_length_factor", 1.0)) \
            if "main_gear_length_factor" in entries else d
        cl = clearance(dd, L, A, ext, shape_of(entries))
        return {"fits": cl >= need - 1e-9, "clearance_in": cl, "required_in": need}
    if c["rule"]["stowage"] == "fixed":
        return {"fits": True, "note": "nothing stows (R8 asks for a retractable gear)"}
    key = "wing" if name.startswith("d3") else "fuselage"
    return {"fits": detail[key]["fits"], "note": f"the {key} check on the reference loft"}


# ---- the candidate ledgers and their evaluation --------------------------------------------------------------------
STOWAGE_ENTRIES = ("main_gear_stowage", "sponson_length_factor", "sponson_width_factor", "sponson_depth_factor",
                   "sponson_centre_ahead_of_main_wheel_over_length", "main_gear_fold", "main_gear_length_factor",
                   "main_gear_half_track_factor", "fixed_gear_tyre_drag_per_area", "fixed_gear_interference")
LOFT_ENTRIES = tuple("loft_wetted_factor_" + k for k in p9.COMPONENTS) + ("tank_volume_factor",)


def stowage_entry(name, value, where):
    """A ledger entry of P9b (no band). where: the record that gives it."""
    what = {"main_gear_stowage": "where the main gear stows: sponsons, fuselage (no sponsons) or fixed (faired wheels)",
            "sponson_length_factor": "sponson length over Stage 1's (the least that holds the folded gear)",
            "sponson_width_factor": "sponson width over Stage 1's depth",
            "sponson_depth_factor": "sponson depth over Stage 1's",
            "sponson_centre_ahead_of_main_wheel_over_length": "sponson centre ahead of the main wheel, share of its length",
            "main_gear_fold": "direction the main leg folds (P3: forward)",
            "main_gear_length_factor": "main gear length over Stage 1's rule (P4's 9 in propeller clearance at rotation)",
            "main_gear_half_track_factor": "half track over Stage 1's: the 63 deg overturn rule at P4's positions and loadings",
            "fixed_gear_tyre_drag_per_area": "Raymer Table 12.5 p. 287: wheel and tyre with fairing, D/q per ft^2 of frontal area",
            "fixed_gear_interference": "Raymer p. 286-288: gear drag sum x 1.2 for mutual interference (no open wells)"}[name]
    conf = "published" if name.startswith("fixed_gear_") else ("definition" if isinstance(value, str) else "computed")
    return {"value": value, "units": "-", "confidence": conf, "source": f"P9b (decision PD-29): {what}; {where}"}


def candidate_ledger_text(entries, where):
    """r1's ledger (data/task12/ledger_r1.yaml) with PD-27's sponson_size_factor removed, the loft factors replaced and
    the candidate's stowage entries added."""
    text = p9.LEDGER_R1.read_text()
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("sponson_size_factor:")]
    text = "\n".join(lines) + "\n"
    for name in LOFT_ENTRIES:
        text = p9.change_value(text, name, float(entries[name]), f"P9b candidate: {where}")
    add = ["  # --- P9b (decision PD-29): the main-gear stowage, entries without a band ---"]
    for name in STOWAGE_ENTRIES:
        if name in entries:
            add.append(p9.entry_line(name, stowage_entry(name, entries[name], where)))
    return text + "\n".join(add) + "\n"


def base_entries(L1):
    """P9's r1 entries without PD-27's sponson and the loft factors (they are the candidate's)."""
    return {k: v for k, v in st.r1_entries(L1).items() if k not in ("sponson_size_factor",) + LOFT_ENTRIES}


def corner_of(pass1, prefix=CORNER):
    return next(c for c in pass1["sizing"]["corner_sets"]["cliff"] if c["label"].startswith(prefix))


def ground_rows(e, L):
    """P4's ground rows on a P4 evaluation: overturn over the payload-on loadings, tipback at nominal empty weight
    (the wheel is placed by it), propeller clearance at rotation. The track and the wheel are placed by the rules
    these rows check, so a row at its limit is compared with 1e-6 deg to spare."""
    on = e["envelope"]["payload_on"]
    tb = e["envelope"]["payload_on_by_empty_weight_factor"]["1"]["tipback_min_deg"]
    pc = e["ground"]["propeller_clearance_in"]
    return {"overturn_max_deg": on["overturn_max_deg"], "overturn_limit_deg": L["overturn_max_deg"],
            "overturn": "pass" if on["overturn_max_deg"] <= L["overturn_max_deg"] + 1e-6 else "fail",
            "tipback_min_nominal_deg": tb, "tipback_min_at_1.05_deg": e["envelope"]["payload_on_by_empty_weight_factor"]["1.05"]["tipback_min_deg"],
            "tipback_limit_deg": L["tipback_angle_deg"], "tipback": "pass" if tb >= L["tipback_angle_deg"] - 1e-6 else "fail",
            "propeller_clearance_in": pc, "propeller_clearance_limit_in": L["prop_clearance_in"],
            "propeller_clearance": "pass" if pc >= L["prop_clearance_in"] - 1e-6 else "fail"}


def lightest(name, tag, entries, folder, corner, A):
    """Stage 1 at 8 h (the bisection's lower end of P9's sizing) with a candidate's ledger: its record, Stage 1 rows,
    nominal values, the climb at the corner, P4's ground rows."""
    lp = folder / "ledgers" / f"{name}_{tag}.yaml"
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_text(candidate_ledger_text(entries, f"{lp.relative_to(REPO)} (P9b study, candidate {name}, {tag})"))
    uav.load_ledger(lp)
    with p9.ledger_in_use(lp):
        a, _, rec = rs.sized_aircraft_guess(p9.POWER, p9.W_S, p9.ASPECT, rs.L_LO, rs.first_guess(p9.POWER, rs.L_LO), rs.VC_RULE)
        row = dict(rs.candidate_row(p9.POWER, p9.W_S, p9.ASPECT), L_sized_h=rs.L_LO, W0_lb=rec["W0_lb"], fuel_lb=rec["fuel_lb"])
        path = rs.write_record_rec(row, folder / "lightest" / f"{name}_{tag}", rec)
        dd = a["design"]
        comp = stage1.compliance(dd, dd["ledger_used"], a["layout"], a["performance"], *a["fuel_volume"], rs._raw())
        b8 = info_gap.Built(path)
        nominal = st.built_values(b8, {})
        lim = st.climb_limit_h(b8, corner["moved"], {}, lp)
    d8, L8 = p9.load(path), uav.load_ledger(path.parent / "ledger.yaml")[0]
    d4, L4 = lofted(d8, L8, entries)
    route = p9.p4_route(d4, L4, A, L8["fuselage_extension_ft"], log_none)
    return {"ledger": str(lp.relative_to(REPO)), "ledger_sha256": p9.sha256(lp), "record": str(path.relative_to(REPO)),
            "W0_lb": rec["W0_lb"], "fuel_lb": rec["fuel_lb"], "We_lb": rec["We_lb"], "span_ft": rec["wing"]["span"],
            "nominal": nominal, "climb_limit_h": lim, "stage1_rows_failed": [r["requirement"] for r in comp if r["met"] is False],
            "ground": ground_rows(route["evaluation"], L8), "p4_x_le_ft": route["layout"]["x_le"],
            "p4_x_main_ft": route["layout"]["x_main"]}, d8, L8


def kinds_of(entries):
    """The measured entries of a candidate and how compare_inputs compares them (all ratios)."""
    return {k: "ratio" for k, v in entries.items() if not isinstance(v, str)
            and k not in ("fixed_gear_tyre_drag_per_area", "fixed_gear_interference",
                          "sponson_centre_ahead_of_main_wheel_over_length")}


def evaluate(name, c, ref, folder, b0, base, corner, detail, log=log_none):
    """One candidate, in passes as PD-26 item 2 sizes r1: its entries measured on the reference give r0 as built with
    every finding and this stowage (W0, CD0, hours, the climb at the corner) and the first lightest design; measured
    again on each lightest design, they size the next, until the entries measured on a design are within PD-26's
    tolerances of those it was sized with (at most p9.MAX_PASSES designs). The last design is the one the table
    reports, with its fit, Stage 1 rows, climb and P4's ground rows; the last comparison says whether it converged."""
    d, L, A, ext, mult = ref
    ent, det = measure(d, L, A, ext, mult, c["rule"])
    e = dict(base, **ent)
    out = {"entries_reference": ent, "detail_reference": det, "fit_reference": fits_on(name, c, d, L, A, ext, ent, detail),
           "r0_with_findings": st.built_values(b0, e),
           "r0_with_findings_climb_limit_h": st.climb_limit_h(b0, corner["moved"], e, p9.LEDGER_R1), "passes": []}
    for n in range(1, p9.MAX_PASSES + 1):
        light, dn, Ln = lightest(name, f"pass{n}", ent, folder, corner, A)
        try:
            new, det = measure(dn, Ln, A, Ln["fuselage_extension_ft"], Ln["fuselage_cm_alpha_factor"], c["rule"])
        except ValueError as err:                      # the candidate's shape holds the gear on no length here
            light.update(entries=ent, measured_on_it=None, comparison={}, converged=False,
                         fit={"fits": False, "note": f"measured on this design: {err}"})
            out["passes"].append(light)
            log(f"  {name} pass {n}: W0 {light['W0_lb']:.1f} lb; {err}")
            break
        rows, ok = p9.compare_inputs(ent, new, kinds_of(ent))
        light.update(entries=ent, measured_on_it=new, detail_measured_on_it=det, comparison=rows, converged=ok,
                     fit=fits_on(name, c, dn, Ln, A, Ln["fuselage_extension_ft"], ent, detail))
        out["passes"].append(light)
        log(f"  {name} pass {n}: W0 {light['W0_lb']:.1f} lb, climb h {light['climb_limit_h']:.3f}, "
            + ("converged" if ok else "changed: " + ", ".join(k for k, r in rows.items() if not r["within"])))
        if ok:
            break
        ent = new
    out["lightest_8h"] = out["passes"][-1]
    lB = out["lightest_8h"]
    log(f"{name}: r0+findings W0 {out['r0_with_findings']['W0_lb']:.1f} lb, CD0 {out['r0_with_findings']['CD0']['mission_altitude']:.5f}, "
        f"hours {out['r0_with_findings']['hours_on_station']:.3f}, climb h {out['r0_with_findings_climb_limit_h']:.3f}; lightest "
        f"W0 {lB['W0_lb']:.1f} lb, climb h {lB['climb_limit_h']:.3f}, converged {lB['converged']}, fit {lB['fit']['fits']}, ground "
        + ", ".join(f"{k} {lB['ground'][k]}" for k in ("overturn", "tipback", "propeller_clearance")))
    return out


RULE_SET = {"overturn": "main_gear_half_track_factor", "propeller_clearance": "main_gear_length_factor",
            "fit": "sponson_length_factor"}       # the row each measured rule places at its limit


def verdicts(c, res):
    """The fit and the ground rows of a candidate's last lightest design. A row that a measured rule of the candidate
    places at its limit (the track at 63 deg overturn, shorter legs at 9 in, the sponson length at 1.0 in clearance)
    passes if it passes on the design, or if the design converged (PD-26 item 2: the rule measured on the design is
    within tolerance of the value it was sized with): then it is 'at its limit', and the miss on the design is the
    tolerance. Any other row must pass on the design."""
    l8, ent = res["lightest_8h"], res["lightest_8h"]["entries"]
    rows = {k: l8["ground"][k] for k in ("overturn", "tipback", "propeller_clearance")}
    rows["fit"] = "pass" if (res["fit_reference"]["fits"] and l8["fit"]["fits"]) else "fail"
    for k, entry in RULE_SET.items():
        if rows[k] == "fail" and entry in ent and l8["converged"] and (k != "fit" or res["fit_reference"]["fits"]):
            rows[k] = "at its limit"
    return rows


def choose(cands, results):
    """CRITERION: the eligible candidates, the chosen one (None if the best climbing h is below h_T) and why."""
    elig, why = [], {}
    for name, c in cands.items():
        v = verdicts(c, results[name])
        reasons = []
        if v["fit"] == "fail":
            reasons.append("does not fit")
        if c["rule"]["stowage"] == "fixed":
            reasons.append("not retractable (R8)")
        reasons += [f"{k} fails" for k in ("overturn", "tipback", "propeller_clearance") if v[k] == "fail"]
        why[name] = reasons
        if not reasons:
            elig.append(name)
    if not elig:
        return {"eligible": [], "excluded": why, "chosen": None, "reason": "no candidate is eligible"}
    h = lambda n: results[n]["lightest_8h"]["climb_limit_h"]
    top = max(h(n) for n in elig)
    near = [n for n in elig if h(n) >= top - 1e-3]
    best = min(near, key=lambda n: results[n]["lightest_8h"]["W0_lb"])
    chosen = best if h(best) >= p9.H_T else None
    return {"eligible": elig, "excluded": why, "best": best, "best_climb_limit_h": h(best), "chosen": chosen,
            "reason": (f"largest lightest-design climbing h among the eligible ({h(best):.3f})" if chosen else
                       f"the best eligible lightest-design climbing h {h(best):.3f} is below h_T {p9.H_T:g}")}


def cmd_study(out, log):
    t0 = time.time()
    own, inputs = p9.start(out, "study")
    rs.use_engine_as_is(True)
    ref = reference()
    d, L, A, ext, mult = ref
    pass1 = p9.load(P9_PASS1)
    corner = corner_of(pass1)
    L1 = uav.load_ledger(p9.LEDGER_R1)[0]
    base = base_entries(L1)
    b0 = info_gap.Built(p9.R0 / "design_pusher.json")
    detail = {}
    log("geometry on the reference: the reshape grid, the fuselage, the wing, the fairing, shorter legs")
    detail["reshape"] = reshape_search(d, L, A, ext, log=log)
    detail["fuselage"] = fuselage_fit(d, L, A, ext)
    detail["wing"] = wing_fit(d, L, A, ext)
    detail["fairing"] = fairing_factor(d, L, A)
    detail["shorter_legs"] = gear_length_factor(d, L, A, ext, mult)
    ds = shorter(d, detail["shorter_legs"]["factor"])
    detail["reshape_shorter_legs"] = reshape_search(ds, L, A, ext, folds=("forward",), log=log)
    log("the best climbing shapes (Pareto front of wetted area and drag, flown at the corner on r0 with the findings)")
    detail["best_climbing"] = best_climbing_shape(detail["reshape"], d, L, A, ext, mult, b0, base, corner, False, log)
    detail["best_climbing_shorter_legs"] = best_climbing_shape(detail["reshape_shorter_legs"], d, L, A, ext, mult, b0, base,
                                                               corner, True, log)
    cands = rules(detail)
    res = {"inputs": dict(inputs, command="python -m prelim.p9b_gear study", review=REVIEW,
                          ledger_r1=str(p9.LEDGER_R1.relative_to(REPO)), ledger_r1_sha256=p9.sha256(p9.LEDGER_R1),
                          p9_pass1=str(P9_PASS1.relative_to(REPO)), seed=None, seed_note="no random numbers are drawn"),
           "criterion": CRITERION, "corner": corner, "base_entries": base, "candidates": cands,
           "detail": {k: ({kk: vv for kk, vv in v.items() if kk != "all"} if isinstance(v, dict) else v) for k, v in detail.items()},
           "r0_built": st.built_values(b0, {}), "results": {}}
    for name, c in cands.items():
        res["results"][name] = evaluate(name, c, ref, out, b0, base, corner, detail, log)
    res["choice"] = choose(cands, res["results"])
    log(f"choice: {res['choice']['chosen']} ({res['choice']['reason']})")
    p9.finish(out, own, res, "study.json", t0)
    log(f"study written ({time.time() - t0:.0f} s)")


# ---- r1 with the chosen stowage (PD-29): its inputs, its ledger, its sizing ----------------------------------------
STUDY = REPO / "runs/task12/pd/2026-11-29/p9b/study/study.json"
CHOSEN_FIXED = ("main_gear_stowage", "sponson_width_factor", "sponson_depth_factor",
                "sponson_centre_ahead_of_main_wheel_over_length", "main_gear_fold")


def chosen():
    """The chosen candidate of the study record: its name and measuring rule (PD-29). Raises if nothing was chosen."""
    s = p9.load(STUDY)
    name = s["choice"]["chosen"]
    if name is None:
        raise SystemExit("P9b chose no stowage: " + s["choice"]["reason"])
    rule = s["candidates"][name]["rule"]
    if rule["stowage"] != "sponsons" or "shape" not in rule:
        raise NotImplementedError("r1's measurement is written for a re-shaped sponson")
    return name, rule


def measured_kinds(rule):
    """r1's loft-measured entries with the chosen stowage: P9's (PD-26) less PD-27's scale, plus the sponson length,
    the track factor and, with shorter legs, the gear-length factor; each a ratio or a length (compare_inputs)."""
    kinds = {k: v for k, v in p9.MEASURED.items() if k != "sponson_size_factor"}
    kinds.update(sponson_length_factor="ratio", main_gear_half_track_factor="ratio")
    if rule.get("shorter"):
        kinds["main_gear_length_factor"] = "ratio"
    return kinds


def fixed_stowage_entries(rule, where):
    """The chosen stowage's entries that are choices, not measurements (PD-29), as ledger entries."""
    sh = rule["shape"]
    values = {"main_gear_stowage": "sponsons", "sponson_width_factor": sh["kW"], "sponson_depth_factor": sh["kD"],
              "sponson_centre_ahead_of_main_wheel_over_length": sh["ahead"], "main_gear_fold": sh["fold"]}
    out = {k: stowage_entry(k, values[k], where) for k in CHOSEN_FIXED}
    for k in ("sponson_width_factor", "sponson_depth_factor", "sponson_centre_ahead_of_main_wheel_over_length"):
        out[k]["confidence"] = "judgement"            # chosen in P9b's study, not measured on this record
    return out


def measure_inputs_b(d, L, A, ext, multhopp, rule, log=log_none):
    """r1's loft inputs on a record with the chosen stowage: the candidate's own measurement (measure: gear length if
    the rule has it, the least sponson length of the chosen shape, the loft factors, the track), the added skin, the
    extension and Multhopp's ratio."""
    entries, detail = measure(d, L, A, ext, multhopp, rule)
    log(f"sponson length factor {entries['sponson_length_factor']:.4f} (clearance {detail['clearance_in']:.2f} in), track "
        f"factor {entries['main_gear_half_track_factor']:.5f}" + (f", gear length factor {entries['main_gear_length_factor']:.5f}"
                                                                    if "main_gear_length_factor" in entries else ""))
    values = {k: entries[k] for k in measured_kinds(rule) if k in entries}
    values.update(fuselage_extension_ft=ext, fuselage_added_skin_ft2=p9.added_skin(d, L, A, ext), fuselage_cm_alpha_factor=multhopp)
    return values, detail


def cmd_inputs(out, log):
    """Pass 0: r1's loft inputs with the chosen stowage on P9's reference (r0's sizes with the PD-21 layout)."""
    t0 = time.time()
    own, inputs = p9.start(out, "inputs")
    name, rule = chosen()
    d, L, A, ext, mult = reference()
    values, detail = measure_inputs_b(d, L, A, ext, mult, rule, log)
    res = {"inputs": dict(inputs, command="python -m prelim.p9b_gear inputs", review=REVIEW, study=str(STUDY.relative_to(REPO)),
                          study_sha256=p9.sha256(STUDY)),
           "pass": 0, "chosen": name, "rule": rule, "values": values, "detail": detail}
    p9.finish(out, own, res, "inputs.json", t0)
    log(f"inputs written ({time.time() - t0:.0f} s)")


def ledger_r1b_text(inputs_path):
    """data/task12/ledger_r1b.yaml: P9's r1 ledger (PD-26) with PD-29's stowage in place of PD-27's sponson."""
    rec = p9.load(inputs_path)
    if "rule" not in rec:                               # a sizing pass's record: the rule is the study's choice
        rec["chosen"], rec["rule"] = chosen()
    path = Path(inputs_path)
    where = str(path.relative_to(REPO)) if path.is_absolute() and path.is_relative_to(REPO) else str(path)
    kinds = measured_kinds(rec["rule"])
    text = p9.ledger_r1_text(rec["values"], inputs_path, measured=kinds,
                             extra=fixed_stowage_entries(rec["rule"], f"chosen in {STUDY.relative_to(REPO)} (candidate {rec['chosen']})"),
                             writer="python -m prelim.p9b_gear ledger")
    return (text.replace("# r1 ledger of Task 12 preliminary design P9 (decision PD-26).",
                         "# r1 ledger of Task 12 preliminary design P9 with P9b's main-gear stowage (decisions PD-26, PD-29).")
            .replace("tests/task12_pd/test_p9_r1.py writes it again", "tests/task12_pd/test_p9b_record.py writes it again"))


def cmd_ledger(inputs_path):
    LEDGER_R1B.write_text(ledger_r1b_text(inputs_path))
    uav.load_ledger(LEDGER_R1B)
    print(f"wrote {LEDGER_R1B.relative_to(REPO)}")


def cmd_size(out, log):
    """One pass: r1 sized with data/task12/ledger_r1b.yaml (P9's procedure, prelim/p9_r1.size_cell), then its loft
    inputs measured on r1 itself with the chosen stowage and compared with those it was sized with (PD-26 item 2)."""
    t0 = time.time()
    own, inputs = p9.start(out, "size")
    rs.use_engine_as_is(True)
    p9.LEDGER_R1 = LEDGER_R1B
    with p9.ledger_in_use(LEDGER_R1B):
        res = {"inputs": dict(inputs, command="python -m prelim.p9b_gear size", review=REVIEW,
                              ledger=str(LEDGER_R1B.relative_to(REPO)), ledger_sha256=p9.sha256(LEDGER_R1B),
                              seed=info_gap.SEED, n_samples=info_gap.N_SAMPLES), "sizing": p9.size_cell(out, log)}
        if res["sizing"]["design"] is not None:
            path = REPO / res["sizing"]["record"]
            d, L = p9.load(path), uav.load_ledger(path.parent / "ledger.yaml")[0]
            A = yaml.safe_load(p9.ARRANGEMENT.read_text())
            route = p9.p4_route(d, L, A, L["fuselage_extension_ft"], log)
            log(f"P4's route on r1: wing leading edge {route['layout']['x_le']:.4f} ft (Stage 1 {d['layout']['x_le']:.4f}), "
                f"extension needed {route['extension_needed_ft']:.4f} ft (used {L['fuselage_extension_ft']:.4f}), "
                f"Multhopp over (16.22) {route['multhopp_over_16_22']:.4f}")
            name, rule = chosen()
            values, detail = measure_inputs_b(d, L, A, route["extension_needed_ft"], route["multhopp_over_16_22"], rule, log)
            kinds = measured_kinds(rule)
            rows, ok = p9.compare_inputs({k: L[k] for k in kinds}, values, kinds)
            res.update(values=values, detail=detail, comparison=rows, inputs_unchanged=ok,
                       p4_route={"x_le_ft": route["layout"]["x_le"], "x_main_ft": route["layout"]["x_main"],
                                 "extension_needed_ft": route["extension_needed_ft"], "tail_rearmost_ft": route["tail_rearmost_ft"],
                                 "multhopp_over_16_22": route["multhopp_over_16_22"]})
            log("inputs unchanged within tolerance" if ok else "inputs changed: " +
                ", ".join(k for k, r in rows.items() if not r["within"]))
    p9.finish(out, own, res, "pass.json", t0)
    log(f"pass written ({time.time() - t0:.0f} s)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("study", "inputs", "ledger", "size"))
    ap.add_argument("--out")
    ap.add_argument("--inputs")
    a = ap.parse_args(argv)
    if a.command == "ledger":
        return cmd_ledger(REPO / a.inputs)
    out = (REPO / a.out).resolve()
    t0, lines = time.time(), []

    def log(msg, **_):
        lines.append(f"[{time.time() - t0:7.0f} s] {msg}")
        print(lines[-1], flush=True)
        if out.exists():
            (out / f"{a.command}.log").write_text("\n".join(lines) + "\n")
    {"study": lambda: cmd_study(out, log), "inputs": lambda: cmd_inputs(out, log),
     "size": lambda: cmd_size(out, log)}[a.command]()


if __name__ == "__main__":
    main()
