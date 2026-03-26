import time
from typing import TYPE_CHECKING, Any

from shared.config.backend_config import config
from shared.utils.logger import logger

if TYPE_CHECKING:
    from daytona import Sandbox
else:
    Sandbox = Any


daytona_settings = config.daytona
logger.info("Initializing Daytona sandbox configuration")


def _get_daytona_runtime():
    from daytona import (
        CreateSandboxFromImageParams,
        Daytona,
        DaytonaConfig,
        Resources,
        SandboxState,
        SessionExecuteRequest as DaytonaSessionExecuteRequest,
    )

    daytona_config = DaytonaConfig(
        api_key=daytona_settings.daytona_api_key,
        server_url=daytona_settings.daytona_server_url,
        target=daytona_settings.daytona_target,
    )
    if daytona_config.api_key:
        logger.info("Daytona API key configured successfully")
    else:
        logger.warning("No Daytona API key found in environment variables")
    if daytona_config.server_url:
        logger.info(f"Daytona server URL set to: {daytona_config.server_url}")
    else:
        logger.warning("No Daytona server URL found in environment variables")
    if daytona_config.target:
        logger.info(f"Daytona target set to: {daytona_config.target}")
    else:
        logger.warning("No Daytona target found in environment variables")
    return {
        "CreateSandboxFromImageParams": CreateSandboxFromImageParams,
        "Daytona": Daytona,
        "DaytonaConfig": DaytonaConfig,
        "Resources": Resources,
        "SandboxState": SandboxState,
        "SessionExecuteRequest": DaytonaSessionExecuteRequest,
        "daytona": Daytona(daytona_config),
    }


def get_session_execute_request_cls():
    return _get_daytona_runtime()["SessionExecuteRequest"]


async def get_or_start_sandbox(sandbox_id: str):
    logger.info(f"Getting or starting sandbox with ID: {sandbox_id}")
    try:
        runtime = _get_daytona_runtime()
        daytona = runtime["daytona"]
        SandboxState = runtime["SandboxState"]
        sandbox = daytona.get(sandbox_id)
        if sandbox.state in (SandboxState.ARCHIVED, SandboxState.STOPPED):
            logger.info(f"Sandbox is in {sandbox.state} state. Starting...")
            daytona.start(sandbox)
            sandbox = daytona.get(sandbox_id)
            start_supervisord_session(sandbox)
        logger.info(f"Sandbox {sandbox_id} is ready")
        return sandbox
    except Exception as exc:
        logger.error(f"Error retrieving or starting sandbox: {str(exc)}")
        raise


def start_supervisord_session(sandbox: Sandbox):
    session_id = "supervisord-session"
    try:
        SessionExecuteRequest = get_session_execute_request_cls()
        logger.info(f"Creating session {session_id} for supervisord")
        sandbox.process.create_session(session_id)
        sandbox.process.execute_session_command(
            session_id,
            SessionExecuteRequest(
                command="exec /usr/bin/supervisord -n -c /etc/supervisor/conf.d/supervisord.conf",
                var_async=True,
            ),
        )
        time.sleep(25)
        logger.info(f"Supervisord started in session {session_id}")
    except Exception as exc:
        logger.error(f"Error starting supervisord session: {str(exc)}")
        raise


def create_sandbox(password: str, project_id: str = None):
    logger.info("Creating new Daytona sandbox environment")
    runtime = _get_daytona_runtime()
    CreateSandboxFromImageParams = runtime["CreateSandboxFromImageParams"]
    Resources = runtime["Resources"]
    daytona = runtime["daytona"]
    labels = {"id": project_id} if project_id else None
    params = CreateSandboxFromImageParams(
        image=daytona_settings.sandbox_image_name,
        public=True,
        labels=labels,
        env_vars={
            "CHROME_PERSISTENT_SESSION": "true",
            "RESOLUTION": "1024x768x24",
            "RESOLUTION_WIDTH": "1024",
            "RESOLUTION_HEIGHT": "768",
            "VNC_PASSWORD": password,
            "ANONYMIZED_TELEMETRY": "false",
            "CHROME_PATH": "",
            "CHROME_USER_DATA": "",
            "CHROME_DEBUGGING_PORT": "9222",
            "CHROME_DEBUGGING_HOST": "localhost",
            "CHROME_CDP": "",
        },
        resources=Resources(cpu=2, memory=4, disk=5),
        auto_stop_interval=15,
        auto_archive_interval=24 * 60,
    )
    sandbox = daytona.create(params)
    logger.info(f"Sandbox created with ID: {sandbox.id}")
    start_supervisord_session(sandbox)
    logger.info("Sandbox environment successfully initialized")
    return sandbox


async def delete_sandbox(sandbox_id: str):
    logger.info(f"Deleting sandbox with ID: {sandbox_id}")
    try:
        daytona = _get_daytona_runtime()["daytona"]
        sandbox = daytona.get(sandbox_id)
        daytona.delete(sandbox)
        logger.info(f"Successfully deleted sandbox {sandbox_id}")
        return True
    except Exception as exc:
        logger.error(f"Error deleting sandbox {sandbox_id}: {str(exc)}")
        raise


__all__ = [
    "create_sandbox",
    "delete_sandbox",
    "get_session_execute_request_cls",
    "get_or_start_sandbox",
    "start_supervisord_session",
]
