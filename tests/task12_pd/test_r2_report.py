"""Preliminary design P10 on r2 (Spec 005, PD-38 / PD-39): the report, Gate C brief, 3D loft record,
rendered figures, and closure rulings YAML match the committed records byte-for-byte and leave prior
r1/r2/O-1 baselines untouched."""
import json
import re
import subprocess

import pytest

from prelim import p10_report as p10
from prelim import r2_report as rep

REPO = rep.REPO
CLOSURE_ROOT = REPO / rep.CLOSURE_ROOT
LOFT_DIR = REPO / rep.CLOSURE_LOFT_DIR
LOFT = REPO / rep.CLOSURE_LOFT
FIGURES = REPO / rep.CLOSURE_FIGURES
REPORT = REPO / rep.CLOSURE_REPORT
GATEC = REPO / rep.CLOSURE_GATEC
FIGURE_NAMES = ("perspective", "top", "side", "front", "arrangement")
UNCERTAINTY_SETS = ("box", "budgeted_gamma_5", "budgeted_gamma_8", "ellipsoid_r_2", "ellipsoid_r_3")
PROTECTED_PATHS = (
    "data/task12/ledger_r2.yaml",
    "data/task12/pd_gatec_outcome.yaml",
    "data/task12/pd_p10_dispositions.yaml",
    "data/task12/o1_su2_polar_validation.yaml",
    "runs/t12_o1_val",
    "runs/task12/pd/2026-12-27/r2_closure",
)


@pytest.fixture(scope="module")
def CR():
    cr = rep.closure_rulings()
    assert cr is not None
    return cr


@pytest.fixture(scope="module")
def F():
    return rep.facts(root=rep.CLOSURE_ROOT)


# ---- 1. data/task12/pd_r2_closure_rulings.yaml structure & honesty ---------------------------------------------------
def test_closure_rulings_contains_pd37_to_pd40_with_owner_ruling_metadata(CR):
    expected = ["PD-37", "PD-38", "PD-39", "PD-40"]
    assert [r["decision"] for r in CR["rulings"]] == expected
    for r in CR["rulings"]:
        assert r["item"] and r["ruling"] and r["on_r2"], r

    assert [d["id"] for d in CR["decisions"]] == expected
    for d in CR["decisions"]:
        assert d["kind"] == "owner ruling" and d["what"] and d["cost"], d


def test_closure_rulings_paths_exist_on_disk(CR):
    rc = CR["r2_closure"]
    path_keys = (
        "closure_report",
        "decision_study_report",
        "o1_baseline_report",
        "o1_diag_v2_report",
        "o1_diag_v2_summary",
        "o1_validation_spec",
        "independent_review",
        "risk_retirement_report",
        "risk_checks_record",
        "gatea_clean_record",
        "requirement_r2_corrected",
    )
    for key in path_keys:
        assert key in rc and (REPO / rc[key]).exists(), (key, rc.get(key))
    for key, val in rc.items():
        if isinstance(val, str) and "/" in val:
            assert (REPO / val).exists(), (key, val)


def test_closure_rulings_words_carry_no_number_of_the_aircraft(CR):
    """Costs and disposition updates are words: a decimal number there would be a result typed by hand."""
    def words(text):
        return re.sub(r"Table \d+\.\d+", "Table", text or "")

    for d in CR["decisions"]:
        assert not re.search(r"\d\.\d", words(d["cost"])), d
    for c in CR["changes_to_dispositions"]:
        assert not re.search(r"\d\.\d", words(c["words"])), c


# ---- 2. docs/specs/00_decisions.md -----------------------------------------------------------------------------------
def test_decisions_doc_records_pd38_pd39_and_pd40():
    text = (REPO / p10.DECISIONS).read_text(encoding="utf-8")
    assert "**PD-38" in text and "**PD-39" in text and "**PD-40" in text


