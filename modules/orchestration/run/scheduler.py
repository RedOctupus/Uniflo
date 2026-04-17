import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from modules.audit_trace.store.workflow_store import WorkflowStore
from modules.orchestration.run.engine import RunEngine
from shared.schemas.background_jobs import BackgroundJob

logger = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class RunScheduler:
    def __init__(self, run_engine: RunEngine, workflow_store: WorkflowStore):
        self.run_engine = run_engine
        self.workflow_store = workflow_store
        self._stop_event = threading.Event()
        self._thread = None

    def start(self):
        if self._thread is None or not self._thread.is_alive():
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()
            logger.info("RunScheduler started")

    def stop(self):
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join()
            logger.info("RunScheduler stopped")

    def _run_loop(self):
        while not self._stop_event.is_set():
            try:
                self._check_and_trigger_jobs()
            except Exception as e:
                logger.error(f"Error in RunScheduler loop: {e}")
            time.sleep(5)  # Polling interval

    def _check_and_trigger_jobs(self):
        active_jobs = self.workflow_store.get_all_active_background_jobs()
        now = utc_now()
        for job in active_jobs:
            if job.status == "paused":
                continue

            # Basic scheduling logic
            if job.next_run_at is None or job.next_run_at <= now:
                self._trigger_job(job, now)

    def _trigger_job(self, job: BackgroundJob, now: datetime):
        logger.info(f"Triggering run for job {job.job_id}")

        # Create a real Run for this job
        run = self.run_engine.create_run(
            entry_type="scheduler",
            goal=f"Execute background job {job.name}",
            second_level_skill_id=job.template_id,
            user_id=job.user_id,
            source_job_id=job.job_id,
        )

        # Calculate next_run_at based on schedule_type
        # For simplicity in minimum skeleton, if schedule_type is interval, use schedule_config_json['interval_seconds']
        # If not specified, default to 60 seconds or just set it far away if it's a one-off
        interval = job.schedule_config_json.get("interval_seconds", 60)
        next_run_at = now + timedelta(seconds=interval)

        self.workflow_store.update_background_job_run_info(
            job_id=job.job_id, last_run_at=now, next_run_at=next_run_at
        )

        logger.info(
            f"Created run {run.run_id} for job {job.job_id}. Next run at {next_run_at}"
        )

        # Advance the run so it doesn't stay queued forever
        try:
            self.run_engine.advance_run(run.run_id)
        except Exception as e:
            logger.error(
                f"Failed to advance run {run.run_id} for job {job.job_id}: {e}"
            )
