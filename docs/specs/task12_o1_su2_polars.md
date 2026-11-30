# Task 12, owner item O-1: the 2D SU2 section polars at flight Reynolds numbers

Written 2026-11-30, **before any case of the new range was staged or run**. Machine-readable twin:
`data/task12/o1_su2_polar_validation.yaml`. A tolerance in this file is not changed after a result exists.

## 1. What was ruled, and what this spec does

- Owner ruling, 2026-11-30 (Éder): **"Widen + validate first."**
- The `airfoil2d` family was bounded to what Task 10 validated: chord Reynolds number 8e4 to 5e5, angle of attack
  −4 to 16 deg. The polars of P2 need 1.64e6 to 6e6 and angles down to −12 deg, so all 50 job specs were refused.
- This spec adds a second, separate range to the schema, a mesh rule for it, a validation batch against
  NACA Report 824 with tolerances fixed here, and a gate that holds the low-Reynolds polars until the validation
  passes.
- Nothing has been run. No SU2 binary is on the container. **No fully turbulent (`transition: NONE`) airfoil2d
  case has ever been run in this repository**: all 303 recorded airfoil2d results use the BCM transition model.
  The validation batch is therefore also the first run of that template branch.

## 2. The new range (`mcp_server/schemas.py`)

| | first range (Task 10, unchanged) | high-Reynolds range (new) |
|---|---|---|
| chord Reynolds number | 8e4 to 5e5 | 1.6e6 to 6e6 |
| angle of attack | −4 to 16 deg | −12 to 20 deg |
| transition | BCM (default), LM, NONE | NONE only, and it must be given |
| mesh level | coarse, medium, fine | medium, fine |
| mesh rule | Task 10's | high-Reynolds rule (section 4) |

- **A second range, not a wider first one.** A Reynolds number between 5e5 and 1.6e6 is refused: nothing was
  meshed or validated there.
- The lower end 1.6e6 covers the lowest design point (tip chord at the stall at altitude, 1,639,647 in P2's
  record). The upper end 6e6 is the higher measured set used here.
- The angle range is the measured sets': they run from about −12 to 20 deg. **The upper end, 20 deg, goes beyond
  the ruling's words** ("down to −12 deg"). It is needed so that a polar can show its peak (section 6, row 3). It
  applies to the new range only.
- BCM and LM are refused in the new range because they were only ever run at low Reynolds number. Coarse is
  refused because it is in no validation row.
- **Being in the range does not mean validated.** The schema lets a case through; the verdict record
  `runs/task12/o1/validation/verdict.json` says whether the range is validated. Until it says "pass" the
  low-Reynolds batch cannot be staged (section 5).
- Every case of the first range is unchanged: same params, same case id, same mesh fingerprint, same config
  hash. `tests/task12_o1/test_old_range_unchanged.py` builds nine recorded cases again and compares them with
  their records.

## 3. First-cell height

**Rule: unchanged from Task 10.** The first cell is derived from the Reynolds number of the case, so its
validity at high Reynolds number is explicit and nothing is tabulated:

    Cf = 0.074 Re^(-1/5)          mean skin friction of a turbulent flat plate
    u_tau / V = sqrt(Cf / 2)
    d0 = y+ c / (Re u_tau / V)    with y+ = 0.5 and c = 1 m (medium); fine is d0 / 1.4

| Re | d0, medium (m) | d0, fine (m) |
|---|---|---|
| 1.64e6 (lowest design point) | 6.63e-6 | 4.74e-6 |
| 3e6 | 3.85e-6 | 2.75e-6 |
| 6e6 | 2.06e-6 | 1.47e-6 |

- **Source of the formula.** The one-fifth-power law of the turbulent flat plate (Prandtl; given in Schlichting,
  *Boundary-Layer Theory*, usually quoted for 5e5 < Re < 1e7). Task 10's spec cites it the same way. The book is
  not in the owner's library; neither its page nor that range was checked in this session.
- **Cross-check against a source that was opened.** Raymer, *Aircraft Design*, Eq. (12.27), p. 282 (owner's
  library notes): Cf = 0.455 / (log10 Re)^2.58 at low Mach number. Against it the rule's Cf is +3.6 % at 1.6e6,
  +2.1 % at 3e6 and −0.03 % at 6e6, so d0 differs by 1.8 % at most. The new range lies inside
  the range usually quoted for the law; Task 10's range lay below it.
