# Task 0 decisions: physics, numerics, objectives, tolerances

Written 2026-11-01 (Day 1) by Fable 5.1 as physics and numerics lead. Éder owns these choices and
must confirm the items marked **CONFIRM** before Task 1 starts. Every other spec cites this file.

All analytic numbers below are evaluated from the stated formulas (calorically perfect air,
gamma = 1.4, R = 287.058 J/kg/K, Sutherland viscosity, Pr = 0.72). They are expectations, not
results. The code's unit tests must reproduce them; nothing here comes from a CFD run.

## 1. Flight condition

**Decision: Mach 4.0, US Standard Atmosphere 1976 at 30 km, sub-scale model (body about 0.3 m).**
**CONFIRM** (alternative: Mach 5, same code, see 1.3).

| Quantity | Value |
|---|---|
| T_inf | 226.509 K |
| p_inf | 1197.03 Pa |
| rho_inf = p/(R T) | 0.018410 kg/m^3 |
| a_inf | 301.71 m/s |
| U_inf (M = 4) | 1206.8 m/s |
| mu_inf (Sutherland, mu_ref 1.716e-5, T_ref 273.15, S 110.4) | 1.4752e-5 Pa s |
| Unit Reynolds number | 1.506e6 1/m |
| T0 | 951.3 K |
| p0_inf = p_inf (1 + 0.2 M^2)^3.5 | 1.8175e5 Pa |
| Dynamic pressure 0.7 p M^2 | 13.4 kPa |

### 1.1 Why laminar is defensible

Body length is 0.25 to 0.33 m, so the freestream-based Reynolds number at the throat is at most
5e5 (post-shock edge units: about 7e5). Transition on sharp cold-wall ramps at Mach 3 to 4
occurs at Re_x of 1e6 to 3e6 in ground tests and later in flight; the Re_theta/M_e at the end of
ramp 1 is roughly 100, well below the 200 to 300 transition band. Laminar Navier-Stokes is the
standard model at these conditions. We say plainly in the talk that this is a sub-scale,
high-altitude condition chosen to keep the flow laminar; a full-scale vehicle at 25 km would be
turbulent and would need RANS. Backup (cut first if time is short): one Spalart-Allmaras run at
the design point to show the sensitivity of both objectives to the turbulence assumption.

### 1.2 Wall boundary condition

**Isothermal wall, T_w = 300 K** on all solid surfaces (T_w/T0 = 0.32). Rationale: an isothermal
wall is required for a meaningful heat flux objective; 300 K is the standard cold-wall
condition of short-duration heat-transfer tests and the same wall temperature is used in the
Fay-Riddell validation. The cold wall also thins the boundary layer and delays laminar
separation at the compression corner. A hot-structure wall (600 to 900 K) would lower heating
by a factor 2 to 3; T_w is a fixed input of every run record and may become a surrogate input
later (stretch, see section 3).

### 1.3 Why Mach 4 rather than Mach 5

Both are supported by the same code (one config value). At Mach 5 and 30 km: T0 = 1359 K (edge
of calorically perfect validity in stagnation regions), the laminar compression-corner
interaction separates at smaller ramp angles, and the two-ramp family gives total pressure
recovery of only 0.13 to 0.25 because the terminal normal shock sits at throat Mach 3 to 4. At
Mach 4: T0 = 951 K (perfect gas is accurate), milder separation, recovery 0.24 to 0.43, which
is 35 to 65 percent of the MIL-E-5008B reference value of 0.67. Mach 4 keeps heating a first
order design driver (ramp heating 15 to 40 kW/m^2, stagnation heating on a 10 mm cylinder about
240 kW/m^2) while making the numerics more robust. The real-gas question disappears.

## 2. Geometry family

**Two-ramp external compression inlet with a cowl, truncated at a throat plane normal to the
duct, with the cowl lip placed by the inviscid shock-on-lip rule.**

Points and parameters (all lengths in metres, origin at the ramp leading edge):

- Leading edge O = (0, 0), sharp.
- Ramp 1: angle theta1, horizontal extent X1 = 0.100. Corner C = (X1, X1 tan theta1).
- Ramp 2: angle theta_t = theta1 + theta2, straight from C to the throat plane.
- Cowl lip P = (x_P, y_P): the intersection of the ramp-1 shock (angle beta1 from O) and the
  ramp-2 shock (angle theta1 + beta2' from C), both from the oblique shock relations at the
  design Mach. This is the standard shock-on-lip design rule; the geometry is therefore fully
  determined by (theta1, theta2).
- Cowl inner surface: straight line from P parallel to ramp 2, length L_d = 0.050. The duct is a
  parallel channel of height h = (P - C) . n2 with n2 the unit normal to ramp 2 (internal
  contraction ratio 1, so no Kantrowitz starting issue).
- Throat plane: segment normal to the duct axis at distance L_d from the lip, from the body wall
  to the cowl inner wall. This is the duct outlet marker and the plane on which recovery is
  measured.
- Cowl outer surface: from P at angle theta_t + 6 degrees to the external outlet (vertical line
  at the x of the duct-exit cowl point). The cowl is a sharp wedge of 6 degrees.
- Upstream boundary x_in = -0.030 (symmetry plane y = 0 ahead of the leading edge). Top
  boundary y_top = 0.200 (freestream). The merged shock leaves through the top or the external
  outlet; all boundaries are supersonic.

Design point for validation: theta1 = theta2 = 8 deg: x_P = 0.2023, y_P = 0.0755, h = 0.0309,
throat Mach 2.962 (inviscid), p_th/p_inf = 4.08, two-shock recovery 0.9316.

### 2.1 Design variables and bounds

**Two design variables: theta1 in [5, 12] deg, theta2 in [5, 14] deg, with theta1 + theta2 <= 24
deg (gate 4).** Total turning 10 to 24 deg; all shocks attached with margin (theta_max at M = 3 is
34 deg). The 24 deg cut (Task 0 had 26) removes the corner where the laminar solution does not
converge: on 2026-11-01, 12/14 diverged on two meshes with entropy fix 0.1 and 0.3 and CFL caps 20
and 5, while 12/12, 8/14 and 5/14 converged (runs/dev/2026-11-01_inlet_box_diagnostics); the gate
rejects such designs before submission and excludes 4 of the 96 pool points. Over the box (inviscid):
x_P in [0.151, 0.282], h in [0.019, 0.050], throat Mach 2.41 to 3.32, two-shock recovery 0.80
to 0.98, recovery including the terminal shock 0.24 to 0.43.

Why not a cowl position variable: with recovery and heating as the two objectives, moving the
lip downstream of the shock-on-lip point (spillage) costs nothing in either objective and
moving it upstream (shock ingestion) costs in both, so the Pareto set would sit on the bound.
Cowl position only matters once mass capture is an objective or a constraint; that is a third
objective and out of scope. Why not more ramps: a 3-ramp family reaches better recovery but
needs a 3D design space, which the run budget (about 100 runs) resolves poorly, and the 2D
space lets every surrogate quantity be plotted as a map in the talk.

Why not wall temperature as a third input: it is a boundary condition, not a design choice, and
as an optimisation variable it drives trivially to its hot bound. Stretch option (only if Task 1
timing gives more than 150 runs): add T_w in [300, 900] K as a context input and report
conditional Pareto fronts. Default: cut.

### 2.2 Expected flow features (so nobody is surprised)

Ramp-1 shock, laminar boundary layer with weak viscous interaction near the sharp leading edge
(chi-bar about 0.1 to 0.3), compression-corner shock-boundary-layer interaction with incipient
laminar separation estimated near theta2 of 9 to 10 deg for this cold wall (Needham-Stollery
scaling), so the upper third of the theta2 range has a steady separation bubble and a
reattachment heating peak on ramp 2. Viscous displacement makes the real shocks slightly
steeper than the inviscid design, so the viscous design point has slight shock ingestion and
a weak reflection inside the duct. Cowl boundary layer from a sharp lip. Separation bubbles
that do not converge to a steady state are a recorded failure mode, not something to tune away.
Found on 2026-11-01 (runs/dev): within about 30 mm of a sharp leading edge SU2's wall-node
temperature departs from the imposed 300 K (weak imposition where the first cell is large
relative to the local boundary layer); this region is outside both objectives by construction.

## 3. Objectives (exact definitions)

Both are computed by `postprocess/metrics.py` from the SU2 surface CSV of the throat and wall
markers. SI units throughout; SU2 runs with `REF_DIMENSIONALIZATION= DIMENSIONAL`.

### 3.1 Total pressure recovery (maximise)

On the throat plane (duct outlet marker), with nodes i, trapezoidal weights w_i along the
segment, unit normal n = duct axis direction, mass flux phi_i = rho_i (u_i n_x + v_i n_y),
local total pressure p0_i = p_i (1 + 0.2 M_i^2)^3.5 and the normal-shock total pressure ratio
pi_NS(M) (equal to 1 for M <= 1):

- `recovery_throat` = sum(w phi p0) / sum(w phi) / p0_inf. Mass-flux-weighted mean of p0 at
  the throat, divided by freestream p0. This is the CFD-only quantity.
- `recovery_total` = sum(w phi p0 pi_NS(M)) / sum(w phi) / p0_inf. **This is the objective.**
  Each streamtube is taken through a normal shock at its own Mach number (none if already
  subsonic), which is the standard critical-operation assumption for an inlet feeding a
  subsonic diffuser. It is what makes external compression worth anything: without the
  terminal shock the best inlet in both objectives is a flat plate.
- Diagnostics also recorded: mass-averaged throat Mach, `recovery_total_bulk` (recovery_throat
  times pi_NS at the mass-averaged Mach), capture ratio = sum(w phi) / (rho_inf U_inf y_P),
  and SU2's own `AVG_TOTALPRESS` from `MARKER_ANALYZE` on the same marker (cross-check, must
  agree with recovery_throat x p0_inf within 0.5 percent).

### 3.2 Peak wall heat flux (minimise)

- Surface: the body wall downstream of the compression corner, x >= X1, i.e. ramp 2 including
  the part under the cowl, excluding nodes within 2 mm of the throat plane (outlet boundary
  nodes). Ramp 1 is excluded because a sharp flat plate has a 1/sqrt(x) heating singularity at
  the leading edge whose computed peak is set by the first cell, not by the design. The cowl is
  excluded for the same reason (sharp lip) and reported separately.
- `q_peak_W_m2` = max over that surface of the wall heat flux into the wall (W/m^2), with the
  node location `x_q_peak_m`. Sign convention is checked at load time: for a cold wall the
  integral over the body must be positive; the loader fails if it is not.
- Diagnostics: integrated heat load on the same surface (W per metre depth), `q_peak_cowl`
  (cowl inner surface excluding the first 2 mm from the lip), ramp-1 heat flux profile
  (validation against Eckert, see 4).

## 4. Validation cases and how each is set up in SU2

All at the section 1 freestream unless stated. Pass/fail types: **hard** = must pass before any
production run or ML (a failure means a bug in mesh, BC, units or scheme, and is fixed, not
tuned); **soft** = reported with an explanation; a soft miss does not block.

### V1 Oblique shock, inviscid (Task 1)

Single wedge, theta = 10 deg, X_w = 0.150 m, `SOLVER= EULER`, slip wall. Shock located on two
vertical lines x = 0.04 and x = 0.08 as the y where p crosses the midpoint of p_inf and the
post-shock plateau; beta from the two locations; plateau = median p between wall + 1 mm and
shock - 3 mm at x = 0.08.
Analytic (M = 4, 10 deg): beta = 22.234 deg, p2/p1 = 2.5060, M2 = 3.2861, rho2/rho1 = 1.8853.
Tolerances (hard): |delta beta| <= 0.5 deg; p2/p1 within 2 percent; M2 within 2 percent.

### V2 Laminar wedge (Task 1 timing case, Task 2 heating check)

Same wedge, `SOLVER= NAVIER_STOKES`, isothermal 300 K.
- V2a (report): plateau pressure above the boundary layer at x = 0.08 (between wall + 3 mm and
  shock - 3 mm) must be higher than inviscid by 0 to 6 percent (weak viscous interaction raises
  it; a value below the inviscid one or above 6 percent is investigated).
- V2b (hard): wall heat flux on 0.3 <= x/X_w <= 0.9 against the Eckert reference-temperature
  laminar flat plate with post-shock edge conditions (M_e = 3.286, T_e = 301.1 K, p_e = 2999.8
  Pa; T* = 0.5 (T_e + T_w) + 0.22 (T_aw - T_e), r = sqrt(Pr), St = 0.332 Re*_x^-1/2 Pr^-2/3,
  q = St rho* u_e c_p (T_aw - T_w)). Expected 26.6 kW/m^2 at x = 0.05 and 19.8 kW/m^2 at
  x = 0.09. Mean absolute relative deviation over the window <= 10 percent and no point beyond
  15 percent. Eckert versus similarity solutions is good to about 3 percent at these conditions,
  so 10 percent leaves room for viscous interaction and discretisation.

