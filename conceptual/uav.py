"""The single-turboprop endurance UAV of Task 12, evaluated with Raymer's methods (Stage 1).

evaluate(concept, W_S, A, L) sizes one aircraft: for a take-off wing loading W_S (lb/ft^2) and
aspect ratio A it iterates the take-off weight W0 with Raymer's refined sizing (3.4), building at
each guess the geometry (ch. 6-7), drag (ch. 12), installed power from the requirements (ch. 5,
17), loads (ch. 14), component weights (ch. 15) and mission fuel (ch. 6, 19). The rubber engine's
power is whatever the binding requirement needs. layout() then places the wing for the static
margin (ch. 16) and checks the fit. Every constant comes from the ledger (data/task12/ledger.yaml)
or is a cited Raymer value.
"""
import functools
import math
from pathlib import Path

import yaml

from conceptual import geometry_sizing as geo
from conceptual import raymer_aero as aero
from conceptual import raymer_loads as loads
from conceptual import raymer_performance as perf
from conceptual import raymer_propulsion as prop
from conceptual import raymer_stability as stab
from conceptual import raymer_weights as wts
from conceptual import sizing
from conceptual.units import GAL_FT3, KT, NM, RHO0, G, isa

LEDGER = Path(__file__).resolve().parents[1] / "data" / "task12" / "ledger.yaml"
CATEGORY = "general_aviation_single"
CONCEPTS = {
    # tail arm fraction of fuselage length (Raymer p. 112-113)
    "tractor": {"tail_arm_fraction": geo.TAIL_ARM_FRACTION["front_propeller"]},
    "pusher": {"tail_arm_fraction": geo.TAIL_ARM_FRACTION["aft_engine"]},
}
N_CRUISE_STEPS, N_LOITER_STEPS = 10, 16
VC_FLOOR_KT = 110.0       # per-design V_C never below the round-4 placard (owner ruling 2026-11-23)
VC_MARGIN = 1.10          # V_C at least 10 % above the fastest cruise sub-step (R18)
VC_MAX_STEPS = 20         # outer V_C loop: at most this many 5 kt steps above the floor
VC_ROUND_KT = 5.0


def per_design_vc_kt(fastest_step_eas_kt):
    """V_C (kt EAS) of the per-design placard rule: 10 % above the fastest cruise sub-step, rounded UP to
    a multiple of 5 kt, never below 110 kt."""
    need = VC_MARGIN * fastest_step_eas_kt
    return max(VC_FLOOR_KT, VC_ROUND_KT * math.ceil(need / VC_ROUND_KT - 1e-9))


def size_with_vc_rule(L, size):
    """Run size(L_step) -> result (a design dict, or a tuple whose first item is one) for the V_C placard of
    ledger values L. Fixed rule: one call. Per-design rule: V_C is NOT part of the weight iteration (its 5 kt
    steps made that iteration cycle). Each call sizes with V_C held at vc_placard_kt_eas = the current step,
    starting at the 110 kt floor; then the rule is read off the converged design's fastest cruise sub-step.
    If the step is below the rule, size again 5 kt higher; stop at the first step that is at or above it.
    A higher step can make the rule ask for less; the higher, safe V_C is kept and 'exact' is False.
    The design gets d["vc_placard"] = {used_kt, rule_kt, exact, steps}."""
    if L.get("vc_placard_rule") != "per_design":
        return size(L)
    vc, steps = VC_FLOOR_KT, []
    for _ in range(VC_MAX_STEPS):
        out = size(dict(L, vc_placard_kt_eas=vc))
        d = out[0] if isinstance(out, tuple) else out
        rule = per_design_vc_kt(d["fastest_step_eas_kt"])
        steps.append({"vc_kt": vc, "rule_kt": rule})
        if vc >= rule:
            d["vc_placard"] = {"used_kt": vc, "rule_kt": rule, "exact": vc == rule, "steps": steps}
            return out
        vc += VC_ROUND_KT
    raise ValueError(f"per-design V_C did not settle in {VC_MAX_STEPS} steps of {VC_ROUND_KT:g} kt: {steps}")


def load_ledger(path=None):
    """Ledger as {name: value} plus the raw entries; checks every entry has value, units, source,
    and that an assumed entry carries a band containing its value. path None reads LEDGER, the module's
    ledger at the time of the call (a run that sizes with another ledger, prelim/p9_r1.py, sets LEDGER)."""
    raw = yaml.safe_load(Path(LEDGER if path is None else path).read_text())
    values, entries = {}, {}
    for group in ("requirements", "assumptions"):
        for name, q in raw[group].items():
            for key in ("value", "units", "confidence", "source"):
                if key not in q:
                    raise ValueError(f"{name}: missing {key}")
            if q["confidence"] == "assumed":
                lo, hi = q.get("band", (None, None))
                if lo is None or not lo <= q["value"] <= hi:
                    raise ValueError(f"{name}: assumed without a band containing its value")
            # a text value (a rule such as vc_placard_rule: per_design) is kept as text
            values[name] = q["value"] if isinstance(q["value"], str) else float(q["value"])
            entries[name] = q
    return values, entries


def _polar(geom, L, V, atm, bhp):
    """Parasite drag build-up at speed V (12.24), p. 280, and K from (12.48)-(12.49)."""
    M = V / atm["a"]
    k = L["roughness_k_ft"]
    w, ht = geom["wing"], geom["ht"]
    wet = drag_areas(geom, L)
    comps = [
        {"name": "wing", "cf": aero.cf_component(atm["rho"], V, w.mac, atm["mu"], M, k,
                                                 L["laminar_fraction_wing"]),
         "ff": aero.form_factor_wing(L["wing_t_c"], L["wing_x_c_max_t"], M), "q": 1.0,
         "s_wet": wet["wing"]},
        {"name": "fuselage", "cf": aero.cf_component(atm["rho"], V, geom["L_f"], atm["mu"], M, k,
                                                     L["laminar_fraction_fuselage"]),
         "ff": aero.form_factor_fuselage(L["fuselage_fineness"]), "q": 1.0,
         "s_wet": wet["fuselage"]},
        {"name": "horizontal_tail", "cf": aero.cf_component(atm["rho"], V, ht.mac, atm["mu"], M, k,
                                                            L["laminar_fraction_wing"]),
         "ff": aero.form_factor_wing(L["tail_t_c"], 0.3, M), "q": L["tail_interference_q"],
         "s_wet": wet["horizontal_tail"]},
        {"name": "vertical_tail", "cf": aero.cf_component(atm["rho"], V, geom["vt_mac"], atm["mu"],
                                                          M, k, L["laminar_fraction_wing"]),
         "ff": aero.form_factor_wing(L["tail_t_c"], 0.3, M), "q": L["tail_interference_q"],
         "s_wet": wet["vertical_tail"]},
    ]
    # P9b candidate (b): with a fixed main gear the "sponsons" are its wheel fairings, whose drag is Table 12.5's
    # faired-wheel value in fixed_gear_dq; only their weight comes from their wetted area
    if geom["s_wet_sponsons"] > 0.0 and L.get("main_gear_stowage", "sponsons") != "fixed":
        comps.append({"name": "sponsons",
                      "cf": aero.cf_component(atm["rho"], V, geom["sponson_length"], atm["mu"], M, k, 0.0),
                      # fineness on the equivalent diameter of the section (the depth when it is round)
                      "ff": aero.form_factor_fuselage(geom["sponson_length"]
                                                      / math.sqrt(geom["sponson_depth"] * geom["sponson_width"])),
                      "q": L["sponson_interference_q"], "s_wet": wet["sponsons"]})
    misc = aero.misc_engine_drag_area(bhp) + L["sensor_drag_area_ft2"] + geom.get("fixed_gear_dq", 0.0)
    CD0, parts = aero.cd0_buildup(comps, w.area, misc_d_q=misc, leakage_fraction=L["leakage_fraction"])
    # r2 (owner ruling GC-2, decision PD-32): a multiplier on the whole build-up, nominal 1, whose ledger band is the
    # CD0 band of the robustness study. A ledger without the entry (every record before r2) has the factor 1.
    return L.get("cd0_factor", 1.0) * CD0, parts


def _geometry(W0, W_S, A, concept, L):
    """Wing, fuselage and tails sized from W0 (ch. 6-7)."""
    S = W0 / W_S
    wing = geo.Trapezoid(S, A, L["wing_taper"])
    L_f = geo.fuselage_length(W0, CATEGORY)                      # Table 6.3
    d_f = L_f / L["fuselage_fineness"]
    arm = CONCEPTS[concept]["tail_arm_fraction"] * L_f           # p. 112-113
    # (6.29); ht_volume_scale > 1 when the tail is enlarged for nose rotation (p. 432-433)
    S_ht = geo.horizontal_tail_area(L["c_ht"] * L.get("ht_volume_scale", 1.0), wing.mac, S, arm)
    S_vt = geo.vertical_tail_area(L["c_vt"], wing.span, S, arm)   # (6.28)
    ht = geo.Trapezoid(S_ht, L["ht_aspect_ratio"], L["ht_taper"])
    vt_h = geo.vertical_tail_span(S_vt, L["vt_aspect_ratio"])
    vt_root = 2.0 * S_vt / (vt_h * (1.0 + L["vt_taper"]))
    vt_mac = (2.0 / 3.0) * vt_root * (1 + L["vt_taper"] + L["vt_taper"] ** 2) / (1 + L["vt_taper"])
    s_exposed = S - wing.root_chord * d_f                        # planform inside the body removed
    return {
        "S": S, "wing": wing, "L_f": L_f, "d_f": d_f, "arm": arm, "ht": ht,
        "S_vt": S_vt, "vt_height": vt_h, "vt_root": vt_root, "vt_mac": vt_mac,
        "s_exposed": s_exposed,
        "s_wet_wing": aero.wetted_area_wing(s_exposed, L["wing_t_c"]),         # (7.11)
        "s_wet_ht": aero.wetted_area_wing(S_ht, L["tail_t_c"]),
        "s_wet_vt": aero.wetted_area_wing(S_vt, L["tail_t_c"]),
        "s_wet_fus": 3.4 * L["fuselage_fill"] * L_f * d_f,                      # (7.12)
        **_sponsons(W0, L),
        # preliminary design (PD-21, PD-26): the aft fuselage lengthened behind the Table 6.3 body; 0 on r0
        "extension": L.get("fuselage_extension_ft", 0.0),
    }


