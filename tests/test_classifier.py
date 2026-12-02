"""Unit tests for the deterministic OMT classification engine."""

from __future__ import annotations

import itertools
from pathlib import Path

from omt.classifier import classify_evaluations, optimal_1d_kmeans
from omt.models import MethodologyConfig, RawEvaluationSnapshot, RawModelEvaluation

METHODOLOGY_PATH = Path(__file__).resolve().parent.parent / "methodology" / "v1.0.0.json"


def _brute_force_1d_wcss(values: list[float], k: int) -> float:
    n = len(values)
    best = float("inf")
    for splits in itertools.combinations(range(1, n), k - 1):
        pts = (0, *splits, n)
        wcss = 0.0
        for a, b in zip(pts, pts[1:]):
            seg = values[a:b]
            mean = sum(seg) / len(seg)
            wcss += sum((x - mean) ** 2 for x in seg)
        best = min(best, wcss)
    return best


def test_optimal_1d_kmeans_matches_brute_force() -> None:
    vals = sorted([10.0, 11.0, 12.5, 30.0, 31.0, 55.0, 56.0, 58.0, 90.0, 92.0])
    clusters, boundaries, wcss = optimal_1d_kmeans(vals, k=4)
    bf_wcss = _brute_force_1d_wcss(vals, k=4)
    assert abs(wcss - bf_wcss) < 1e-9
    assert len(clusters) == 4
    assert len(boundaries) == 3
    assert boundaries == [21.25, 43.0, 74.0]


def test_deterministic_tie_breaking_and_repeatability() -> None:
    # Equally spaced points produce exact ties in split cost
    vals = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]
    c1, b1, w1 = optimal_1d_kmeans(vals, k=4)
    c2, b2, w2 = optimal_1d_kmeans(vals, k=4)
    assert c1 == c2
    assert b1 == b2
    assert w1 == w2


def test_unrated_and_boundary_uncertainty() -> None:
    methodology = MethodologyConfig.from_file(METHODOLOGY_PATH)
    evals = [
        RawModelEvaluation("p/a", "P", "A", "A", "default", 10.0, 9.0, 11.0, "2026-06-01", None, "https://example.com"),
        RawModelEvaluation("p/b", "P", "B", "B", "default", 12.0, 11.0, 13.0, "2026-06-01", None, "https://example.com"),
        RawModelEvaluation("p/c", "P", "C", "C", "default", 30.0, 15.0, 32.0, "2026-06-01", None, "https://example.com"),
        RawModelEvaluation("p/d", "P", "D", "D", "default", 50.0, 49.0, 51.0, "2026-06-01", None, "https://example.com"),
        RawModelEvaluation("p/e", "P", "E", "E", "default", 80.0, 79.0, 81.0, "2026-06-01", None, "https://example.com"),
        RawModelEvaluation("p/missing", "P", "Missing", "Missing", "default", None, None, None, "2026-06-01", None, "https://example.com"),
    ]
    snap = RawEvaluationSnapshot(
        benchmark_source="TestBench",
        benchmark_version="1.0",
        fetched_at="2026-12-01T00:00:00Z",
        source_license="CC BY 4.0",
        source_attribution="Test",
        evaluations=evals,
    )
    reg = classify_evaluations(snap, methodology, reference_date="2026-12-01")
    by_id = {m.id: m for m in reg.models}

    assert by_id["p/missing"].tier_id == "Unrated"
    assert by_id["p/missing"].tier_name == "Unrated"
    assert by_id["p/missing"].benchmark_score is None
    assert by_id["p/c"].boundary_uncertain is True  # CI [15, 32] straddles T1/T2 boundary (21.0)
    assert by_id["p/e"].tier_id == "T4"
    assert by_id["p/e"].tier_name == "Apex"