- **Why y+ = 0.5 is kept.** Spalart-Allmaras without wall functions needs the first node in the viscous
  sublayer, y+ about 1 or less. The target is a flat-plate mean, and an airfoil is not a flat plate. Task 10's
  committed surface files show what the rule delivers: on the medium mesh a node-mean wall y+ of 0.45 to 0.50 and
  a largest value of 1.25 to 2.02 (seven committed medium cases, Re 1.2e5 to 2.0e5, BCM). A target of 1 would
  double both. The physics does not require a change, so none is made.
- **Checked on the solution, not assumed.** For a high-Reynolds case the worker now records `y_plus_mean` and
  `y_plus_max` from SU2's own `Y_Plus` column of the surface file (`postprocess/metrics.py`). Rows 6 and 7 of
  section 6 gate them. Cases of the first range record nothing new.

## 4. Mesh rule above Re 5e5 (`geometry/airfoil2d.py`)

With Task 10's sizes the quality gate **fails** at every new Reynolds number (measured, NACA 4415, all levels):

| Re | min angle (gate ≥ 40 deg) | max aspect ratio (gate ≤ 5000) |
|---|---|---|
| 1.64e6 | 35.5 | 2764 |
| 3e6 | 26.8 | 3117 |
| 6e6 | 16.5 | 5816 |

The gate was not loosened. Two causes, two changes, applied only above Re 5e5:

1. **Wall aspect ratio.** The largest wall spacing (1.2e-2) over the first cell reaches 5816 at 6e6. The
   high-Reynolds sizes use a largest wall spacing of 9.0e-3 and 209 nodes per surface instead of 161.
2. **Wake skew.** Task 10's wake rule re-stretches every wake column with its own first spacing. With a thin
   first cell, neighbouring columns behind the trailing edge get different stretching ratios and their layers
   shear. The high-Reynolds wake columns keep the trailing-edge column's distribution and add the height
   (dx − dx_TE) / 2500 to every cell, then scale to the column's length.

Measured with the new rule (81 meshes: camber 0, 4, 6 %; thickness 8, 12, 15 %; Re 1.6e6, 3e6, 6e6; three
levels): no gate failure, minimum angle 61.7 deg, largest aspect ratio 4362, largest wall-normal growth 1.166
at medium and 1.116 at fine (1.242 at coarse, which the schema does not offer). Cells: 52,224 medium and
102,376 fine, against 43,008 and 84,152 in the first range.

Farfield (30 chords), leading- and trailing-edge spacings, 97 wall-normal nodes and 65 wake nodes are Task 10's.

## 5. Solver settings and batches

**Solver: Task 10's template, nothing changed.** Incompressible RANS, Spalart-Allmaras, `SA_OPTIONS= NONE`
(turbulent from the leading edge), CFL adapted up to 20, Cauchy stop on lift and drag (1e-5 over 200
iterations), budget 6,000 iterations at medium (decision 6) and 12,000 at fine (decision 11).

- Fully turbulent is the choice spec P2 row 5 already made. At these Reynolds numbers it is also the regime the
  model was built for; the BCM model was validated here only at Re 2e5 to 3e5.
- The solver is incompressible. The tunnel's Mach number was low and P2's design points are at Mach 0.08 to
  0.21; the family has no Mach number and none is added.
- Known risk, not a change: the Cauchy criterion is relative, and at −4 deg the lift is near zero (the measured
  zero-lift angle is −4.2 deg). That run may use its whole budget; it is then dropped by Task 10's rule and
  reported.

**Batches** (`python -m designs.make_task12_polars`, job specs in `designs/task12_pd_su2_polars.json`):

