import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CLI = REPO_ROOT / "apps" / "workflow_cli" / "main.py"


def _run_cli(tmp_path, *args):
    return subprocess.run(
        [
            sys.executable,
            str(CLI),
            "run-plan",
            "--db-path",
            str(tmp_path / "run_plan_cli.db"),
            *args,
        ],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def _json(stdout: str):
    return json.loads(stdout.strip())


def test_run_plan_cli_create_action_status_plan_events(tmp_path):
    created = _run_cli(
        tmp_path,
        "create",
        "--task",
        "Create a CLI-verifiable backend plan",
        "--session-id",
        "session_cli",
    )
    assert created.returncode == 0
    create_data = _json(created.stdout)
    assert create_data["ok"] is True
    assert create_data["run_id"].startswith("run_")
    assert create_data["plan_id"].startswith("plan_")
    assert create_data["plan_version"] == 1
    assert create_data["run_state"] == "awaiting_confirmation"
    assert create_data["run_stage"] == "confirm"

    approved = _run_cli(
        tmp_path,
        "action",
        "--run-id",
        create_data["run_id"],
        "--plan-id",
        create_data["plan_id"],
        "--version",
        str(create_data["plan_version"]),
        "--action",
        "approve",
    )
    assert approved.returncode == 0
    approve_data = _json(approved.stdout)
    assert approve_data["ok"] is True
    assert approve_data["plan_status"] == "approved"
    assert approve_data["run_state"] == "running"
    assert approve_data["run_stage"] == "execute"
    assert approve_data["event_seq"] > 0

    status = _run_cli(tmp_path, "status", "--run-id", create_data["run_id"])
    assert status.returncode == 0
    assert _json(status.stdout)["run"]["state"] == "running"

    plan = _run_cli(tmp_path, "plan", "--run-id", create_data["run_id"])
    assert plan.returncode == 0
    assert _json(plan.stdout)["plan"]["status"] == "approved"

    events = _run_cli(tmp_path, "events", "--run-id", create_data["run_id"])
    assert events.returncode == 0
    event_data = _json(events.stdout)["events"]
    seqs = [event["seq"] for event in event_data]
    assert seqs == sorted(seqs)
    assert "plan.approved" in [event["event_type"] for event in event_data]


def test_run_plan_cli_returns_nonzero_json_errors(tmp_path):
    missing = _run_cli(tmp_path, "status", "--run-id", "run_missing")
    assert missing.returncode != 0
    missing_data = _json(missing.stdout)
    assert missing_data["ok"] is False
    assert missing_data["error_type"] == "LookupError"

    created = _run_cli(tmp_path, "create", "--task", "Create stale plan case")
    create_data = _json(created.stdout)
    stale = _run_cli(
        tmp_path,
        "action",
        "--run-id",
        create_data["run_id"],
        "--plan-id",
        create_data["plan_id"],
        "--version",
        "2",
        "--action",
        "approve",
    )
    assert stale.returncode != 0
    stale_data = _json(stale.stdout)
    assert stale_data["ok"] is False
    assert stale_data["error_type"] == "ValueError"
    assert "stale plan version" in stale_data["error"]
