"""Asset boundary for Uniflo personal-space records.

The P3.1 index is a small, best-effort JSON store scoped to the active workspace.
"""

from uniflo.assets.store import AssetStore
from uniflo.assets.types import AssetRecord
from uniflo.assets.service import AssetService

__all__ = (
    "AssetRecord",
    "AssetService",
    "AssetStore",
)
