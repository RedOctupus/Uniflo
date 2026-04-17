from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from shared.schemas.background_jobs import BackgroundJob


class CreateJobRequest(BaseModel):
    template_id: str
    name: str
    schedule_type: str
    schedule_config_json: Dict[str, Any]


class JobResponse(BaseModel):
    status: str = "success"
    job_id: str


class ListJobsResponse(BaseModel):
    items: List[BackgroundJob]