### V3 Fay-Riddell stagnation heating (Task 2)

Circular cylinder, R = 10 mm, laminar, isothermal 300 K, half domain phi in [0, 100] deg,
symmetry on the stagnation line, farfield (supersonic inflow) on the outer arc
r_out(phi) = R (2.0 + 1.5 sin^2 phi), supersonic outlet at phi = 100 deg.
Reference (two-dimensional Fay-Riddell constant 0.57, modified-Newtonian velocity gradient,
perfect gas, Lewis term dropped):
q_FR = 0.57 Pr^-0.6 (rho_e mu_e)^0.4 (rho_w mu_w)^0.1 sqrt(du_e/dx) (h0 - h_w),
du_e/dx = (1/R) sqrt(2 (p02 - p_inf) / rho_e), with p02 the pitot pressure (21.068 p_inf =
25219 Pa), rho_e = 0.09235 kg/m^3, mu_e = 4.029e-5, rho_w = 0.2928, mu_w = 1.846e-5,
du_e/dx = 7.213e4 1/s, h0 - h_w = c_p (951.3 - 300). Expected q_FR = 2.44e5 W/m^2.
Tolerances: stagnation-point heat flux within 15 percent of q_FR on the fine mesh (hard; the
correlation itself and the Newtonian gradient carry about 10 percent); grid study with
first-cell heights 8, 4, 2 micrometres, medium-to-fine change <= 5 percent (hard). Shock
stand-off versus Billig (delta/R = 0.386 exp(4.67/M^2) = 0.517) within 15 percent (report).
Also report q_FR evaluated with du_e/dx extracted from the CFD edge velocity, which removes
the Newtonian approximation.

### V4 Inlet design point (Task 2)

theta1 = theta2 = 8 deg.
- V4e (hard), `SOLVER= EULER`: area-averaged p0/p0_inf on the throat plane within 2 percent of
  the two-shock value 0.9316; area-averaged throat Mach within 2 percent of 2.962. In the
  inviscid case the lip is exactly on the shocks, so the duct flow is uniform.
- V4v (soft), laminar: p0/p0_inf area-averaged over the middle 50 percent of the duct height
  within 5 percent of 0.9316, with the difference explained (expected: slight ingestion from
  displacement and the reflected shock). The mass-averaged value with boundary layers is the
  objective, not a validation quantity, and is reported next to it.
- Mesh convergence (hard): coarse, medium, fine levels (factor 1.4 per direction and in
  first-cell height) at the design point, plus medium and fine at the most demanding corner
  (theta1 = 12, theta2 = 14: highest throat pressure, wall-cell Reynolds number 42 at medium).
  Medium-to-fine change in recovery_total <= 2 percent relative and in q_peak <= 5 percent at
  both points. If medium fails, fine becomes production and the timing gate is
  re-evaluated; if that is unaffordable, the discretisation uncertainty is reported on every
  plot.

## 5. Tolerance table (replaces every "(proposed)" in PLAN.md)

| Id | Case | Quantity | Tolerance | Type |
|---|---|---|---|---|
| V1 | Euler wedge 10 deg | beta | +-0.5 deg | hard |
| V1 | Euler wedge 10 deg | p2/p1, M2 | 2 percent | hard |
| V2a | laminar wedge | plateau p vs inviscid | +0 to +6 percent | report |
| V2b | laminar wedge | q_w vs Eckert, 0.3 <= x/X_w <= 0.9 | mean 10 percent, max 15 percent | hard |
| V3 | cylinder R = 10 mm | q_stag vs Fay-Riddell (fine mesh) | 15 percent | hard |
| V3 | cylinder grid study | q_stag medium vs fine | 5 percent | hard |
| V3 | cylinder | stand-off vs Billig | 15 percent | report |
| V4e | Euler inlet 8/8 | throat area-avg p0 ratio, Mach | 2 percent | hard |
| V4v | laminar inlet 8/8 | core (mid 50 percent) p0 ratio | 5 percent | soft |
| V4m | inlet grid study | recovery_total; q_peak, medium vs fine | 2 percent; 5 percent | hard |
| X1 | every run | SU2 AVG_TOTALPRESS vs our mass average | 0.5 percent | hard |
| T1 | Task 1 | wall time per medium-mesh production run, 2 cores | <= 5 min go; 5 to 10 min pool 64 and Colab Pro; > 10 min coarse mesh is production | gate |
| C1 | Task 4 | 90 percent interval coverage on held-out | reported; outside 80 to 97 percent is flagged | report |
| C2 | Task 5 | confirmation run inside the 90 percent interval | pass/fail reported | report |

## 6. Numerics (defaults; Task 1 verifies every key against the pinned SU2 version)

- SU2 v8.x release binary (pinned in Task 1, exact version string recorded in every run).
- `FLUID_MODEL= STANDARD_AIR`, Sutherland viscosity, `CONDUCTIVITY_MODEL= CONSTANT_PRANDTL`,
  `PRANDTL_LAM= 0.72`, `REF_DIMENSIONALIZATION= DIMENSIONAL`, `FREESTREAM_OPTION=
  TEMPERATURE_FS`, `MACH_NUMBER= 4.0`, `AOA= 0`.
- Convective scheme `ROE` with `ENTROPY_FIX_COEFF= 0.3`, `MUSCL_FLOW= YES`, limiter
  `VENKATAKRISHNAN_WANG`, `VENKAT_LIMITER_COEFF= 0.05`; viscous terms second-order central;
  gradients `WEIGHTED_LEAST_SQUARES`. Task 0 proposed `AUSMPLUSUP2`; on 2026-11-01 four
  800-iteration Euler-wedge variants (SU2 v8.2.0, medium wedge mesh, this repository's
  config) gave: AUSMPLUSUP2 at fixed CFL 5 diverged (Error Exit at iteration 50);
  AUSMPLUSUP2 with adaptive CFL capped at 20 stalled at log10 rms density -2.5;
  AUSMPLUSUP2 with the plain Venkatakrishnan limiter stalled at -2.4; ROE with entropy fix
  0.1 and the same CFL settings fell from -3.45 to -12.05 in 603 iterations. ROE is therefore
  the default. The cylinder (V3) then showed Roe's carbuncle with entropy fix 0.1 (coarse stalled
  with a non-monotonic heating distribution, medium diverged, fine stalled; see
  runs/dev/2026-11-01_cylinder_v3_attempt1). A six-scheme comparison (attempt 2: HLLC, AUSM+-up2,
  SLAU2, JST, first-order Roe, Roe with entropy fix 0.3) and a split test (attempt 3) showed that
  the entropy fix, not the CFL cap, is the cure: entropy fix 0.3 at CFL max 20 converges on all
  three cylinder meshes and gives stagnation heating within 0.3, 1.1 and 4.5 percent of
  Fay-Riddell (coarse, medium, fine). On the laminar wedge the larger fix moves the Eckert
  deviation from 0.75 to 1.6 percent (gate 10). Final: `ENTROPY_FIX_COEFF= 0.3` for every family.
- `TIME_DISCRE_FLOW= EULER_IMPLICIT`, `LINEAR_SOLVER= FGMRES`, `LINEAR_SOLVER_PREC= ILU`,
  15 Krylov iterations, tolerance 1e-6; `CFL_NUMBER= 1.0` with `CFL_ADAPT= YES`
  (down 0.5, up 1.05, min 1.0, max 20). The Task 0 values (up 1.2, max 100) made the CFL
  controller hunt between 0.5 and 47 with the residual stuck near -3.
- Convergence: `CONV_FIELD= RMS_DENSITY`, `CONV_RESIDUAL_MINVAL= -10` (the initial rms density
  level is about -3.4 in dimensional units, so -10 is more than six orders below it),
  `CONV_STARTITER= 200`, `ITER= 6000` (wedge 4000). The postprocess
  independently classifies each run: converged (residual drop >= 5 orders and both objectives
  drift < 0.2 percent over the last 20 percent of iterations), stationary (objectives drift
  < 0.2 percent but residual stalled), not_converged, diverged (NaN), timeout, error.
  Only converged and stationary runs train the surrogate; the status is recorded on every
  point.