# ---- 3. Clean-tree r2 loft record ------------------------------------------------------------------------------------
def test_r2_loft_record_is_from_clean_tree_and_passes_wetted_check():
    for fname in ("loft.json", "loft.stl", "loft.log"):
        assert (LOFT_DIR / fname).exists(), fname
    lo = json.loads(LOFT.read_text(encoding="utf-8"))
    expected_design = "runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json"
    assert lo["inputs"]["git_dirty"] is False
    assert lo["inputs"]["tree_unchanged_during_run"] is True
    assert lo["inputs"]["design"] == expected_design
    assert lo["inputs"]["design_sha256"] == p10.sha256(expected_design)
    assert lo["stl"]["sha256"] == p10.sha256(rep.CLOSURE_LOFT_DIR + "/loft.stl")
    assert lo["wetted_check"]["verdict"] == "pass"
    assert lo["wetted_check"]["worst_relative_difference"] <= 1e-9


# ---- 4. Rendered figures and sidecar JSONs ---------------------------------------------------------------------------
def test_r2_rendered_figures_and_sidecars_match_loft():
    lo = json.loads(LOFT.read_text(encoding="utf-8"))
    loft_sha = p10.sha256(rep.CLOSURE_LOFT)
    stl_sha = lo["stl"]["sha256"]
    for name in FIGURE_NAMES:
        png = FIGURES / f"{name}.png"
        side_path = FIGURES / f"{name}.json"
        assert png.exists() and side_path.exists(), name
        assert png.stat().st_size > 10 * 1024, (name, png.stat().st_size)
        side = json.loads(side_path.read_text(encoding="utf-8"))
        assert side["record"] == rep.CLOSURE_LOFT, name
        assert side["stl_sha256"] == stl_sha, name
        assert side["loft_json_sha256"] == loft_sha, name
        assert side["label"] == p10.RENDER_LABEL, name


# ---- 5. prelim.r2_report facts, checklist, and honesty ---------------------------------------------------------------
def test_closure_facts_match_records(F):
    design = json.loads((CLOSURE_ROOT / "pass3/r2/design_pusher.json").read_text(encoding="utf-8"))
    cand = json.loads((CLOSURE_ROOT / "pass3/r2/robust_candidate.json").read_text(encoding="utf-8"))
    rob = json.loads((CLOSURE_ROOT / "robustness/robustness.json").read_text(encoding="utf-8"))
    assert F["d2"]["W0_lb"] == design["W0_lb"]
    assert F["c2"]["L_sized_h"] == cand["L_sized_h"]
    assert F["ruling_set"] == "ellipsoid_r_3"
    assert F["hh"] == rob["info_gap"]["h_hat"]


def test_closure_checklist_c1_to_c14_and_honesty(F):
    C = rep.checklist(F, include_closure=True)
    assert [c[0] for c in C] == [f"C{k}" for k in range(1, 15)]
    by = {c[0]: c for c in C}

    rob = json.loads((CLOSURE_ROOT / "robustness/robustness.json").read_text(encoding="utf-8"))
    ell_h = f"{rob['sets']['ellipsoid_r_3']['R5_guarantee_h_hat']:.4f}"
    box_h = f"{rob['sets']['box']['R5_guarantee_h_hat']:.4f}"
    assert ell_h == "1.0449" and box_h == "0.8008"
    assert by["C10"][2] == "yes"
    assert "ellipsoid_r_3" in by["C10"][3] and ell_h in by["C10"][3]
    assert "box" in by["C10"][3] and box_h in by["C10"][3]
    assert "PD-40" in by["C10"][3]

    d2 = json.loads((REPO / rep.O1_DIAG_V2_SUMMARY).read_text(encoding="utf-8"))
    pol = d2["polar_re6m_exit0_diagnostic"]
    clm = pol["cl_max"]
    ref = pol["measured_reference"]
    strict = {r["row"]: r for r in d2["mesh_check_sst_strict"]}
    m0_cd = strict["mesh, cd at 0 deg, medium against fine"]["deviation"]
    m8_cd = strict["mesh, cd at 8 deg, medium against fine"]["deviation"]
    s04 = pol["slope_0_4_deg"]["slope_rel_err_vs_set1"]
    s048 = pol["slope_0_4_8_deg"]["slope_rel_err_vs_set1"]
    o1_tokens = (
        "PD-39",
        f"{d2['n_kept']}/{d2['n_recorded']}",
        f"{d2['n_y_plus_populated']}/{d2['n_exit0_result_json']}",
        f"{100 * s04:+.2f} %",
        f"{100 * s048:+.2f} %",
        f"{100 * m8_cd:+.2f} %",
        f"{100 * m0_cd:+.2f} %",
        f"{clm['cl_max']:.4f}",
        f"{ref['smooth_set2_cl_max']:.4f}",
    )
    for cid in ("C7", "C13"):
        for token in o1_tokens:
            assert token in by[cid][3], (cid, token)
    assert "PD-40" in by["C13"][3]

    aud = rep.closure_records_audit(rep.CLOSURE_ROOT)
    assert len(aud["ellipsoid_closure_partial"]) == 8
    assert "documented partial metadata on 8 r2_ellipsoid_closure.py files" in by["C14"][2]
    assert "AC-4" in by["C14"][3] and "PD-40" in by["C14"][3]


