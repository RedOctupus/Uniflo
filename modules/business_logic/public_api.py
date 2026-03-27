"""Public API draft for the business_logic module.

This file documents the recommended external boundary for turning collected
data into business-facing results. It does not provide runtime implementations.

Status: planned / recommended boundary
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from shared.schemas.data_result import DataResult
    from shared.schemas.final_result import FinalResult
    from shared.schemas.normalized_result import NormalizedResult


class NormalizerAPI(Protocol):
    """Normalize one or more raw data batches into a stable business shape.

    Goal:
        Convert ``DataResult`` batches into a consistent intermediate result for
        later ranking, aggregation, and presentation.
    """

    def normalize(
        self,
        data_results: list["DataResult"],
        *,
        context: dict[str, Any] | None = None,
    ) -> "NormalizedResult":
        """Return a workflow-friendly normalized result."""


class ResultBuilderAPI(Protocol):
    """Build a user-facing result from normalized data.

    Goal:
        Produce the final recommended plan / summary object without exposing
        internal dedupe, sorting, or rationale-building details.
    """

    def build_result(
        self,
        normalized: "NormalizedResult",
        *,
        request: str,
        context: dict[str, Any] | None = None,
    ) -> "FinalResult":
        """Return a stable final result for API or frontend usage."""


def normalize(
    data_results: list["DataResult"],
    *,
    context: dict[str, Any] | None = None,
) -> "NormalizedResult":
    """Recommended normalization entry for cross-module usage."""
    ...


def build_result(
    normalized: "NormalizedResult",
    *,
    request: str,
    context: dict[str, Any] | None = None,
) -> "FinalResult":
    """Recommended final result construction entry for cross-module usage."""
    ...


INTERNALS_NOT_RECOMMENDED = (
    "internal dedupe helpers",
    "internal ranking helpers",
    "scenario-specific result assembly details",
)

CURRENT_ENTRYPOINTS = (
    "modules.business_logic.tools.normalize",
    "shared.schemas.normalized_result",
    "shared.schemas.final_result",
)

