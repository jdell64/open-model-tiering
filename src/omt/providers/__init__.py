"""Benchmark provider registry."""

from __future__ import annotations

from omt.providers.artificial_analysis import ArtificialAnalysisProvider
from omt.providers.base import BenchmarkProvider
from omt.providers.epoch_eci import EpochECIProvider

PROVIDERS: dict[str, type[BenchmarkProvider]] = {
    EpochECIProvider.name: EpochECIProvider,
    ArtificialAnalysisProvider.name: ArtificialAnalysisProvider,
}


def get_provider(name: str) -> BenchmarkProvider:
    if name not in PROVIDERS:
        available = ", ".join(sorted(PROVIDERS))
        raise ValueError(f"Unknown provider '{name}'. Available: {available}")
    return PROVIDERS[name]()
