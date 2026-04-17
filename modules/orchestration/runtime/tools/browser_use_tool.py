"""
Compatibility wrapper for the old browser-use tool module name.

The refactored repository keeps the implementation in `browser_use.py`. This
module exists so older orchestration code can be migrated into the current
structure without reintroducing the legacy package layout.
"""

from modules.orchestration.runtime.tools.browser_use import BrowserUseTool

__all__ = ["BrowserUseTool"]
