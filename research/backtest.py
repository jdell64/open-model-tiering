"""
Phase 1 Empirical Backtest for Open Model Tiering (OMT).

Downloads Epoch AI's CC BY 4.0 benchmark_data.zip (cached locally in research/cache/),
extracts epoch_capabilities_index/eci_scores.csv, and evaluates:
1. Score distribution & outlier characteristics.
2. Exact 1D Optimal K-Means / Jenks Natural Breaks for k = 2..6 (GVF, Silhouette, CH).
3. Comparison of Optimal 1D K-Means vs Equal-Interval vs Quantiles.
4. Outlier sensitivity (leave-top-N-out, leave-bottom-N-out).
5. Temporal stability across historical snapshots and rolling windows.
6. Confidence-interval boundary straddling rates.

Pure Python standard library implementation (no numpy/scipy required).
"""

from __future__ import annotations

import csv
import io
import json
import math
import statistics
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

DATA_URL = "https://epoch.ai/data/benchmark_data.zip"
CACHE_PATH = Path(__file__).parent / "cache" / "benchmark_data.zip"


@dataclass(frozen=True)
class ModelRecord:
    model: str
    display_name: str
    eci: float
    ci_low: float | None
    ci_high: float | None
    date: str
    organization: str
    accessibility: str


def load_eci_records() -> list[ModelRecord]:
    if not CACHE_PATH.exists():
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {DATA_URL} -> {CACHE_PATH} ...")
        with urllib.request.urlopen(DATA_URL, timeout=30) as resp:
            CACHE_PATH.write_bytes(resp.read())

    with zipfile.ZipFile(CACHE_PATH, "r") as zf:
        raw = zf.read("epoch_capabilities_index/eci_scores.csv").decode("utf-8")

    records: list[ModelRecord] = []
    reader = csv.DictReader(io.StringIO(raw))
    for row in reader:
        try:
            score = float(row["eci"])
        except (ValueError, TypeError):
            continue
        ci_low = float(row["eci_ci_low"]) if row.get("eci_ci_low") else None
        ci_high = float(row["eci_ci_high"]) if row.get("eci_ci_high") else None
        records.append(
            ModelRecord(
                model=row["Model"].strip(),
                display_name=row["Display name"].strip(),
                eci=score,
                ci_low=ci_low,
                ci_high=ci_high,
                date=row["date"].strip(),
                organization=row["Organization"].strip(),
                accessibility=row["Accessibility group"].strip(),
            )
        )
    return records


def optimal_1d_kmeans(sorted_values: Sequence[float], k: int) -> tuple[list[list[float]], list[float], float]:
    """
    Exact deterministic 1D K-Means (= Jenks Natural Breaks) via dynamic programming.

    Minimizes total Within-Cluster Sum of Squares (WCSS).
    Deterministic tie-breaking: strictly `<` when scanning split points from left to right
    (prefers earlier split on exact ties).

    Returns (clusters, boundaries, wcss) where `boundaries` has length k - 1
    and each boundary is the midpoint between max(cluster_i) and min(cluster_{i+1}).
    """
    n = len(sorted_values)
    if k <= 0 or k > n:
        raise ValueError(f"Invalid k={k} for n={n}")
    if k == 1:
        mean = sum(sorted_values) / n
        wcss = sum((x - mean) ** 2 for x in sorted_values)
        return [list(sorted_values)], [], wcss

    # Prefix sums for O(1) range WCSS queries
    prefix_sum = [0.0] * (n + 1)
    prefix_sq = [0.0] * (n + 1)
    for i, x in enumerate(sorted_values):
        prefix_sum[i + 1] = prefix_sum[i] + x
        prefix_sq[i + 1] = prefix_sq[i] + x * x

    def range_sse(i: int, j: int) -> float:
        """SSE for sorted_values[i..j] inclusive (0-indexed)."""
        length = j - i + 1
        s = prefix_sum[j + 1] - prefix_sum[i]
        sq = prefix_sq[j + 1] - prefix_sq[i]
        return max(0.0, sq - (s * s) / length)

    INF = float("inf")
    dp = [[INF] * n for _ in range(k)]
    back = [[0] * n for _ in range(k)]

    for j in range(n):
        dp[0][j] = range_sse(0, j)

    for c in range(1, k):
        for j in range(c, n):
            best_cost = INF
            best_split = c - 1
            for i in range(c - 1, j):
                cost = dp[c - 1][i] + range_sse(i + 1, j)
                if cost < best_cost:
                    best_cost = cost
                    best_split = i
            dp[c][j] = best_cost
            back[c][j] = best_split

    # Reconstruct clusters
    bounds_idx: list[tuple[int, int]] = []
    end = n - 1
    for c in range(k - 1, 0, -1):
        split = back[c][end]
        bounds_idx.append((split + 1, end))
        end = split
    bounds_idx.append((0, end))
    bounds_idx.reverse()

    clusters = [list(sorted_values[a : b + 1]) for a, b in bounds_idx]
    boundaries = [(clusters[i][-1] + clusters[i + 1][0]) / 2.0 for i in range(k - 1)]
    return clusters, boundaries, dp[k - 1][n - 1]


