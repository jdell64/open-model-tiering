"""Artificial Analysis Data API v2 provider."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from omt.models import RawEvaluationSnapshot, RawModelEvaluation, slugify_id
from omt.providers.base import BenchmarkProvider

DEFAULT_AA_URL = "https://artificialanalysis.ai/api/v2/language/models"
SOURCE_URL = "https://artificialanalysis.ai/"


class ArtificialAnalysisProvider(BenchmarkProvider):
    """
    Fetches Intelligence Index scores from the Artificial Analysis Data API v2.

    Requires an API key via `api_key` or `ARTIFICIAL_ANALYSIS_API_KEY`.
    Note: Public redistribution of Artificial Analysis data requires an authorized
    commercial license under Artificial Analysis Data Platform Terms.
    """

    name = "artificial_analysis"
    description = "Artificial Analysis Intelligence Index (requires ARTIFICIAL_ANALYSIS_API_KEY)"

    def __init__(
        self,
        api_key: str | None = None,
        url: str = DEFAULT_AA_URL,
        timeout: int = 30,
    ) -> None:
        self.api_key = api_key or os.environ.get("ARTIFICIAL_ANALYSIS_API_KEY", "")
        self.url = url
        self.timeout = timeout

    def fetch(self) -> RawEvaluationSnapshot:
        if not self.api_key:
            raise RuntimeError(
                "ARTIFICIAL_ANALYSIS_API_KEY is not set. "
                "Provide an API key or use --provider epoch_eci for open CC BY 4.0 data."
            )

        req = urllib.request.Request(
            self.url,
            headers={
                "x-api-key": self.api_key,
                "Accept": "application/json",
                "User-Agent": "open-model-tiering/0.1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                raise RuntimeError("Artificial Analysis API returned 401 Unauthorized: invalid API key.") from exc
            if exc.code == 403:
                raise RuntimeError("Artificial Analysis API returned 403 Forbidden: endpoint requires higher tier.") from exc
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After", "unknown")
                raise RuntimeError(
                    f"Artificial Analysis API returned 429 Rate Limit Exceeded (Retry-After: {retry_after})."
                ) from exc
            raise RuntimeError(f"Artificial Analysis API error HTTP {exc.code}: {exc.reason}") from exc

        return self.parse_payload(payload)

    @staticmethod
    def parse_payload(payload: dict[str, Any] | list[dict[str, Any]], fetched_at: str | None = None) -> RawEvaluationSnapshot:
        items = payload.get("data", payload) if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            raise ValueError("Unexpected Artificial Analysis API response format: expected list of models")

        evaluations: list[RawModelEvaluation] = []
        seen_ids: set[str] = set()
        benchmark_version = "aa-intelligence-index"

        if isinstance(payload, dict) and payload.get("index_version"):
            benchmark_version = str(payload["index_version"])

        for item in items:
            model_name = str(item.get("name") or item.get("slug") or "").strip()
            if not model_name:
                continue

            creator = item.get("model_creator") or {}
            provider = str(
                creator.get("name") if isinstance(creator, dict) else item.get("provider") or "Unknown"
            ).strip()
            model_version = str(item.get("slug") or model_name).strip()
            reasoning = item.get("reasoning_effort") or item.get("reasoning_configuration") or "default"

            evals = item.get("evaluations") or {}
            raw_score = (
                evals.get("artificial_analysis_intelligence_index")
                if isinstance(evals, dict)
                else None
            )
            if raw_score is None:
                raw_score = item.get("intelligence_index")
            score = float(raw_score) if raw_score is not None else None

            release_date = item.get("release_date")
            if isinstance(release_date, str):
                release_date = release_date[:10] or None

            model_id = slugify_id(provider, model_version, str(reasoning))
            if model_id in seen_ids:
                suffix = 2
                while f"{model_id}-{suffix}" in seen_ids:
                    suffix += 1
                model_id = f"{model_id}-{suffix}"
            seen_ids.add(model_id)

            evaluations.append(
                RawModelEvaluation(
                    id=model_id,
                    provider=provider,
                    model_name=model_name,
                    model_version=model_version,
                    reasoning_configuration=str(reasoning),
                    benchmark_score=score,
                    ci_low=None,
                    ci_high=None,
                    release_date=release_date,
                    accessibility=item.get("accessibility"),
                    source_url=SOURCE_URL,
                )
            )

        now_iso = fetched_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return RawEvaluationSnapshot(
            benchmark_source="Artificial Analysis Intelligence Index",
            benchmark_version=benchmark_version,
            fetched_at=now_iso,
            source_license="Artificial Analysis Data Platform Terms (attribution required; commercial license required for redistribution)",
            source_attribution="Powered by Artificial Analysis (https://artificialanalysis.ai/)",
            evaluations=evaluations,
        )
