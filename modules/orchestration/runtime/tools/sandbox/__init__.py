__all__ = [
    "SandboxBrowserTool",
    "SandboxFilesTool",
    "SandboxShellTool",
    "SandboxVisionTool",
]


def __getattr__(name: str):
    if name == "SandboxBrowserTool":
        from modules.orchestration.runtime.tools.sandbox.sb_browser_tool import (
            SandboxBrowserTool,
        )

        return SandboxBrowserTool
    if name == "SandboxFilesTool":
        from modules.orchestration.runtime.tools.sandbox.sb_files_tool import (
            SandboxFilesTool,
        )

        return SandboxFilesTool
    if name == "SandboxShellTool":
        from modules.orchestration.runtime.tools.sandbox.sb_shell_tool import (
            SandboxShellTool,
        )

        return SandboxShellTool
    if name == "SandboxVisionTool":
        from modules.orchestration.runtime.tools.sandbox.sb_vision_tool import (
            SandboxVisionTool,
        )

        return SandboxVisionTool
    raise AttributeError(name)