- Boundary markers: `MARKER_ISOTHERMAL` (walls, 300 K) or `MARKER_EULER` for Euler cases,
  `MARKER_SYM` (plane ahead of the leading edge, cylinder stagnation line), `MARKER_FAR`
  (inlet and top; supersonic inflow imposes the freestream), `MARKER_SUPERSONIC_OUTLET` (duct
  and external outlets). `MARKER_ANALYZE= (outlet_duct)` with `MARKER_ANALYZE_AVERAGE=
  MASSFLUX`. Output: `SURFACE_TECPLOT_ASCII` always, volume `TECPLOT_ASCII` for validation cases
  only (SU2's CSV writers hold only the conservative variables; found 2026-11-01).
- Mesh (medium): body and cowl first cell 20 micrometres (wall-cell Reynolds number about 20
  on ramp 2, about 20 to 25 cells inside a 2 mm boundary layer), wall-normal growth <= 1.15,
  61 nodes body-to-lip-line, 33 nodes lip-line-to-top, streamwise first cell 0.1 mm at the
  leading edge, 0.3 mm at the corner and the lip, maximum 1.0 mm. Expected about 25 k cells.
  Coarse and fine scale all sizes by 1.4 and 1/1.4. Cylinder medium: 81 x 81 nodes, first cell
  4 micrometres (wall-cell Reynolds number 22, about 20 cells in the 78 micrometre thermal
  layer); coarse 8 micrometres 57 x 57; fine 2 micrometres 113 x 113.
- Mesh-quality gate (every mesh, before anything is written to the queue): no inverted or
  zero-area cell; minimum interior angle >= 40 deg; first-cell height within 10 percent of the
  requested value on every wall; wall-normal growth ratio <= 1.25 anywhere; aspect ratio
  <= 5000; duct height >= 8 mm; x_P - X1 >= 0.02 m. A failure is an error with the offending
  value, not a warning. Wall-cell Reynolds number gate (physics gate 5) is 50; Task 0 wrote 40,
  which excluded the (12, 14) corner of the box at 42; the grid study covers that corner instead.

## 7. Run budget and sampling design

- Pool-based replay. A Sobol design (scrambled, seed 0) of 96 points in the box, run in
  sequence order so any prefix is usable; 64 is the minimum (balanced prefix). All strategies
  (random, LHS, two active-learning variants) are replayed offline against this pool with 10
  seeds, so the comparison is on identical ground truth and costs no extra CFD.
- Compute (confirmed by Éder 2026-11-01): Colab runtime with 8 vCPU and 51 GB for all runs;
  the worker notebook uses 4 MPI ranks on it. Task 1 measured about 0.1 s per iteration for
  the 17.7k-cell wedge on 2 ranks of that machine, so a medium inlet run (30.6k cells, about
  1300 to 2200 iterations) is 4 to 6 minutes on 2 ranks and less on 4; the pool of 92 fits in
  one night.
- Budget estimate (Task 0): medium mesh, 2 cores, about 5 min per run gives 12 per hour; pool of 96 plus
  about 20 validation and mesh-study runs plus 3 confirmation runs is about 120 runs, two
  Colab nights. If Task 1 gives more than 5 min, see gate T1.
- The surrogate (Gaussian process on 2 inputs, <= 100 points) runs on CPU in seconds; the
  Colab GPU is not needed and we will say so rather than pretend otherwise.

## 8. What changed relative to PLAN.md (summary; PLAN.md carries the same list)

1. Mach 4 at 30 km, sub-scale, instead of an open choice; laminar justified by Re <= 5e5.
2. Two design variables (theta1, theta2) with the cowl lip fixed by the shock-on-lip rule; cowl
   position and wall temperature are not design variables (reasons in 2.1).
3. recovery objective includes the terminal normal shock per streamtube (3.1).
4. Heat flux objective is the peak on ramp 2 including the duct wall (3.2).
5. Mesh generator is a numpy structured multi-block writer in SU2 format, not gmsh: simpler to
   explain, deterministic, and the quality metrics come for free.
6. Tolerances replaced as in section 5 (oblique shock 3 percent -> 2 percent plus 0.5 deg;
   Fay-Riddell 20 -> 15 percent plus a grid-convergence requirement; inlet recovery 5 percent ->
   2 percent inviscid hard, 5 percent viscous-core soft; mesh-convergence and cross-check gates
   added; Eckert flat-plate heating check added).
7. Active-learning comparison done as a pool-based offline replay (7).
8. A `physics/` package (analytic relations and gates) and a `runs/` folder of committed run
   records are added to the layout.

## 9. Task 12 owner rulings (M250 engine, drone conceptual design)

Added 2026-11-24. These are owner (Éder) rulings on Task 12, recorded here because until now they
were only in commit messages, a docstring and the review files. Each points to the commit and
record that carry it out. Nothing below is a new result.

- **R-a (2026-11-23).** Re-size the pusher around the Rolls-Royce M250-B17F (`RR_M250_B17F`, 450 shp,
  212 lb). The TP100 design and its records are kept for comparison. Commit 72bbec7; record
  `runs/task12/stage1/2026-11-23`; report `docs/validation/2026-11-23_task12_conceptual_m250.md`.
- **R-b (2026-11-23).** M250 SFC allowance 1.02 (the table is calibrated to the brochure's guaranteed
  maximum SFC, so 1.02 covers installation losses only); propeller rpm 2,030. TP100 records keep
  1.05 and 2,158. Commit 72bbec7; ledger copy in `runs/task12/stage1/2026-11-23/ledger.yaml`.
- **R-c (2026-11-23).** SFC +-10 % on top of the allowance and power +-10 %, with the power band as a
  cap on the available power: SFC at a given shaft power does not change with it. Commit 72bbec7;
  records `runs/task12/stage3/2026-11-23/m250_info_gap` and `m250_robust_105`.
- **R-d (2026-11-23).** The baseline is the robust design at h_T = 1.05, from a refined grid. Commit
  4d6dac6; record `runs/task12/stage3/2026-11-23/m250_robust_105_refined`; report
  `docs/validation/2026-11-23_task12_m250_robust_refined.md`. Superseded in its cell by the
  baseline-cell choice below; the rule (h_T 1.05) stands.
- **R-e (2026-11-24).** The power cap is clipped at the rated power: a multiplier above 1 cannot take
  the available power above the rating, one below 1 still cuts it. Commits ee68128
  (`TableEngine.power_available`) and 319a20e (the info-gap take-off row, review MB-2). The TP100
  "rescale" records are unchanged.
- **Baseline cell (2026-11-24).** After review MB-1 (`docs/reviews/2026-11-24_task12_m250_baseline_review.md`),
  Éder chose W/S 16, A 7 over W/S 18, A 7 for its cliff margin (cliff h 1.194 against 1.084, for 1 lb
  of take-off weight). Commit 27e1cda; record `runs/task12/stage3/2026-11-24/m250_baseline_ws16_a7`;
  report `docs/validation/2026-11-24_task12_m250_baseline_ws16_a7.md`.
- **MD-1 erratum (2026-11-24).** One candidate of `m250_robust_105` was lost to a working-tree stash.
  The erratum is in `docs/reviews/2026-11-24_task12_m250_baseline_review.md` (section "Draft erratum
  for MD-1"); the report was not changed.
- **R-f (2026-11-24, R6).** The M250-B17F engine's maximum operating altitude and its in-flight
  relight envelope are declared **design assumptions**. No public source gives either one. The
  Stage 1 R6 rows stay "no source". The 23,000 ft ceiling requirement is above every certified B17
  installation found, all at 20,000 ft. Cross-references and the searches that came back empty:
  `docs/validation/2026-11-24_task12_m250_r6_sources.md`. Not re-run: no report was regenerated.

### Owner rulings on the Stage 3 review of the M250 baseline (Éder, 2026-11-24/25)

Answers to the owner questions of `docs/reviews/2026-11-24_task12_stage3_m250_review.md`. The code and
report-generator changes that carry them out are in the commits of 2026-11-25 (engine, perf, aero,
rotation reports; `measurement/ground_effect_validation.py`). No Stage 3 record was re-run for these:
the baseline changes with G-4 and the runs are redone on the new one.

- **G-1 (R7; review S3M-5, question 1).** Field length is the computed take-off and landing distance
  over a 50 ft obstacle, unfactored. No FAR 1.666 or 1.15 factor. Reason: the requirement is the
  distance the aircraft needs, and the repository has judged R7 this way since Stage 1; the factored
  figure (landing 5 % margin, not robust) would be a different requirement. The perf report states
  the basis.
- **G-2 (W0 row; S3M-12, question 2).** Anderson's first estimate with his historical empty fraction of
  0.62 counts as explained, not failed. Reason: 0.62 is a crewed-aircraft historical fraction and does
  not apply to an uncrewed composite UAV. The report gives three values side by side: 0.62 (6,396 lb),
  Stage 1's fraction (3,061 lb) and Anderson's build-up (3,376 lb); the perf report generates them from
  the record.
- **G-3 (CD0 row; S3M-2, question 3).** The row uses Anderson's propeller-aircraft Cfe 0.0043 ((8.40),
  p. 414), with the jet-curve value 0.00312 (Fig. 2.55) reported alongside. Reason: Fig. 2.55's curve is
  drawn through jet fighters and transports; the propeller value is the book's own for this class of
  aircraft. The method resolves CD0 to about +-20 %; the row cannot confirm Stage 1's CD0 to +-10 %.
- **G-4 (propeller; S3M-3, question 4).** Stage 1 moves to the App. L efficiency per flight condition,
  with the static thrust capped at the momentum limit. Reason: App. L gives 0.62 at sea-level climb
  against the flat 0.80 (recorded, perf report), and the review's probe found Stage 1's static thrust cap
  above the ideal momentum value for the disk (a probe, not a recorded run). Implemented by another agent in `conceptual/`; the Stage 1 and Stage 3
  records are redone on the new baseline.
- **G-5 (missing rows; S3M-10, question 5).** Before Gate B only Anderson's static-margin route
  ((8.76)-(8.78), p. 444) is coded (`measurement/anderson.py`, rows in `measurement/stage3_aero.py`).
  Waived: the SU2 polars and C_L,max, the gust load factor second source, and the blade-element
  propeller efficiency. They are listed as open in the Gate B report. Reason: only the static-margin
  route has a library relation that can be coded now; the others need SU2 runs on Colab, a second gust source
  the library does not have, or a blade-element code (S3M-10).
- **G-6 (engine closing row; S3M-6, question 6).** Accepted as "rests on the model" until part-power
  or altitude data exist, carried by the +-10 % SFC band. The engine report states that the brochure
  rows cannot discriminate: a constant SFC also passes.
- **G-7 (ground effect; S3M-9, question 7).** Raymer (12.61) is added as a second reference to the
  ground-effect validation and the rotation report. Result as reported: within Raymer, outside
  Anderson; the books disagree by 29 % at h/b 0.1. Rotation meets its limit with or without ground
  effect, so the validation does not decide the row.

Question 8 of the review (R13: second neutral-point estimate before Gate B) was not ruled in this
batch. The aero report states that R13 is met by layout construction with the same downwash model as
Stage 1 (S3M-8) and that an independent neutral point is needed.

### Owner rulings on the App. L baseline (Éder, 2026-11-26)

- **Edits A and B (APL-1, APL-2).** Approved: the transit-cliff score uses the record's propeller, and the
  TP100 ledger pins `propeller_model: flat` (commit 8501980). Optional edit C (drop the inert `eta_p` from
  the info-gap study under app_l) not made.
- **G-8 (R13; Stage 3 review question 8, S3A).** VSPAERO's wing-and-tail neutral point is re-run on the
  App. L baseline (3,160 lb record, `runs/task12/stage3/2026-11-25/m250_baseline_appl/`) without the
  fuselage, and quoted in Gate B with that limit stated. Not a fuselage-inclusive estimate.
- **G-9 (take-off factor; APL-5).** A recorded sweep of take-off distance over the propeller
  real-to-ideal factor f is run on the App. L baseline and quoted next to R7 in Gate B, with f at static
  and take-off conditions stated as a judgement beyond App. L.

### Owner rulings at Gate B (Éder, 2026-11-26; review docs/reviews/2026-11-26_task12_gateB_performance_review.md)

- **B-1 (7.4 part 1).** The declared evidence classes (independent, partly independent, coding check,
  ruling or waiver, assumption, layout construction) stand in for "independent measurement" for every
  requirement.
- **B-2 (composite band, GB-1).** Record an info-gap run on the frozen design with the composite band
  acting on the Table 15.4 component factors, plus an empty-weight band; decide on a re-size from the result.
- **B-2a (result and re-size, 2026-11-26; record runs/task12/stage3/2026-11-26/composite_band_study/).** The
  agent's mapping is confirmed: `composite_model: saving` (each Table 15.4 saving scaled by (1 - c)/0.05, so
  c = 1.00 is metal) and `empty_weight_factor` 1.0 with band 0.95-1.05. With both bands the frozen design fails
  R5 (guarantee horizon 0.906, worst endurance at h = 1 is 2.915 h against 3.5 h). The design is re-sized
  robustly to h_T 1.05 with both bands acting, and Stage 3, VSPAERO, V-n and the compliance table are re-run
  on the new design before the Gate B pass.
- **B-2b (cell, 2026-11-26; record runs/task12/stage3/2026-11-26/m250_bands_resize/).** W/S 16, A 7 has no
  design under both bands. Before a cell is chosen, the full info-gap study is run on W/S 13 A 8 and W/S 13 A 9
  as well as the tool's lightest design W/S 14 A 8 (cliff horizon 1.062); the cell is chosen from the three
  recorded horizons.
- **B-2c (new baseline, 2026-11-27; record runs/task12/stage3/2026-11-26/m250_bands_cells/ws13_a8/).** W/S 13,
  A 8 is the new baseline (W0 3,517 lb, L_sized 11.00 h, span 46.5 ft; R5 guarantee 1.0501, cliff 1.0924,
  R7 1.2845), chosen over 14/8 for its cliff and R7 margin. The frozen design is superseded. Stage 3,
  VSPAERO wing+tails, the V-n check, the compliance table and the Gate A re-check are re-run on it.
- **B-9 (Gate B on W/S 13 A 8, 2026-11-27; review docs/reviews/2026-11-27_task12_gateB_ws13a8_review.md).**
  (a) Stage 1 package: the baseline record, compliance table and the Gate A re-check are accepted; A9 and A11 are
  inherited from the 2026-11-25 designs, and a Stage 1 package for the new sizes is a preliminary-design entry item.
  (b) The G-9 take-off sweep over f is re-run on the new baseline.
  (c) Ceiling: quote the engine-cycle value 30,407-30,432 ft with the caveat that Stage 1's 31,738 ft reads above the
  30,000 ft engine-table top (clamped); table reads above 30,000 ft are flagged; extending the table to 35,000 ft is a
  preliminary-design entry item. R12 is met by every value.
  (d) B-4 confirmed at the new margins (0.296 g positive, 0.196 g negative): V_C 110 kt and the gust rule stand; the
  preliminary-design envelope-protection item covers level flight at every altitude and a gust criterion above V_C.
  (e) G-2 and B-5 stand at the new values (Anderson W0 +114.9 %; take-off power -11.6 %, CD0 -14.3 %, K.3 -5.7/-5.6 %).
  (f) B-6 covers the VSPAERO L2 full-fuel margin 0.004 above the 5-15 % band.
  (g) The +-5 % empty-weight band stands; the gap to Anderson's build-up (+14.7 %) and to Table 15.2 is a named
  preliminary-design risk.
- **B-10 (gate close-out, 2026-11-27; report docs/validation/2026-11-27_task12_performance.md).** (a) B-8 is
  confirmed at the new baseline's nominal 8 h horizon 0.4135; no new target. (b) The ledger label of
  `prop_real_to_ideal` becomes a judgement (APL-6); no number changes. (c) Before the Gate B ruling, three gaps are
  closed from existing records: a recorded pytest report at the gate commit, a worst-case robustness-curve figure
  (spec 7.3), and the Gate A re-check generated as a record. (d) Gate B passes on the W/S 13, A 8 baseline once (a)-(c)
  are recorded, with the open items carried to preliminary design.
- **B-11 (Gate B passed, 2026-11-27).** The B-10 conditions are recorded: the B-8 confirmation (B-10a), the ledger
  relabel of `prop_real_to_ideal` to `assumed` (fe74282), the robustness figure
  (runs/task12/stage3/2026-11-27/robustness_figure_ws13a8/), the Gate A re-check record
  (runs/task12/stage3/2026-11-27/gateA_recheck_ws13a8/) and the pytest record at the gate commit bc8bf5d (417 passed,
  1 xfailed, exit 0; runs/task12/stage3/2026-11-27/pytest_gate/). Gate B passes on the W/S 13, A 8 baseline
  (docs/validation/2026-11-27_task12_performance.md: 13 pass, 0 fail, 12 not tested), with the open items and
  waivers listed there carried to preliminary design. After the gate commit the figure gained the stored worst
  points at the R7 horizons (plotting only; no record changed).
- **B-3 (R9).** The negative limit is -1.8 with the 0.1 g margin (Gate A round 1 and round 4 rulings);
  spec section 3 is updated.
- **B-4 (R18, V_C).** The per-design V_C rule of 2026-11-23 (10 % above the fastest cruise sub-step,
  rounded up to 5 kt, at least 110 kt EAS; 115 kt for the frozen design) is confirmed and written into
  spec R18. Envelope protection (level top speed above V_D at sea level) is a preliminary-design
  requirement. One recorded V-n check at V_D and at level top speed is run.
