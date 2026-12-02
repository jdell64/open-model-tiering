"""Integration tests for registry persistence, snapshots, validation, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from omt.cli import main as cli_main
from omt.providers.epoch_eci import EpochECIProvider
from omt.registry import save_raw_snapshot

METHODOLOGY_PATH = Path(__file__).resolve().parent.parent / "methodology" / "v0.1.0.json"
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "model-registry.schema.json"


def test_end_to_end_cli_and_immutable_snapshots(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    csv_lines = [
        "Model,Display name,eci,eci_ci_low,eci_ci_high,date,Organization,Country (of organization),Model accessibility,Accessibility group,model_versions"
    ]
    # 12 synthetic test-fixture models (strictly for unit/integration testing of CLI flow)
    for i in range(12):
        score = 100.0 + i * 5.0
        csv_lines.append(
            f"TestModel-{i},TestModel {i},{score},{score-1},{score+1},2026-08-01,Lab{i % 3},USA,API,Closed weights,"
        )
    snap = EpochECIProvider.parse_csv("\n".join(csv_lines), fetched_at="2026-12-01T00:00:00Z")

    raw_path = tmp_path / "raw.json"
    reg_path = tmp_path / "models.json"
    hist_dir = tmp_path / "history"
    save_raw_snapshot(snap, raw_path)

    rc = cli_main(
        [
            "classify",
            "--input",
            str(raw_path),
            "--output",
            str(reg_path),
            "--methodology",
            str(METHODOLOGY_PATH),
            "--reference-date",
            "2026-12-01",
            "--snapshot",
            "--history-dir",
            str(hist_dir),
        ]
    )
    assert rc == 0
    assert (hist_dir / "2026-12-01.json").exists()
    assert (hist_dir / "index.json").exists()

    rc_val = cli_main(["validate", "--registry", str(reg_path), "--schema", str(SCHEMA_PATH)])
    assert rc_val == 0

    rc_list = cli_main(["list", "--registry", str(reg_path), "--tier", "apex"])
    assert rc_list == 0
    out = capsys.readouterr().out
    assert "T4 Apex" in out

    rc_show = cli_main(["show", "lab0/testmodel-0", "--registry", str(reg_path)])
    assert rc_show == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["id"] == "lab0/testmodel-0"

    # Re-running same snapshot is idempotent; mutating and overwriting same date must fail
    rc_again = cli_main(
        [
            "classify",
            "--input",
            str(raw_path),
            "--output",
            str(reg_path),
            "--methodology",
            str(METHODOLOGY_PATH),
            "--reference-date",
            "2026-12-01",
            "--snapshot",
            "--history-dir",
            str(hist_dir),
        ]
    )
    assert rc_again == 0

    # Tamper with existing snapshot and verify overwrite is refused
    (hist_dir / "2026-12-01.json").write_text('{"tampered": true}', encoding="utf-8")
    with pytest.raises(FileExistsError, match="forbids silently overwriting"):
        cli_main(
            [
                "classify",
                "--input",
                str(raw_path),
                "--output",
                str(reg_path),
                "--methodology",
                str(METHODOLOGY_PATH),
                "--reference-date",
                "2026-12-01",
                "--snapshot",
                "--history-dir",
                str(hist_dir),
            ]
        )


def test_historical_snapshot_reproducibility() -> None:
    """Re-running classification on the published raw snapshot must reproduce data/models.json identically."""
    repo_root = Path(__file__).resolve().parent.parent
    raw_path = repo_root / "data" / "raw_evaluations.json"
    reg_path = repo_root / "data" / "models.json"
    if not raw_path.exists() or not reg_path.exists():
        pytest.skip("Published registry artifacts not present")

    from omt.classifier import classify_evaluations
    from omt.models import MethodologyConfig
    from omt.registry import load_raw_snapshot, load_registry

    published = load_registry(reg_path)
    snap = load_raw_snapshot(raw_path)
    methodology = MethodologyConfig.from_file(METHODOLOGY_PATH)
    recomputed = classify_evaluations(
        snap,
        methodology,
        reference_date=published["classification_date"],
    ).to_dict()

    assert recomputed == published