def drag_areas(g, L):
    """Wetted areas the drag build-up (12.24) uses: Stage 1's (7.11)/(7.12) areas times the loft's wetted area over
    Stage 1's, per component (P3 gate 3, decision PD-26), measured on the lofted r1 layout. A ledger without the
    factors (every record before r1) gets Stage 1's areas unchanged. The weights keep Stage 1's own areas."""
    names = {"wing": "s_wet_wing", "fuselage": "s_wet_fus", "horizontal_tail": "s_wet_ht", "vertical_tail": "s_wet_vt",
             "sponsons": "s_wet_sponsons"}
    return {k: L.get("loft_wetted_factor_" + k, 1.0) * g[key] for k, key in names.items()}


def _sponsons(W0, L):
    """Two main-gear sponsons (Gate A round 3): bodies sized on the Table 11.1 main tyre, wetted
    area by (7.12) with the fuselage fill factor."""
    # no_sponsons: reference trade only; main_gear_stowage "fuselage": P9b's candidate with the mains in the body
    if L.get("no_sponsons") or L.get("main_gear_stowage", "sponsons") == "fuselage":
        return {"sponson_length": 0.0, "sponson_depth": 0.0, "sponson_width": 0.0, "s_wet_sponsons": 0.0}
    tyre_ft = geo.main_tyre_in(L["main_wheel_load_fraction"] * W0)["diameter"] / 12.0
    k = L.get("sponson_size_factor", 1.0)        # PD-27: the whole sponson scaled to hold the retracted gear; 1 on r0
    # P9b: length, width and depth may be scaled apart; each defaults to the one factor of PD-27
    length = L.get("sponson_length_factor", k) * L["sponson_length_per_tyre"] * tyre_ft
    depth = L.get("sponson_depth_factor", k) * L["sponson_depth_per_tyre"] * tyre_ft
    width = L.get("sponson_width_factor", k) * L["sponson_depth_per_tyre"] * tyre_ft
    # (7.12): 3.4 times the mean of the top and side areas (fill factor times length times width, or depth)
    return {"sponson_length": length, "sponson_depth": depth, "sponson_width": width,
            "s_wet_sponsons": 2.0 * 3.4 * L["fuselage_fill"] * length * 0.5 * (width + depth)}


def _cl_max(L):
    """Clean wing (12.15) and flapped (12.21) maximum lift."""
    clean = aero.wing_cl_max(L["airfoil_cl_max"])
    dl = L["flap_delta_cl_max"] * L["flap_span_fraction"]
    return {"clean": clean, "landing": clean + dl, "takeoff": clean + L["takeoff_flap_fraction"] * dl}


def _gear_length_in(geom, L, D_prop, concept):
    """Main-gear length (in): the ledger value, or longer if the propeller needs it for the 9 in
    clearance of Raymer p. 222. Tractor: level attitude at the nose. Pusher: rotated by the
    landing/rotation angle (p. 232) about a main wheel at the assumed station."""
    clear = L["prop_clearance_in"] / 12.0
    r = D_prop / 2.0
    if concept == "tractor":
        need_ft = r + clear - geom["d_f"] / 2.0
    else:
        th = math.radians(L["rotation_angle_deg_pusher"])
        # the propeller is at the end of the fuselage, lengthened by the extension of PD-21 (0 on r0)
        dx = geom["L_f"] * (1.0 - L["main_gear_station_guess"]) + geom["extension"]
        # centreline height h above ground at the wheel; after rotation the propeller hub sits at
        # h cos(th) - dx sin(th); its lowest tip must clear by 9 in
        need_ft = ((r + clear + dx * math.sin(th)) / math.cos(th) - geom["d_f"] / 2.0
                   - L.get("prop_hub_offset_ft", 0.0))                 # raised thrust line
    # P9b candidate (d): the legs shortened by a factor measured on the loft with P4's clearance rule; 1 before P9b
    return L.get("main_gear_length_factor", 1.0) * max(L["main_gear_length_in"], 12.0 * need_ft)


def _gear_drag_area(W0, L, gear_in, mains=True):
    """Gear-down D/q (ft^2): tyres (Table 11.1 size) and struts times the D/q-per-area values of
    Raymer's gear-drag table (DR-1 p. 572), times 1.2 interference and 1.07 open wells (p. 286-288).
    Two mains and one nose wheel; the nose tyre at 80 % of main size (p. 233: 60-100 %).
    mains=False: the nose gear alone (P9b: a fixed main gear is in the clean polar instead)."""
    main = geo.main_tyre_in(L["main_wheel_load_fraction"] * W0)
    a_main = main["diameter"] * main["width"] / 144.0
    n_main = 2 if mains else 0
    a_tyres = n_main * a_main + L["nose_tyre_scale"] ** 2 * a_main
    a_struts = (n_main + 1) * gear_in * L["strut_width_in"] / 144.0
    return L["gear_interference"] * (L["tyre_drag_per_area"] * a_tyres
                                     + L["strut_drag_per_area"] * a_struts)


def _fixed_main_gear_drag_area(W0, L, gear_in):
    """P9b candidate (b): D/q (ft^2) of two fixed main legs in cruise, Raymer Table 12.5 (p. 287): each wheel and
    tyre with a fairing at fixed_gear_tyre_drag_per_area of its frontal area, each strut streamlined at the
    ledger's strut value, the sum times 1.2 for mutual interference and no open-well term (p. 286-288)."""
    main = geo.main_tyre_in(L["main_wheel_load_fraction"] * W0)
    a_tyres = 2 * main["diameter"] * main["width"] / 144.0
    a_struts = 2 * gear_in * L["strut_width_in"] / 144.0
    return L["fixed_gear_interference"] * (L["fixed_gear_tyre_drag_per_area"] * a_tyres
                                           + L["strut_drag_per_area"] * a_struts)


def _flap_cd0(L, deflection_deg):
    """Flap parasite drag 0.0023 (flap span/wing span) delta (12.37), p. 288, with the flapped-area
    fraction standing in for the span fraction."""
    return 0.0023 * L["flap_span_fraction"] * deflection_deg


def _prop_diameter_ft(bhp, L):
    """Propeller diameter: statistical (10.24), limited by the tip speed at the ledger rpm."""
    return min(geo.propeller_diameter_statistical_in(bhp, blades=3) / 12.0,
               geo.max_diameter_for_tip_speed(300.0, L["propeller_rpm"], L["tip_speed_limit_fps"]))


def _propeller(L, atm, D_prop):
    """eta_p for the performance code at this air density: the flat ledger number or the App. L
    actuator disk (ledger propeller_model, owner ruling G-4)."""
    return prop.propeller(L, atm["rho"], D_prop)


def _min_power_for(W, S, atm, CD0, K, eta_p, rate, lapse, clmax_clean, L, n=1.0):
    """Smallest sea-level-rated bhp that gives a rate of climb (ft/s) at load factor n: minimum
    over speed of (W V_v + D V)/(550 eta_p) from (17.37), divided by the power lapse (13.9).
    eta_p as returned by _propeller (a number, or the actuator disk, which sets eta from the thrust
    D + W V_v/V at each speed). Speeds from the climb-speed floor (Raymer p. 489) upward."""
    best = None
    V_lo = L["climb_speed_over_stall"] * perf.stall_speed(n * W / S, atm["rho"], clmax_clean)
    for i in range(400):
        V = V_lo + i * 1.0
        hp = prop.shaft_hp(W * rate + perf.drag(W, S, atm["rho"], V, CD0, K, n) * V, V, eta_p)
        best = hp if best is None or hp < best else best
    return best / lapse


def _lapse(model, h_ft, atm, V):
    """Full-throttle shaft power over rated: the engine table when there is one, else the piston
    lapse (13.9) Stage 1 used for the turboprop (Gate A record)."""
    if model is None:
        return prop.piston_power_lapse(atm["sigma"])
    return model.lapse(h_ft, V / KT)


def _leg_speed(W, S, atm, h_ft, CD0, K, clmax_clean, L, mode, model, bhp):
    """Speed for one mission sub-step, at least 1.3 V_stall (R17). Without an engine table:
    Raymer's best-range or best-endurance speed. With one: the speed on a grid from the floor to
    2.5 times it that minimises fuel per unit distance (range) or per unit time (loiter), using
    the table's part-power SFC; (6.12) and (6.15) assume a constant SFC, which a turbine at part
    power does not have. Returns (V, floored, cbhp)."""
    V, floored = _cruise_speed(W, S, atm["rho"], CD0, K, clmax_clean, L, mode)
    if model is None:
        return V, floored, None
    floor = L["speed_over_stall"] * perf.stall_speed(W / S, atm["rho"], clmax_clean)
    best = None
    eta_p = _propeller(L, atm, _prop_diameter_ft(bhp, L))
    for i in range(76):
        Vi = floor * (1.0 + 0.02 * i)
        shp = prop.shaft_hp(perf.drag(W, S, atm["rho"], Vi, CD0, K) * Vi, Vi, eta_p)
        if shp > bhp * model.lapse(h_ft, Vi / KT):
            continue
        c = model.bsfc(h_ft, Vi / KT, shp)
        vw = L.get("headwind_kt", 0.0) * KT if mode == "range" else 0.0
        if Vi <= vw:
            continue
        cost = c * shp / (Vi - vw if mode == "range" else 1.0)     # fuel per ground distance or per time
        if best is None or cost < best[0]:
            best = (cost, Vi, i == 0, c)
    if best is None:
        raise ValueError("no speed on the leg within the engine's power")
    return best[1], best[2], best[3]


