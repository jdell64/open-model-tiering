"""Deterministic 1D classification engine for Open Model Tiering (OMT)."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Sequence

from omt.models import (
    ClassifiedModel,
    MethodologyConfig,
    RawEvaluationSnapshot,
    RawModelEvaluation,
    RegistryDocument,
)

SCHEMA_VERSION = "0.1.0"


def optimal_1d_kmeans(sorted_values: Sequence[float], k: int = 4) -> tuple[list[list[float]], list[float], float]:
    """
    Exact deterministic 1D K-Means (equivalent to Jenks Natural Breaks) via Bellman DP.

    Minimizes Within-Cluster Sum of Squares (WCSS) with strict `<` left-to-right
    tie-breaking as required by OMT Specification Section 6.2.

    Returns (clusters, boundaries, wcss).
    """
    n = len(sorted_values)
    if k <= 0 or k > n:
        raise ValueError(f"Cannot partition {n} values into k={k} clusters")
    if k == 1:
        mean = sum(sorted_values) / n
        wcss = sum((x - mean) ** 2 for x in sorted_values)
        return [list(sorted_values)], [], wcss

    prefix_sum = [0.0] * (n + 1)
    prefix_sq = [0.0] * (n + 1)
    for i, x in enumerate(sorted_values):
        prefix_sum[i + 1] = prefix_sum[i] + x
        prefix_sq[i + 1] = prefix_sq[i] + x * x

    def range_sse(i: int, j: int) -> float:
        length = j - i + 1
        s = prefix_sum[j + 1] - prefix_sum[i]
        sq = prefix_sq[j + 1] - prefix_sq[i]
        return max(0.0, sq - (s * s) / length)

    inf = float("inf")
    dp = [[inf] * n for _ in range(k)]
    back = [[0] * n for _ in range(k)]

    for j in range(n):
        dp[0][j] = range_sse(0, j)

    for c in range(1, k):
        for j in range(c, n):
            best_cost = inf
            best_split = c - 1
            for i in range(c - 1, j):
                cost = dp[c - 1][i] + range_sse(i + 1, j)
                if cost < best_cost:
                    best_cost = cost
                    best_split = i
            dp[c][j] = best_cost
            back[c][j] = best_split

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


def compute_quality_metrics(clusters: list[list[float]]) -> dict[str, float]:
    """Compute Goodness of Variance Fit (GVF) and mean 1D Silhouette score."""
    all_vals = [v for c in clusters for v in c]
    n = len(all_vals)
    if n == 0:
        return {"gvf": 0.0, "silhouette": 0.0}
    grand_mean = sum(all_vals) / n
    tss = sum((v - grand_mean) ** 2 for v in all_vals)
    wcss = 0.0
    for c in clusters:
        if not c:
            continue
        m = sum(c) / len(c)
        wcss += sum((v - m) ** 2 for v in c)
    gvf = 1.0 - (wcss / tss) if tss > 0 else 1.0

    sil_scores: list[float] = []
    for ci, c in enumerate(clusters):
        for i, v in enumerate(c):
            if len(c) <= 1:
                sil_scores.append(0.0)
                continue
            a = sum(abs(v - u) for j, u in enumerate(c) if j != i) / (len(c) - 1)
            other_dists = [
                sum(abs(v - u) for u in other) / len(other)
                for cj, other in enumerate(clusters)
                if cj != ci and other
            ]
            b = min(other_dists) if other_dists else 0.0
            denom = max(a, b)
            sil_scores.append((b - a) / denom if denom > 0 else 0.0)

    silhouette = sum(sil_scores) / len(sil_scores) if sil_scores else 0.0
    return {"gvf": round(gvf, 6), "silhouette": round(silhouette, 6)}


def _is_valid_score(score: float | None) -> bool:
    return score is not None and math.isfinite(score)


def _assign_tier_index(score: float, boundaries: Sequence[float]) -> int:
    idx = 0
    for b in boundaries:
        if score >= b:
            idx += 1
    return idx


def select_cohort(
    evaluations: Sequence[RawModelEvaluation],
    reference_date: date,
    window_days: int,
    min_cohort_size: int,
) -> tuple[list[RawModelEvaluation], str]:
    """
    Select eligible models within [reference_date - window_days, reference_date].
    Falls back to all eligible models if fewer than `min_cohort_size` match.
    """
    eligible = [e for e in evaluations if _is_valid_score(e.benchmark_score)]
    cutoff = reference_date - timedelta(days=window_days)
    cutoff_iso = cutoff.isoformat()
    ref_iso = reference_date.isoformat()

    cohort = [
        e
        for e in eligible
        if e.release_date is not None and cutoff_iso <= e.release_date <= ref_iso
    ]
    if len(cohort) >= min_cohort_size:
        return cohort, f"{cutoff_iso}..{ref_iso}"

    dates = [e.release_date for e in eligible if e.release_date]
    full_period = f"{min(dates)}..{ref_iso}" if dates else f"..{ref_iso}"
    return eligible, full_period


def classify_evaluations(
    snapshot: RawEvaluationSnapshot,
    methodology: MethodologyConfig,
    reference_date: str | None = None,
) -> RegistryDocument:
    """Classify all evaluations deterministically according to the OMT methodology."""
    if methodology.algorithm != "optimal_1d_kmeans":
        raise ValueError(f"Unsupported algorithm: {methodology.algorithm}")
    if methodology.k != len(methodology.tiers):
        raise ValueError("methodology.k must match len(methodology.tiers)")

    ref_date_str = reference_date or snapshot.fetched_at[:10]
    ref_date = date.fromisoformat(ref_date_str)

    cohort, reference_period = select_cohort(
        snapshot.evaluations,
        reference_date=ref_date,
        window_days=methodology.cohort_window_days,
        min_cohort_size=methodology.min_cohort_size,
    )
    if len(cohort) < methodology.k:
        raise ValueError(f"Need at least {methodology.k} eligible models to classify, got {len(cohort)}")

    cohort_scores = sorted(float(e.benchmark_score) for e in cohort if e.benchmark_score is not None)
    clusters, boundaries, _ = optimal_1d_kmeans(cohort_scores, k=methodology.k)
    metrics = compute_quality_metrics(clusters)

    classified: list[ClassifiedModel] = []
    # Sort deterministically by score descending (Unrated last), then by id ascending
    ordered_evals = sorted(
        snapshot.evaluations,
        key=lambda e: (
            0 if _is_valid_score(e.benchmark_score) else 1,
            -(e.benchmark_score or 0.0),
            e.id,
        ),
    )

    for ev in ordered_evals:
        if not _is_valid_score(ev.benchmark_score):
            tier_id = methodology.unrated.id
            tier_name = methodology.unrated.name
            ci_dict = None
            uncertain = True
        else:
            score = float(ev.benchmark_score)  # type: ignore[arg-type]
            tier_idx = _assign_tier_index(score, boundaries)
            tier_def = methodology.tiers[tier_idx]
            tier_id = tier_def.id
            tier_name = tier_def.name

            if ev.ci_low is not None and ev.ci_high is not None and math.isfinite(ev.ci_low) and math.isfinite(ev.ci_high):
                ci_dict = {"low": round(ev.ci_low, 4), "high": round(ev.ci_high, 4)}
                uncertain = _assign_tier_index(ev.ci_low, boundaries) != _assign_tier_index(ev.ci_high, boundaries)
            else:
                ci_dict = None
                margin = methodology.uncertainty_margin_fallback
                uncertain = any(abs(score - b) <= margin for b in boundaries)

        classified.append(
            ClassifiedModel(
                id=ev.id,
                provider=ev.provider,
                model_name=ev.model_name,
                model_version=ev.model_version,
                reasoning_configuration=ev.reasoning_configuration,
                tier_id=tier_id,
                tier_name=tier_name,
                benchmark_score=round(ev.benchmark_score, 4) if _is_valid_score(ev.benchmark_score) else None,  # type: ignore[arg-type]
                confidence_interval=ci_dict,
                boundary_uncertain=uncertain,
                benchmark_source=snapshot.benchmark_source,
                benchmark_version=snapshot.benchmark_version,
                methodology_version=methodology.methodology_version,
                classification_date=ref_date_str,
                reference_period=reference_period,
                release_date=ev.release_date,
                accessibility=ev.accessibility,
                source_url=ev.source_url,
            )
        )

    return RegistryDocument(
        schema_version=SCHEMA_VERSION,
        specification_version=methodology.specification_version,
        methodology_version=methodology.methodology_version,
        classification_date=ref_date_str,
        reference_period=reference_period,
        benchmark_source=snapshot.benchmark_source,
        benchmark_version=snapshot.benchmark_version,
        source_license=snapshot.source_license,
        source_attribution=snapshot.source_attribution,
        cohort_size=len(cohort),
        boundaries={
            "T1_T2": round(boundaries[0], 4),
            "T2_T3": round(boundaries[1], 4),
            "T3_T4": round(boundaries[2], 4),
        },
        quality_metrics=metrics,
        models=classified,
    )