| batch | part | cases | Re | angles (deg) | mesh, budget |
|---|---|---|---|---|---|
| validation | polars | 28 | 3e6, 6e6 | −12, −8, −4, −2, 0, 2, 4, 8, 10, 12, 14, 16, 18, 20 | medium, 6,000 |
| validation | mesh check | 3 | 6e6 | 0, 8, 12 | fine, 12,000 |
| low_re | polars | 36 | 2.77e6, 2.07e6, 1.64e6 (from P2's record) | −12, −8, −4, 0, 4, 8, 10, 12, 14, 16, 18, 20 | medium, 6,000 |

- The validation angles are P2's ten, plus −2 and 2 (five points in the linear range, as the measured set has)
  and 18 and 20 (so the polar can turn over).
- The mesh check is at 6e6, the top of the range: thinnest first cell and largest aspect ratio. Fine has 1.96
  times the cells of medium, with every spacing and the first cell divided by 1.4.
- **`stage low_re` and `submit low_re` refuse to run unless the verdict record says "pass".**

## 6. Validation rows and tolerances (fixed before any run)

Measured data: NACA Report 824, printed page 142, NACA 4415, as digitized and checked in P2
(`runs/task12/pd/2026-11-27/p2b/p2.json`): set 1 at Re 3e6 and set 2 at 6e6, smooth; set 4 at 6e6 with standard
roughness. Only kept runs enter a row (Task 10's rule: converged, stationary, or stopped by SU2's Cauchy
criterion before the budget).

| # | Row, at each Reynolds number unless said | SU2 value | Reference | Tolerance | Gated |
|---|---|---|---|---|---|
| 0 | kept runs | validation angles from −8 to 8 deg that are kept | all seven | none missing | yes |
| 1 | lift-curve slope | least squares over the kept angles in [−6, 6] deg (at least 3) | set 1's fit, 0.1019 per deg | ±5 % | yes |
| 2 | lift at zero angle | the same line at 0 deg | set 1's fit, 0.431 | ±0.05 | yes |
| 3 | maximum lift | highest lift among the kept angles, only if a higher kept angle has less | highest measured point: 1.418 at 3e6, 1.570 at 6e6 | ±0.10 | yes |
| 4 | moment about the quarter chord | mean of −CMz over the kept angles in [−6, 6] deg | −0.0911 at 3e6, −0.0901 at 6e6 | ±0.010 | yes |
| 5 | drag, fully turbulent, 6e6 only | mean of \|cd / cd_rough − 1\| over kept points with SU2 lift in [0, 0.7] | set 4 at the SU2 lift | 20 % | yes |
| 5b | drag against the smooth set | mean of cd / cd_smooth − 1, same band | sets 1 and 2 | none | report |
| 6 | wall y+, node mean | largest `y_plus_mean` among the kept medium runs | 1.0 | at or below | yes |
| 7 | wall y+, largest | largest `y_plus_max` among the kept medium runs | 5.0 | at or below | yes |
| 8 | mesh, 6e6, at 0 and 8 deg | medium against fine: cl, cd, −CMz | fine | \|Δcl\| 0.02; cd 5 %; \|Δcm\| 0.005 | yes |
| 8b | mesh, 6e6, at 12 deg | the same | fine | none | report |

**Verdict.** pass: every gated row passes. fail: a gated row fails. incomplete: none fails and one could not be
judged (a missing result, a polar that does not turn over, a missing y+). Only "pass" releases the low_re batch.
By spec P2 row 5, after a fail the SU2 polars are not used.

Where each number comes from:

- Rows 1 to 3: spec P2 acceptance row 5 (slope 5 %, lift at zero angle 0.05, maximum lift 0.10), written on
  2026-11-27 before this work. They are taken as they are.
- **Rows 1 and 2 use set 1's fit at both Reynolds numbers.** P2's figure check found that the three smooth
  curves coincide within the line width in the linear range, and that set 2's own four-point fit (slope 0.0970,
  0.437) disagrees with the figure because one digitized point sits 0.25 deg off its symbol; P2 uses set 2's fit
  in no row. The report prints each set's own fit beside the row, without a verdict.
- Row 4: 0.010 is three reading uncertainties of the report's figure (0.0032 in moment, P2's source record),
  rounded. **Sign:** the record's `cm` is SU2's CMz, nose-down positive (all 235 recorded cases with a camber
  of 2 % or more, or a file section, have a positive value, 0.024 to 0.134). The report's moment is nose-up positive, so the row uses −CMz. A sign error
  would show as a miss of about 0.18.