def equal_interval_classify(sorted_values: Sequence[float], k: int) -> tuple[list[list[float]], list[float]]:
    lo, hi = sorted_values[0], sorted_values[-1]
    step = (hi - lo) / k
    boundaries = [lo + step * i for i in range(1, k)]
    return assign_by_boundaries(sorted_values, boundaries), boundaries


def quantile_classify(sorted_values: Sequence[float], k: int) -> tuple[list[list[float]], list[float]]:
    n = len(sorted_values)
    boundaries = []
    for i in range(1, k):
        idx = (n * i) // k
        boundaries.append((sorted_values[idx - 1] + sorted_values[idx]) / 2.0)
    return assign_by_boundaries(sorted_values, boundaries), boundaries


def assign_by_boundaries(sorted_values: Sequence[float], boundaries: Sequence[float]) -> list[list[float]]:
    clusters: list[list[float]] = [[] for _ in range(len(boundaries) + 1)]
    for v in sorted_values:
        idx = 0
        for b in boundaries:
            if v >= b:
                idx += 1
        clusters[idx].append(v)
    return clusters


def cluster_metrics(clusters: list[list[float]]) -> dict[str, float]:
    all_vals = [v for c in clusters for v in c]
    n = len(all_vals)
    k = len(clusters)
    grand_mean = sum(all_vals) / n
    tss = sum((v - grand_mean) ** 2 for v in all_vals)
    wcss = 0.0
    bcss = 0.0
    for c in clusters:
        if not c:
            continue
        m = sum(c) / len(c)
        wcss += sum((v - m) ** 2 for v in c)
        bcss += len(c) * (m - grand_mean) ** 2
    gvf = 1.0 - (wcss / tss) if tss > 0 else 1.0
    ch = (bcss / (k - 1)) / (wcss / (n - k)) if (k > 1 and n > k and wcss > 0) else 0.0

    # Mean Silhouette Score (1D)
    sil_scores = []
    for ci, c in enumerate(clusters):
        for i, v in enumerate(c):
            if len(c) <= 1:
                sil_scores.append(0.0)
                continue
            a = sum(abs(v - u) for j, u in enumerate(c) if j != i) / (len(c) - 1)
            b = min(
                sum(abs(v - u) for u in other) / len(other)
                for cj, other in enumerate(clusters)
                if cj != ci and other
            )
            sil_scores.append((b - a) / max(a, b) if max(a, b) > 0 else 0.0)
    silhouette = sum(sil_scores) / len(sil_scores)
    return {"gvf": gvf, "wcss": wcss, "calinski_harabasz": ch, "silhouette": silhouette}


def assign_tier_idx(score: float, boundaries: Sequence[float]) -> int:
    idx = 0
    for b in boundaries:
        if score >= b:
            idx += 1
    return idx


