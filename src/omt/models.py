"""Data models for Open Model Tiering (OMT)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def slugify_id(provider: str, model_name: str, reasoning_configuration: str | None = None) -> str:
    """Create a canonical, deterministic lowercase identifier."""
    def _clean(text: str) -> str:
        s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
        return s or "unknown"

    base = f"{_clean(provider)}/{_clean(model_name)}"
    if reasoning_configuration and reasoning_configuration.lower() not in {"default", "none", ""}:
        base = f"{base}--{_clean(reasoning_configuration)}"
    return base


@dataclass(frozen=True)
class RawModelEvaluation:
    """Normalized third-party evaluation entry prior to OMT classification."""

    id: str
    provider: str
    model_name: str
    model_version: str
    reasoning_configuration: str | None
    benchmark_score: float | None
    ci_low: float | None
    ci_high: float | None
    release_date: str | None
    accessibility: str | None
    source_url: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RawModelEvaluation:
        return cls(
            id=str(data["id"]),
            provider=str(data["provider"]),
            model_name=str(data["model_name"]),
            model_version=str(data["model_version"]),
            reasoning_configuration=data.get("reasoning_configuration"),
            benchmark_score=float(data["benchmark_score"]) if data.get("benchmark_score") is not None else None,
            ci_low=float(data["ci_low"]) if data.get("ci_low") is not None else None,
            ci_high=float(data["ci_high"]) if data.get("ci_high") is not None else None,
            release_date=data.get("release_date"),
            accessibility=data.get("accessibility"),
            source_url=str(data["source_url"]),
        )


@dataclass(frozen=True)
class RawEvaluationSnapshot:
    """Fetched evaluation dataset with provenance metadata."""

    benchmark_source: str
    benchmark_version: str
    fetched_at: str
    source_license: str
    source_attribution: str
    evaluations: list[RawModelEvaluation]

    def to_dict(self) -> dict[str, Any]:
        return {
            "benchmark_source": self.benchmark_source,
            "benchmark_version": self.benchmark_version,
            "fetched_at": self.fetched_at,
            "source_license": self.source_license,
            "source_attribution": self.source_attribution,
            "evaluations": [e.to_dict() for e in self.evaluations],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RawEvaluationSnapshot:
        return cls(
            benchmark_source=str(data["benchmark_source"]),
            benchmark_version=str(data["benchmark_version"]),
            fetched_at=str(data["fetched_at"]),
            source_license=str(data["source_license"]),
            source_attribution=str(data["source_attribution"]),
            evaluations=[RawModelEvaluation.from_dict(e) for e in data["evaluations"]],
        )


@dataclass(frozen=True)
class TierDefinition:
    id: str
    name: str
    slug: str
    description: str


@dataclass(frozen=True)
class MethodologyConfig:
    """Machine-readable OMT methodology configuration."""

    methodology_version: str
    specification_version: str
    algorithm: str
    tie_breaking: str
    k: int
    tiers: list[TierDefinition]
    unrated: TierDefinition
    cohort_window_days: int
    min_cohort_size: int
    boundary_assignment: str
    uncertainty_margin_fallback: float = 1.0
    refresh_schedule_cron: str = "0 0 1 * *"

    @classmethod
    def from_file(cls, path: Path) -> MethodologyConfig:
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            methodology_version=data["methodology_version"],
            specification_version=data["specification_version"],
            algorithm=data["algorithm"],
            tie_breaking=data["tie_breaking"],
            k=int(data["k"]),
            tiers=[TierDefinition(**t) for t in data["tiers"]],
            unrated=TierDefinition(**data["unrated"]),
            cohort_window_days=int(data["cohort_window_days"]),
            min_cohort_size=int(data["min_cohort_size"]),
            boundary_assignment=data["boundary_assignment"],
            uncertainty_margin_fallback=float(data.get("uncertainty_margin_fallback", 1.0)),
            refresh_schedule_cron=str(data.get("refresh_schedule_cron", "0 0 1 * *")),
        )


@dataclass(frozen=True)
class ClassifiedModel:
    """A single OMT-classified registry entry."""

    id: str
    provider: str
    model_name: str
    model_version: str
    reasoning_configuration: str | None
    tier_id: str
    tier_name: str
    benchmark_score: float | None
    confidence_interval: dict[str, float] | None
    boundary_uncertain: bool
    benchmark_source: str
    benchmark_version: str
    methodology_version: str
    classification_date: str
    reference_period: str
    release_date: str | None
    accessibility: str | None
    source_url: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RegistryDocument:
    """Top-level OMT registry JSON document."""

    schema_version: str
    specification_version: str
    methodology_version: str
    classification_date: str
    reference_period: str
    benchmark_source: str
    benchmark_version: str
    source_license: str
    source_attribution: str
    cohort_size: int
    boundaries: dict[str, float]
    quality_metrics: dict[str, float]
    models: list[ClassifiedModel] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "specification_version": self.specification_version,
            "methodology_version": self.methodology_version,
            "classification_date": self.classification_date,
            "reference_period": self.reference_period,
            "benchmark_source": self.benchmark_source,
            "benchmark_version": self.benchmark_version,
            "source_license": self.source_license,
            "source_attribution": self.source_attribution,
            "cohort_size": self.cohort_size,
            "boundaries": self.boundaries,
            "quality_metrics": self.quality_metrics,
            "models": [m.to_dict() for m in self.models],
        }
