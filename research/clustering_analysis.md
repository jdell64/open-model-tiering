# Phase 1: Clustering & Methodology Analysis

## 1. Purpose

Evaluate deterministic one-dimensional clustering algorithms against real composite capability data (`epoch_capabilities_index/eci_scores.csv`, `n = 264` models spanning `2023-02-24` to `2026-11-20`) to determine:
1. Which deterministic 1D algorithm best partitions capability scores.
2. Whether four meaningful clusters (`T1`–`T4`) exist.
3. How sensitive classifications are to outliers, temporal drift, and benchmark uncertainty.

All metrics below are directly reproduced by running `python research/backtest.py`.

---

## 2. Dataset Characteristics (`eci_scores.csv`)

- **Total models:** 264
- **Date range:** `2023-02-24` to `2026-11-20`
- **Score summary:** `min = 50.44`, `Q1 = 117.45`, `median = 140.43`, `Q3 = 152.08`, `max = 172.87`, `stdev = 26.95`
- **Distribution shape:** Left-skewed with a sparse 2023 lower tail (`50.44` to `89.69`) containing the largest adjacent gaps (`6.50`, `5.78`, `4.52`, `3.66`), and a dense 2025–2026 upper region (`133` to `173`).

---

## 3. Mathematical Equivalence: Jenks Natural Breaks vs. Optimal 1D K-Means

In one dimension, **Jenks Natural Breaks** and **Optimal 1D K-Means** (Bellman dynamic programming, `Ckmeans.1d.dp`) minimize the exact same objective function: total **Within-Cluster Sum of Squares (WCSS)**, equivalently maximizing **Goodness of Variance Fit (GVF = 1 - WCSS / TSS)**.