def _vmax_consistent(W, S, geom, L, atm, h_ft, K, bhp, model, v_lo):
    """Maximum level speed with the shaft power and CD0 both taken at that speed: fixed point
    over max_level_speed (Gate A round 4, R4-1; the earlier code used them at the cruise speed)."""
    V = 1.5 * v_lo
    vmax = None
    eta_p = _propeller(L, atm, _prop_diameter_ft(bhp, L))
    for _ in range(20):
        CD0, _ = _polar(geom, L, V, atm, bhp)
        vmax = perf.max_level_speed(W, S, atm["rho"], CD0, K, bhp * _lapse(model, h_ft, atm, V),
                                    eta_p, v_lo, 1200.0)
        if vmax is None or abs(vmax - V) < 0.01:
            break
        V = vmax
    return vmax


def _thrust_fn(bhp, L, D_prop):
    """Take-off thrust T(V) at sea level: the smaller of the static thrust from C_T/C_P (13.16) and
    550 bhp eta_p/V. With the App. L propeller (owner ruling G-4) eta_p follows from the thrust and
    the thrust is also capped at the momentum limit of the disk (prop.static_thrust_limit). That cap is a guard
    that does not bind for f <= 1: the disk's static thrust is f^(2/3) of the limit. The factor f taken to static
    conditions is a judgement beyond App. L, which speaks of efficiency in flight."""
    n_rps = L["propeller_rpm"] / 60.0
    eta_p = _propeller(L, isa(0.0), D_prop)
    cap = (prop.static_thrust_limit(bhp, RHO0, D_prop) if isinstance(eta_p, prop.ActuatorDisk)
           else math.inf)

    def thrust(V):
        t_static = prop.static_thrust(L["static_ct_over_cp"], bhp, n_rps, D_prop)
        return min(t_static, prop.thrust_from_power(bhp, eta_p, max(V, 1.0)), cap)
    return thrust


def _takeoff(W, S, CD0_to, K, clmax_to, L, bhp, D_prop):
    return perf.takeoff_distance(W, S, RHO0, CD0_to, K, clmax_to, _thrust_fn(bhp, L, D_prop),
                                 mu=L["rolling_mu"], CL_ground=L["cl_ground"])


def _takeoff_power(W, S, CD0_to, K, clmax_to, L, D_prop):
    """Smallest bhp with take-off over 50 ft within the field length (17.8), by bisection."""
    def dist(bhp):
        try:
            return _takeoff(W, S, CD0_to, K, clmax_to, L, bhp, D_prop)["total"]
        except ValueError:
            return float("inf")

    lo, hi = 10.0, 20000.0
    if dist(hi) > L["field_length_ft"]:
        return float("inf")
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if dist(mid) > L["field_length_ft"] else (lo, mid)
    return hi


def _cruise_speed(W, S, rho, CD0, K, clmax_clean, L, mode):
    """Best-range (L/D max) or best-endurance (minimum power) speed, at least 1.3 V_stall.
    Returns (speed, True if the 1.3 V_stall floor set it)."""
    f = perf.speed_max_ld if mode == "range" else perf.speed_min_power
    V, _ = f(W / S, rho, CD0, K)
    floor = L["speed_over_stall"] * perf.stall_speed(W / S, rho, clmax_clean)
    return (V, False) if V >= floor else (floor, True)


def _mission(W0, geom, A, e, L, bhp, clmax, model=None, leg_speed_fn=None):
    """Mission fuel (R5): take-off at full power (DR-1 p. 586), climb by the energy method (19.8),
    cruise out and back by (6.12) and loiter by (6.15) in sub-segments at the current weight,
    landing 0.995 (Table 3.2), 6 % reserve and trapped fuel (3.11). Returns (fuel, rows); a row is
    (segment, W start, W end, mean TAS ft/s, fraction of sub-segments where the floor set speed, mean
    C_bhp, fraction of sub-steps in unchoked table cells, top speed, time, fuel lb burned in those
    unchoked sub-steps); see unchoked_fuel_share."""
    leg_speed = _leg_speed if leg_speed_fn is None else leg_speed_fn
    S = geom["S"]
    K = aero.induced_drag_factor(A, e)
    alt = isa(L["mission_altitude_ft"])
    sl = isa(0.0)
    rows = []
    h_alt = L["mission_altitude_ft"]
    c_to = L["cbhp_cruise"] if model is None else model.bsfc(0.0, 60.0, bhp * model.lapse(0.0, 60.0))
    W = W0 * sizing.takeoff_fraction_power(c_to, bhp, L["takeoff_minutes"], W0)
    # App. K choked-turbine validity at take-off power (Gate A round 5, G-1): a real check, not a placeholder
    unch_to = 0.0 if model is None else float(not model.turbine_choked(0.0, 60.0, bhp * model.lapse(0.0, 60.0))[0])
    rows.append(("takeoff", W0, W, 0.0, 0.0, c_to, unch_to, 0.0, 0.0, unch_to * (W0 - W)))
    CD0_sl, _ = _polar(geom, L, 200.0, sl, bhp)
    D_prop = _prop_diameter_ft(bhp, L)
    v_lo = L["climb_speed_over_stall"] * perf.stall_speed(W / S, sl["rho"], clmax["clean"])
    _, V_cl = perf.best_rate_of_climb(W, S, sl["rho"], CD0_sl, K, bhp, _propeller(L, sl, D_prop), v_lo,
                                      v_lo + 350.0)
    CD0_alt, _ = _polar(geom, L, 250.0, alt, bhp)
    V_cr, _ = _cruise_speed(W, S, alt["rho"], CD0_alt, K, clmax["clean"], L, "range")
    lapse = _lapse(model, h_alt, alt, V_cl)
    d_t = 0.5 * (perf.drag(W, S, sl["rho"], V_cl, CD0_sl, K)
                 / prop.thrust_from_power(bhp, _propeller(L, sl, D_prop), V_cl)
                 + perf.drag(W, S, alt["rho"], V_cl, CD0_alt, K)
                 / prop.thrust_from_power(bhp * lapse, _propeller(L, alt, D_prop), V_cl))
    dhe = sizing.energy_height_change(0.0, V_cl, L["mission_altitude_ft"], V_cr)
    # climb at full throttle: SFC at mid-altitude, full power, from the table when there is one
    c_cl = (L["cbhp_cruise"] if model is None
            else model.bsfc(0.5 * h_alt, V_cl / KT, bhp * model.lapse(0.5 * h_alt, V_cl / KT)))
    # the climb's equivalent TSFC (3.10): efficiency at the mid-altitude of the climb, where c_cl is taken
    mid = isa(0.5 * h_alt)
    eta_cl = prop.efficiency_at_power(_propeller(L, mid, D_prop),
                                      bhp * _lapse(model, 0.5 * h_alt, mid, V_cl), V_cl)
    C = sizing.equivalent_tsfc(c_cl, V_cl, eta_cl)
    if L.get("climb_model", "two_point") == "integrated":
        # preliminary design (P1 finding, decision PD-26): the climb flown in steps, each altitude at its own best speed
        W2 = W - integrated_climb(W, geom, K, bhp, D_prop, clmax, L, model, V_cr, CLIMB_STEP_FT)["fuel_lb"]
    else:
        W2 = W * sizing.climb_fraction_energy(C, dhe, V_cl, min(d_t, 0.95))
    unch_cl = (0.0 if model is None else
               float(not model.turbine_choked(0.5 * h_alt, V_cl / KT, bhp * model.lapse(0.5 * h_alt, V_cl / KT))[0]))
    rows.append(("climb", W, W2, 0.0, 0.0, c_cl, unch_cl, 0.0, 0.0, unch_cl * (W - W2)))
    W = W2

    eta_alt = _propeller(L, alt, D_prop)

    def leg(W, name, distance_ft=None, time_s=None):
        W_in = W
        n = N_CRUISE_STEPS if distance_ft else N_LOITER_STEPS
        mode = "range" if distance_ft else "loiter"
        cbhp = L["cbhp_cruise"] if distance_ft else L["cbhp_loiter"]
        v_sum, floor_steps, c_sum, unchoked, v_top, t_sum = 0.0, 0, 0.0, 0, 0.0, 0.0
        unchoked_fuel = 0.0                          # fuel burned in sub-steps whose table cell is unchoked
        for _ in range(n):
            step_unchoked, W_before = False, W
            CD0, _ = _polar(geom, L, 250.0, alt, bhp)
            V, floored, c_tab = leg_speed(W, S, alt, h_alt, CD0, K, clmax["clean"], L, mode, model, bhp)
            if c_tab is not None:
                cbhp = c_tab
                shp = prop.shaft_hp(perf.drag(W, S, alt["rho"], V, CD0, K) * V, V, eta_alt)
                step_unchoked = not model.turbine_choked(h_alt, V / KT, shp)[0]
                unchoked += step_unchoked
            v_sum += V / n
            v_top = max(v_top, V)
            c_sum += cbhp / n
            floor_steps += floored
            CD0, _ = _polar(geom, L, V, alt, bhp)
            q = 0.5 * alt["rho"] * V ** 2
            LD = sizing.lift_to_drag(q, CD0, W / S, A, e)
            eta_leg = prop.efficiency_for_thrust(eta_alt, W / LD, V)      # thrust = drag = W/(L/D)
            if distance_ft:
                # R19 headwind (Gate A round 4, Eder 2026-11-21): (6.12) is written in air distance;
                # the ground leg needs air distance = ground distance x V/(V - V_wind)
                vw = L.get("headwind_kt", 0.0) * KT
                if V <= vw:
                    raise ValueError("cruise speed below the headwind")
                f = sizing.cruise_fraction_prop(distance_ft / n * V / (V - vw), cbhp, eta_leg, LD)
                t_sum += distance_ft / n / (V - vw)
            else:
                f = sizing.loiter_fraction_prop(time_s / n, V, cbhp, eta_leg, LD)
                t_sum += time_s / n
            W *= f
            if step_unchoked:
                unchoked_fuel += W_before - W
        rows.append((name, W_in, W, v_sum, floor_steps / n, c_sum, unchoked / n, v_top, t_sum, unchoked_fuel))
        return W

    W = leg(W, "cruise_out", distance_ft=L["radius_nm"] * NM)
    W = leg(W, "loiter", time_s=L["loiter_h"] * 3600.0)
    W = leg(W, "cruise_back", distance_ft=L["radius_nm"] * NM)
    W_end = W * sizing.LANDING_FRACTION
    rows.append(("landing", W, W_end, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0))
    fuel = sizing.RESERVE_FACTOR * (W0 - W_end)
    return fuel, rows


