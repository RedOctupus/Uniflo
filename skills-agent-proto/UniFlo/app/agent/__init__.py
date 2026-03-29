from app.agent.base import BaseAgent
from app.agent.toolcall import ToolCallAgent
try:
    from app.agent.browser import BrowserAgent
except ImportError:  # pragma: no cover
    BrowserAgent = None  # type: ignore

try:
    from app.agent.mcp import MCPAgent
except ImportError:  # pragma: no cover
    MCPAgent = None  # type: ignore

try:
    from app.agent.react import ReActAgent
except ImportError:  # pragma: no cover
    ReActAgent = None  # type: ignore

try:
    from app.agent.swe import SWEAgent
except ImportError:  # pragma: no cover
    SWEAgent = None  # type: ignore


__all__ = [
    "BaseAgent",
    "ToolCallAgent",
]

if BrowserAgent is not None:
    __all__.insert(1, "BrowserAgent")
if ReActAgent is not None:
    __all__.insert(2, "ReActAgent")
if SWEAgent is not None:
    __all__.insert(3, "SWEAgent")
if MCPAgent is not None:
    __all__.append("MCPAgent")