- **B-5 (outside rows).** Take-off power (-10.9 %), CD0 (-18.6 %) and Fig. K.3 (about -5.7 %) are explained
  and carried. Spec 7.1a's take-off power row is replaced by the take-off distance row at installed
  power. The +-10 % SFC band covers K.3 as well as the engine model.
- **B-6 (R13 and the G-5 waivers).** R13 is accepted by layout construction with the G-8 VSPAERO run as
  support. SU2 polars and C_L,max, the gust second source, the blade-element propeller and a
  fuselage-inclusive neutral point are named entry items for preliminary design.
- **B-7 (Stage 1 package).** The Stage 1 compliance table is generated for the frozen design and Gate A
  items A1 to A12 are re-checked before the pass.
- **B-8 (8 h nominal).** The nominal's small robustness (horizon 0.198) is acknowledged as what the
  restated R5 of 2026-11-22 allows; no new target.

### Preliminary design started (2026-11-27, after B-11)

- **PD-start (2026-11-27).** Owner instruction after the Gate B pass (Éder, 2026-11-27): "Continue with the design.
  Make common sense assumptions and document your choices. Only prompt for my input if absolutely necessary."
  Preliminary design of the W/S 13, A 8 baseline starts under the assumptions PD-1 to PD-17 of
  `docs/specs/task12_preliminary_design.md` section 2. They are the agent's assumptions, not owner rulings; they
  stand in for rulings until the owner overrides them, and Gate C (section 4 of that spec, item C13) asks him to
  confirm or change them. In short: no rented compute and no 3D CFD, with 2D SU2 polars queued for Colab without
  blocking (PD-1); matplotlib only (PD-2); the configuration stays frozen and only sizes and details change (PD-3);
  no full study of W/S 13, A 7, which is the named fallback (PD-4); wing section NACA 4415 unless its test rejects
  it, measured open data before computed polars (PD-5, PD-6); one preliminary-design baseline record r0 and one
  closing re-record r1 (PD-7); the ruled gust rule stays (PD-8); structures limited to the wing spar (PD-9); one
  representative blade-element propeller (PD-10); envelope protection as a requirement, not a control law (PD-11);
  payload bay at 30 lb/ft^3 (PD-12); lightest weight for loads is zero-fuel with the payload on (PD-13); numpy,
  scipy and matplotlib only (PD-14); spec 7.1a tolerances carry over (PD-15); R1 to R19 and the standing rulings
  unchanged (PD-16); same branch and model allocation (PD-17). Work packages P0 to P10 and Gate C are in that
  spec. Owner items O-1 to O-3 there each have a default; none blocks the work. Nothing was run for this entry.
- **PD-18 (2026-11-27, package P6: the blade of the representative propeller).** An agent's assumption under PD-10, not an
  owner ruling. The representative propeller is three blades at the record's diameter and 2,030 rpm, constant speed, with:
  the planform and thickness distribution of the Navy propeller 5868-9 of NACA Report 640 (the propeller the strip theory
  was checked on), scaled to an activity factor of 100 per blade (band 90 to 140; Raymer p. 327); every station at a section
  lift coefficient of 0.5 at the loiter point (band 0.4 to 0.6); the flat-bottomed propeller sections of NACA Report 259 as
  section data. The entries and their bands are in `data/task12/pd_p6_blade_ledger.yaml`; the Gate B ledger and r0 are not
  edited. No product is selected. The numbers computed with this blade are in
  `docs/validation/2026-11-27_task12_pd_p6.md`; that report says whether they may be used in r1 (they may not while its
  validation row 5 fails). Override: a maker's propeller map replaces the whole check (O-3).