CLIMB_STEP_FT = 1000.0     # altitude step of the integrated climb (spec P0)


def integrated_climb(W_start, geom, K, bhp, D_prop, clmax, L, model, V_end, step_ft=CLIMB_STEP_FT):
    """The climb from sea level to the mission altitude at full throttle in steps of step_ft (ledger climb_model
    "integrated"; P1's finding at the worst endurance point, decision PD-26). The same integration as
    prelim/p0_baseline.integrate_climb with its climb_point_fn, written here so that the sizing and every info-gap
    rebuild fly it. Per step, with the weight at the start of the step used at both of its ends:
      rate and speed at each end    best rate of climb over speed (17.37), climb_rate_at below
      energy height gained          dhe = dh + (V_b^2 - V_a^2)/(2 g), Raymer (19.9), p. 523
      time                          dt = dhe / mean rate of the two ends, (17.88), (17.90), p. 479-482
      fuel                          mean of the full-throttle fuel flows c P/3600 times dt, (17.45), p. 466
    V_end replaces the speed at the top (the cruise speed there, as in Stage 1's energy-height change). An altitude
    with no rate of climb raises ValueError: the mission cannot be flown (measurement/info_gap.UNFLYABLE)."""
    if model is None:
        raise ValueError("the integrated climb needs an engine table")
    S, h_top = geom["S"], L["mission_altitude_ft"]
    n = round(h_top / step_ft)
    altitudes = [h_top * i / n for i in range(n + 1)]
    state = {"geom": geom, "K": K, "bhp": bhp, "D_prop": D_prop, "clmax": clmax, "engine_model": model}

    def point(h, W):
        d = dict(state, W0=W, W_S=W / S)
        power_at = climb_power_default(d, L)
        rate, V = climb_rate_at(d, L, h, power_at)
        if rate <= 0.0:
            raise ValueError(f"cannot climb to the mission altitude: no rate of climb at {h:.0f} ft")
        V_floor = L["climb_speed_over_stall"] * perf.stall_speed(W / S, isa(h)["rho"], clmax["clean"])
        shp = power_at(h)
        return rate, V, model.bsfc(h, V_floor / KT, shp) * shp / 3600.0

    W, t = W_start, 0.0
    for i in range(n):
        h_a, h_b = altitudes[i], altitudes[i + 1]
        r_a, V_a, f_a = point(h_a, W)
        r_b, V_b, f_b = point(h_b, W)
        if i == n - 1:
            V_b = V_end
        dhe = (h_b - h_a) + (V_b ** 2 - V_a ** 2) / (2.0 * G)
        dt = dhe / (0.5 * (r_a + r_b))
        W, t = W - 0.5 * (f_a + f_b) * dt, t + dt
    return {"fuel_lb": W_start - W, "time_s": t, "W_end": W, "steps": n}


def unchoked_fuel_share(rows):
    """(share, by segment): the fraction of the mission fuel burned (weight lost from take-off to the
    end of the last cruise, before the landing allowance and the reserve) in sub-steps whose table
    cell fails App. K's choked-turbine assumption (TableEngine.turbine_choked). By segment:
    {name: (unchoked lb, burned lb)}. No table (rubber engine): 0."""
    by = {r[0]: (r[9], r[1] - r[2]) for r in rows if r[0] != "landing"}
    burned = sum(b for _, b in by.values())
    return sum(u for u, _ in by.values()) / burned, by


