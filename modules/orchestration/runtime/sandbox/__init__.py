from modules.orchestration.runtime.sandbox.client import (
    BaseSandboxClient,
    LocalSandboxClient,
    SANDBOX_CLIENT,
    create_sandbox_client,
)
from modules.orchestration.runtime.sandbox.core.exceptions import (
    SandboxError,
    SandboxResourceError,
    SandboxTimeoutError,
)

try:
    from modules.orchestration.runtime.sandbox.core.manager import SandboxManager
    from modules.orchestration.runtime.sandbox.core.sandbox import DockerSandbox
except ModuleNotFoundError:
    SandboxManager = None  # type: ignore
    DockerSandbox = None  # type: ignore

__all__ = [
    "BaseSandboxClient",
    "LocalSandboxClient",
    "create_sandbox_client",
    "SANDBOX_CLIENT",
    "SandboxError",
    "SandboxTimeoutError",
    "SandboxResourceError",
]

if SandboxManager is not None:
    __all__.insert(0, "SandboxManager")
if DockerSandbox is not None:
    __all__.insert(0, "DockerSandbox")
