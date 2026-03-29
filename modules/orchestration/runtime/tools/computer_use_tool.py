"""
Compatibility wrapper for the old computer-use tool module name.

The refactored repository keeps the implementation in `computer_use.py`. This
module exists so older orchestration code can be migrated into the current
structure without reintroducing the legacy package layout.
"""

from modules.orchestration.runtime.tools.computer_use import ComputerUseTool

__all__ = ["ComputerUseTool"]