def _build(W0, concept, W_S, A, L, fuel_guess, engine=None, mission=True, geometry_fn=None, leg_speed_fn=None):
    """Everything that depends on W0 at one guess. engine: None for a rubber engine (power from
    the binding requirement, weight from Table 10.4), or {"bhp", "weight_lb"} for a fixed engine
    (Raymer 6.3, p. 108-109)."""
    geom = (_geometry if geometry_fn is None else geometry_fn)(W0, W_S, A, concept, L)
    S, wing = geom["S"], geom["wing"]
    e = aero.oswald_straight_wing(A)                              # (12.49)
    K = aero.induced_drag_factor(A, e)
    clmax = _cl_max(L)
    sl, alt, ceil = isa(0.0), isa(L["mission_altitude_ft"]), isa(L["ceiling_ft"])
    bhp = 0.1 * W0 if engine is None else engine["bhp"]
    model = None if engine is None else engine.get("model")
    h_alt, h_ceil = L["mission_altitude_ft"], L["ceiling_ft"]
    fixed = L.get("main_gear_stowage", "sponsons") == "fixed"
    for _ in range(3):        # the misc engine drag and the propeller depend on bhp
        D_prop = _prop_diameter_ft(bhp, L)                                             # (10.24)
        gear_in = _gear_length_in(geom, L, D_prop, concept)
        # P9b: a fixed main gear is in the clean polar (faired wheels and struts); the gear-down increment is then
        # the nose gear's alone. Neither depends on the polar, so they come first (the order changes nothing else)
        geom["fixed_gear_dq"] = _fixed_main_gear_drag_area(W0, L, gear_in) if fixed else 0.0
        gear_dq = _gear_drag_area(W0, L, gear_in, mains=not fixed)
        CD0_sl, _ = _polar(geom, L, 180.0, sl, bhp)
        CD0_alt, _ = _polar(geom, L, 250.0, alt, bhp)
        CD0_to = CD0_sl + gear_dq / S + _flap_cd0(L, L["flap_deflection_takeoff_deg"])
        CD0_land = CD0_sl + gear_dq / S + _flap_cd0(L, L["flap_deflection_landing_deg"])
        V_lt, _ = _cruise_speed(W0, S, alt["rho"], CD0_alt, K, clmax["clean"], L, "loiter")
        n_turn = 1.0 / math.cos(math.radians(L["turn_bank_deg"]))
        V_ceil = L["climb_speed_over_stall"] * perf.stall_speed(W0 / S, ceil["rho"], clmax["clean"])
        req = {
            "climb_sl": _min_power_for(W0, S, sl, CD0_sl, K, _propeller(L, sl, D_prop),
                                       L["climb_rate_sl_fpm"] / 60.0, 1.0, clmax["clean"], L),
            # CD0 and power at the climb-speed floor at the ceiling, where the best climb sits
            # (Gate A round 4, R4-2), not at the 250 ft/s cruise reference
            "ceiling": _min_power_for(W0, S, ceil, _polar(geom, L, V_ceil, ceil, bhp)[0], K,
                                      _propeller(L, ceil, D_prop), L["ceiling_rate_fpm"] / 60.0,
                                      _lapse(model, h_ceil, ceil, V_ceil), clmax["clean"], L),
            "takeoff": _takeoff_power(W0, S, CD0_to, K, clmax["takeoff"], L, D_prop),
            # R16: sustained turn at loiter speed and altitude, level (17.4), power = D V
            "turn_at_loiter": (prop.shaft_hp(perf.drag(W0, S, alt["rho"], V_lt, CD0_alt, K, n_turn) * V_lt,
                                             V_lt, _propeller(L, alt, D_prop))
                               / _lapse(model, h_alt, alt, V_lt)),
        }
        V_cr, _ = _cruise_speed(W0, S, alt["rho"], CD0_alt, K, clmax["clean"], L, "range")
        req["cruise_at_altitude"] = (prop.shaft_hp(perf.drag(W0, S, alt["rho"], V_cr, CD0_alt, K) * V_cr,
                                                   V_cr, _propeller(L, alt, D_prop))
                                     / _lapse(model, h_alt, alt, V_cr))
        bhp = max(req.values()) if engine is None else engine["bhp"]
    # loads: gust at the maximum level speed (the V-n cruise point, p. 338-340) at sea level and
    # mission altitude, at take-off and at zero-fuel weight (a lighter aircraft takes a larger gust
    # load factor, p. 340); equivalent airspeeds
    # the mission does not depend on the structure, so it comes first: the per-design V_C placard needs its
    # fastest sub-step. mission=False skips it (fuel stays fuel_guess): for field-length studies of a built
    # aircraft where a member of the uncertainty set cannot fly the transit (info-gap review IG-5); the
    # per-design rule still runs it, because size_with_vc_rule reads the fastest cruise sub-step from it
    per_design = L.get("vc_placard_rule") == "per_design"
    fuel, rows = (_mission(W0, geom, A, e, L, bhp, clmax, model, leg_speed_fn=leg_speed_fn)
                  if mission or per_design else (fuel_guess, []))
    fastest_eas_kt = max((m[7] * math.sqrt(alt["sigma"]) for m in rows), default=0.0) / KT
    if not mission:
        fuel, rows = fuel_guess, []
    CLa = aero.lift_slope(A, V_cr / alt["a"], L["airfoil_efficiency"], 0.0,
                          geom["s_exposed"] / S, aero.fuselage_lift_factor(geom["d_f"], wing.span))
    v_c_eas = {}
    for label, atm, h in (("sea_level", sl, 0.0), ("mission_altitude", alt, h_alt)):
        lo = L["climb_speed_over_stall"] * perf.stall_speed(W_S, atm["rho"], clmax["clean"])
        vmax = _vmax_consistent(W0, S, geom, L, atm, h, K, bhp, model, lo)
        v_c_eas[label] = (vmax or lo) * math.sqrt(atm["sigma"])
        if per_design and not L.get("vc_placard_kt_eas"):
            raise ValueError("per_design V_C: size through size_with_vc_rule, which sets vc_placard_kt_eas")
        if L.get("vc_placard_kt_eas"):
            # R18 (Gate A round 4 ruling, Eder 2026-11-21): one V_C placard in EAS at every
            # altitude, enforced by the autopilot; the structure and gusts are sized at it. Under the
            # per_design rule (owner ruling 2026-11-23) it is the current step of size_with_vc_rule
            v_c_eas[label] = L["vc_placard_kt_eas"] * KT
    W_zf = W0 - fuel_guess
    gusts = {}
    for label, atm in (("sea_level", sl), ("mission_altitude", alt)):
        # lift slope at the V_C Mach number of this altitude (Gate A round 4 re-check, RC-6)
        M_c = v_c_eas[label] / math.sqrt(atm["sigma"]) / atm["a"]
        CLa_g = aero.lift_slope(A, M_c, L["airfoil_efficiency"], 0.0, geom["s_exposed"] / S,
                                aero.fuselage_lift_factor(geom["d_f"], wing.span))
        for wlabel, W in (("takeoff_weight", W0), ("zero_fuel_weight", W_zf)):
            gusts[f"{label}/{wlabel}"] = loads.gust_load_factor(W / S, v_c_eas[label],
                                                                L["gust_ude_fps"], CLa_g, wing.mac,
                                                                atm["rho"])[0]
    n_gust = max(gusts.values())
    n_limit = max(L["limit_load_factor"], n_gust)
    Nz = loads.ultimate_load_factor(n_limit)
    # weights, Raymer (15.46)-(15.57) with Table 15.4 composite factors; no crew items (R14). The
    # dynamic pressure q is taken at the design cruise speed V_C of the V-n diagram (the sea-level
    # maximum level speed), so the structure is sized at the speed it is cleared to fly
    q_design = 0.5 * RHO0 * v_c_eas["sea_level"] ** 2
    fuel_gal = fuel_guess / L["fuel_density_lb_gal"]
    f = wts.composite_fudge(L["composite_factor"], L.get("composite_model"))       # ruling B-2
    eng = geo.turboprop_statistical(bhp)
    if engine is not None:
        eng = dict(geo.turboprop_statistical(bhp), weight_lb=engine["weight_lb"],
                   fixed=engine.get("name", ""))
    W_av = wts.avionics(L["avionics_uninstalled_lb"])
    W_fs = wts.fuel_system(fuel_gal, fuel_gal, 2)
    fus, fus_added = fuselage_weight(geom, L, Nz, W0, q_design, f["fuselage"])
    comp = {
        "wing": f["wing"] * wts.wing(S, fuel_guess, A, 0.0, q_design, L["wing_taper"], L["wing_t_c"], Nz, W0),
        "horizontal_tail": f["tails"] * wts.horizontal_tail(Nz, W0, q_design, geom["ht"].area, L["tail_t_c"],
                                                            L["ht_aspect_ratio"], tail_sweep(L, "quarter_chord"),
                                                            L["ht_taper"]),
        "vertical_tail": f["tails"] * wts.vertical_tail(0.0, Nz, W0, q_design, geom["S_vt"], L["tail_t_c"],
                                                        L["vt_aspect_ratio"], 0.0, L["vt_taper"]),
        "fuselage": fus,
        "main_gear": f["landing_gear"] * wts.main_gear(L["gear_load_factor_ultimate"], W0, gear_in),
        "nose_gear": f["landing_gear"] * wts.nose_gear(L["gear_load_factor_ultimate"], W0, gear_in),
        "installed_engine": L["installed_engine_factor"] * eng["weight_lb"],
        "sponsons": f["fuselage"] * L["sponson_weight_per_wetted"] * geom["s_wet_sponsons"],
        "fuel_system": W_fs,
        "flight_controls": wts.flight_controls(geom["L_f"] + geom["extension"], wing.span, Nz, W0),
        "hydraulics": wts.hydraulics(W0),
        "avionics": W_av,
        "electrical": wts.electrical(W_fs, W_av),
    }
    # ruling B-2: the fit-against-build-up multiplier acts on the sum; 1 (or no ledger line) changes nothing
    We = L.get("empty_weight_factor", 1.0) * sum(comp.values())
    return {"geom": geom, "e": e, "K": K, "clmax": clmax, "bhp": bhp, "power_req": req, "engine_model": model,
            "D_prop": D_prop, "gear_length_in": gear_in, "gear_drag_area": gear_dq,
            "engine": eng, "CLa": CLa, "gusts": gusts, "n_gust": n_gust, "n_limit": n_limit,
            "n_negative_gust": 2.0 - n_gust, "Nz": Nz, "V_c_eas": v_c_eas, "q_design": q_design,
            "V_c_rule": "per_design" if per_design else "fixed", "fastest_step_eas_kt": fastest_eas_kt,
            "components": comp, "fuselage_added_lb": fus_added, "We": We, "fuel": fuel, "mission": rows,
            "V_cruise_start": V_cr, "V_loiter_start": V_lt, "CD0_alt": CD0_alt, "CD0_sl": CD0_sl,
            "CD0_takeoff": CD0_to, "CD0_landing": CD0_land}


def fuselage_weight(geom, L, Nz, W0, q, factor):
    """(fuselage weight, the part of it the extension adds) in lb. Raymer (15.49), p. 404, times the Table 15.4 factor,
    on Stage 1's wetted area. With the aft fuselage lengthened (PD-21; P4b's route, decision PD-26): the area plus the
    skin the loft adds, the fineness of the longer body, the same tail arm, and a shaft of the extension's length at the
    ledger's weight per foot (no composite factor). Without an extension both are Stage 1's own and the added part is 0."""
    e = geom["extension"]
    base = factor * wts.fuselage(geom["s_wet_fus"], Nz, W0, geom["arm"], L["fuselage_fineness"], q)
    if e == 0.0:
        return base, 0.0
    longer = factor * wts.fuselage(geom["s_wet_fus"] + L["fuselage_added_skin_ft2"], Nz, W0, geom["arm"],
                                   L["fuselage_fineness"] * (geom["L_f"] + e) / geom["L_f"], q)
    total = longer + L["shaft_lb_per_ft"] * e
    return total, total - base


def tail_le_slope(L, which):
    """Leading-edge slope (dx per unit span) of a tail with a straight trailing edge (PD-20 item 1, PD-21): all the
    taper on the leading edge, 4 (1 - taper)/(A (1 + taper)) for the tailplane and 2 (1 - taper)/(A (1 + taper)) for
    the fin ((7.5)-(7.7), p. 139-140; prelim/p4_methods.tail_le_slope). 0 for the tails as Stage 1 draws them."""
    if L.get("tail_trailing_edges", "tapered") != "straight":
        return 0.0
    if which == "horizontal":
        return 4.0 * (1.0 - L["ht_taper"]) / (L["ht_aspect_ratio"] * (1.0 + L["ht_taper"]))
    return 2.0 * (1.0 - L["vt_taper"]) / (L["vt_aspect_ratio"] * (1.0 + L["vt_taper"]))


def tail_sweep(L, line):
    """Sweep (rad) of a line of the tailplane with a straight trailing edge: the quarter chord, at 0.75 of the
    leading edge's slope (for (15.47)), or the maximum-thickness line at 30 % of the chord, 0.7 of it (for the lift
    slope (12.6)); as prelim/p4_methods. 0 for Stage 1's unswept tailplane."""
    share = {"quarter_chord": 0.75, "max_thickness": 0.7}[line]
    return math.atan(share * tail_le_slope(L, "horizontal"))


def evaluate(concept, W_S, A, L, W0_guess=3000.0, engine=None):
    """Size one aircraft (V_C by the ledger's rule, see size_with_vc_rule). Returns the converged state with
    W0, or raises ValueError if the mission does not close. engine as in _build. With a fixed engine,
    power_ok says whether its power meets every requirement."""
    return size_with_vc_rule(L, lambda Ls: _evaluate_at_vc(concept, W_S, A, Ls, W0_guess, engine))


