# Project Constitution — `ai-engineering` (`aerothermal`)

**Version:** 1.0.0  
**Effective Date:** 2026-12-27  
**Harmonized With:** `CLAUDE.md`, `docs/specs/00_decisions.md`, `docs/specs/01_interfaces.md`

---

## Core Mission

This repository embodies a single engineering standard: **"a physics-ML engineer who automates his own workflow."** Physics, numerical verification, and calibrated statistics are the substance; the agent/MCP layer is a thin, gated, auditable interface over validated tools.

---

## Non-Negotiable Principles

### Article I — Scientific Integrity & Open Provenance
1. **Open sources only:** Use exclusively open data, published correlations, and open-source solvers. Never commit secrets, tokens, personal data, or non-public material.
2. **No invented numbers:** Every reported metric, figure, and claim must trace directly to a committed run record under `runs/` or a verified unit test. Unrun experiments must be stated as unrun.
3. **Validation before ML:** Analytic and benchmark validation gates precede surrogate training and optimization. Failed validations are recorded verbatim and never tuned away.
4. **Honest baseline comparisons:** Active learning, multi-fidelity models, and accelerated optimization must be compared against simple baselines (random, LHS, single-level, nominal) and reported faithfully—including null or negative results.

### Article II — Deterministic, Gated Automation
5. **The LLM never chooses sampling points:** Design tables, deterministic solvers, surrogates, and acquisition functions choose candidates; the agent only invokes typed, gated tools.
6. **Gate bad inputs before execution:** Strict Pydantic schemas, physics gates, mesh-quality gates, and SHA-256 content digests guard every submission and ingestion boundary.
7. **Immutable historical records & backwards-compatible hashes:** Existing committed files under `runs/`, git history, and canonical `case_id` / `config_sha256` / `mesh_fingerprint` derivations MUST NOT be altered or invalidated. New features default to legacy behavior unless explicitly opted in.

### Article III — Explainable, Maintainable Software Architecture
8. **Clear over clever:** Every module must remain clean, modular, and explainable line by line. Avoid heavy opaque frameworks when a short, tested function suffices.
9. **No global state mutation:** Dependency injection (explicit hooks, callbacks, state dataclasses) MUST be used instead of runtime monkey-patching of module or class private attributes.
10. **Single source of truth:** Physical constants live in `physics/constants.py` or versioned YAML ledgers; geometry/state shared across disciplines must flow from one immutable representation rather than duplicated re-computations.

### Article IV — Verification, CI & Model-Tier Governance
11. **Zero silent regressions:** All code changes must pass `ruff check .` with zero errors and pass `pytest` without requiring external solvers (`SU2`, `OpenVSP`) or optional presentation libraries (`python-pptx`) to be installed.
12. **Right-sized model allocation:**
    - **High-reasoning / Main model (Pro / Inherit):** Constitution, specifications, architectural design, physics/UQ mathematics, safety-critical diffs, and final independent review.
    - **Mid-tier model (`flash`):** Well-specified module implementation, refactors, and unit tests from explicit specs.
    - **Lightweight model (`flash_lite`):** Mechanical lint cleanups, documentation synchronization, YAML/CI scaffolding, and `.gitattributes`/`.gitignore` updates.
13. **Commit discipline:** Do not commit automatically unless explicitly requested by the repository owner; keep the working tree clean, verified, and review-ready.
