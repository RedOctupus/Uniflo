"""JSON stores for workflow plans and workflow runs."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from uniflo.data.json_store import read_json, write_json
from uniflo.workflows.models import WorkflowPlan, WorkflowRun


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_workflow_plan_id() -> str:
    return f"wf_{uuid.uuid4().hex[:12]}"


def new_workflow_run_id() -> str:
    return f"wfr_{uuid.uuid4().hex[:12]}"


class WorkflowPlanStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _read_all(self) -> list[WorkflowPlan]:
        raw = read_json(self.path, [])
        if not isinstance(raw, list):
            return []
        records: list[WorkflowPlan] = []
        from uniflo.workflows.models import validate_workflow_plan

        for item in raw:
            if not isinstance(item, dict):
                continue
            plan, errors = validate_workflow_plan(item)
            if plan is not None and not errors:
                records.append(plan)
        return records

    def _write_all(self, records: list[WorkflowPlan]) -> None:
        write_json(self.path, [record.to_dict() for record in records])

    def create(self, plan: WorkflowPlan) -> WorkflowPlan:
        records = self._read_all()
        if any(record.id == plan.id for record in records):
            raise ValueError(f"duplicate workflow plan id: {plan.id}")
        records.append(plan)
        self._write_all(records)
        return plan

    def get(self, plan_id: str) -> WorkflowPlan | None:
        for record in self._read_all():
            if record.id == plan_id:
                return record
        return None

    def list(self, *, workspace_id: str | None = None) -> list[WorkflowPlan]:
        records = self._read_all()
        if workspace_id:
            records = [record for record in records if record.workspace_id == workspace_id]
        return sorted(records, key=lambda item: item.id, reverse=True)

    def update(self, plan_id: str, mutator: Callable[[WorkflowPlan], WorkflowPlan]) -> WorkflowPlan:
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id != plan_id:
                continue
            updated = mutator(record)
            records[index] = updated
            self._write_all(records)
            return updated
        raise KeyError(plan_id)


class WorkflowRunStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _read_all(self) -> list[WorkflowRun]:
        raw = read_json(self.path, [])
        if not isinstance(raw, list):
            return []
        return [WorkflowRun.from_dict(item) for item in raw if isinstance(item, dict)]

    def _write_all(self, records: list[WorkflowRun]) -> None:
        write_json(self.path, [record.to_dict() for record in records])

    def create(self, run: WorkflowRun) -> WorkflowRun:
        records = self._read_all()
        records.append(run)
        self._write_all(records)
        return run

    def get(self, run_id: str) -> WorkflowRun | None:
        for record in self._read_all():
            if record.id == run_id:
                return record
        return None

    def list(self, *, workspace_id: str | None = None) -> list[WorkflowRun]:
        records = self._read_all()
        if workspace_id:
            records = [record for record in records if record.workspace_id == workspace_id]
        return sorted(records, key=lambda item: item.created_at, reverse=True)

    def update(self, run_id: str, mutator: Callable[[WorkflowRun], WorkflowRun]) -> WorkflowRun:
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id != run_id:
                continue
            updated = mutator(record)
            updated.updated_at = utc_now()
            records[index] = updated
            self._write_all(records)
            return updated
        raise KeyError(run_id)