- **PD-19 (2026-11-27, package P3: nose packaging, and what the loft adds to the layout).** An agent's assumption under the
  owner's instruction of PD-start, not an owner ruling. P1 found (its finding 4, "nose packaging") that the nose-gear leg,
  retracted aft, passes through the payload bay and the avionics station, and that Stage 1 has no stow check for the nose gear.
  Choice, the simplest that passes the box gate of P3 (spec gate 4): the nose wheel stays at r0's station and retracts aft into
  a bay on the centreline (two boxes round the leg, one wheel well); the payload bay of PD-12 becomes two boxes above the
  stowed leg and ahead of the wheel well, in fuselage sections made squarer (conic shape parameter 0.70, Raymer (7.2) and
  p. 133); the avionics box sits above the wheel well behind the payload bay; the sensor turret stays where r0 draws it.
  Rejected: forward retraction (the wheel is 1.14 ft from the nose); a shorter nose leg (the leg length follows from the
  propeller's ground clearance, and a shorter nose leg alone puts the aircraft nose-down on the ground); a longer or fuller
  nose (changes the outer lines for a packaging problem that boxes solve). Cost: the payload and the avionics move aft; the
  masses, stations and moment change are in `docs/validation/2026-11-27_task12_pd_p3.md` section 6, for P4. r0 is not edited:
  the moves are findings for r1 (PD-7), and P4 decides whether the wing must move to keep R13. The same entry records the
  loft's other choices, all in `data/task12/pd_p3_arrangement.yaml` with bands where they are judgements: box clearance to the
  skin 1.0 in (the spec names a ledger clearance that the ledger does not have); front spar at 15 % of the chord; the
  fuselage ends in a circle of 20 % of the propeller diameter; the engine bay is drawn round the TCDS envelope at r0's
  engine station; the layout convention of the conceptual render (wing and tail heights, unswept leading edges) is kept.
  Override: a real payload's dimensions (PD-12) or a different gear arrangement replaces the boxes.
- **PD-20 (2026-11-27, package P4: the tail clear of the propeller disc, solved with the wing position).** An agent's
  assumption under PD-3 (tail area and arm and the wing's fore-and-aft position may change) and the owner's instruction of
  PD-start, not an owner ruling. P3 (its row 9) found the horizontal tail 1.78 ft and the fin 0.87 ft behind the propeller
  plane inside the disc: r0 places each tail by its mean chord at a tail arm of 0.475 of the fuselage length (Raymer
  p. 112-113), and on a pusher whose propeller is at the end of the fuselage the root chords then run past it. P3 also moved
  the payload and avionics aft (PD-19), which takes the empty-fuel static margin below R13. Both are answered together,
  because the tail arm and the centre of gravity depend on each other. Choice: (1) both tails get a straight trailing
  edge, with all the taper on the leading edge; areas, aspect ratios and tapers stay as the ledger has them; (2) the tails
  move forward, as one, by the least distance that puts the rearmost point of either tail inside the disc's radius 1.0 ft
  ahead of the propeller plane (clearance band 0.5 to 2.0 ft, a judgement: the library gives no number); (3) their areas
  grow as the arm shortens, so that both tail volume coefficients of r0 are kept (Raymer (6.28), (6.29), p. 111); (4) the
  wing is placed by Stage 1's own rule, the mean of the full-fuel and empty-fuel static margins at 0.10 MAC, with the
  fuselage-inclusive neutral point of P4 (Multhopp, NACA TM 1036) in place of Raymer's (16.22); (5) the main wheels follow
  by Stage 1's tipback rule and the nose wheel stays. The tail and fuselage weights follow Raymer (15.47) to (15.49),
  p. 404, as ratios on r0's weights. History, kept because it is a finding: the entry was first written without (1), with
  r0's tail planforms. A trial of the methods, before any recorded run, showed that form does not close: with an unswept
  leading edge the root chord runs so far behind the mean chord that the tail must come far forward, the kept volume
  coefficient then enlarges it, and no wing position reaches the middle of R13 while the tail can no longer rotate the
  aircraft. That form is still solved in the record and reported as failed. Rejected: a longer fuselage or a shaft
  extension to carry the propeller aft of the tail (lowers the propeller at rotation, adds a shaft whose weight the
  library does not give, and changes the outer lines more than the tail does); tail booms or a propeller ahead of the
  tail on a pylon (a change of configuration, outside PD-3); a cut-out in the tails inside the disc (the loft and the
  weight and lift-slope methods assume plain tapered surfaces). The numbers (arm, areas, wing station, main-wheel station,
  weights, the margins that result, the form that does not close and the solution at the clearance band ends) are in
  `docs/validation/2026-11-27_task12_pd_p4.md`, generated from `runs/task12/pd/2026-11-27/p4/p4.json`; none is typed
  here. r0 is not edited: these are findings for r1 (PD-7). For r1, Stage 1 needs the tail arm and the tails' leading-edge
  sweep as inputs in place of its fixed fraction of the fuselage length. Known cost, reported there: the tailplane becomes
  larger and sits close behind the wing, and the solution does not hold at the high end of the clearance band. Not
  answered here and listed for P9: the sponson that does not hold the retracted main gear (P3 finding 7), and where the
  tail roots sit on the engine bay (inlet, exhaust and structure are not drawn). Override: any other way of clearing the
  disc replaces (1) to (3); the wing rule (4) then runs again.
- **PD-21 (2026-11-28, package P4b: tail and aft-body layout for r1; supersedes PD-20's items (2) and (3)).** An agent's
  assumption under PD-3 (tail area and arm, fuselage lines and the wing's position may change) and the owner's instruction
  of PD-start, not an owner ruling. PD-20's text above is kept as written; its rejection of a longer fuselage was made
  without numbers, and the lead reviewer asked for the trade. P4b ran it with P4's own code and rules (Stage 1 tail rule,
  mean static margin 0.10, tipback 15 deg, R13 full and empty, nose-wheel load 5 to 20 %, tail lift at rotation within 1.0,
  1.0 ft disc clearance, propeller ground clearance at least 9 in). The selection rule was written in
  `data/task12/pd_p4b_choices.yaml` before any run: (1) every payload-on row passes; (2) if any layout flies payload-off
  without ballast, only those stay; (3) most hours on station on r0's fuel with the layout's wetted areas and its
  empty-weight change in the take-off weight; (4) ties within 0.01 h go to the least empty-weight change; (5) if nothing
  passes, the owner decides. Layouts: A, PD-20 as recorded; B, r0's tail planforms and arm with the aft fuselage lengthened;
  Bs, the same with straight trailing edges; an arm scan of eleven tail arms between PD-20's and r0's with straight
  trailing edges, of which C is the row of least empty-weight change. **Choice: Bs. For r1 the tails keep r0's arm and
  areas, get straight trailing edges (PD-20's item (1), kept), and the aft fuselage is lengthened behind the engine bay by
  the least length that leaves 1.0 ft between the tails and the propeller plane; the engine stays at r0's station and a
  shaft carries the propeller; the wing is placed by PD-20's rule (4) and the main wheels by its rule (5).** Numbers,
  copied from the record `runs/task12/pd/2026-11-28/p4b/p4b.json` (commit 03b75ee, clean tree): extension 1.976 ft, to a
  fuselage of 30.559 ft; tail arm 13.577 ft, tailplane 135.48 ft^2, fin 37.08 ft^2; wing leading edge +0.918 ft from r0's;
  main wheels at 14.895 ft; empty weight +27.15 lb against +26.93 lb for PD-20; hours on station -0.158 h against
  -0.423 h (rule's case; -0.042 h against -0.309 h at r0's weight and fuel); tail lift at rotation 0.928 of the limit
  against 0.986; propeller ground clearance at rotation 12.10 in against 15.88 in; tailplane 0.501 of the wing area with
  its root 3.85 ft behind the wing's trailing edge, against 0.611 and 1.06 ft. Reported, not tuned: B fails the propeller
  ground clearance (8.55 in with an extension of 3.928 ft). By empty weight alone the least change is C (arm 12.354 ft,
  +25.17 lb); the rule ranks by hours, and the scan's empty weight is flat within about 2 lb. What rests on an assumption:
  the shaft weight, 5 lb/ft with a band of 2 to 10 lb/ft, for which no open or library number was found (Raymer p. 221
  gives no weight); the trade was repeated at both band ends and the choice does not change. **Payload off: no layout
  passes without ballast** (all 132 payload-off loadings are aft of the aft limit on every layout, and the centre of
  gravity ends 0.263 ft behind the main wheels on the chosen one). Moving the main wheels does not cure it (the aft limit
  of R13 is what breaks, and wheels placed for payload-off tipback would need 2.434 of the tail-lift limit at rotation).
  The smallest ballast is 474 lb at the payload station (465 lb for PD-20); it is an operating limit for P8 under PD-13.
  The report is `docs/validation/2026-11-28_task12_pd_p4b.md`. r0 is not edited: these are findings for r1 (PD-7). Not
  answered here and listed for P9: the shaft, its bearings and critical speed; the tail cone's structure and the tail
  roots on it; the form factor of the longer body; Stage 1 needs the extension, the tail arm and the tails' sweep as
  inputs. Override: a maker's or measured shaft weight outside the band, a different clearance, or an arm longer than
  r0's (not studied; hours were still rising at the scan's end) re-opens the trade with the same code.
- **PD-22 (2026-11-28, owner ruling: packages P5, P7 and P8 run on Opus 5.5 while the Fable model's usage limit is spent).**
  An owner ruling (Éder, 2026-11-28), not an agent's assumption. The Fable 5.1 model's usage limit is spent until
  2026-11-30 17:00 UTC. The owner ruled that packages P5 (loads), P7 (wing spar) and P8 (envelope protection) run now on
  Opus 5.5 in place of the allocation of `docs/specs/task12_preliminary_design.md` section 3 and `CLAUDE.md` (Fable 5.1 for
  physics, tolerances, acceptance tests, verdicts and review of any diff that can change a number). The same rules apply
  unchanged: the spec's acceptance rows and tolerances, tests written first, every number from a recorded run, failed
  checks reported and not tuned. Every report from these packages is marked "not yet Fable-reviewed" near its top, and
  Fable reviews their diffs after the limit resets and before P9's closing re-record r1. Nothing was run for this entry.
  Override: a finding of that review re-opens the package concerned with the same code and records.
- **PD-23 (2026-11-28, package P7: how the wing spar is idealised and sized).** An agent's assumption under PD-9 and the
  owner's instruction of PD-start, not an owner ruling; run on Opus 5.5 under PD-22, not yet Fable-reviewed. Choice, all
  in `data/task12/pd_p7_choices.yaml`, written before any code or run: (1) one bending spar at the P3 arrangement's front
  spar station (0.15 of the chord, band 0.12 to 0.25), its depth the loft's NACA 4415 depth there less two skins of
  0.06 in (band 0.04 to 0.10 in); caps of 0 deg high-strength graphite/epoxy, each 0.10 of the local chord wide (band
  0.06 to 0.15), carry all the bending; a +-45 deg web carries all the shear and does not buckle at ultimate load
  (Raymer (14.37) with K 5.5, simply supported long panel, Fig. 14.42); the rear spar, ribs, skins and joints are not
  sized and no minimum gauge is applied; (2) typical values of Raymer Table 14.4 times one knock-down factor of 0.50
  on the strengths (band 0.35 to 0.65), a judgement for which no open source was opened; (3) every station is sized to
  the envelope of the ruled load cases at ultimate load, so the governing case has a margin of zero by construction and
  P7's row 3 asks whether a sizing exists and what margin the other cases keep; the P5 row 4 cases are applied to that
  spar as a sensitivity; (4) every case is balanced in pitch with P4's tail trim equation, gusts included; (5) inertia
  relief from the wing weight by chord, the fuel in P4's tanks, and the sponsons and main gear at the main wheels;
  nothing else. Rejected: a two-spar box sharing the bending (the share needs a stiffness model PD-9 leaves out); sizing
  to Stage 1's design point alone (the spec asks for every ruled case). r0 is not edited. The numbers are in
  `docs/validation/2026-11-28_task12_pd_p7.md`, generated from `runs/task12/pd/2026-11-28/p7/p7.json`; none is typed
  here. Override: a laminate design with its own allowables, a two-spar box, or a different knock-down replaces (1) to
  (3) with the same code.
- **PD-24 (2026-11-28, package P8: three choices in the envelope-protection requirement).** An agent's assumption under
  PD-11 and the owner's instruction of PD-start, not an owner ruling; run on Opus 5.5 under PD-22, not yet Fable-reviewed.
  Choice, all in `data/task12/pd_p8_choices.yaml`, written before any run: (1) EP-3's allowed speed excursion above V_C is
  found with the gust held at its V_C value, 30 ft/s (ledger `gust_ude_fps`), at the excursion speed, inside P5 row 3's
  limits, at every flown weight up to the altitude limit of (3). Reason: under the ruled rule (PD-8) the gust speed falls
  from V_C to V_D about as fast as the speed rises, so the spec's reading (the rule's gust at the speed) may bound nothing
  below V_D; a gust met while overspeeding in level flight is a level-flight gust, not a dive gust (P5 row 4's held case).
  The spec's reading is computed and reported beside it. (2) EP-5's load-factor command limits are R9's +3.8 and -1.8
  less the ledger's gust margin of 0.1 g (`margin_gust_g`, B-3) on each side. (3) EP-8: the protection holds the aircraft
  at or below R12's 23,000 ft (ledger `ceiling_ft`), the highest altitude any requirement needs and so the highest at
  which R-f's declared engine assumptions are used; r0's service ceiling is above it. Rejected: an excursion bounded by
  the spec's reading alone (it allows V_D in level flight, which R18 and ruling B-4 exclude); command limits at the
  structural limits themselves (no room for a gust on a commanded manoeuvre); no altitude limit (the engine's altitude is
  an assumption with no source, R-f). r0 is not edited. The numbers are in `docs/specs/task12_envelope_protection.md` and
  `docs/validation/2026-11-28_task12_pd_p8.md`, generated from `runs/task12/pd/2026-11-28/p8/p8.json`; none is typed here.
  Override: an owner's overspeed allowance, command margin or altitude limit replaces (1), (2) or (3) with the same code.
- **PD-25 (2026-11-28, owner ruling: package P9 runs on Opus 5.5 now, ahead of the Fable review of P5, P7 and P8).** An
  owner ruling (Éder, 2026-11-28), not an agent's assumption. PD-22 placed Fable's review of P5, P7 and P8 before P9's
  closing re-record r1. The owner ruled that P9 (closing re-record r1 and robustness) runs now on Opus 5.5, ahead of that
  review; Fable 5.1 reviews P5, P7, P8 and P9 together once its usage limit resets (2026-11-30 17:00 UTC), before P10 and
  Gate C. The rules of PD-22 apply unchanged: the spec's acceptance rows and tolerances, tests written first, every number
  from a recorded run, failed checks reported and not tuned. Every P9 report is marked "Not yet Fable-reviewed (rulings
  PD-22 and PD-25)" near its top. Nothing was run for this entry. Override: a finding of that review re-opens P9, and the
  package it concerns, with the same code and records; r1 is then recorded again.
- **PD-26 (2026-11-28, package P9: how the findings of P0 to P8 enter the closing re-record r1).** An agent's assumption
  under PD-7 and the owner's instruction of PD-start, not an owner ruling; run on Opus 5.5 under PD-25, not yet
  Fable-reviewed. The findings and what is applied are listed with their records in `data/task12/pd_p9_findings.yaml`,
  written before any P9 code or run. Choice: (1) every applied finding is a value in a ledger copy for r1,
  `data/task12/ledger_r1.yaml`, written by code from the Gate B ledger, which is not edited. Two values change inside
  their unchanged bands (`airfoil_cl_max` to P2's 1.41777, `airfoil_cm0` to P2's -0.0911291); every other applied finding
  is a new entry without a band, so the info-gap study varies exactly the quantities it varied on r0 (no band is added
  or changed without the owner: not P1's five proposals, not a CD0 band, not PD-21's shaft band): the integrated climb
  as the mission's climb model; the loft's wetted area over Stage 1's per drag component; the loft's tank volume over
  Stage 1's; the P3 stations of payload and avionics; Multhopp's fuselage moment slope over (16.22)'s; straight tail
  trailing edges; the aft-fuselage extension, the skin it adds and the shaft weight per foot of PD-21; the sponson scale
  of PD-27. (2) What is measured on the loft enters Stage 1 as a ratio or a length that Stage 1's sizing carries, and is
  measured on the r1 layout at a reference size: first r0's sizes with the PD-21 layout, then r1's own; r1 is re-sized
  with the new values until every value is within 0.5 % (ratios) or 0.02 ft (lengths) of the one r1 was sized with, at
  most three passes, each recorded. (3) The drag build-up takes the loft's wetted areas; the weights keep Stage 1's own
  routes, as P4b used them: fuselage (15.49) on Stage 1's area plus the loft's added skin, with the tail arm and the
  longer fineness; flight controls (15.54) on the longer fuselage; a shaft of the extension's length at PD-21's 5 lb/ft
  in the fuselage weight at the middle of the added length; the sponsons at the ledger's weight per ft^2 of Stage 1's
  (7.12) area of the resized sponson; the tailplane (15.47) with its quarter-chord sweep and the fin unswept (as P4).
  (4) The propeller sits at the end of the longer fuselage wherever Stage 1 places it (gear-length rule for propeller
  clearance and the propeller-clearance row); the skin-friction length and fineness of the drag build-up stay Stage 1's
  (PD-21). (5) The tails keep Stage 1's rule (arm 0.475 of the Table 6.3 length, Table 6.4 volume coefficients,
  enlarged for rotation by Stage 1's loop) with straight trailing edges; the tailplane lift slope carries the sweep of
  its maximum-thickness line, as P4. (6) Stage 1's layout places the wing by its own rule (mean static margin 0.10)
  with its fuselage term times the Multhopp ratio; P4's own route (Multhopp on the loft, the P3 tanks, gear up and down,
  P4b's placement and ballast) is run on r1 and gives the R13 verdict and the operating limit; both wing positions are
  reported. (7) The re-size is measurement/robust_sizing.py's procedure on the one cell W/S 13, A 8 at 450 shp with the
  per-design V_C rule, seed 20261122 and 200 samples: L_sized bisected against the final corner sets of the Gate B re-size
  (`runs/task12/stage3/2026-11-26/m250_bands_resize/curve.json`, 450 shp, h_T 1.05), re-scaled to h_T 1.05 in r1's
  ledger, then refined by the mode searches at h_T (a violating worst point is added, at most three iterations), then
  the mode scans, the doubled-steps bias and the full info-gap study. (8) "r0 built with the findings" is r0's record
  (wing area, fuel, tail scale) rebuilt with r1's ledger values (measurement.info_gap.Built: W0 from the empty-weight
  fixed point, hours on station on r0's fuel), so that the r1-minus-r0 table separates the findings from the re-size.
  (9) CD0 +-10 %: P1's route, `leakage_fraction` at 1.10 x 1.05 - 1 and 0.90 x 1.05 - 1, held on r1 as built through the
  full info-gap study; a labelled sensitivity, not a band. (10) The faired peak of P2 (section 1.43 by eye, wing about
  1.29): a sensitivity on r1 as built. Rejected: editing the Gate B ledger; fixed weight and drag increments from P4b
  (they would not follow the re-size); building the loft inside Stage 1's weight iteration (slow, and not explainable
  line by line); placing r1's wing at P4b's +0.918 ft by hand (Stage 1 re-places it at its new sizes). The numbers are in
  `docs/validation/2026-11-28_task12_pd_p9.md`, generated from `runs/task12/pd/2026-11-28/p9/`; none is typed here.
  Override: the owner's acceptance of a band (P1's proposals, CD0, the shaft) adds it to r1's ledger and r1 is re-sized
  with the same code.
- **PD-27 (2026-11-28, package P9: the sponson that holds the retracted main gear).** An agent's assumption under PD-3
  (sizes and details may change) and the owner's instruction of PD-start, not an owner ruling; run on Opus 5.5 under
  PD-25, not yet Fable-reviewed. P3 (its finding 7) found that the main gear, folded forward from a pivot on the sponson's
  centre line, does not fit r0's sponson; PD-20 and PD-21 left it to P9. Choice: the sponson keeps its ellipsoid form and
  every proportion of the P3 arrangement (`data/task12/pd_p3_arrangement.yaml`: semi-axes 0.5, 0.45 and 0.5 of length,
  depth and depth; centre 0.3 of the length ahead of the main wheel and 0.45 of the depth below the wing plane) and is
  scaled as a whole: length and depth by one factor k, the least k (bisection to 0.001) at which each of P3's three
  main-gear boxes on each side (leg, leg, wheel, built by geometry3d/aircraft.py from the pivot at the sponson's centre
  and the wheel on the ground at r1's gear length) is inside the sponson with P3's box clearance of 1.0 in. Stage 1 takes
  k as `sponson_size_factor` on its sponson length and depth (the per-tyre entries and their bands stay as they are); the
  drag takes the loft's wetted area of the scaled sponson and the weight Stage 1's own route (the ledger's lb per ft^2
  on Stage 1's (7.12) area). Rejected: stretching the length alone (a different form, and the depth also falls short at
  the ellipsoid's ends); a box-shaped fairing (not P3's form); folding the gear aft or sideways, or moving the pivot (a
  different gear, not P3's convention); moving the wheel (the tipback rule places it). The value of k and what it costs
  are in `docs/validation/2026-11-28_task12_pd_p9.md`, generated from the P9 record; none is typed here. Override: a
  gear design with its own stowage replaces the scale with the same code.
- **PD-28 (2026-11-28, owner ruling: rework the main-gear stowage before anything else).** An owner ruling (Éder,
  2026-11-28), not an agent's assumption. P9 failed its acceptance 1 (no re-size of W/S 13, A 8 reaches a guarantee
  horizon of 1; `docs/validation/2026-11-28_task12_pd_p9.md`): the climb to 20,000 ft at the sizing's cliff corner C2
  fails, and the main cause recorded there is the uniformly scaled sponson of PD-27. Of the choices put to the owner
  (rework the gear stowage first, or return to Stage 1 with the full study of W/S 13, A 7 under PD-4), the owner chose
  "Rework gear stowage first": PD-27 is treated as the problem; a work package P9b studies other stowages of the main
  gear on W/S 13, A 8 (retraction into the fuselage, a fixed gear with fairings, a re-shaped sponson, and any other
  sensible option), each with a fit check against P3's gear boxes and its weight and drag through the routes P9 used,
  no band added; the choice is recorded as PD-29, which supersedes PD-27; then P9 is run again with it. No other cell
  is sized: if no stowage gives the lightest design a climbing horizon of at least 1.05 at corner C2, or if P9's
  acceptance 1 or 2 fails again, the work stops and is reported. P9b and the P9 re-run are made on Opus 5.5 now, as
  PD-22 and PD-25; Fable 5.1 reviews them later with P5, P7, P8 and P9, and every new report is marked "not yet
  Fable-reviewed". Nothing was run for this entry. Override: a finding of that review re-opens P9b with the same code.
- **PD-29 (2026-11-29, package P9b: where the main gear stows; supersedes PD-27).** An agent's assumption under PD-28
  and PD-3 (sizes and details may change; the configuration keeps a retractable tricycle gear in sponsons), not an
  owner ruling; run on Opus 5.5 under PD-28, not yet Fable-reviewed. PD-27's text above is kept as written. Study
  (`prelim/p9b_gear.py`, record `runs/task12/pd/2026-11-29/p9b/study/study.json`): eleven candidates, each a rule that
  measures its ledger entries on a record, checked against P3's gear boxes and costed through P9's routes (PD-26 item 3,
  no band added), on r0 as built with every P9 finding and on a lightest design (Stage 1 at 8 h) measured again on
  itself until converged: PD-27 as recorded; (a) the main gear in the fuselage; (b) a fixed main gear with closed wheel
  fairings (Raymer Table 12.5, p. 287, faired wheel; x 1.2 and no open-well term, p. 286-288); (c) the sponson re-shaped
  (length, width and depth apart, centre placed: PD-27's rule at 0.4, the least wetted area, the least frontal area,
  and the shape that climbs highest at corner C2 among the grid's Pareto front of wetted area and drag); (d) shorter
  legs (P4's 9 in propeller clearance), alone and with a re-shaped sponson, the wing, and an aft fold. The criterion
  was fixed in the code before the run (fit, R8, P4's ground rows on the last lightest design, then the largest
  climbing h at C2, ties to the lighter). Choice: **candidate c3**: the sponson is P3's ellipsoid with its width 0.85
  and its depth 1.15 of Stage 1's sponson depth, its centre 0.45 of its length ahead of the main wheel, the gear folding
  forward as P3's; its length is the least (to 0.001 of Stage 1's) that holds P3's three boxes per side with 1.0 in,
  measured on each record (entries `sponson_width_factor`, `sponson_depth_factor`,
  `sponson_centre_ahead_of_main_wheel_over_length`, `main_gear_fold` as chosen; `sponson_length_factor` measured). With
  it, for every candidate alike, the half track follows Raymer's 63 deg overturn rule (p. 232) at the positions and
  loadings of P4's route (`main_gear_half_track_factor`, measured), because P9's lightest design with PD-27's sponson
  failed P4's overturn row by Stage 1's track. Reasons: of the eligible candidates its lightest design climbs to
  20,000 ft at C2 up to the largest h, above the brief's 1.05; the long, slender sponson trades a larger wetted area
  (weight) for a much smaller form factor ((12.31) at its fineness). Rejected, by the criterion: (a) and the wing do not
  hold the gear (the fuselage at the wheel station is taken by the wing carry-through, the bays and the stowed nose
  gear; the wing between the spars at the half track is shallower than the tyre); (b) is not retractable (R8, and PD-3), although it climbs best of
  all; the least-frontal shape holds the gear on no length of its lightest design; shorter legs with a re-shaped
  sponson climbs higher than c3 but did not converge in three passes (the wing's loft factor) and its overturn row
  fails on its last design; the others climb less. A fixed gear or a fuselage bay would be a change of configuration
  (PD-3) that only the owner can make. The numbers are in `docs/validation/2026-11-29_task12_pd_p9b.md`, generated from
  the record; none is typed here. Override: the owner's choice of another candidate of the table (or of R8) replaces
  the rule with the same code; a gear design with its own stowage replaces it as PD-27 said.
- **PD-30 (2026-11-30, owner ruling: P10 runs now, and review finding F-1 goes to Gate C as a decision).** An owner
  ruling (Éder, 2026-11-30), not an agent's assumption: "Run P10 now with F-1 as a Gate C item." Background: the Fable
  review of P5, P7, P8, P9 and P9b asked for by PD-22, PD-25 and PD-28 is done
  (`docs/reviews/2026-11-30_task12_pd_p5_p9b_review.md`): r1 passes P9's four acceptance rows, no number changed, and
  its finding F-1 needs "an owner ruling or a closing pass". The ruling: no fourth sizing pass is made now. P10 (the
  preliminary-design report and the Gate C brief) is written on r1 as recorded
  (`runs/task12/pd/2026-11-29/p9b/pass3/r1/`), and F-1 is put to the owner at Gate C as a decision between two
  options: (a) accept the two rows that r1 misses by PD-26's convergence tolerance, which are P3's gate 4 at the
  main-wheel boxes (clearance 0.99609 in against 1.0 in) and P4's overturn row (63.00061 deg against 63 deg), both
  read from `runs/task12/pd/2026-11-29/p9b/reruns/reruns.json`; or (b) order a fourth pass with the sponson length and
  the track factor measured on r1, which the review estimates lengthens the sponson by about 0.1 in (its arithmetic,
  not a run) and which needs a full re-record of r1 and of every check made on it. Until the owner decides, both rows
  stay reported as failed, with their numbers; nothing is tuned and r1 is not edited. **Dated note on PD-29, asked for
  by the review (F-1); PD-29's text above is kept as written.** PD-29 says candidate c3 was chosen "by the criterion".
  To be exact: on its last lightest design c3 fails two of the criterion's own gates, the fit (clearance 0.99609 in
  against 1.0 in) and the overturn row (63.00017 deg against 63 deg), and is eligible only through the criterion's
  clause that a row placed at its limit by one of the candidate's measured rules passes "at its limit" when the design
  converged under PD-26 item 2's tolerances (`runs/task12/pd/2026-11-29/p9b/study/study.json`, `criterion` and
  `results.c3_best_climbing.lightest_8h`). The clause was in the code before the recorded run (review section 4).
  Without it the choice would have been c1, the least-wetted shape, the best candidate that passes the plain gates
  (climbing h 1.2107 against c3's 1.3601, same record). r1 carries the same two misses. Nothing was run for this
  entry. Override: the owner's decision at Gate C; option (b) re-opens P9 with the same code and one more pass.

### Owner rulings at Gate C (Éder, 2026-11-30; brief docs/reviews/2026-11-30_task12_gateC.md, independent review docs/reviews/2026-11-30_task12_gateC_independent_review.md)

These six entries record the owner's rulings on GC-1 to GC-10 and on review findings F-2 and F-8. They are owner
rulings, not an agent's assumptions, except where an entry says "agent's choice under the ruling". They were written
before the re-size was run; r2's numbers are in `docs/validation/2026-11-30_task12_pd_p9_r2.md`, generated from the
records under `runs/task12/pd/2026-11-30/r2/`, and none is typed here. The rulings' values that enter r2's ledger are
data in `data/task12/pd_r2_rulings.yaml`.

- **PD-31 (2026-11-30, owner ruling on GC-1: the two rows r1 misses by the convergence tolerance, and the sizing rule
  for the re-size).** (1) On the current r1, the main-wheel fit is closed by action A-1's recorded run
  (`runs/task12/pd/2026-11-30/gatec/a1_clearance/clearance.json`: both main-wheel boxes inside at exactly 1.0 in;
  refined clearance 1.0055 in). Gate 4's recorded verdict in the re-run record is not rewritten; this ruling is what
  closes the row. (2) On the current r1, the overturn angle of 63.0006 deg against 63 deg
  (`runs/task12/pd/2026-11-29/p9b/reruns/reruns.json` `p4.envelope.payload_on.overturn_max_deg`) is accepted under
  PD-26's convergence tolerance. (3) In the re-size, the sponson length and the track are sized with the measured
  value plus the tolerance, so that the converged design passes both gates outright and not "at its limit". Agent's
  choice under the ruling, how (3) is applied: the two measured ratios `sponson_length_factor` and
  `main_gear_half_track_factor` enter r2's ledger multiplied by 1 + 0.005, PD-26 item 2's tolerance for a ratio;
  convergence is judged, as before, between the value measured on the sized design and the measured value that design
  was sized from, so a converged design was sized with at least what it measures on itself. Each pass records both
  values and that comparison. P3's gate 4 and P4's overturn row are then judged on r2 with no tolerance and no "at its
  limit" clause; gate 4's inside test at exactly the required clearance (A-1's run) is repeated on r2. Not changed:
  PD-26's tolerances and its limit of three passes; PD-29's choice of candidate c3. Override: none needed for r1; a
  row that still fails on r2 is reported as failed.
- **PD-32 (2026-11-30, owner ruling on GC-2: a band of +-10 % on CD0).** The robustness study gets a CD0 band of
  +-10 %, and r2 is sized so that the R5 guarantee and R7 horizons are at least 1 with it acting. The owner left the
  carrier to the agent: `leakage_fraction`, as P1 names it, or a clearer multiplier. Agent's choice under the ruling:
  a new ledger entry `cd0_factor`, value 1.0, band 0.9 to 1.1, that multiplies the parasite-drag build-up of (12.24)
  in `conceptual/uav._polar`. Reasons: (a) it acts at the same place as P1's route and equals it to rounding (P1's
  +10 % is `leakage_fraction` 1.10 x 1.05 - 1; a test compares the two on r1); (b) `leakage_fraction` keeps its
  meaning, Raymer's 5 % for leaks and protuberances, where a band on it would run from -5.5 % to +15.5 % and call a
  negative number a leak; (c) the entry reads as what it is in every worst-point table. A ledger without the entry
  has the factor 1, so every earlier record rebuilds unchanged. As P1's route, the factor does not multiply the
  landing gear's and the flaps' drag at take-off and landing, which have their own ledger entries. The R5 sizing
  target stays h_T 1.05 (ruling B-2b): no reason was found to change it. The band is now inside the horizon, so the
  margin of 0.05 above 1 is again a margin over every banded quantity and no longer has to cover CD0; a higher target
  would add weight for an uncertainty the bands already carry, and a lower one would undo B-2b. Override: another
  band width, or `leakage_fraction` as the carrier, is a ledger change and a re-size with the same code.
- **PD-33 (2026-11-30, owner rulings on GC-3, GC-6 and review finding F-8: seven bands).** (1) GC-3: all five of P1's
  proposed bands are accepted: `tail_interference_q` 1.04 to 1.05, `cl_ground` 0 to 0.1, `tyre_drag_per_area` 0.13 to
  0.25, `gear_interference` 1.2 to 1.284, `flap_cp_fraction` 0.44 to 0.45 (`runs/task12/pd/2026-11-27/p1/p1.json`
  `ledger.audit`). Each has the ledger value at one end. (2) GC-6: the shaft's assumed weight of 5 lb/ft is accepted
  for preliminary design, and its band of 2 to 10 lb/ft (PD-21) is added to the robustness study. The shaft stays a
  named risk: it, its bearings and supports, its critical speed and the tail cone round it are not designed. (3)
  F-8: the band of `airfoil_cl_max` is re-centred on P2's measured 1.41777 with the old relative width. The old band,
  1.3 to 1.7 about 1.5, is -13.33 % and +13.33 % (exactly 2/15 each side); the new ends are 1.41777 x 1.3/1.5 and
  1.41777 x 1.7/1.5, computed by `prelim/r2_resize.cl_max_band` from the two ledgers: 1.228734 and 1.606806 (a test
  holds both). The low end is below the old 1.3, so the study now explores a lower section maximum lift than r1's
  did. P2's caveat stands: the lowest measured Reynolds number is above the loiter's stall Reynolds number at
  altitude. All seven bands act in r2's sizing and in its info-gap study; the nine other entries of P1's audit that
  need a band and have no proposal stay without one, except `leakage_fraction`, whose question PD-32 answers.
  Override: a band changed or withdrawn is a ledger change and a re-size.
- **PD-34 (2026-11-30, owner ruling on GC-9: the forward sponsons).** (1) The sponsons' pitch term, action A-6's
  reading of Multhopp's (3.7) (NACA TM 1036, printed p. 12; `runs/task12/pd/2026-11-30/gatec/a4_a6_stability/stability.json`),
  is included in P4's fuselage-inclusive neutral point for the re-size, so that r2's static margins and ballast
  include it. The (3.10) estimate is reported on r2 as a sensitivity, read as an upper estimate, and is not in the
  neutral point. (2) The masking of the sensor turret by the sponsons and directional stability are carried as named
  open risks; neither was computed (PD-11 excludes lateral-directional analysis; R1 to R19 state no field of regard).
  Agent's choice under the ruling, how (1) is applied: a ledger entry `sponson_pitch_term: multhopp_3_7` makes
  `prelim/p4_methods.stability` add the two sponsons' (3.7) integral to the fuselage's
  (`prelim/p4_methods.sponsons_moment`; the sponson is the loft's ellipsoid, rides with the main wheels, and takes
  the upwash in chords of the wing at its span station, as A-6 did; a test reproduces A-6's margins on r1). Every
  consumer of P4's neutral point then carries it: P4's wing placement, R13's row, the envelope, P4b's payload-off
  ballast, and, through the measured ratio `fuselage_cm_alpha_factor` (now the bodies' moment slope over (16.22)'s),
  Stage 1's own wing placement in the sizing. Still not applied, because the source gives no factor: the increase of
  the sponsons' moment by the fuselage's cross-flow. A ledger without the entry (r1 and before) is unchanged.
  Override: a shorter sponson or another gear is a new choice under PD-29 (GC-9's options c and d were not taken).
- **PD-35 (2026-11-30, owner rulings that confirm: GC-4, GC-5, GC-7, GC-8, GC-10 with O-1, O-3 and C13).** (1) GC-4:
  the ruled gust rule is kept (PD-8 confirmed: 30 ft/s to V_C falling to 15 ft/s at V_D). The result with CS-23's
  gust speeds stays a named risk; its weight cost is recorded on r0 only. (2) GC-5: flight with the payload off
  needs ballast, and that is an operating limit, not a sizing case (PD-13 confirmed). The ballast is stated again on
  r2. (3) GC-7: the main gear stays retractable, in sponsons (R8 and PD-3 confirmed). The fixed faired gear is not
  studied further. (4) GC-8, review finding F-2 and action A-7: **closed: owner's check against the printed page, and
  the main session's comparison with the owner's photographs of pp. 368–369, 2026-11-30: all nine values match.**
  Éder checked Raymer Table 14.4 (p. 368-369) against the printed page and reported that the values match, and the
  main session compared the nine values P7 uses with his photographs of the two pages; the row order across the pages
  is confirmed (no row slipped). The photographs and the table's text are not committed: the book is copyrighted and
  this repository is public. The nine values: the
  high-strength graphite/epoxy rows at 60 % fibre volume, 0 deg laminate: density 0.056 lb/in^3, F_tu and F_cu
  180 x 10^3 psi, E_t and E_c 21.0 x 10^6 psi; +-45 deg laminate: density 0.056 lb/in^3, F_su 65.5 x 10^3 psi, E_t and
  E_c 2.34 x 10^6 psi, G_LT 5.52 x 10^6 psi. These are the values in `data/task12/pd_p7_choices.yaml` (a test
  compares them). No number changes. The check is recorded as data in `data/task12/pd_p7_page_check.yaml`, which P7's
  report and the P10 documents print; `pd_p7_choices.yaml` itself is left byte for byte as P7's record hashed it,
  with its paragraph of 2026-11-28 that says the page could not be opened then. (5) O-1: the owner will start the
  Colab notebook so that the 2D SU2 section polars can run, low-Reynolds points included. The job specs are prepared
  in the Drive queue's format; nothing waits for them and they are a non-blocking cross-check (PD-1, PD-6). (6)
  O-3: no maker's part-power engine curve or propeller map is supplied; the item is carried. (7) C13: decisions PD-1
  to PD-30 are confirmed as amended by PD-31 to PD-36. Nothing was run for this entry.
- **PD-36 (2026-11-30, Gate C outcome: pass with actions; the action is the re-size to a new design of record r2).**
  The owner's outcome at Gate C on r1 is "pass with actions" (spec section 4). The action is one re-size, to r2, with
  PD-31 to PD-34 in the ledger, and every check of P9 repeated on r2. r1's records, ledger and reports stay as they
  are. Agent's choices under the ruling, fixed before the run: (a) the route is the P9 re-run's
  (`prelim/p9_r1.size_cell`: the one cell W/S 13, A 8 at 450 shp, per-design V_C, h_T 1.05, seed 20261122, 200
  samples, the start corner sets of the Gate B re-size re-scaled in r2's ledger; PD-29's stowage and measuring rule;
  PD-26 item 2's passes and tolerances, at most three), in `prelim/r2_resize.py`; (b) the first measurement (pass 0)
  is made on r1 itself, the design nearest to r2, not on r0's sizes; (c) r2's ledger is
  `data/task12/ledger_r2.yaml`, written by code from the Gate B ledger, P9's findings, the rulings file and the
  measurement record; (d) on r2: P3's gates, P4's route with the sponson term (R13, overturn, tipback, ballast), P5
  rows 1 to 3, P7 rows 1 to 4, P8 rows 1 to 8, the compliance matrix by action A-5's code, the full info-gap study,
  step doubling, and gate 4's inside test and the (3.10) sensitivity by the Gate C actions' code; (e) the CD0 +-10 %
  sensitivity of PD-26 item 9 is not repeated as two held studies, because +10 % is now inside the horizon: what is
  reported instead is the nominal effect of the two band ends on r2 as built and the band's one-at-a-time share in
  the study's record; (f) P9's four acceptance rows are judged on r2 by the spec's rules, with r2 minus r1
  tabulated; (g) if acceptance 1 or 2 fails on r2, the work stops and is reported, and nothing is loosened. P10's
  report and the Gate C brief are generated again for r2. Override: the owner's.
  **Dated note on PD-36, 2026-11-30, after the run (an agent's record, not a ruling).** The re-size was run once and
  found no design: with the rulings' bands acting at h_T 1.05, the cell W/S 13, A 8 at 450 shp has no sized loiter
  that both gives R5's 3.5 h at the worst endurance point and stays flyable at the worst cliff point
  (`runs/task12/pd/2026-11-30/r2/pass1/pass.json`). By item (g) the work stopped: P9's acceptance row 1 fails on r2,
  rows 2 to 4 cannot be judged, none of the checks of item (d) was made, and nothing was loosened. There is no r2;
  r1 stays as recorded. The numbers and a diagnosis (which ruling's band the cell cannot carry) are in
  `docs/validation/2026-11-30_task12_pd_p9_r2.md`, generated from the records; none is typed here. P10's report and
  the Gate C brief were therefore not made again for r2: r1's two documents were generated again with a section on
  the outcome and this result. The code written beforehand for the checks and documents on r2
  (`prelim/r2_checks.py`, `prelim/r2_report.py`) never ran and is marked as a draft. What follows is the owner's
  (spec P9, "If 1 or 2 fails").
- **PD-37 (2026-11-30, owner's rulings after the failed re-size to r2).** (a) **Back to the Stage 1 grid**, as spec
  P9 "If 1 or 2 fails" says: the grid is run again with r2's ledger (the measured values and the bands of PD-31 to
  PD-35) including the full study of W/S 13, A 7 (PD-4), and the owner chooses the cell as at B-2c. r1 stays the
  design of record until then. (b) **O-1, SU2 section polars: widen the airfoil2d bounds and validate first.** A
  second airfoil2d range for Re 1.6e6 to 6e6 (transition NONE, medium and fine meshes) sits beside Task 10's range,
  which is unchanged; Re between 5e5 and 1.6e6 is refused. The validation batch (NACA 4415 at Re 3e6 and 6e6 against
  NACA Report 824, tolerances fixed before any run in `docs/specs/task12_o1_su2_polars.md` section 6 and
  `data/task12/o1_su2_polar_validation.yaml`) runs first; the low-Reynolds stall batch is staged only if its verdict
  is "pass". (c) **The angle range of the new range is -12 to 20 deg**: the upper end of 20 deg, beyond the ruling's
  words "down to -12", was proposed by the agent so that a polar can show its peak (Report 824's sets reach 20.4 deg)
  and confirmed by the owner on 2026-11-30. (d) The validation batch runs on **two sharded Colab CPU runtimes**,
  started from the session with the Colab command-line interface; the owner signs in for Drive on each. The polars
  stay non-blocking for the Stage 1 return. Override: the owner's.
- **PD-38 (2026-12-27, formalized 2026-12-29, owner ruling on r2 closure: real 450 shp M250-B17F at W/S 13, A 7 under
  the L2 ellipsoid r = 3 uncertainty set).** Background: the Stage 1 return (`docs/validation/2026-12-01_task12_stage1_return.md`)
  and the Spec 002 decision study (`docs/validation/2026-12-27_task12_decision_study.md`) established that under the
  62-variable L-infinity box rule no real 450 shp design exists (minimum photo-scaled power 492.41 shp), whereas under
  Bertsimas-Sim budgeted sets and L2 ellipsoidal sets (`measurement/info_gap_sets.py`) the real 450 shp RR_M250_B17F
  closes all 7/7 candidate `(W/S, A)` cells. Ruling (Éder, 2026-12-27; formalized for P10/Gate C 2026-12-29): close r2
  at cell `W/S = 13, A = 7`, real 450 shp `RR_M250_B17F`, `h_T = 1.05`, under the L2 ellipsoid `r = 3` (3-sigma RSS)
  uncertainty set (`ellipsoid_r_3`), with all PD-31 to PD-35 ledger bands preserved unchanged in
  `data/task12/ledger_r2.yaml`. The 62-variable L-infinity box horizon and budgeted/ellipsoidal comparison horizons are
  reported alongside in all r2 records and P10/Gate C documents (`runs/task12/pd/2026-12-27/r2_closure/`,
  `docs/validation/2026-12-27_task12_r2_closure.md`, `docs/validation/2026-12-29_task12_preliminary_design_r2.md`,
  `docs/reviews/2026-12-29_task12_gateC_r2.md`). Data words: `data/task12/pd_r2_closure_rulings.yaml`. Override:
  choosing another uncertainty set or engine requires a re-size with `prelim/r2_ellipsoid_closure.py`.
- **PD-39 (2026-12-29, owner ruling on O-1 SU2 section polars after Spec 004 Phase 2A-2C).** Background: the
  2026-12-02 31-case SA validation batch (`runs/t12_o1_val/`, `docs/validation/2026-12-02_task12_o1_su2_polars.md`)
  failed O-1. Spec 004 Phase 2A-2C (`runs/t12_o1_diag/`, `runs/t12_o1_diag_v2/`,
  `docs/validation/2026-12-28_task12_o1_diagnostic_v2_results.md`) resolved solver convergence (`8/8` attached/pre-stall
  kept, `0` timeouts, ~2x speedup with `CFL_ADAPT_PARAM=(0.7, 1.15, 10, 100)` and `LINEAR_SOLVER_ITER=40`), wall `y+`
  (`10/10` populated), linear aerodynamics (`cl_alpha`, `CL(0)`, `Cm,c/4`), and gated 8-deg mesh convergence (`3/3`
  pass), while two gates still fail honestly under the frozen `data/task12/o1_su2_polar_validation.yaml`: 0-deg
  medium-vs-fine drag (`-5.67%` vs `+-5.0%`) and steady 2D RANS `C_L,max` (`1.7475` at 16 deg vs NACA 824 `1.5699` at
  14.3 deg, `+0.1777` vs `+-0.10`, reflecting the steady-RANS stall-delay floor). Ruling (Éder, 2026-12-29): (1) keep
  the frozen tolerances in `data/task12/o1_su2_polar_validation.yaml` untouched (no post-hoc tolerance relaxation; the
  2026-12-02 absolute gate remains FAIL); (2) scope steady 2D SU2 `SST V2003m + MUSCL_TURB = YES` usage in Task 12 to
  attached linear polars/moments and relative Reynolds-number scaling (`Delta C_L,max(Re)` anchored to NACA Report 824);
  (3) keep absolute stall `C_L,max` anchored to NACA Report 824 and the PD-33 re-centred uncertainty band in
  `data/task12/ledger_r2.yaml`. Data words: `data/task12/pd_r2_closure_rulings.yaml`. Override: pursuing unsteady URANS
  or transitional (`SST+LM`) stall validation requires a new validation batch against the unchanged frozen spec.
- **PD-40 (2026-12-29, owner rulings closing Gate C actions `AC-1` to `AC-4` on `r2`).** Background: the independent
  read-only Gate C review at `cc86ee7` (`docs/reviews/2026-12-29_task12_gateC_r2_independent_review.md`) verified 24/24
  numerical spot-checks and recommended "Pass with actions" (`AC-1` to `AC-4`), while Spec 006
  (`docs/validation/2026-12-29_task12_r2_risk_retirement.md`, `runs/task12/r2_risks/risk_checks.json`) quantified the
  open PD-33/PD-34 risks and reconciled the `0.112 ft` wing-LE offset. Ruling (Éder, 2026-12-29):
  (a) **Robustness horizon (`AC-3`):** accept `R5_guarantee = 1.0449` under `ellipsoid_r_3` as final for Gate C
  (`>= 1.0` specification pass; `0.0051` below the `h_T = 1.05` sizing target; no re-size).
  (b) **Wing root leading-edge CAD baseline (`AC-3`):** keep the recorded loft station `x_le = 10.0675 ft` as the CAD
  baseline (Stage 1 and P4 Multhopp+(3.7) neutral points agree to `+0.0014 ft` / `+0.0002 MAC`; keeping `10.0675 ft`
  gives `+0.010 MAC` higher static margin and `20 lb` less payload-off ballast, `444 lb` vs `464 lb`).
  (c) **Directional stability action (`AC-3` / PD-34):** `r2` stays statically weathercock-stable (`C_n_beta > 0`) with
  both forward sponsons, but drops below the `0.0573 /rad` (`0.001 /deg`) target (`+0.0550 /rad` nominal DATCOM,
  `+0.0414 /rad` conservative without HT endplate; `+0.0642 /rad` without sponsons); carry a detailed-design action to
  grow the vertical tail by `+2.2%` to `+17.3%` (`+0.7` to `+5.7 ft^2`) or add a ventral fin and verify with 3D VLM or
  CFD.
  (d) **Gate C close-out (`AC-1`, `AC-2`, `AC-4`):** `AC-1` is closed by the clean-tree `cc86ee7` pytest record
  (`runs/task12/pd/2026-12-29/r2_p10/pytest/`: `1065 passed, 1 xfailed, 0 failed, 0 errors, 3 skipped`, `exit 0`);
  `AC-2` is closed by multi-set support in `postprocess/task12_gateA_recheck.py` and the clean Gate A record
  (`runs/task12/r2_risks/gatea/gateA.json`, `0` read errors across `A1`–`A12`); `AC-4` is closed by fixing dynamic
  `W/S` and `A` labels in `prelim/p8_report.py` (`runs/task12/r2_risks/p8_r2/requirement_r2.md`), replacing stale `r1`
  strings in `prelim/r2_report.py`, and explicitly documenting the partial C14 metadata on the 8
  `r2_ellipsoid_closure.py` JSON files (waived as historical `2026-12-27` closure records with verified ancestor
  commits and matching `manifest.yaml` SHA-256 hashes). Data words: `data/task12/pd_r2_closure_rulings.yaml`. Override:
  the owner's.
- **PD-41 — Detailed-design vertical-tail sizing (`vt_span_p10`) and Spec 007 carried-risk dispositions (owner ruling,
  2026-12-30).** Following the 3D OpenVSP 3.57.1 / `VSPAERO v.7.2.2` sideslip study
  (`docs/validation/2026-12-30_task12_r2_cnbeta_sizing.md`, `runs/task12/r2_risks/cnbeta/cnbeta_vspaero.json`) and the
  Spec 007 carried-risk package (`docs/validation/2026-12-30_task12_r2_carried_risks.md`,
  `runs/task12/r2_risks/carried_risks/carried_risks.json`), ruling (Éder, 2026-12-30):
  (a) **Directional stability (`PD-34` / `PD-40` action closed):** adopt **`vt_span_p10`** — grow dorsal vertical-tail
  span by `+10%` (`h_v = 7.0367 -> 7.7403 ft`, `S_v = 33.0099 -> 36.3108 ft^2`, `A_v = 1.50 -> 1.65`, chords unchanged
  at `c_root = 6.2548 ft`, `c_tip = 3.1274 ft`, straight trailing edge fixed at `x_te = 28.7688 ft`, `1.81 ft` ahead
  of the pusher propeller plane). At worst payload-on aft CG (`x_cg = 12.9663 ft`, including the `+0.0180 ft` CG shift
  from `+3.41 lb` added tail weight), 3D VSPAERO L2 `C_n_beta` rises from `+0.0623` to **`+0.0791 /rad`** (`L1`:
  `+0.0757 /rad`; `L2 C_l_beta = -0.0185 /rad`; DATCOM nominal `+0.0733 /rad`, conservative `+0.0556 /rad`), clearing
  both the `0.0573 /rad` (`0.001 /deg`) floor and the `0.0650 /rad` inviscid-to-viscous margin target for `+3.41 lb`,
  `+0.55%` `CD0`, `-0.0028` aft static margin, and `-3.3 min` (`-0.055 h`) fixed-MTOW loiter endurance. No re-size of
  the closed Gate C `r2` baseline is required; `vt_span_p10` is the detailed-design CAD vertical-tail baseline.
  (b) **Carried-risk status recorded on `r2`:** `PD-35` (CS-23 Amendment 4 gust weight cost now quantified directly on
  `r2`: `4.934 g` peak, `+241.8 lb` MTOW, `+90.4 lb` wing, `power_ok = True`, `+152.0 hp` margin; gust-rule selection
  remains owner risk O-2); `PD-14` (P3 Gate 8 OpenVSP 3.57.1 wetted-area discrepancy diagnosed to intersection-trimming
  discretization and bounded at `+1.10%` `CD0` / `-0.053 h` loiter); `PD-32` (`CD0` independent second routes via
  OpenVSP `ParasiteDrag` and textbook Hoerner/Torenbeek verified inside the ruled `±10%` band across all three flight
  conditions, `4.3–9.5%` max spread); `O-3` / P6 (validation failures audited and r2 `prop_real_to_ideal` sensitivity
  quantified; stays open pending a manufacturer propeller map and engine deck). Data words:
  `data/task12/pd_r2_detailed_design_rulings.yaml`. Override: the owner's.
- **PD-42 — Spec 008 detailed-design rulings: gust basis (O-2/PD-35), `7075-T6` drive-shaft baseline (PD-33),
  wing-tip low-Re washout (O-1/PD-39), and vendor RFQ gate (O-3) (owner ruling, 2026-12-31).** Following Spec 008
  Part A (`docs/validation/2026-12-30_task12_r2_shaft_detail.md`,
  `runs/task12/r2_risks/shaft_detail/shaft_detail.json`) and Part B
  (`docs/validation/2026-12-30_task12_o1_lowre_sweep.md`, `runs/t12_o1_lowre/summary.json`), plus the `r2` CS-23 gust
  quantification in Spec 007 (`runs/task12/r2_risks/carried_risks/carried_risks.json`), ruling (Éder, 2026-12-31):
  (a) **Gust certification basis (`O-2` / `PD-35` closed):** keep the ruled STANAG 4671 gust envelope
  (`U_de = 30 fps @ V_C`, `15 fps @ V_D`, peak gust `+3.33 / -1.33 g` inside `n_limit = +3.8 / -1.8`, `N_z = 5.7`) —
  `r2` stays at `W0 = 3,382.5 lb` with no structural re-size (declining the `+241.8 lb` civil CS-23 `50/25 fps`
  growth).
  (b) **Pusher drive-shaft baseline (`PD-33` analytical design closed):** adopt **`7075_t6_aluminum`**
  (`2.50 × 0.095 in` torque tube over the `3.781 ft` full span, forward stainless disc-pack coupling
  `k_c = 4.0e+05 in·lb/rad`, forward floating `6011` radial bearing, aft `7211-B` DB angular-contact thrust pair in a
  7075-T6 bulkhead housing; complete BOM `15.53 lb` inside PD-21 `[4.21, 21.04 lb]`, coupled torsional `f_t1 = 24.79 Hz`
  clearing 1P by `26.7%` and 3P by `75.6%`, coupled FEM 1st forward whirl `10,204 rpm` = `5.03×`, aft `L10h = 287,874 h`,
  static `s_0 = 8.85`), subject to a mandatory bench/ground torsional tap-test verification gate prior to first flight
  once supplier M250-B17F and propeller inertias are confirmed.
  (c) **Wing-tip low-Re stall detailing (`O-1` computational sweep closed under `PD-39`):** specify **`2°–3°` outboard
  washout** for detailed wing lofting so stall initiates cleanly at the root, reflecting the NACA-824-anchored `Re = 1.8M`
  wing-tip $C_{l,\max}$ (`1.3506` additive / `1.3605` ratio / `1.2977` slope-calibrated / `1.3057` log-Re, all inside
  `r2`'s `[1.2287, 1.6068]` ledger band). Frozen `data/task12/o1_su2_polar_validation.yaml` remains untouched and the
  2026-12-02 absolute O-1 gate stays `FAIL`.
  (d) **External vendor RFQ gate (`O-3`):** carry `O-3` strictly as a procurement/RFQ gate requiring the supplier
  propeller polar/efficiency map, Rolls-Royce M250-B17F engine deck, and gearbox output spline/inertia drawings prior to
  PDR/CDR hardware freeze. Data words: `data/task12/pd_r2_detailed_design_rulings.yaml`. Override: the owner's.
- **PD-43 — Spec 009 detailed-design flying-qualities & control-surface baseline: `+2.0°` wing dihedral, resized
  elevator (`c_e/c_h = 0.35`, `-28°/+20°`), and resized rudder (`c_r/c_v = 0.40`, `±30°`) (owner ruling, 2027-01-01).**
  Following the Spec 009 6-DOF OpenVSP 3.57.1 / `VSPAERO v.7.2.2` stability, flying-qualities, and control-authority
  study (`docs/validation/2027-01-01_task12_r2_flight_dynamics.md`,
  `runs/task12/r2_risks/flight_dynamics/flight_dynamics.json`) on `r2` + PD-41 `vt_span_p10` + PD-42 (`2.5°` linear
  outboard wing washout & `7075-T6` drive shaft), ruling (Éder, 2027-01-01):
  (a) **Wing geometric dihedral (`+2.0°` adopted over `0.0°` and `+2.5°`):** adopt **`+2.0°` upward geometric dihedral**
  on the low wing. In 3D VSPAERO, raising dihedral from `0.0°` to `+2.0°` strengthens full-aircraft `Cl_beta` at loiter
  to `-0.0624 /rad` (`L2_full` `-0.0586 /rad`) and moves bare-airframe MIL-STD-1797A Class II/III compliance from `4/8`
  to **`8/8` Level 1 across all five modes (`40/40` mode checks)**: short period (`8/8`, `ζ_sp = 0.79–0.97`,
  `CAP = 0.71–1.42`), phugoid (`8/8`, `ζ_ph = 0.064–0.160`), Dutch roll (`8/8`, `ω_n,dr = 1.37–2.25 rad/s`,
  `ζ_dr = 0.112–0.244`, min `ζ_dr ω_n,dr = 0.153 rad/s`, no yaw damper needed), roll subsidence (`8/8`,
  `τ_r = 0.071–0.271 s`), and spiral (`8/8`, `T_2 = 16.7–16.8 s` approach Cat C vs `>= 12 s`, `46.0–46.2 s` loiter Cat B
  vs `>= 20 s`, `110.5–117.0 s` cruise/`V_C`). The `+2.5°` dihedral trade check is declined because spiral-vs-Dutch-roll
  coupling drops `loiter_20kft` takeoff `ζ_dr ω_n,dr` to `0.146 rad/s` (`< 0.150 rad/s` Level 1) and high-alpha wake
  interaction trims approach spiral `T_2` to `11.5 s` (`5/8` overall Level 1).
  (b) **Elevator sizing (`c_e/c_h = 0.35`, `-28°/+20°`):** adopt plain-flap elevator span `eta = 0.10–0.95`, chord
  fraction **`c_e/c_h = 0.35`**, and deflection limits **`-28°` up / `+20°` down** (replacing baseline `0.30` /
  `-25°/+20°`), widening `41.3 kt` takeoff rotation margin (`0.85` Roskam viscous factor) from `+0.9°` (`-24.1°`) to
  **`+5.7°` (`-22.3°`)**, trimming all conditions within `5.0°`, and arresting EP-4's `-45°` dive from `V_C = 110 kt` in
  **`2.23 s`** (`V_peak = 120.3 kt` vs `V_D = 165 kt`, `183 ft` lost, `-2.2°` elevator).
  (c) **Rudder & aileron sizing (`c_r/c_v = 0.40`, `±30°`; ailerons `c_a/c = 0.25`, `±20°`):** adopt rudder span
  `eta = 0.10–0.95` on PD-41 `vt_span_p10`, chord fraction **`c_r/c_v = 0.40`**, and travel **`±30°`** (replacing
  baseline `0.35` / `±25°`), raising steady `90°` wing-low approach crosswind capability (`61.0 kt`, `0.85` viscous
  factor) from `19.5 kt` to **`28.9 kt`** (`rudder_30deg`) and cleanly clearing `25 kt` (`δ_r = +25.7°`, `δ_a = -4.3°`,
  `φ = +5.9°`). Retain baseline ailerons (`eta = 0.65–0.95`, `c_a/c = 0.25`, `±20°`), which pass MIL-STD-1797A Level 1
  `t_30` across all four flight conditions (`1.19 s` approach vs `1.80 s`, `0.88 s` loiter vs `2.00 s`). Data words:
  `data/task12/pd_r2_detailed_design_rulings.yaml`. Override: the owner's.

