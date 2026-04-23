import argparse
import json
from pathlib import Path
from typing import Any, Dict, Optional

import uvicorn
from dotenv import load_dotenv


for _env in (
    Path(__file__).resolve().parents[3] / ".env",
    Path(__file__).resolve().parents[3] / "backend" / ".env",
):
    if _env.is_file():
        load_dotenv(_env)

from shared.config.backend_config import config

config.reload()

from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import (
    CheckpointRecoveryRequest,
    PlanAction,
    PlanActionRequest,
)


def _json_ready(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    return value


def _print_json(payload: Dict[str, Any]) -> None:
    print(json.dumps(_json_ready(payload), sort_keys=True, separators=(",", ":")))


class RunPlanCliService:
    def __init__(self, db_path: Optional[str] = None) -> None:
        store = RunStore(Path(db_path) if db_path else None)
        self.engine = RunEngine(store)

    def create(
        self,
        *,
        task: str,
        session_id: Optional[str] = None,
        owner_id: str = "default_user",
        source: str = "api",
        target_type: str = "prompt",
    ) -> Dict[str, Any]:
        result = self.engine.create_run_for_task(
            task,
            session_id=session_id,
            owner_id=owner_id,
            source=source,
            target_type=target_type,
        )
        run = result["run"]
        plan = result["plan"]
        return {
            "ok": True,
            "run_id": run.run_id,
            "plan_id": plan.plan_id,
            "plan_version": plan.version,
            "run_state": run.state.value,
            "run_stage": run.stage.value,
        }

    def action(
        self,
        *,
        run_id: str,
        plan_id: str,
        version: int,
        action: str,
        reason: Optional[str] = None,
        requested_by: str = "default_user",
    ) -> Dict[str, Any]:
        result = self.engine.apply_plan_action(
            PlanActionRequest(
                run_id=run_id,
                plan_id=plan_id,
                version=version,
                action=PlanAction(action),
                reason=reason,
                requested_by=requested_by,
            )
        )
        run = result["run"]
        plan = result["plan"]
        event = result["event"]
        return {
            "ok": True,
            "run_id": run.run_id,
            "plan_id": plan.plan_id,
            "plan_version": plan.version,
            "plan_status": plan.status.value,
            "run_state": run.state.value,
            "run_stage": run.stage.value,
            "event_seq": event["seq"],
            "event_type": event["event_type"],
        }

    def recover(
        self,
        *,
        run_id: str,
        checkpoint_id: str,
        requested_by: str = "default_user",
    ) -> Dict[str, Any]:
        result = self.engine.recover_from_checkpoint(
            CheckpointRecoveryRequest(
                run_id=run_id,
                checkpoint_id=checkpoint_id,
                requested_by=requested_by,
            )
        )
        run = result["run"]
        plan = result["plan"]
        event = result["event"]
        return {
            "ok": True,
            "run_id": run.run_id,
            "plan_id": plan.plan_id,
            "plan_version": plan.version,
            "plan_status": plan.status.value,
            "run_state": run.state.value,
            "run_stage": run.stage.value,
            "event_seq": event["seq"],
            "event_type": event["event_type"],
        }

    def status(self, *, run_id: str) -> Dict[str, Any]:
        return {"ok": True, "run": self.engine.get_contract_run_status(run_id)}

    def plan(self, *, run_id: str) -> Dict[str, Any]:
        return {"ok": True, "plan": self.engine.get_current_plan(run_id)}

    def events(self, *, run_id: str) -> Dict[str, Any]:
        return {"ok": True, "events": self.engine.get_event_timeline(run_id)}

    def audit(self, *, run_id: str) -> Dict[str, Any]:
        return {"ok": True, **self.engine.get_audit_summary(run_id)}


def build_run_plan_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run-plan",
        description="Create and inspect backend run-plan-event loops",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help=argparse.SUPPRESS,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="Create a run and plan")
    create.add_argument("--task", required=True)
    create.add_argument("--session-id", default=None)
    create.add_argument("--owner-id", default="default_user")
    create.add_argument("--source", default="api", choices=["chat", "api", "skill", "create"])
    create.add_argument("--target-type", default="prompt")

    action = subparsers.add_parser("action", help="Apply a plan action")
    action.add_argument("--run-id", required=True)
    action.add_argument("--plan-id", required=True)
    action.add_argument("--version", required=True, type=int)
    action.add_argument("--action", required=True, choices=[item.value for item in PlanAction])
    action.add_argument("--reason", default=None)
    action.add_argument("--requested-by", default="default_user")

    status = subparsers.add_parser("status", help="Query run status")
    status.add_argument("--run-id", required=True)

    plan = subparsers.add_parser("plan", help="Query latest plan")
    plan.add_argument("--run-id", required=True)

    events = subparsers.add_parser("events", help="Query run event timeline")
    events.add_argument("--run-id", required=True)

    audit = subparsers.add_parser("audit", help="Query run audit summary")
    audit.add_argument("--run-id", required=True)

    recover = subparsers.add_parser("recover", help="Recover a run from a checkpoint")
    recover.add_argument("--run-id", required=True)
    recover.add_argument("--checkpoint-id", required=True)
    recover.add_argument("--requested-by", default="default_user")
    return parser


def run_plan_cli(argv: Optional[list[str]] = None) -> int:
    parser = build_run_plan_parser()
    args = parser.parse_args(argv)
    service = RunPlanCliService(db_path=args.db_path)
    try:
        if args.command == "create":
            payload = service.create(
                task=args.task,
                session_id=args.session_id,
                owner_id=args.owner_id,
                source=args.source,
                target_type=args.target_type,
            )
        elif args.command == "action":
            payload = service.action(
                run_id=args.run_id,
                plan_id=args.plan_id,
                version=args.version,
                action=args.action,
                reason=args.reason,
                requested_by=args.requested_by,
            )
        elif args.command == "status":
            payload = service.status(run_id=args.run_id)
        elif args.command == "plan":
            payload = service.plan(run_id=args.run_id)
        elif args.command == "events":
            payload = service.events(run_id=args.run_id)
        elif args.command == "audit":
            payload = service.audit(run_id=args.run_id)
        elif args.command == "recover":
            payload = service.recover(
                run_id=args.run_id,
                checkpoint_id=args.checkpoint_id,
                requested_by=args.requested_by,
            )
        else:
            parser.error("unknown command")
    except (LookupError, ValueError, NotImplementedError) as exc:
        _print_json({"ok": False, "error": str(exc), "error_type": type(exc).__name__})
        return 1
    _print_json(payload)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the OpenUniflo API service")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Bind host")
    parser.add_argument("--port", type=int, default=8000, help="Bind port")
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for development",
    )
    args = parser.parse_args()
    from modules.orchestration.api.api import app

    uvicorn.run(app, host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
