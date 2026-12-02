# Phase 1: Independent Evaluation Provider Research

## 1. Objective

Identify one or more independently maintained, vendor-neutral composite intelligence benchmarks suitable for deterministic, automated classification under Open Model Tiering (OMT), while respecting API access constraints, rate limits, cost, historical coverage, and redistribution licensing.

---

## 2. Candidate Providers Evaluated

### 2.1 Artificial Analysis (Intelligence Index)

- **Overview:** Independent AI benchmarking and inference telemetry platform publishing the **Artificial Analysis Intelligence Index** (currently in the v5.x series, e.g., v5.0.2).
- **Composite Methodology:** Aggregates 9 evaluations across 4 equal pillars (25% each):
  1. *Knowledge Work (25%):* AA-Briefcase (15%), AutomationBench-AA (5%), GDP.pdf (5%).
  2. *Coding (25%):* FrontierCode-AA 2.0 (15%), Terminal-Bench 4.0/4.1 (10%).
  3. *General Knowledge & Reasoning (25%):* AA-Omniscience v1.1 (15%), HLE-Diamond (10%).
  4. *Science & Research (25%):* Terminal-Bench-Science (15%), CritPt v2 (10%).
  - Roughly 60% of the index uses private/held-out test sets to mitigate training contamination, and models are evaluated inside agentic harnesses with reasoning-effort variants tracked separately (e.g., Max, Xhigh, High).
- **API & Access:**
  - Endpoint: `https://artificialanalysis.ai/api/v2/language/models` (authenticated via `x-api-key` header).
  - Free tier: 100 requests/day (up to 200/day when signed in); exposes headline indices, median performance, and pricing. Historical series and percentiles require Pro/Commercial tiers.
- **Licensing & Redistribution Blocker:**
  - Free API terms require mandatory attribution (`https://artificialanalysis.ai/`) and **restrict usage to internal/non-redistributive use**. Publicly redistributing Artificial Analysis scores in an open-source GitHub registry (`data/models.json`) requires a **Commercial license/tier** or explicit written permission.
- **Assessment:** Excellent methodological fit (composite score, reasoning-configuration granularity, versioned index), **but cannot be used as the default unauthenticated CI/CD public registry source without an API key and redistribution rights.** Must be supported via a first-class pluggable provider (`ArtificialAnalysisProvider`) for organizations or deployments with an authorized key.

### 2.2 Epoch AI — Epoch Capabilities Index (ECI)

- **Overview:** Independent AI research institute maintaining the **Epoch Capabilities Index (ECI)**, a Bayesian Item Response Theory (IRT) / latent-capability composite score fitted across dozens of major benchmarks (GPQA Diamond, MATH Level 5, SWE-bench Verified, FrontierMath, HLE, Terminal-Bench, LiveBench, etc.).
- **API & Access:**
  - Direct public archive: `https://epoch.ai/data/benchmark_data.zip` (~2.36 MB, no API key required, no restrictive rate-limit key management).
  - Open-source pipeline: `github.com/epoch-research/eci-public`.
  - Includes `epoch_capabilities_index/eci_scores.csv` with 264+ models, 95% confidence intervals (`eci_ci_low`, `eci_ci_high`), release dates (`2023-02-24` to `2026-11-20`), organizations, and accessibility metadata.
- **Licensing & Redistribution:**
  - Published under **Creative Commons Attribution 4.0 (CC BY 4.0)**. Free to use, distribute, and reproduce in open registries (`data/models.json`) with attribution to Epoch AI (`https://epoch.ai/benchmarks`).
- **Assessment:** Ideal open-licensed baseline provider (`EpochECIProvider`) for OMT v1.0, enabling reproducible empirical backtesting, zero-key GitHub Actions automation, and legally clean public registry redistribution.

### 2.3 LiveBench (LiveBench 2.0)

- **Overview:** Contamination-free benchmark with regularly refreshed tasks and programmatic grading across coding, reasoning, data analysis, and long-horizon agentic work.
- **Access & License:** Codebase (`github.com/LiveBench/LiveBench`) is Apache 2.0; leaderboard snapshots are served as `table_<YYYY_MM_DD>.csv` and `categories_<YYYY_MM_DD>.json` on `livebench.ai`.
- **Assessment:** Strong secondary/future provider, though snapshot filenames rotate by date and core scored task sets are private.

### 2.4 LMArena (formerly LMSYS Chatbot Arena)

- **Overview:** Crowdsourced blind A/B human preference Elo ratings.
- **Assessment:** Measures *human conversational preference* rather than objective task capability; can favor verbosity/style over factual accuracy, and dataset redistribution has research-only restrictions. Not recommended as a primary OMT capability source.

### 2.5 Hugging Face Open LLM Leaderboard

- **Overview:** Community leaderboard evaluating open-weight models via `lm-evaluation-harness` (MIT).
- **Assessment:** Covers **only open-weight models**, excluding proprietary frontier models (OpenAI, Anthropic, Google), which violates OMT's vendor-neutral, industry-wide coverage requirement.

---

## 3. Recommendation

1. **Dual-Provider Pluggable Architecture:** Design OMT around a provider-agnostic `BenchmarkProvider` interface.
2. **Default Public Registry Source (OMT v1.0):** Use **Epoch Capabilities Index (ECI)** (`EpochECIProvider`) for the public, automated OMT registry because it is CC BY 4.0 licensed, requires no credentials, provides 95% confidence intervals for boundary uncertainty analysis, and spans 264+ proprietary and open-weight models.
3. **First-Class Enterprise/Opt-In Source:** Ship `ArtificialAnalysisProvider` supporting `ARTIFICIAL_ANALYSIS_API_KEY` so users with an Artificial Analysis Commercial/Pro/Internal key can run OMT directly against the Artificial Analysis Intelligence Index (including reasoning-effort configurations).