def _evaluate_at_vc(concept, W_S, A, L, W0_guess, engine):
    """evaluate with V_C held fixed by L (the weight iteration does not change it)."""
    if engine is not None:
        # a fixed engine may carry its own fuel consumption (datasheet values replace Table 3.4)
        L = dict(L, **{k: engine[k] for k in ("cbhp_cruise", "cbhp_loiter") if engine.get(k)})
    state = {"fuel": 0.25 * W0_guess}
    cache = {}

    def build(W):
        key = round(W, 6)
        if key not in cache:
            cache[key] = _build(W, concept, W_S, A, L, state["fuel"], engine)
            state["fuel"] = cache[key]["fuel"]
        return cache[key]

    W0, hist = sizing.solve_takeoff_weight(
        L["payload_lb"], lambda W: build(W)["fuel"] / W, lambda W: build(W)["We"] / W, W0_guess)
    out = _build(W0, concept, W_S, A, L, state["fuel"], engine)  # final pass at the converged W0
    out["power_ok"] = max(out["power_req"].values()) <= out["bhp"] * (1 + 1e-9)
    out.update({"concept": concept, "W_S": W_S, "A": A, "W0": W0, "iterations": len(hist),
                "We_over_W0": out["We"] / W0, "fuel_over_W0": out["fuel"] / W0,
                "ledger_used": L})
    return out


def statistical_empty_fractions(d, L):
    """Raymer's statistical empty fractions at the converged design against the component
    build-up, and a decomposition of the gap (reviewer finding F4):
    - crew items Raymer's general-aviation set would add: furnishings (15.59) and air conditioning
      and anti-ice (15.58), the latter zero with no crew;
    - the build-up without the Table 15.4 composite factors (metal), against the fit without the
      0.95 factor, which isolates how far the group equations sit from the fit at this size;
    - Raymer's approximate group weights (Table 15.2, general aviation) as a cross-check.
    Vmax in mph is the computed sea-level maximum level speed."""
    W0 = d["W0"]
    comp = d["components"]
    f = wts.composite_fudge(L["composite_factor"], L.get("composite_model"))
    vmax_mph = d["V_c_eas"]["sea_level"] / KT * 1.151
    furnishings = max(0.0, 0.0582 * W0 - 65.0)                                   # (15.59)
    fudge_of = {"wing": f["wing"], "horizontal_tail": f["tails"], "vertical_tail": f["tails"],
                "fuselage": f["fuselage"], "main_gear": f["landing_gear"], "nose_gear": f["landing_gear"]}
    metal = sum(v / fudge_of.get(k, 1.0) for k, v in comp.items())
    g = d["geom"]
    approx = (2.5 * g["s_exposed"] + 2.0 * (g["ht"].area + g["S_vt"]) + 1.4 * g["s_wet_fus"]
              + 0.057 * W0 + 1.4 * d["engine"]["weight_lb"] + 0.10 * W0)            # Table 15.2
    t31 = sizing.empty_fraction_table31(W0, CATEGORY)
    return {
        "table_3_1": t31 * L["composite_factor"],
        "table_3_1_metal": t31,
        "table_6_2": sizing.empty_fraction_table62(W0, CATEGORY, d["A"], d["bhp"] / W0, d["W_S"],
                                                   vmax_mph, material_factor=L["composite_factor"]),
        "build_up": d["We"] / W0,
        "build_up_metal": metal / W0,
        "crew_items_furnishings": furnishings / W0,
        "build_up_metal_with_crew_items": (metal + furnishings) / W0,
        "table_15_2_approximate": approx / W0,
    }


def fuel_volume_check(d, L):
    """Fuel volume needed against integral wing-tank volume (Raymer 10.5, p. 227-228): a box between
    the spars of depth t/c x chord over the tank span, 85 % usable. Returns (needed, available) ft^3."""
    w = d["geom"]["wing"]
    needed = d["fuel"] / L["fuel_density_lb_gal"] * GAL_FT3
    n = 50
    half = w.span / 2.0
    y_end = L["wing_tank_span_fraction"] * half
    y0 = d["geom"]["d_f"] / 2.0
    vol = 0.0
    for i in range(n):
        y = y0 + (y_end - y0) * (i + 0.5) / n
        c = w.root_chord * (1.0 - (1.0 - w.taper) * y / half)
        vol += L["wing_tank_chord_fraction"] * c * L["wing_t_c"] * c * (y_end - y0) / n
    # tank_volume_factor: the loft's tank volume over this box's (P3 gate 4, decision PD-26); 1 before r1
    return needed, 2.0 * vol * L["wing_tank_usable"] * L.get("tank_volume_factor", 1.0)


def _stations(concept, L):
    t = concept == "tractor"
    return {
        "installed_engine": L["station_engine_tractor"] if t else L["station_engine_pusher"],
        "payload": L["station_payload_tractor"] if t else L["station_payload_pusher"],
        "avionics": L["station_avionics"], "fuselage": L["station_fuselage"],
        "flight_controls": L["station_flight_controls"], "hydraulics": L["station_systems"],
        "electrical": L["station_systems"], "nose_gear": L["station_nose_gear"],
    }


def wing_moment_coefficient(L, A):
    """Wing moment about its a.c. from the airfoil's, Cm_w = Cm0 A cos^2 L/(A + 2 cos L) (16.16),
    p. 422, unswept."""
    return L["airfoil_cm0"] * A / (A + 2.0)


def overturn_track(x_main, x_nose, x_cg, h_cg, max_deg):
    """Main-gear half-track for an overturn angle of at most max_deg (Raymer p. 232: at most 63 deg,
    measured from the CG to the line through the nose and main wheels, viewed along that line). In
    plan the CG lies a distance d from that line, d = (x_cg - x_nose) sin(delta), with
    tan(delta) = half-track/(x_main - x_nose); the overturn angle is atan(h_cg/d)."""
    d_req = h_cg / math.tan(math.radians(max_deg))
    if d_req >= x_cg - x_nose:
        return float("inf")
    delta = math.asin(d_req / (x_cg - x_nose))
    return (x_main - x_nose) * math.tan(delta)


@functools.lru_cache(maxsize=256)
def _lattice_downwash_cached(span, A, taper, arm, ht_span, z):
    from drone import geometry, vlm
    pf = geometry.tapered(span, A, taper)                        # unswept leading edge
    x_t = pf.x_ref + arm                                         # tail quarter-MAC station
    pts = [[x_t, f * ht_span / 2.0, z] for f in (0.1, 0.3, 0.5, 0.7, 0.9)]
    return vlm.downwash_gradient(pf, pts, "medium")


def lattice_downwash(span, A, taper, arm, ht_span, z):
    """d(eps)/d(alpha) at the horizontal tail from the study's vortex lattice (drone/vlm.py, Task 10
    V6a-V6c; far wake checked to 3 %): mean of five spanwise points at the tail's quarter-MAC
    station, at height z above the wing plane; planar wake. Cached: the layout calls it often."""
    if abs(z) < 0.5 * span / 30.0:
        # within one trailing-leg spacing of the planar wake the lattice result is mesh noise
        # (Gate A round 5, G-2)
        raise ValueError(f"tail height {z:.2f} ft is inside the lattice wake sheet (needs |z| >= {span / 60:.2f} ft)")
    r = lambda v: round(float(v), 3)
    return _lattice_downwash_cached(r(span), r(A), r(taper), r(arm), r(ht_span), r(z))


