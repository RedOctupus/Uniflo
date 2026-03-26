from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any, ClassVar, Dict, Optional

from pydantic import Field

from modules.orchestration.runtime.tools.base import BaseTool
from shared.config.backend_config import config
from shared.utils.logger import logger

if TYPE_CHECKING:
    from daytona import Sandbox
else:
    Sandbox = Any


def _state_name(state: Any) -> str:
    value = getattr(state, "value", state)
    return str(value).upper()


@dataclass
class ThreadMessage:
    """
    Represents a message to be added to a thread.
    """

    type: str
    content: Dict[str, Any]
    is_llm_message: bool = False
    metadata: Optional[Dict[str, Any]] = None
    timestamp: Optional[float] = field(
        default_factory=lambda: datetime.now().timestamp()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "content": self.content,
            "is_llm_message": self.is_llm_message,
            "metadata": self.metadata or {},
            "timestamp": self.timestamp,
        }


class SandboxToolsBase(BaseTool):
    """Base class for sandbox tools that creates and resumes Daytona sandboxes lazily."""

    _urls_printed: ClassVar[bool] = False

    project_id: Optional[str] = None
    _sandbox: Optional[Sandbox] = None
    _sandbox_id: Optional[str] = None
    _sandbox_pass: Optional[str] = None
    workspace_path: str = Field(default="/workspace", exclude=True)
    _sessions: dict[str, str] = {}

    class Config:
        arbitrary_types_allowed = True
        underscore_attrs_are_private = True

    async def _ensure_sandbox(self) -> Sandbox:
        if self._sandbox is None:
            try:
                from modules.orchestration.runtime.daytona.sandbox import (
                    create_sandbox,
                )

                self._sandbox = create_sandbox(password=config.daytona.VNC_password)
                if not SandboxToolsBase._urls_printed:
                    vnc_link = self._sandbox.get_preview_link(6080)
                    website_link = self._sandbox.get_preview_link(8080)
                    vnc_url = vnc_link.url if hasattr(vnc_link, "url") else str(vnc_link)
                    website_url = (
                        website_link.url
                        if hasattr(website_link, "url")
                        else str(website_link)
                    )
                    print("\033[95m***")
                    print(f"VNC URL: {vnc_url}")
                    print(f"Website URL: {website_url}")
                    print("***\033[0m")
                    SandboxToolsBase._urls_printed = True
            except Exception as exc:
                logger.error(f"Error retrieving or starting sandbox: {exc}")
                raise
        else:
            sandbox_state = _state_name(getattr(self._sandbox, "state", ""))
            if sandbox_state in {"ARCHIVED", "STOPPED"}:
                logger.info(f"Sandbox is in {sandbox_state} state. Starting...")
                try:
                    from modules.orchestration.runtime.daytona.sandbox import (
                        start_supervisord_session,
                    )
                    from daytona import Daytona, DaytonaConfig

                    daytona_settings = config.daytona
                    daytona = Daytona(
                        DaytonaConfig(
                            api_key=daytona_settings.daytona_api_key,
                            server_url=daytona_settings.daytona_server_url,
                            target=daytona_settings.daytona_target,
                        )
                    )
                    daytona.start(self._sandbox)
                    start_supervisord_session(self._sandbox)
                except Exception as exc:
                    logger.error(f"Error starting sandbox: {exc}")
                    raise
        return self._sandbox

    @property
    def sandbox(self) -> Sandbox:
        if self._sandbox is None:
            raise RuntimeError("Sandbox not initialized. Call _ensure_sandbox() first.")
        return self._sandbox

    @property
    def sandbox_id(self) -> str:
        if self._sandbox_id is None:
            raise RuntimeError(
                "Sandbox ID not initialized. Call _ensure_sandbox() first."
            )
        return self._sandbox_id

    def clean_path(self, path: str) -> str:
        path = path.lstrip("/")
        workspace = self.workspace_path.lstrip("/")
        if path.startswith(workspace):
            path = path[len(workspace) :]
        if path.startswith("workspace/"):
            path = path[9:]
        return path.lstrip("/")


__all__ = ["Sandbox", "SandboxToolsBase", "ThreadMessage"]