- Row 5: 20 % is Task 10's V6e drag tolerance. The tripped set is the nearest measured thing to a fully
  turbulent solution, but grit is not only a trip: above a lift of about 0.7 the rough drag climbs while the
  smooth drag stays flat. The band stops there. Below it the rough drag is within about 10 % of its lowest value.
- Row 5b: spec P2 row 5 says drag against the smooth sets carries no verdict (natural transition in the tunnel).
- Rows 6 and 7: 1.0 is the model's usual requirement on the mean; 5 is the edge of the viscous sublayer.
  Task 10's medium meshes gave 0.45 to 0.50 and 1.25 to 2.02 (section 3).
- Row 8: 5 % on drag is Task 10's mesh criterion (V6e medium against fine). 0.02 in lift and 0.005 in moment
  are two fifths and one half of the tolerances of rows 2 and 4, so the mesh cannot use up most of them.

## 7. Caveats recorded before any result

1. **Maximum lift from steady RANS is the weakest row.** Spalart-Allmaras tends to keep the flow attached too
   long, so a later stall and a higher maximum are the expected direction of a miss. A separated steady solution
   may not settle; such a run uses its budget, is dropped, and the polar may then not turn over (row 3 is "not
   judged" and the verdict "incomplete"). No budget-exhausted run is accepted here without an owner ruling
   (Task 10 decisions 9 and 10 are the precedent).
2. The angles are 2 deg apart near the stall, on both sides. The measured maximum is the highest plotted symbol;
   P2 notes that the drawn curve at 3e6 peaks about 0.01 above it.
3. Set 1's lift points scatter about their line by 0.034 (root mean square, P2's record). That is two thirds of
   row 2's tolerance.
4. Negative stall is in no row: set 1 does not show it.
5. The Task 10 result at low Reynolds number (lift slope 5.5 % and 6.4 % high against the E387 tunnel, with BCM)
   is not evidence about this range in either direction.
6. A pass validates the NACA 4415 at 3e6 and 6e6 on the medium mesh. The low-Reynolds polars at 1.64e6 to
   2.77e6 are then an extrapolation below the lowest measured set by a factor of up to 1.8, on the same mesh
   rule. They stay a non-blocking cross-check (PD-1, PD-6).

## 8. Running it (the main session)

The worker regenerates each mesh and compares fingerprints, so **the Colab notebook must check out a commit
that contains this change** (`COMMIT` in `notebooks/01_worker_colab.ipynb`), pushed before the worker starts.

    python -m designs.make_task12_polars stage validation     # 31 cases through mcp_server.queue.create
    python -m designs.make_task12_polars submit validation    # flags them pending, writes the batch file

- `submit` uploads nothing. Put the batch file it names, unchanged, into Drive `su2queue/jobs`.
- The fine cases carry `timeout_s` 12,197. The notebook's worker cell caps a run at 7,200 s; start the worker
  with `--timeout 12600` (decision 11 used 10,800 for the same reason), or a long fine run is killed.
- After the runs: download `runs/<case_id>.result.json` and `.result.sha256` (and any error files) into one
  folder, then

      python -m mcp_server.ingest_files <folder>
      python -m analysis.task12_polar_validation --date <YYYY-MM-DD>

  This writes `runs/task12/o1/validation/verdict.json` and `docs/validation/<date>_task12_o1_su2_polars.md`.
- Only if the verdict is "pass": `python -m designs.make_task12_polars stage low_re`, then `submit low_re`.

## 9. Expected compute (from Task 10's records, not a measurement of these cases)

- Cost per iteration per cell on 4 Colab ranks: 6.62e-6 s (`runs/smoke2/airfoil2d-51d551f2cc`; 6.3 to 6.6e-6 at
  all three levels).
- Medium, 52,224 cells: 0.35 s per iteration, so 35 minutes if the whole 6,000-iteration budget is used.
  Task 10's ten medium E387 cases stopped at 4,146 to 5,034 iterations with BCM, in 1,061 to 1,315 s at 43,008
  cells.
  How soon a fully turbulent case stops is not known.
- Fine, 102,376 cells: 0.68 s per iteration, 136 minutes at the full 12,000.
- Validation batch: 28 medium and 3 fine cases; at full budgets 16 h plus 7 h on one worker with 4 ranks. Two
  sharded workers halve it. The low_re batch: 36 medium cases, 21 h at full budgets.