def layout(d, L):
    """Place the components (stations from the ledger), the main gear by the tipback rule (Raymer
    p. 232) and the wing so that the static margin range (full and empty fuel) is centred in R13.
    Then: nose-wheel load (p. 232-233), moving the nose wheel forward inside its band when the load
    is above the 8-15 % optimum; main-gear track for the overturn limit (p. 232) and where the
    wheels retract; propeller clearance (p. 222); trim on every leg (16.7); nose rotation at
    0.8 V_TO with the forward CG (p. 432-433)."""
    g, w = d["geom"], d["geom"]["wing"]
    L_f, comp = g["L_f"], d["components"]
    fixed = _stations(d["concept"], L)
    mac = w.mac
    CLa_w = d["CLa"]
    CLa_h = aero.lift_slope(L["ht_aspect_ratio"], 0.0, L["airfoil_efficiency"], tail_sweep(L, "max_thickness"))
    # downwash at the tail from the vortex lattice (Stage 3 ruling, Eder 2026-11-21): the far-wake
    # formula under-stated it for this aircraft (0.338 against 0.389), so Stage 1 uses the lattice
    dah = 1.0 - lattice_downwash(w.span, d["A"], L["wing_taper"], g["arm"], g["ht"].span,
                                 L["tail_height_over_df"] * g["d_f"])
    Cma_fus = stab.fuselage_cm_alpha_per_deg(L["fuselage_kf"], g["d_f"], L_f, mac, g["S"]) * 180 / math.pi
    # r1 (P4 finding, decision PD-26): (16.22) times Multhopp's strip integral over it, measured on the loft
    Cma_fus *= L.get("fuselage_cm_alpha_factor", 1.0)
    e = g["extension"]
    h_cg = d["gear_length_in"] / 12.0 + g["d_f"] / 2.0          # CG height above ground (ft)
    tb = math.tan(math.radians(L["tipback_angle_deg"]))
    cm_w = wing_moment_coefficient(L, d["A"])

    def state(x_le, nose_station):
        x_ac = x_le + 0.25 * mac
        x_wing = x_le + 0.40 * mac
        x_ht = x_ac + g["arm"] + 0.15 * g["ht"].mac                # tail 40 % MAC = ac + 0.15 MAC
        x_vt = x_ac + g["arm"] + 0.15 * g["vt_mac"]
        items = {k: (comp[k], fixed[k] * L_f) for k in comp if k in fixed}
        items["nose_gear"] = (comp["nose_gear"], nose_station * L_f)
        items["payload"] = (L["payload_lb"], fixed["payload"] * L_f)
        # r1: payload and avionics at the stations of the P3 arrangement (PD-19), in ft from the nose
        if "station_payload_ft" in L:
            items["payload"] = (L["payload_lb"], L["station_payload_ft"])
        if "station_avionics_ft" in L:
            items["avionics"] = (comp["avionics"], L["station_avionics_ft"])
        if e > 0.0:      # the part of the fuselage weight the extension adds sits at the middle of the added length
            added = d["fuselage_added_lb"]
            items["fuselage"] = (comp["fuselage"], ((comp["fuselage"] - added) * fixed["fuselage"] * L_f
                                                     + added * (L_f + 0.5 * e)) / comp["fuselage"])
        items["wing"] = (comp["wing"], x_wing)
        items["horizontal_tail"] = (comp["horizontal_tail"], x_ht)
        items["vertical_tail"] = (comp["vertical_tail"], x_vt)
        items["fuel_system"] = (comp["fuel_system"], x_wing)
        x_main = x_wing
        if "sponsons" in comp:
            items["sponsons"] = (comp["sponsons"], x_wing)
        for _ in range(20):                                      # main gear by tipback, iterated
            items["main_gear"] = (comp["main_gear"], x_main)
            W_e = sum(m for m, _ in items.values())
            M_e = sum(m * x for m, x in items.values())
            cg_full = (M_e + d["fuel"] * x_wing) / (W_e + d["fuel"])
            cg_empty = M_e / W_e
            x_main = max(cg_full, cg_empty) + h_cg * tb
        x_np = stab.neutral_point(CLa_w, x_ac / mac, Cma_fus, L["tail_eta_h"],
                                  g["ht"].area / g["S"], CLa_h, dah, (x_ac + g["arm"]) / mac) * mac
        x_nose = nose_station * L_f
        return {"x_le": x_le, "x_ac": x_ac, "x_np": x_np, "cg_full": cg_full, "cg_empty": cg_empty,
                "sm_full": (x_np - cg_full) / mac, "sm_empty": (x_np - cg_empty) / mac,
                "items": items, "x_ht": x_ht, "x_vt": x_vt, "x_main": x_main, "x_wing": x_wing,
                "W_empty_items": W_e, "x_nose": x_nose,
                "nose_load": {k: (x_main - cg) / (x_main - x_nose)
                              for k, cg in (("full", cg_full), ("empty", cg_empty))}}

    def placed(nose_station):
        target = 0.5 * (L["static_margin_min"] + L["static_margin_max"])
        lo, hi = 0.05 * L_f, 0.75 * L_f
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            st = state(mid, nose_station)
            lo, hi = (mid, hi) if 0.5 * (st["sm_full"] + st["sm_empty"]) < target else (lo, mid)
        return state(0.5 * (lo + hi), nose_station)

    nose_station = L["station_nose_gear"]
    s = placed(nose_station)
    if max(s["nose_load"].values()) > L["nose_load_max"]:        # move the nose wheel forward
        for _ in range(20):
            cand = max(L["station_nose_gear_min"], nose_station - 0.01)
            if cand == nose_station:
                break
            nose_station = cand
            s = placed(nose_station)
            if max(s["nose_load"].values()) <= L["nose_load_max"]:
                break
    s.update({"dah_da": dah, "Cma_fus": Cma_fus, "CLa_h": CLa_h, "h_cg": h_cg,
              "nose_station": nose_station, "cm_wing": cm_w})
    # track for the overturn limit, and where the main wheels retract
    half = max(overturn_track(s["x_main"], s["x_nose"], cg_, h_cg, L["overturn_max_deg"])
               for cg_ in (s["cg_full"], s["cg_empty"]))           # the more critical CG
    # P9b (PD-29): the same rule at the positions and loadings of P4's route, as a ratio measured on the loft; 1 before
    half *= L.get("main_gear_half_track_factor", 1.0)
    tyre = geo.main_tyre_in(L["main_wheel_load_fraction"] * d["W0"])
    y = min(half, w.span / 2.0)
    chord_y = w.root_chord * (1.0 - (1.0 - w.taper) * y / (w.span / 2.0))
    x_le_root = s["x_le"]                                         # unswept leading edge
    s["gear_track"] = {
        "half_track_ft": half, "fuselage_half_width_ft": g["d_f"] / 2.0,
        "retracts_into": "fuselage" if half <= g["d_f"] / 2.0 else "wing",
        "wing_depth_at_wheel_in": 12.0 * L["wing_t_c"] * chord_y,
        "tyre_diameter_in": tyre["diameter"],
        "wheel_under_wing_chord": x_le_root <= s["x_main"] <= x_le_root + chord_y,
    }
    s["gear_track"]["fits_wing"] = (s["gear_track"]["retracts_into"] == "fuselage"
                                    or (s["gear_track"]["wing_depth_at_wheel_in"] >= tyre["diameter"]
                                        and s["gear_track"]["wheel_under_wing_chord"]))
    # Gate A round 3 ruling: the mains retract into sponsons at the overturn track, so they stow
    s["gear_track"]["retracts_into"] = "sponsons"
    s["gear_track"]["sponson_length_ft"] = g["sponson_length"]
    s["gear_track"]["sponson_depth_ft"] = g["sponson_depth"]
    s["gear_track"]["sponson_width_ft"] = g["sponson_width"]
    s["gear_track"]["fits"] = (d["gear_length_in"] / 12.0 <= g["sponson_length"]
                               and tyre["diameter"] / 12.0 <= g["sponson_depth"])
    # propeller clearance: pusher rotated about the main wheel by its rotation angle; tractor with
    # the nose strut compressed (nose-down pitch about the main wheel)
    r = d["D_prop"] / 2.0
    if d["concept"] == "pusher":
        th = math.radians(L["rotation_angle_deg_pusher"])
        hub = ((h_cg + L.get("prop_hub_offset_ft", 0.0)) * math.cos(th)
               - (L_f + e - s["x_main"]) * math.sin(th))
    else:
        th = math.radians(L["nose_down_deg"])
        hub = h_cg * math.cos(th) - s["x_main"] * math.sin(th)
    s["prop_clearance_in"] = 12.0 * (hub - r)
    # trim: tail lift coefficient from (16.7) without thrust terms, wing moment by (16.16)
    S, S_h = g["S"], g["ht"].area
    alt = isa(L["mission_altitude_ft"])
    x_h = s["x_ac"] + g["arm"]
    den_of = lambda cg: L["tail_eta_h"] * S_h / S * (x_h - cg) / mac

    def cg_at(fuel_left):
        W_e = s["W_empty_items"]
        return (s["cg_empty"] * W_e + fuel_left * s["x_wing"]) / (W_e + fuel_left)

    # thrust-line height above the CG (pusher hub raised by the ledger offset; the CG is taken on
    # the fuselage centreline); the thrust term -T z_t/(q S c) of (16.7), p. 416
    z_t = L.get("prop_hub_offset_ft", 0.0) if d["concept"] == "pusher" else 0.0
    trims = {}
    W_ld = d["W0"] - d["fuel"]
    for seg in d["mission"]:
        name, W_in, W_out, V = seg[0], seg[1], seg[2], seg[3]
        if V <= 0.0:
            continue
        for tag, W in (("start", W_in), ("end", W_out)):
            cg = cg_at(W - W_ld)
            CL = W / (0.5 * alt["rho"] * V ** 2 * S)
            q_ = 0.5 * alt["rho"] * V ** 2
            T = perf.drag(W, S, alt["rho"], V, d["CD0_alt"], d["K"])      # level: thrust = drag
            cm_t = -T * z_t / (q_ * S * mac)                               # (16.7) thrust term
            trims[f"{name}_{tag}"] = {"CL_wing": CL,
                                      "CL_tail": (CL * (cg - s["x_ac"]) / mac + cm_w + cm_t) / den_of(cg)}
    s["trim"] = trims
    s["trim_ok"] = all(abs(t["CL_tail"]) <= L["tail_cl_max_trim"] for t in trims.values())
    # rotation at 0.8 V_TO, most-forward CG, sea level (p. 432-433). Moments about the CG, nose-up
    # positive: wing lift at its a.c., wing moment (16.16), the flap lift increment at its centre of
    # pressure (16.17; 0.44 of the chord for slotted flaps, Fig. 16.9), the main-wheel reaction and
    # its rolling friction (both nose-down: the reaction acts aft of the CG, the friction below it),
    # and the tail. Ground effect is not modelled (stated). A negative tail CL is a download.
    cg = min(s["cg_full"], s["cg_empty"])
    W = d["W0"]
    V_r = 0.8 * 1.1 * perf.stall_speed(d["W_S"], RHO0, d["clmax"]["takeoff"])
    q = 0.5 * RHO0 * V_r ** 2
    dCL_flap = L["takeoff_flap_fraction"] * L["flap_delta_cl_max"] * L["flap_span_fraction"]
    CL_w = L["cl_ground"] + dCL_flap
    x_cp = s["x_le"] + L["flap_cp_fraction"] * mac
    # The main-wheel load is the weight less the total lift, tail included (p. 432-433); the tail
    # download adds to it, so the balance is solved by fixed-point iteration.
    T_r = _thrust_fn(d["bhp"], L, d["D_prop"])(V_r)
    CL_tail = 0.0
    for _ in range(50):
        N_main = max(0.0, W - q * S * CL_w - L["tail_eta_h"] * q * S_h * CL_tail)
        cm = (L["cl_ground"] * (cg - s["x_ac"]) / mac + cm_w + dCL_flap * (cg - x_cp) / mac
              - (N_main * (s["x_main"] - cg) + L["rolling_mu"] * N_main * h_cg) / (q * S * mac)
              - T_r * z_t / (q * S * mac))                         # take-off thrust above the CG
        # tail term -eta (S_h/S) CL_h (x_h - cg)/c balances cm
        new = cm / den_of(cg)
        if abs(new - CL_tail) < 1e-10:
            break
        CL_tail = new
    s["rotation"] = {"V_kt": V_r / KT, "CL_wing": CL_w, "Cm_without_tail": cm,
                     "CL_tail_needed": CL_tail, "main_wheel_load_lb": N_main}
    s["rotation_ok"] = abs(CL_tail) <= L["tail_cl_max_rotation"]
    return s


