"""Public API draft for the data_ingest module.

This file is a collaboration contract for module owners. It lists the
recommended external boundary for ``modules.data_ingest`` without changing
current runtime behavior.

Status: planned / recommended boundary
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from shared.schemas.data_result import DataResult
    from shared.schemas.skill_manifest import SkillManifest
    from modules.data_ingest.skill_registry import SkillBundle


class DataIngestFetcher(Protocol):
    """Fetch structured data from one platform/category pair.

    Goal:
        Provide one stable entry for other modules to request external data.
    Input:
        platform, category, query, plus optional runtime parameters.
    Output:
        A ``DataResult`` object that business logic and orchestration can consume.
    """

    def __call__(
        self,
        *,
        platform: str,
        category: str,
        query: str,
        **kwargs: Any,
    ) -> "DataResult": ...


class SkillRegistryAPI(Protocol):
    """Read and manage locally available skills.

    Goal:
        Let other modules discover, filter, and load skills without depending on
        local file layout or manifest parsing details.
    """

    def list_manifests(self, **filters: Any) -> list["SkillManifest"]:
        """Return the registered skill manifests matching the given filters."""

    def load_bundle(self, skill_id: str) -> "SkillBundle":
        """Return the full local asset bundle for one skill."""

    def register(self, bundle: "SkillBundle", **kwargs: Any) -> "SkillManifest":
        """Register a downloaded or newly created skill into the local library."""


class SkillFactoryAPI(Protocol):
    """Create a new local skill definition.

    Goal:
        Give orchestration a stable boundary for auto-created skills without
        exposing file write details.
    """

    def create_skill(self, **definition: Any) -> "SkillManifest":
        """Create, persist, and register a new skill definition."""


def fetch(
    *,
    platform: str,
    category: str,
    query: str,
    **kwargs: Any,
) -> "DataResult":
    """Recommended data ingest entry.

    This is a declaration only. Implementers may back it with tools, services,
    or connectors, as long as it returns ``DataResult``.
    """
    ...


def list_skill_manifests(**filters: Any) -> list["SkillManifest"]:
    """Recommended registry query entry for cross-module usage."""
    ...


def load_skill_bundle(skill_id: str) -> "SkillBundle":
    """Recommended skill asset loading entry for cross-module usage."""
    ...


def register_skill(bundle: "SkillBundle", **kwargs: Any) -> "SkillManifest":
    """Recommended skill registration entry after download or local creation."""
    ...


def create_skill(**definition: Any) -> "SkillManifest":
    """Recommended skill creation entry for auto-create flows."""
    ...


INTERNALS_NOT_RECOMMENDED = (
    "modules.data_ingest.core.connectors",
    "modules.data_ingest.core.service",
    "modules.data_ingest.skill_registry.registry",
)

CURRENT_ENTRYPOINTS = (
    "modules.data_ingest.skill_registry",
    "modules.data_ingest.tools.data_ingest_fetch",
    "shared.schemas.data_result",
)

