from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Dict, Optional, Protocol

from shared.config.backend_config import SandboxSettings

if TYPE_CHECKING:  # pragma: no cover
    from modules.orchestration.runtime.sandbox.core.sandbox import DockerSandbox


class SandboxFileOperations(Protocol):
    async def copy_from(self, container_path: str, local_path: str) -> None:
        ...

    async def copy_to(self, local_path: str, container_path: str) -> None:
        ...

    async def read_file(self, path: str) -> str:
        ...

    async def write_file(self, path: str, content: str) -> None:
        ...


class BaseSandboxClient(ABC):
    @abstractmethod
    async def create(
        self,
        config: Optional[SandboxSettings] = None,
        volume_bindings: Optional[Dict[str, str]] = None,
    ) -> None:
        """Create sandbox."""

    @abstractmethod
    async def run_command(self, command: str, timeout: Optional[int] = None) -> str:
        """Execute command."""

    @abstractmethod
    async def copy_from(self, container_path: str, local_path: str) -> None:
        """Copy file from container."""

    @abstractmethod
    async def copy_to(self, local_path: str, container_path: str) -> None:
        """Copy file to container."""

    @abstractmethod
    async def read_file(self, path: str) -> str:
        """Read file."""

    @abstractmethod
    async def write_file(self, path: str, content: str) -> None:
        """Write file."""

    @abstractmethod
    async def cleanup(self) -> None:
        """Cleanup resources."""


class LocalSandboxClient(BaseSandboxClient):
    def __init__(self):
        self.sandbox: Optional["DockerSandbox"] = None

    async def create(
        self,
        config: Optional[SandboxSettings] = None,
        volume_bindings: Optional[Dict[str, str]] = None,
    ) -> None:
        from modules.orchestration.runtime.sandbox.core.sandbox import DockerSandbox

        self.sandbox = DockerSandbox(config, volume_bindings)
        await self.sandbox.create()

    async def run_command(self, command: str, timeout: Optional[int] = None) -> str:
        if not self.sandbox:
            raise RuntimeError("Sandbox not initialized")
        return await self.sandbox.run_command(command, timeout)

    async def copy_from(self, container_path: str, local_path: str) -> None:
        if not self.sandbox:
            raise RuntimeError("Sandbox not initialized")
        await self.sandbox.copy_from(container_path, local_path)

    async def copy_to(self, local_path: str, container_path: str) -> None:
        if not self.sandbox:
            raise RuntimeError("Sandbox not initialized")
        await self.sandbox.copy_to(local_path, container_path)

    async def read_file(self, path: str) -> str:
        if not self.sandbox:
            raise RuntimeError("Sandbox not initialized")
        return await self.sandbox.read_file(path)

    async def write_file(self, path: str, content: str) -> None:
        if not self.sandbox:
            raise RuntimeError("Sandbox not initialized")
        await self.sandbox.write_file(path, content)

    async def cleanup(self) -> None:
        if self.sandbox:
            await self.sandbox.cleanup()
            self.sandbox = None


def create_sandbox_client() -> LocalSandboxClient:
    return LocalSandboxClient()


SANDBOX_CLIENT = create_sandbox_client()


__all__ = [
    "BaseSandboxClient",
    "LocalSandboxClient",
    "SANDBOX_CLIENT",
    "SandboxFileOperations",
    "create_sandbox_client",
]
