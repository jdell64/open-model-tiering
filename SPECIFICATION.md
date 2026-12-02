# Open Model Tiering (OMT) Specification

- **Specification Version:** `0.1.0`
- **Status:** Provisional Open Standard (pending methodology validation and community feedback)
- **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

## 1. Purpose & Scope

Open Model Tiering (OMT) defines a vendor-neutral, deterministic standard for classifying AI models into four universally recognizable capability tiers. OMT enables model routers, agent orchestrators, AI gateways, and enterprise procurement workflows to reference stable capability tiers rather than hardcoding provider-specific model names.

OMT standardizes the **classification vocabulary and deterministic partitioning rules**. It does **not** define a new intelligence benchmark, run model inference, or assign subjective tiers.

---

## 2. Tier Definitions

The OMT tier identifiers and names are **permanent** and MUST remain stable across methodology versions:

| Tier ID | Tier Name | Slug | Explanatory Description |
|---|---|---|---|
| `T1` | `Lite` | `lite` | Lower-capability models suitable for simple tasks and delegation |
| `T2` | `Core` | `core` | Capable general-purpose models suitable for everyday workloads |
| `T3` | `Flagship` | `flagship` | High-capability models suitable for complex professional workloads |
| `T4` | `Apex` | `apex` | Frontier models suitable for the most demanding workloads |

Models lacking sufficient verified evaluation evidence MUST be designated:

| Tier ID | Tier Name | Slug | Meaning |
|---|---|---|---|
| `Unrated` | `Unrated` | `unrated` | Insufficient independent evaluation data for classification |

Explanatory descriptions are informative only and MUST NOT be used as classification criteria.

---

## 3. Model Eligibility Requirements

A model entry is eligible for tier classification if and only if:
1. It has a unique, canonical identifier (`id`).
2. It has a non-null, finite numeric composite intelligence score from a qualifying independent evaluation source.
3. Its release date (ISO 8601 `YYYY-MM-DD`) is known when cohort windowing is active; models without a release date MAY still be classified against computed boundaries if permitted by the active methodology, or excluded from boundary fitting.

---

## 4. Independent Evaluation Source Requirements

A qualifying benchmark provider MUST:
1. Be organizationally independent of frontier model labs (no self-reported-only rankings).
2. Publish a documented, versioned composite capability methodology.
3. Expose machine-readable scores with explicit benchmark version identifiers and reference dates.
4. Permit attribution and, for public registry redistribution, grant compatible data licensing (e.g., CC BY 4.0 or explicit redistribution rights).

---

## 5. Model Versions & Reasoning Configurations

1. Distinct model versions (e.g., `gpt-6` vs. `gpt-6.2`) MUST be treated as separate classifiable entries.
2. Distinct **reasoning configurations** of the same base model (e.g., `default`, `low`, `medium`, `high`, `xhigh`, `max`) MUST be independently classifiable whenever the evaluation source reports separate scores for those configurations.
3. If an evaluation source does not specify a reasoning configuration, the registry entry MUST record `reasoning_effort: "default"` (or `null` when unknown).

---

## 6. Deterministic Classification Algorithm (`OMT v0.1.0`)

Two independent implementations given the exact same input dataset and `methodology/v0.1.0.json` configuration MUST produce **byte-identical tier assignments and boundaries**.

### 6.1 Active Cohort Selection (Boundary Fitting Pool)

To prevent obsolete historical models from distorting current capability boundaries:
1. Given reference date $D_{\text{ref}}$ (`YYYY-MM-DD`) and `cohort_window_days = 365`:
   - Select all eligible models whose `release_date >= D_ref - 365 days` and `release_date <= D_ref`.
2. If the cohort size is less than `min_cohort_size` (`24`), fall back to the full eligible model set.
3. Sort the cohort scores $x_0 \le x_1 \le \dots \le x_{n-1}$ in ascending order.

### 6.2 Exact 1D Optimal K-Means (Jenks Natural Breaks)

Partition the sorted cohort scores into $k = 4$ contiguous clusters minimizing total Within-Cluster Sum of Squares (WCSS):

