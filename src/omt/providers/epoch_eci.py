"""Epoch Capabilities Index (ECI) provider (CC BY 4.0)."""

from __future__ import annotations

import csv
import io
import urllib.request
import zipfile
from datetime import datetime, timezone

from omt.models import RawEvaluationSnapshot, RawModelEvaluation, slugify_id
from omt.providers.base import BenchmarkProvider

DEFAULT_ECI_URL = "https://epoch.ai/data/benchmark_data.zip"
SOURCE_URL = "https://epoch.ai/benchmarks"


class EpochECIProvider(BenchmarkProvider):
    """Fetches composite capability scores from Epoch AI's public ECI archive."""

    name = "epoch_eci"
    description = "Epoch Capabilities Index (CC BY 4.0, no API key required)"

    def __init__(self, url: str = DEFAULT_ECI_URL, timeout: int = 30) -> None:
        self.url = url
        self.timeout = timeout

    def fetch(self) -> RawEvaluationSnapshot:
        with urllib.request.urlopen(self.url, timeout=self.timeout) as resp:
            raw_zip = resp.read()
        return self.parse_zip_bytes(raw_zip)

    @staticmethod
    def parse_zip_bytes(raw_zip: bytes) -> RawEvaluationSnapshot:
        with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
            csv_text = zf.read("epoch_capabilities_index/eci_scores.csv").decode("utf-8")
        return EpochECIProvider.parse_csv(csv_text)

    @staticmethod
    def parse_csv(csv_text: str, fetched_at: str | None = None) -> RawEvaluationSnapshot:
        reader = csv.DictReader(io.StringIO(csv_text))
        evaluations: list[RawModelEvaluation] = []
        seen_ids: set[str] = set()

        for row in reader:
            display_name = (row.get("Display name") or row.get("Model") or "").strip()
            if not display_name:
                continue
            provider = (row.get("Organization") or "Unknown").strip() or "Unknown"
            model_version = (row.get("Model") or display_name).strip()

            score = _parse_float(row.get("eci"))
            ci_low = _parse_float(row.get("eci_ci_low"))
            ci_high = _parse_float(row.get("eci_ci_high"))
            release_date = (row.get("date") or "").strip() or None
            accessibility = (row.get("Accessibility group") or "").strip() or None

            model_id = slugify_id(provider, model_version)
            if model_id in seen_ids:
                # Guarantee unique IDs even if upstream has duplicate display strings
                suffix = 2
                while f"{model_id}-{suffix}" in seen_ids:
                    suffix += 1
                model_id = f"{model_id}-{suffix}"
            seen_ids.add(model_id)

            evaluations.append(
                RawModelEvaluation(
                    id=model_id,
                    provider=provider,
                    model_name=display_name,
                    model_version=model_version,
                    reasoning_configuration="default",
                    benchmark_score=score,
                    ci_low=ci_low,
                    ci_high=ci_high,
                    release_date=release_date,
                    accessibility=accessibility,
                    source_url=SOURCE_URL,
                )
            )

        now_iso = fetched_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        dates = [e.release_date for e in evaluations if e.release_date]
        version_tag = f"eci-{max(dates)}" if dates else "eci-unknown"

        return RawEvaluationSnapshot(
            benchmark_source="Epoch Capabilities Index",
            benchmark_version=version_tag,
            fetched_at=now_iso,
            source_license="CC BY 4.0",
            source_attribution="Epoch AI, 'Capabilities & benchmarking'. Retrieved from https://epoch.ai/benchmarks",
            evaluations=evaluations,
        )


def _parse_float(val: str | None) -> float | None:
    if val is None or val.strip() == "":
        return None
    try:
        return float(val.strip())
    except ValueError:
        return None
