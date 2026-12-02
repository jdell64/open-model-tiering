"""Unit tests for benchmark providers."""

from __future__ import annotations

import pytest

from omt.providers import get_provider
from omt.providers.artificial_analysis import ArtificialAnalysisProvider
from omt.providers.epoch_eci import EpochECIProvider


def test_epoch_eci_csv_parsing() -> None:
    sample_csv = (
        "Model,Display name,eci,eci_ci_low,eci_ci_high,date,Organization,Country (of organization),"
        "Model accessibility,Accessibility group,model_versions\n"
        "Claude Fable 5.2,Claude Fable 5.2,172.87,169.46,176.52,2026-11-09,Anthropic,USA,API access,Closed weights,\n"
        "Missing Score Model,Missing Score Model,,,,2026-10-01,OpenLab,USA,Open weights,Open weights,\n"
    )
    snap = EpochECIProvider.parse_csv(sample_csv, fetched_at="2026-12-02T00:00:00Z")
    assert snap.benchmark_source == "Epoch Capabilities Index"
    assert snap.source_license == "CC BY 4.0"
    assert len(snap.evaluations) == 2
    assert snap.evaluations[0].id == "anthropic/claude-fable-5-2"
    assert snap.evaluations[0].benchmark_score == 172.87
    assert snap.evaluations[1].benchmark_score is None


def test_artificial_analysis_payload_parsing() -> None:
    payload = {
        "index_version": "v5.0.2",
        "data": [
            {
                "name": "GPT-6.2 Astra",
                "slug": "gpt-6-2-astra",
                "reasoning_effort": "max",
                "release_date": "2026-11-17",
                "model_creator": {"name": "OpenAI"},
                "evaluations": {"artificial_analysis_intelligence_index": 88.4},
            },
            {
                "name": "GPT-6.2 Astra",
                "slug": "gpt-6-2-astra",
                "reasoning_effort": "low",
                "release_date": "2026-11-17",
                "model_creator": {"name": "OpenAI"},
                "evaluations": {"artificial_analysis_intelligence_index": 72.1},
            },
        ],
    }
    snap = ArtificialAnalysisProvider.parse_payload(payload, fetched_at="2026-12-02T00:00:00Z")
    assert snap.benchmark_version == "v5.0.2"
    assert len(snap.evaluations) == 2
    assert snap.evaluations[0].id == "openai/gpt-6-2-astra--max"
    assert snap.evaluations[1].id == "openai/gpt-6-2-astra--low"
    assert snap.evaluations[0].reasoning_configuration == "max"


def test_artificial_analysis_requires_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARTIFICIAL_ANALYSIS_API_KEY", raising=False)
    provider = ArtificialAnalysisProvider(api_key="")
    with pytest.raises(RuntimeError, match="ARTIFICIAL_ANALYSIS_API_KEY"):
        provider.fetch()


def test_unknown_provider_raises() -> None:
    with pytest.raises(ValueError, match="Unknown provider"):
        get_provider("nonexistent")
