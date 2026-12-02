"""Command-line interface for Open Model Tiering (OMT)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from omt.classifier import classify_evaluations
from omt.models import MethodologyConfig
from omt.providers import PROVIDERS, get_provider
from omt.registry import (
    load_raw_snapshot,
    load_registry,
    save_historical_snapshot,
    save_raw_snapshot,
    save_registry,
    validate_registry_document,
)

DEFAULT_RAW_PATH = Path("data/raw_evaluations.json")
DEFAULT_REGISTRY_PATH = Path("data/models.json")
DEFAULT_HISTORY_DIR = Path("data/history")
DEFAULT_METHODOLOGY_PATH = Path("methodology/v1.0.0.json")
DEFAULT_SCHEMA_PATH = Path("schemas/model-registry.schema.json")


def cmd_update(args: argparse.Namespace) -> int:
    provider = get_provider(args.provider)
    snapshot = provider.fetch()
    save_raw_snapshot(snapshot, Path(args.output))
    print(
        f"Fetched {len(snapshot.evaluations)} evaluations from {snapshot.benchmark_source} "
        f"({snapshot.benchmark_version}) -> {args.output}"
    )
    return 0


def cmd_classify(args: argparse.Namespace) -> int:
    snapshot = load_raw_snapshot(Path(args.input))
    methodology = MethodologyConfig.from_file(Path(args.methodology))
    registry = classify_evaluations(snapshot, methodology, reference_date=args.reference_date)

    out_path = Path(args.output)
    save_registry(registry, out_path)
    print(
        f"Classified {len(registry.models)} models (cohort={registry.cohort_size}, "
        f"GVF={registry.quality_metrics['gvf']:.4f}, Sil={registry.quality_metrics['silhouette']:.4f}) -> {out_path}"
    )
    print(
        f"Boundaries: T1/T2={registry.boundaries['T1_T2']}, "
        f"T2/T3={registry.boundaries['T2_T3']}, T3/T4={registry.boundaries['T3_T4']}"
    )

    if args.snapshot:
        snap_path = save_historical_snapshot(registry, Path(args.history_dir))
        print(f"Saved historical snapshot -> {snap_path}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    reg_path = Path(args.registry)
    if not reg_path.exists():
        print(f"Error: registry file not found: {reg_path}", file=sys.stderr)
        return 1
    data = load_registry(reg_path)
    errors = validate_registry_document(data, Path(args.schema))
    if errors:
        for err in errors:
            print(f"Validation error: {err}", file=sys.stderr)
        return 1
    print(f"OK: {reg_path} is valid ({len(data['models'])} models).")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    data = load_registry(Path(args.registry))
    models = data.get("models", [])

    if args.tier:
        needle = args.tier.lower()
        models = [
            m
            for m in models
            if m["tier_id"].lower() == needle or m["tier_name"].lower() == needle
        ]
    if args.provider:
        p_needle = args.provider.lower()
        models = [m for m in models if p_needle in m["provider"].lower()]

    if args.json:
        print(json.dumps(models, indent=2))
        return 0

    print(f"{'Tier':<12} {'Score':>7}  {'Provider':<20} {'Model':<32} {'ID'}")
    print("-" * 100)
    for m in models:
        tier_str = f"{m['tier_id']} {m['tier_name']}"
        score_str = f"{m['benchmark_score']:.2f}" if m["benchmark_score"] is not None else "Unrated"
        uncertain = "*" if m.get("boundary_uncertain") else ""
        print(f"{tier_str:<12} {score_str:>7}{uncertain:<1} {m['provider']:<20} {m['model_name']:<32} {m['id']}")
    print(f"\nTotal: {len(models)} models (* = boundary uncertain)")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    data = load_registry(Path(args.registry))
    for m in data.get("models", []):
        if m["id"] == args.model_id:
            print(json.dumps(m, indent=2))
            return 0
    print(f"Model not found: {args.model_id}", file=sys.stderr)
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omt", description="Open Model Tiering (OMT) CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_up = sub.add_parser("update", help="Fetch latest benchmark data from a provider")
    p_up.add_argument("--provider", default="epoch_eci", choices=sorted(PROVIDERS))
    p_up.add_argument("--output", default=str(DEFAULT_RAW_PATH))
    p_up.set_defaults(func=cmd_update)

    p_cls = sub.add_parser("classify", help="Classify raw evaluations using OMT methodology")
    p_cls.add_argument("--input", default=str(DEFAULT_RAW_PATH))
    p_cls.add_argument("--output", default=str(DEFAULT_REGISTRY_PATH))
    p_cls.add_argument("--methodology", default=str(DEFAULT_METHODOLOGY_PATH))
    p_cls.add_argument("--reference-date", default=None, help="Override YYYY-MM-DD reference date")
    p_cls.add_argument("--snapshot", action="store_true", help="Also write immutable snapshot to data/history/")
    p_cls.add_argument("--history-dir", default=str(DEFAULT_HISTORY_DIR))
    p_cls.set_defaults(func=cmd_classify)

    p_val = sub.add_parser("validate", help="Validate generated registry against OMT schema")
    p_val.add_argument("--registry", default=str(DEFAULT_REGISTRY_PATH))
    p_val.add_argument("--schema", default=str(DEFAULT_SCHEMA_PATH))
    p_val.set_defaults(func=cmd_validate)

    p_lst = sub.add_parser("list", help="List classified models")
    p_lst.add_argument("--registry", default=str(DEFAULT_REGISTRY_PATH))
    p_lst.add_argument("--tier", default=None, help="Filter by tier ID or name (e.g., T4 or flagship)")
    p_lst.add_argument("--provider", default=None, help="Filter by provider substring")
    p_lst.add_argument("--json", action="store_true", help="Output JSON")
    p_lst.set_defaults(func=cmd_list)

    p_shw = sub.add_parser("show", help="Show full details for a model ID")
    p_shw.add_argument("model_id")
    p_shw.add_argument("--registry", default=str(DEFAULT_REGISTRY_PATH))
    p_shw.set_defaults(func=cmd_show)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