def main() -> None:
    records = load_eci_records()
    scores = sorted(r.eci for r in records)
    n = len(scores)
    print(f"Loaded {n} models from Epoch Capabilities Index (ECI)")
    print(f"Date range: {min(r.date for r in records if r.date)} to {max(r.date for r in records if r.date)}")
    print(
        f"Score stats: min={scores[0]:.2f}, Q1={statistics.quantiles(scores, n=4)[0]:.2f}, "
        f"median={statistics.median(scores):.2f}, Q3={statistics.quantiles(scores, n=4)[2]:.2f}, "
        f"max={scores[-1]:.2f}, stdev={statistics.stdev(scores):.2f}"
    )

    # Top gaps in sorted scores
    gaps = [(scores[i + 1] - scores[i], scores[i], scores[i + 1]) for i in range(n - 1)]
    gaps.sort(reverse=True)
    print("\nTop 8 largest adjacent score gaps:")
    for g, a, b in gaps[:8]:
        print(f"  gap={g:.2f} between {a:.2f} and {b:.2f}")

    # Evaluate k = 2..6 with Optimal 1D K-Means
    print("\n=== Optimal 1D K-Means (Jenks) across k = 2..6 ===")
    for k in range(2, 7):
        clusters, boundaries, _ = optimal_1d_kmeans(scores, k)
        m = cluster_metrics(clusters)
        sizes = [len(c) for c in clusters]
        print(
            f"k={k}: GVF={m['gvf']:.4f}, Silhouette={m['silhouette']:.4f}, "
            f"CH={m['calinski_harabasz']:.1f}, sizes={sizes}, boundaries={[round(b, 2) for b in boundaries]}"
        )

    # Compare methods at k=4
    print("\n=== Method Comparison at k=4 ===")
    opt_c, opt_b, _ = optimal_1d_kmeans(scores, 4)
    eq_c, eq_b = equal_interval_classify(scores, 4)
    q_c, q_b = quantile_classify(scores, 4)
    for name, c, b in [
        ("Optimal 1D K-Means (Jenks)", opt_c, opt_b),
        ("Equal Interval", eq_c, eq_b),
        ("Quantile (Quartiles)", q_c, q_b),
    ]:
        m = cluster_metrics(c)
        print(
            f"{name:28s} | GVF={m['gvf']:.4f} Sil={m['silhouette']:.4f} CH={m['calinski_harabasz']:.1f} "
            f"sizes={[len(x) for x in c]} bounds={[round(x, 2) for x in b]}"
        )

    # Outlier sensitivity for k=4 Optimal 1D K-Means
    print("\n=== Outlier Sensitivity (k=4 Optimal 1D K-Means) ===")
    base_map = {r.model: assign_tier_idx(r.eci, opt_b) for r in records}
    for label, subset in [
        ("Drop top 1", sorted(records, key=lambda r: r.eci)[:-1]),
        ("Drop top 3", sorted(records, key=lambda r: r.eci)[:-3]),
        ("Drop bottom 3", sorted(records, key=lambda r: r.eci)[3:]),
        ("Drop bottom 5", sorted(records, key=lambda r: r.eci)[5:]),
    ]:
        sub_scores = sorted(r.eci for r in subset)
        _, sub_b, _ = optimal_1d_kmeans(sub_scores, 4)
        flips = sum(1 for r in subset if assign_tier_idx(r.eci, sub_b) != base_map[r.model])
        print(f"  {label:15s}: bounds={[round(x, 2) for x in sub_b]}, flips={flips}/{len(subset)} ({100*flips/len(subset):.1f}%)")

    # Temporal stability across cutoff dates
    print("\n=== Temporal Stability (Cumulative Snapshots) ===")
    cutoffs = ["2025-06-30", "2025-12-31", "2026-06-30", "2026-09-30", "2026-10-31", "2026-11-30"]
    prev_map: dict[str, int] | None = None
    prev_cutoff = ""
    for cutoff in cutoffs:
        sub = [r for r in records if r.date and r.date <= cutoff]
        sub_scores = sorted(r.eci for r in sub)
        _, sub_b, _ = optimal_1d_kmeans(sub_scores, 4)
        cur_map = {r.model: assign_tier_idx(r.eci, sub_b) for r in sub}
        if prev_map is not None:
            common = [m for m in prev_map if m in cur_map]
            changed = sum(1 for m in common if prev_map[m] != cur_map[m])
            print(
                f"  {cutoff} (n={len(sub):3d}): bounds={[round(x, 2) for x in sub_b]} | "
                f"changed vs {prev_cutoff}: {changed}/{len(common)} ({100*changed/len(common):.1f}%)"
            )
        else:
            print(f"  {cutoff} (n={len(sub):3d}): bounds={[round(x, 2) for x in sub_b]}")
        prev_map = cur_map
        prev_cutoff = cutoff

    # Confidence interval boundary straddling
    straddling = 0
    with_ci = 0
    for r in records:
        if r.ci_low is not None and r.ci_high is not None:
            with_ci += 1
            t_low = assign_tier_idx(r.ci_low, opt_b)
            t_high = assign_tier_idx(r.ci_high, opt_b)
            if t_low != t_high:
                straddling += 1
    print(f"\n=== Boundary Uncertainty (95% CI Straddling at k=4) ===")
    print(f"  Models with CI straddling a tier boundary: {straddling}/{with_ci} ({100*straddling/with_ci:.1f}%)")

    # Print sample models per tier (top 5 in each tier)
    print("\n=== Sample Models per Tier (k=4 Optimal 1D K-Means on Full ECI) ===")
    tiers = ["T1 (Lite)", "T2 (Core)", "T3 (Flagship)", "T4 (Apex)"]
    by_tier: list[list[ModelRecord]] = [[], [], [], []]
    for r in records:
        by_tier[assign_tier_idx(r.eci, opt_b)].append(r)
    for idx, tname in enumerate(tiers):
        group = sorted(by_tier[idx], key=lambda r: r.eci, reverse=True)
        print(f"  {tname} (n={len(group)}, range={group[-1].eci:.2f}..{group[0].eci:.2f}):")
        for r in group[:5]:
            print(f"    - {r.display_name} ({r.organization}, {r.date}): ECI={r.eci:.2f}")

    # Active Cohort Window comparison (18-month and 12-month)
    print("\n=== Active Cohort Window Comparison (k=4 Optimal 1D K-Means) ===")
    for label, min_date in [("Last 18m (since 2025-06-01)", "2025-06-01"), ("Last 12m (since 2025-12-01)", "2025-12-01")]:
        sub = [r for r in records if r.date and r.date >= min_date]
        sub_scores = sorted(r.eci for r in sub)
        c, b, _ = optimal_1d_kmeans(sub_scores, 4)
        m = cluster_metrics(c)
        _, b_drop3, _ = optimal_1d_kmeans(sub_scores[3:], 4)
        flips = sum(1 for r in sub[3:] if assign_tier_idx(r.eci, b_drop3) != assign_tier_idx(r.eci, b))
        print(
            f"\n{label} (n={len(sub)}): GVF={m['gvf']:.4f}, Sil={m['silhouette']:.4f}, "
            f"CH={m['calinski_harabasz']:.1f}, sizes={[len(x) for x in c]}, bounds={[round(x, 2) for x in b]}"
        )
        print(f"  Drop bottom 3 flips: {flips}/{len(sub)-3} ({100*flips/(len(sub)-3):.1f}%)")
        by_t: list[list[ModelRecord]] = [[], [], [], []]
        for r in sub:
            by_t[assign_tier_idx(r.eci, b)].append(r)
        for idx, tname in enumerate(tiers):
            group = sorted(by_t[idx], key=lambda r: r.eci, reverse=True)
            top3 = ", ".join(f"{x.display_name} ({x.eci:.1f})" for x in group[:3])
            print(f"  {tname} (n={len(group):2d}, {group[-1].eci:.1f}..{group[0].eci:.1f}): {top3}")


if __name__ == "__main__":
    main()
