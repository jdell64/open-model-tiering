"""Registry persistence, historical snapshots, and schema validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from omt.models import RawEvaluationSnapshot, RegistryDocument

REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "specification_version",
    "methodology_version",
    "classification_date",
    "reference_period",
    "benchmark_source",
    "benchmark_version",
    "source_license",
    "source_attribution",
    "cohort_size",
    "boundaries",
    "quality_metrics",
    "models",
}

REQUIRED_MODEL_KEYS = {
    "id",
    "provider",
    "model_name",
    "model_version",
    "reasoning_configuration",
    "tier_id",
    "tier_name",
    "benchmark_score",
    "boundary_uncertain",
    "benchmark_source",
    "benchmark_version",
    "methodology_version",
    "classification_date",
    "reference_period",
    "source_url",
}

VALID_TIER_IDS = {"T1", "T2", "T3", "T4", "Unrated"}
VALID_TIER_NAMES = {"Lite", "Core", "Flagship", "Apex", "Unrated"}


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON atomically via a sibling temp file to prevent partial writes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def save_raw_snapshot(snapshot: RawEvaluationSnapshot, path: Path) -> None:
    write_json_atomic(path, snapshot.to_dict())


def load_raw_snapshot(path: Path) -> RawEvaluationSnapshot:
    data = json.loads(path.read_text(encoding="utf-8"))
    return RawEvaluationSnapshot.from_dict(data)


def save_registry(document: RegistryDocument, path: Path) -> None:
    write_json_atomic(path, document.to_dict())


def load_registry(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_historical_snapshot(document: RegistryDocument, history_dir: Path) -> Path:
    """
    Save an immutable snapshot in `history_dir/YYYY-MM-DD.json` and update `index.json`.

    Never silently overwrites an existing snapshot with differing content.
    """
    history_dir.mkdir(parents=True, exist_ok=True)
    snap_path = history_dir / f"{document.classification_date}.json"
    payload = document.to_dict()

    if snap_path.exists():
        existing = json.loads(snap_path.read_text(encoding="utf-8"))
        if existing != payload:
            raise FileExistsError(
                f"Historical snapshot {snap_path} already exists and differs from new output. "
                "OMT Specification Section 10.2 forbids silently overwriting historical snapshots."
            )
    else:
        write_json_atomic(snap_path, payload)

    _rebuild_history_index(history_dir)
    return snap_path


def _rebuild_history_index(history_dir: Path) -> None:
    snapshots = sorted(
        p for p in history_dir.glob("*.json") if p.name != "index.json"
    )
    entries: list[dict[str, Any]] = []
    prev_tiers: dict[str, str] = {}

    for snap_path in snapshots:
        data = json.loads(snap_path.read_text(encoding="utf-8"))
        counts: dict[str, int] = {"T1": 0, "T2": 0, "T3": 0, "T4": 0, "Unrated": 0}
        cur_tiers: dict[str, str] = {}
        changes: list[dict[str, str]] = []

        for m in data.get("models", []):
            tid = m["tier_id"]
            counts[tid] = counts.get(tid, 0) + 1
            cur_tiers[m["id"]] = tid
            if m["id"] in prev_tiers and prev_tiers[m["id"]] != tid:
                changes.append(
                    {
                        "id": m["id"],
                        "model_name": m["model_name"],
                        "from_tier": prev_tiers[m["id"]],
                        "to_tier": tid,
                    }
                )

        entries.append(
            {
                "date": data["classification_date"],
                "file": snap_path.name,
                "methodology_version": data["methodology_version"],
                "benchmark_version": data["benchmark_version"],
                "boundaries": data["boundaries"],
                "model_count": len(data.get("models", [])),
                "tier_counts": counts,
                "tier_changes": changes,
            }
        )
        prev_tiers = cur_tiers

    write_json_atomic(history_dir / "index.json", {"snapshots": entries})


def validate_registry_document(data: dict[str, Any], schema_path: Path | None = None) -> list[str]:
    """
    Validate a registry document structurally and (if `jsonschema` is installed)
    against `schemas/model-registry.schema.json`. Returns a list of error strings.
    """
    errors: list[str] = []
    missing_top = REQUIRED_TOP_LEVEL_KEYS - set(data.keys())
    if missing_top:
        errors.append(f"Missing top-level keys: {sorted(missing_top)}")

    bounds = data.get("boundaries")
    if isinstance(bounds, dict):
        if not ({"T1_T2", "T2_T3", "T3_T4"} <= set(bounds.keys())):
            errors.append("boundaries must contain T1_T2, T2_T3, T3_T4")
        elif not (bounds["T1_T2"] < bounds["T2_T3"] < bounds["T3_T4"]):
            errors.append("boundaries must be strictly increasing: T1_T2 < T2_T3 < T3_T4")
    else:
        errors.append("boundaries must be an object")

    models = data.get("models")
    if not isinstance(models, list):
        errors.append("models must be a list")
    else:
        seen_ids: set[str] = set()
        for idx, m in enumerate(models):
            if not isinstance(m, dict):
                errors.append(f"models[{idx}] must be an object")
                continue
            missing_m = REQUIRED_MODEL_KEYS - set(m.keys())
            if missing_m:
                errors.append(f"models[{idx}] missing keys: {sorted(missing_m)}")
            mid = m.get("id")
            if mid in seen_ids:
                errors.append(f"Duplicate model id: {mid}")
            if isinstance(mid, str):
                seen_ids.add(mid)
            if m.get("tier_id") not in VALID_TIER_IDS:
                errors.append(f"models[{idx}] invalid tier_id: {m.get('tier_id')}")
            if m.get("tier_name") not in VALID_TIER_NAMES:
                errors.append(f"models[{idx}] invalid tier_name: {m.get('tier_name')}")

    if schema_path and schema_path.exists():
        try:
            import jsonschema  # type: ignore

            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            jsonschema.validate(instance=data, schema=schema)
        except ImportError:
            pass
        except Exception as exc:
            errors.append(f"JSON Schema validation failed: {exc}")

    return errors