$$\text{WCSS} = \sum_{c=1}^{k} \sum_{x \in C_c} (x - \mu_c)^2$$

Implementations MUST use exact dynamic programming (Bellman 1973 / Wang & Song 2011) rather than heuristic iterative K-Means:
- **Cost function:** $\text{SSE}(i, j) = \sum_{m=i}^{j} x_m^2 - \frac{(\sum_{m=i}^{j} x_m)^2}{j - i + 1}$, clamped to $\ge 0.0$ for floating-point safety.
- **Canonical tie-breaking:** When scanning candidate split indices $i \in [c - 1, j - 1]$ in ascending order, update the optimum **only on strict inequality** (`cost < best_cost`). This guarantees deterministic split selection on ties.
- **Boundaries:** Let $C_0, C_1, C_2, C_3$ be the 4 ordered clusters from lowest to highest score. The three scalar boundaries $b_1, b_2, b_3$ are:
  $$b_m = \frac{\max(C_{m-1}) + \min(C_m)}{2}, \quad m \in \{1, 2, 3\}$$

### 6.3 Tier Assignment

Every eligible model with score $s$ (both within and outside the active cohort window) is assigned to a tier using half-open intervals:
- `T1` (`Lite`): $s < b_1$
- `T2` (`Core`): $b_1 \le s < b_2$
- `T3` (`Flagship`): $b_2 \le s < b_3$
- `T4` (`Apex`): $s \ge b_3$

---

## 7. Missing Data & `Unrated` Designation

- If a model has no valid numeric score in the active benchmark snapshot, or fails schema validation, it MUST be assigned `tier_id: "Unrated"`, `tier_name: "Unrated"`.
- Implementations MUST NOT impute, interpolate, or estimate missing scores from parameter counts, pricing, or provider reputation.

---

## 8. Boundary Uncertainty

- When the evaluation source provides a confidence interval `[ci_low, ci_high]`, an entry MUST set `boundary_uncertain: true` if `tier(ci_low) != tier(ci_high)`.
- When confidence intervals are unavailable, `boundary_uncertain: true` MUST be set if $\min_{m \in \{1,2,3\}} |s - b_m| \le \text{uncertainty\_margin}$ (defined in the methodology config, or `0.0` if disabled).
- `boundary_uncertain` is informational and MUST NOT alter the deterministic point-estimate tier assignment.

---

## 9. Benchmark Version Compatibility

1. Every registry entry MUST record `benchmark_source` and `benchmark_version`.
2. Scores from incompatible major benchmark versions (e.g., Intelligence Index v4 vs. v5) MUST NOT be mixed within a single clustering run.
3. When a provider releases a new major benchmark version, a new historical snapshot SHOULD be created with the updated `benchmark_version` clearly recorded.

---

## 10. Refresh Schedule & Historical Retention

1. **Scheduled Recalculation:** Official registry boundaries MUST be recalculated on a fixed **monthly schedule** (1st day of each month at `00:00 UTC`), rather than shifting unpredictably on every model release.
2. **Immutable History:** Each official classification run MUST be preserved as an immutable snapshot in `data/history/YYYY-MM-DD.json`. Existing historical snapshots MUST NEVER be silently overwritten.
3. **Failure Handling:** If data ingestion or validation fails during a scheduled run, the existing `data/models.json` MUST remain untouched and the failure MUST be surfaced explicitly.

---

## 11. Methodology Versioning

Methodology configurations follow Semantic Versioning (`MAJOR.MINOR.PATCH`):
- **MAJOR:** Changes to $k$, clustering objective, cohort windowing rules, or tier assignment semantics.
- **MINOR:** Backward-compatible additions (e.g., new uncertainty metadata fields or provider parameters).
- **PATCH:** Clarifications or bug fixes that do not alter boundary math.

---

## 12. Governance & Amendment Process

Amendments to this specification and `methodology/` definitions are governed by `GOVERNANCE.md`. Material methodology changes require an RFC, reproducible backtest evidence, and maintainer sign-off prior to release.
