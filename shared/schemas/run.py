from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RunState(str, Enum):
    queued = "queued"
    planning = "planning"
    running = "running"
    waiting_input = "waiting_input"
    paused = "paused"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class RunStage(str, Enum):
    intent_parse = "intent_parse"
    plan_build = "plan_build"
    skill_resolve = "skill_resolve"
    subagent_execute = "subagent_execute"
    result_compose = "result_compose"
    persist_asset = "persist_asset"
    done = "done"


class SharedContext(BaseModel):
    goal: Optional[str] = None
    constraints: List[str] = Field(default_factory=list)
    plan_summary: Optional[str] = None
    confirmed_facts: Dict[str, Any] = Field(default_factory=dict)
    artifact_refs: List[str] = Field(default_factory=list)
    environment_summary: Optional[str] = None
    used_skills: List[str] = Field(default_factory=list)
    used_tools: List[str] = Field(default_factory=list)
    used_mcps: List[str] = Field(default_factory=list)
    data_ingest_sources: List[str] = Field(default_factory=list)


class Run(BaseModel):
    run_id: str
    entry_type: str
    second_level_skill_id: Optional[str] = None
    user_id: Optional[str] = None
    source_job_id: Optional[str] = None
    goal: Optional[str] = None
    status: RunState = RunState.queued
    stage: RunStage = RunStage.intent_parse
    shared_context: SharedContext = Field(default_factory=SharedContext)
    result_summary: Optional[Dict[str, Any]] = None
    artifact_refs: List[str] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class RunCheckpoint(BaseModel):
    checkpoint_id: str
    run_id: str
    stage: RunStage
    shared_context_snapshot: SharedContext
    created_at: datetime = Field(default_factory=utc_now)
