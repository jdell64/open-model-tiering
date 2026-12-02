# Open Model Tiering (OMT) — Implementation Plan

## Project Goal

Establish **Open Model Tiering (OMT)** as a **provisional open standard (`v0.1.0`)** for classifying AI models into four capability tiers (`T1` Lite, `T2` Core, `T3` Flagship, `T4` Apex) using independently published evaluation data, a formal specification, a minimal-dependency Python reference implementation, a static public website, and automated GitHub Actions pipelines — operating indefinitely with zero recurring infrastructure or data acquisition costs.

**Primary Acceptance Criterion:** Two independent implementations given the same published evaluation data and methodology configuration MUST produce identical classifications.

---

## Phased Milestones & Acceptance Criteria

### Milestone 0: Repository Initialization & Planning
- **Deliverables:**
  - Verify name availability (`open-model-tiering` on GitHub and PyPI).
  - Initialize Git repository and public GitHub remote (`jdell64/open-model-tiering`).
  - Author `IMPLEMENTATION_PLAN.md` and `.gitignore`.
- **Acceptance Criteria:**
  - Name availability verified.
  - Repository initialized with clean initial commit.

### Milestone 1: Phase 1 — Research & Methodology Selection
- **Deliverables:**
  - `research/provider_evaluation.md`: Assessment of independent evaluation providers (Artificial Analysis, Epoch AI ECI, LiveBench, LMArena, Hugging Face Open LLM Leaderboard) covering APIs, methodologies, historical coverage, rate limits, costs, and redistribution licenses.
  - `research/backtest.py`: Reproducible backtesting script evaluating 1D deterministic clustering algorithms (Jenks Natural Breaks / Optimal 1D K-Means via Bellman DP, Equal-Interval, Quantile/Percentile, and Unbounded/Gap-based variants) on real public evaluation data.
  - `research/clustering_analysis.md`: Empirical findings on cluster validity (silhouette, GVF, WCSS), classification stability across rolling time windows, outlier sensitivity, benchmark saturation/scale drift, and recommendation for the provisional OMT v0.1.0 methodology.
- **Acceptance Criteria:**
  - Findings are grounded in real evaluation data (no fabricated scores).
  - Clustering algorithm choice is empirically justified, including explicit assessment of whether 4 clusters are meaningful and stable.
  - Zero-cost, open-licensed primary data sourcing (Epoch ECI, CC BY 4.0) is established with no API key blockers.

### Milestone 2: Phase 2 — Open Specification & Governance
- **Deliverables:**
  - `LICENSE` (MIT for code, CC BY 4.0 note for specification) and `SPECIFICATION_LICENSE` (CC BY 4.0).
  - `SPECIFICATION.md` (OMT Provisional Specification v0.1.0): Tier definitions, model eligibility, independent source requirements, deterministic classification algorithm, `Unrated` designation, reasoning configuration handling, benchmark version compatibility, refresh schedule, historical retention, methodology versioning, boundary uncertainty handling, and amendment process.
  - `GOVERNANCE.md` & `CONTRIBUTING.md`.
  - `methodology/v0.1.0.json`: Machine-readable methodology configuration.
- **Acceptance Criteria:**
  - Specification is unambiguous enough for two independent implementations to yield identical outputs.
  - Terminology (`T1`/`Lite`, `T2`/`Core`, `T3`/`Flagship`, `T4`/`Apex`, `Unrated`) is decoupled from methodology version changes.

### Milestone 3: Phase 3 — Python Reference Implementation
- **Deliverables:**
  - `pyproject.toml` (minimal dependencies; pure-Python standard library core where possible).
  - `schemas/model-registry.schema.json` & `schemas/methodology.schema.json`.
  - `src/omt/`:
    - `providers/base.py`: Pluggable `BenchmarkProvider` interface.
    - `providers/artificial_analysis.py`: Artificial Analysis Data API v2 provider (with attribution & API key support).
    - `providers/epoch_eci.py`: Epoch Capabilities Index (ECI) CC BY 4.0 provider (zero-key open baseline).
    - `classifier.py`: Exact deterministic 1D optimal K-means / Jenks DP implementation + boundary uncertainty & `Unrated` handling.
    - `registry.py`: Ingestion, validation, registry generation (`data/models.json`), and immutable historical snapshots (`data/history/`).
    - `cli.py`: `omt` CLI (`update`, `classify`, `validate`, `list`, `show`).
  - `tests/`: Comprehensive unit and integration tests (including determinism and cross-implementation test vectors).
  - Initial `data/models.json` and `data/history/` snapshot generated from real Epoch ECI data.
- **Acceptance Criteria:**
  - All unit and integration tests pass.
  - `omt update`, `omt classify`, `omt validate`, `omt list`, and `omt show` work end-to-end.
  - Registry validates cleanly against `schemas/model-registry.schema.json`.

### Milestone 4: Phase 4 — Public Static Website
- **Deliverables:**
  - `website/` (pure HTML/CSS/JS, zero backend, GitHub Pages ready):
    - Problem statement & standard overview.
    - Visual explanation of `T1`–`T4` + `Unrated`.
    - Searchable, filterable model registry loaded from `data/models.json`.
    - Classification methodology documentation & specification version history.
    - Benchmark source attribution & licensing notices.
    - Historical tier changes viewer.
    - Downloadable machine-readable registry & integration examples (orchestrator config, router config).
- **Acceptance Criteria:**
  - Renders cleanly and responsively without a build step or database.
  - Clearly distinguishes official, evidence-backed classifications from illustrative integration examples.

### Milestone 5: Phase 5 — GitHub Actions Automation & Documentation
- **Deliverables:**
  - `.github/workflows/ci.yml`: Run tests & schema validation on PRs and pushes.
  - `.github/workflows/update-registry.yml`: Scheduled monthly classification refresh using zero-key Epoch ECI data, validation, deterministic reclassification, immutable snapshot preservation, and safe failure handling without corrupting existing data.
  - `.github/workflows/pages.yml`: Deploy `website/` + `data/` to GitHub Pages.
  - `README.md`: Clear project overview, quickstart, CLI usage, and links to spec and website.
- **Acceptance Criteria:**
  - Workflows run green on GitHub Actions and Pages deploys live with zero recurring costs.
  - Historical snapshots are never silently overwritten.
