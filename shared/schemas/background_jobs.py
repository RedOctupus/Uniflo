from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BackgroundJob(BaseModel):
    job_id: str
    template_id: str
    user_id: str
    name: str
    schedule_type: str
    schedule_config_json: Dict[str, Any]
    status: str = "pending"  # pending, running, paused, completed, terminated
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