def climb_power_default(d, L):
    """power_at(h_ft) that `ceiling` uses by default: the rated bhp times the lapse (the engine table when the
    design has one, else the piston lapse (13.9)) at the climb-speed floor, climb_speed_over_stall times the
    clean stall speed at that altitude."""
    def power_at(h):
        a = isa(h)
        V = L["climb_speed_over_stall"] * perf.stall_speed(d["W_S"], a["rho"], d["clmax"]["clean"])
        return d["bhp"] * _lapse(d.get("engine_model"), h, a, V)
    return power_at


def climb_rate_at(d, L, h, power_at):
    """(best rate of climb in ft/s, its speed in ft/s) at altitude h (ft) and weight d["W0"], from (17.37)
    by a search over speed from the climb-speed floor upward, with CD0 evaluated at the best-climb speed
    (three passes; Gate A round 4, R4-2). power_at(h) is the shaft hp available. This is the rate `ceiling`
    bisects on; the preliminary-design climb profile (prelim/p0_baseline.py) reads the same function."""
    a = isa(h)
    lo = L["climb_speed_over_stall"] * perf.stall_speed(d["W_S"], a["rho"], d["clmax"]["clean"])
    V = lo
    for _ in range(3):
        CD0, _ = _polar(d["geom"], L, V, a, d["bhp"])
        r, V = perf.best_rate_of_climb(d["W0"], d["geom"]["S"], a["rho"], CD0, d["K"], power_at(h),
                                       _propeller(L, a, d["D_prop"]), lo, lo + 400.0)
    return r, V


def ceiling(d, L, power_at=None):
    """Service ceiling: the highest altitude with best rate of climb at least 100 ft/min, by
    bisection, with CD0 evaluated at each altitude (reviewer finding F5). power_at(h_ft) gives the
    shaft hp available; by default the rated bhp times the piston lapse (13.9). Stage 3 passes
    the Mattingly App. K engine instead."""
    if power_at is None:
        power_at = climb_power_default(d, L)

    def roc(h):
        return climb_rate_at(d, L, h, power_at)[0]
    target = L["ceiling_rate_fpm"] / 60.0
    lo, hi = 0.0, 60000.0
    if roc(lo) < target:
        return 0.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if roc(mid) >= target else (lo, mid)
    return lo


def ceiling_above_table_top(d, ceiling_ft):
    """(flag, table top in ft). The engine table clamps its inputs (conceptual/engine_model.py _locate), so a
    ceiling above the table's top altitude rests on power held constant there (review W-4, ruling B-9c). The
    flag is None when the design has no table engine (no top to compare with)."""
    h = getattr(d.get("engine_model"), "h", None)
    if h is None:
        return None, None
    top = float(max(h))
    return ceiling_ft > top, top


def performance(d, L):
    """As-sized performance at take-off weight: stall, take-off and landing distance, sea-level
    climb, service ceiling, maximum level speed at mission altitude (ch. 5, 17)."""
    W0, S, K = d["W0"], d["geom"]["S"], d["K"]
    sl = isa(0.0)
    bhp = d["bhp"]
    to = _takeoff(W0, S, d["CD0_takeoff"], K, d["clmax"]["takeoff"], L, bhp, d["D_prop"])
    ld = perf.landing_distance(W0, S, sl["rho"], d["CD0_landing"], K, d["clmax"]["landing"],
                               mu_brake=L["braking_mu"], free_roll_s=L["free_roll_s"])
    clean = d["clmax"]["clean"]
    v_lo = L["climb_speed_over_stall"] * perf.stall_speed(d["W_S"], sl["rho"], clean)
    vv, v_best = perf.best_rate_of_climb(W0, S, sl["rho"], d["CD0_sl"], K, bhp,
                                         _propeller(L, sl, d["D_prop"]), v_lo, v_lo + 350.0)
    alt = isa(L["mission_altitude_ft"])
    m = d.get("engine_model")
    # level maximum speeds with power and CD0 at that speed (closing check C-1, C-5)
    vmax = _vmax_consistent(W0, S, d["geom"], L, alt, L["mission_altitude_ft"], K, bhp, m,
                            L["climb_speed_over_stall"] * perf.stall_speed(d["W_S"], alt["rho"], clean))
    vmax_sl = _vmax_consistent(W0, S, d["geom"], L, sl, 0.0, K, bhp, m, v_lo)
    ceil_ft = ceiling(d, L)
    above_top, table_top = ceiling_above_table_top(d, ceil_ft)
    return {"V_stall_clean_kt": perf.stall_speed(d["W_S"], sl["rho"], clean) / KT,
            "V_stall_landing_kt": perf.stall_speed(d["W_S"], sl["rho"], d["clmax"]["landing"]) / KT,
            "takeoff_ft": to["total"], "takeoff": to, "landing_ft": ld["total"], "landing": ld,
            "roc_sl_fpm": vv * 60.0, "v_best_climb_kt": v_best / KT,
            "service_ceiling_ft": ceil_ft, "service_ceiling_above_table_top": above_top,
            "engine_table_top_ft": table_top, "vmax_alt_kt": (vmax or 0.0) / KT,
            "vmax_alt_kt_eas": (vmax or 0.0) * math.sqrt(alt["sigma"]) / KT,
            "vmax_sl_kt_eas": (vmax_sl or 0.0) / KT}


def propeller_points(d, L):
    """Advance ratio and power coefficient (13.10)-(13.11) at sea-level best climb and at the
    mission speeds, for the record, with the propeller efficiency used there (the ledger value for the
    flat model, Table 3.4; the App. L actuator disk times the real-to-ideal factor for app_l)."""
    from conceptual import raymer_propulsion as rp
    n = L["propeller_rpm"] / 60.0
    out = {}
    sl, alt = isa(0.0), isa(L["mission_altitude_ft"])
    m = d.get("engine_model")
    pts = [("climb_sea_level", sl, 1.0, d["mission"][1][1], None)]
    pts += [(r[0], alt, _lapse(m, L["mission_altitude_ft"], alt, r[3]), r[1], r[3])
            for r in d["mission"] if r[3] > 0.0]
    for name, atm, lp, W, V in pts:
        if V is None:
            lo = L["climb_speed_over_stall"] * perf.stall_speed(W / d["geom"]["S"], atm["rho"],
                                                                 d["clmax"]["clean"])
            eta_p = _propeller(L, atm, d["D_prop"])
            _, V = perf.best_rate_of_climb(W, d["geom"]["S"], atm["rho"], d["CD0_sl"], d["K"],
                                           d["bhp"], eta_p, lo, lo + 350.0)
            P = d["bhp"]
            eta = prop.efficiency_at_power(eta_p, P, V)
        else:
            eta_p = _propeller(L, atm, d["D_prop"])
            work = perf.drag(W, d["geom"]["S"], atm["rho"], V, d["CD0_alt"], d["K"]) * V
            P = prop.shaft_hp(work, V, eta_p)
            eta = prop.efficiency_for_thrust(eta_p, work / V, V)
        out[name] = {"V_kt": V / KT, "shaft_hp": P, "eta_p": eta, "throttle": P / (d["bhp"] * lp),
                     "J": rp.advance_ratio(V, n, d["D_prop"]),
                     "C_P": rp.power_coefficient(P, atm["rho"], n, d["D_prop"])}
    return out


def size_tail_for_rotation(concept, W_S, A, L, engine=None, max_iter=8, W0_guess=3000.0):
    """Raymer p. 432-433: rotation can size the elevator and tail. Starting from the Table 6.4
    volume coefficient, enlarge the horizontal tail until the tail lift coefficient needed to
    rotate at 0.8 V_TO with the most-forward CG is within the available value, re-sizing the
    aircraft each time. V_C by the ledger's rule: the tail loop runs inside each V_C step of
    size_with_vc_rule. Returns (design, layout, scale)."""
    return size_with_vc_rule(L, lambda Ls: _tail_loop(concept, W_S, A, Ls, engine, max_iter, W0_guess))


def _tail_loop(concept, W_S, A, L, engine, max_iter, W0_guess):
    """The tail-sizing loop at the V_C held fixed by L."""
    scale = 1.0
    for _ in range(max_iter):
        L2 = dict(L, ht_volume_scale=scale)
        d = _evaluate_at_vc(concept, W_S, A, L2, W0_guess, engine)
        lay = layout(d, L2)
        need = abs(lay["rotation"]["CL_tail_needed"])
        if lay["rotation_ok"]:
            return d, lay, scale
        scale *= need / L["tail_cl_max_rotation"] * 1.02
    # the last update was not evaluated: evaluate it, and say if rotation still fails (G-5)
    L2 = dict(L, ht_volume_scale=scale)
    d = _evaluate_at_vc(concept, W_S, A, L2, W0_guess, engine)
    lay = layout(d, L2)
    return d, lay, scale