Unlike heuristic iterative K-Means (Lloyd's algorithm), which depends on random initialization and can get trapped in local minima, exact 1D dynamic programming is:
- **Globally optimal** in $O(k \cdot n^2)$ time (sub-millisecond for $n \le 1000, k = 4$).
- **100% deterministic** when paired with a strict left-to-right `<` tie-breaking rule on split points and canonical sorting of input scores.

---

## 4. Empirical Findings on Full Dataset (`n = 264`)

### 4.1 Cluster Count (`k = 2..6`) via Optimal 1D K-Means

| `k` | GVF | Silhouette | Calinski-Harabasz | Cluster Sizes | Boundaries |
|---|---|---|---|---|---|
| 2 | 0.7187 | 0.6499 | 669.5 | `[73, 191]` | `[120.35]` |
| 3 | 0.8656 | 0.5793 | 840.5 | `[47, 78, 139]` | `[104.72, 138.17]` |
| **4** | **0.9190** | **0.5384** | **982.7** | **`[28, 49, 89, 98]`** | **`[91.84, 122.02, 145.81]`** |
| 5 | 0.9502 | 0.5595 | 1236.1 | `[19, 32, 51, 83, 79]` | `[81.04, 108.5, 131.4, 149.57]` |
| 6 | 0.9645 | 0.5487 | 1401.1 | `[19, 28, 32, 46, 75, 64]` | `[81.04, 104.72, 123.42, 138.17, 152.44]` |

- `k = 4` achieves **GVF = 0.9190** (explaining 91.9% of variance) and **Silhouette = 0.5384** (indicating genuine structure rather than arbitrary slicing).
- **Method Comparison at `k = 4`:** Optimal 1D K-Means (`GVF = 0.9190`, `CH = 982.7`) outperforms both Equal Interval (`GVF = 0.9090`, `CH = 866.1`) and Quantiles/Quartiles (`GVF = 0.8688`, `CH = 573.8`, `Sil = 0.4881`).

### 4.2 Failure Mode of Unwindowed Historical Pooling

Clustering all 264 historical models (2023–2026) together exhibits two severe pathologies:
1. **Top-Tier Inflation:** `T4 (Apex)` absorbs **98 models (37.1%)**, including mid-2025/early-2026 budget models, because 2023 models (`50.44`–`91.31`) anchor `T1 (Lite)` in 2023.
2. **Extreme Lower-Tail Outlier Sensitivity:** Removing just the **bottom 3** 2023 models causes **52/261 (19.9%)** of all models to flip tiers (`23.9%` when dropping bottom 5).

---

## 5. Active Cohort Windowing Analysis

To prevent obsolete 2023–2024 models from distorting current capability boundaries, we evaluated fitting `k = 4` Optimal 1D K-Means on a **rolling active cohort window** (models released within the trailing 12 or 18 months), then classifying all models against those boundaries:

| Cohort Window | `n` | GVF | Silhouette | Cluster Sizes (`T1..T4`) | Boundaries | Drop-Bottom-3 Flips |
|---|---|---|---|---|---|---|
| Full History (2023–2026) | 264 | 0.9190 | 0.5384 | `[28, 49, 89, 98]` | `[91.84, 122.02, 145.81]` | **19.9%** (52/261) |
| Trailing 18 Months (`>= 2025-06-01`) | 129 | 0.9101 | 0.5489 | `[32, 39, 40, 18]` | `[145.81, 153.31, 162.18]` | **4.0%** (5/126) |
| **Trailing 12 Months (`>= 2025-12-01`)** | **100** | **0.9191** | **0.5483** | **`[25, 28, 31, 16]`** | **`[149.13, 155.63, 163.16]`** | **1.0%** (1/97) |

### Key Observations on the 12-Month Active Cohort
- **Outlier stability improves 20x:** Dropping the bottom 3 models flips only **1/97 (1.0%)** vs. 19.9% on the full history.
- **Natural pyramid structure:** `T4 (Apex)` is selective (`16` models, `163.5..172.9`, e.g., `Claude Fable 5.2`, `Gemini 4 Neon`, `GPT-6.2 Astra`), `T3 (Flagship)` holds `31` models (`155.8..162.8`), `T2 (Core)` holds `28` models (`149.4..155.4`), and `T1 (Lite)` holds `25` models (`139.5..148.9`), with older legacy models naturally mapping to `T1 (Lite)` as industry capabilities advance.
- **Cluster validity:** `GVF = 0.9191` and `Silhouette = 0.5483` confirm that four well-separated capability regimes exist in the active 12-month cohort.

---

## 6. Boundary Uncertainty & Refresh Cadence

- **Confidence Interval Straddling:** On the full dataset, **68/262 (26.0%)** of models have a 95% confidence interval `[ci_low, ci_high]` that straddles a tier boundary. OMT should therefore record a `boundary_uncertain` flag (or `confidence_interval` metadata) when a model's CI crosses a tier threshold, without altering deterministic point-estimate assignment.
- **Temporal Drift & Scheduled Refresh:** Cumulative snapshots show up to 12.5%–24.1% tier movement across major release waves. Recalculating boundaries on a **fixed monthly schedule** (e.g., 1st of each month UTC) prevents unpredictable day-to-day boundary jitter while keeping tiers aligned with frontier progress.

---

## 7. Recommended Methodology (Provisional `OMT v0.1.0`)

1. **Algorithm:** Exact Deterministic 1D Optimal K-Means (Jenks Natural Breaks) via Bellman Dynamic Programming with `k = 4` and strict `<` left-to-right tie-breaking.
2. **Cohort Window:** Fit tier boundaries on eligible models released within a **trailing 365-day active cohort window** (falling back to the full eligible set only if fewer than `min_cohort_size = 24` models exist in the window), then classify all eligible models against those boundaries.
3. **Missing Data:** Models lacking a valid score from the active benchmark source are designated **`Unrated`**, never estimated.
4. **Boundary Uncertainty:** Flag `boundary_uncertain: true` whenever `[ci_low, ci_high]` straddles a tier boundary (or when `|score - boundary| <= margin` if CIs are unavailable).
5. **Refresh Schedule:** Monthly boundary recalculation on the 1st of each month (UTC), preserving immutable historical snapshots.