def test_closure_report_includes_uncertainty_table_figures_rulings_and_consistency_note():
    text = rep.report_text(closure=True)
    assert "Uncertainty-set comparison on r2" in text
    for sname in UNCERTAINTY_SETS:
        assert f"`{sname}`" in text, sname
    stem = rep.CLOSURE_FIGURES.split("/")[-1]
    for name in FIGURE_NAMES:
        assert f"figures/{stem}/{name}.png)" in text, name
    assert "PD-38" in text and "PD-39" in text and "PD-40" in text
    cs = json.loads((CLOSURE_ROOT / "closure_state.json").read_text(encoding="utf-8"))
    assert "closure_state.json" in text
    for warning in cs["r2_consistency_warnings"]:
        assert warning in text


def test_ac2_clean_multiset_gatea_record_and_ac4_labels():
    ga = json.loads((REPO / rep.CLOSURE_GATEA_CLEAN).read_text(encoding="utf-8"))
    assert len(ga["items"]) == 12
    assert [x["id"] for x in ga["items"] if x.get("read_error")] == []
    a1 = {v["name"]: v["value"] for v in next(x for x in ga["items"] if x["id"] == "A1")["values"]}
    a7 = {v["name"]: v["value"] for v in next(x for x in ga["items"] if x["id"] == "A7")["values"]}
    assert a1["R5 guarantee horizon (ellipsoid_r_3)"] == pytest.approx(1.044921875)
    assert a1["R5 guarantee horizon (box)"] == pytest.approx(0.80078125)
    assert a7["info-gap variables"] == 62
    assert a7["info-gap ruling set"] == "ellipsoid_r_3"
    assert a7["info-gap sets evaluated"] == 5

    req_txt = (REPO / rep.CLOSURE_REQ_R2).read_text(encoding="utf-8")
    assert req_txt.splitlines()[0] == "# Envelope protection requirement, W/S 13, A 7 design r2 (Task 12 preliminary design P8)"
    assert "the r1 value" not in req_txt

    for doc in (REPORT, GATEC):
        txt = doc.read_text(encoding="utf-8")
        assert "not re-run on r1" not in txt, doc
        assert "r1 changes neither" not in txt, doc
        assert "All from clean trees" not in txt, doc


# ---- 6. Byte-for-byte reproducibility --------------------------------------------------------------------------------
def test_closure_report_and_gatec_brief_are_reproducible_byte_for_byte():
    assert REPORT.read_text(encoding="utf-8") == rep.report_text(closure=True)
    assert GATEC.read_text(encoding="utf-8") == rep.gatec_text(closure=True)


# ---- 7. Non-destructive invariant ------------------------------------------------------------------------------------
def test_prior_r1_r2_and_o1_records_are_clean_in_git_status():
    res = subprocess.run(
        ["git", "status", "--porcelain", "--", *PROTECTED_PATHS],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    )
    assert res.stdout.strip() == "", res.stdout
