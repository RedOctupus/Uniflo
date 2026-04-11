"""Public API draft for the business_logic module.

This file documents the recommended external boundary for turning collected
data into business-facing results. It does not provide runtime implementations.

Status: planned / recommended boundary
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from modules.business_logic.models import DataRequest, DataRoute
    from shared.schemas.data_result import DataResult
    from shared.schemas.final_result import FinalResult
    from shared.schemas.normalized_result import NormalizedResult


def normalize(
    data_results: list["DataResult"],
    *,
    context: dict[str, Any] | None = None,
) -> "NormalizedResult":
    """Recommended normalization entry for cross-module usage."""
    from modules.business_logic.services.normalize import NormalizeService

    return NormalizeService.normalize_data(data_results)


def build_result(
    normalized: "NormalizedResult",
    *,
    request: str,
    collected: list["DataResult"],
    context: dict[str, Any] | None = None,
) -> "FinalResult":
    """Recommended final result construction entry for cross-module usage."""
    from modules.business_logic.services.normalize import NormalizeService

    return NormalizeService.build_final_result(
        request=request,
        collected=collected,
        normalized=normalized,
    )


def normalize_task_semantics(
    user_request: str,
    *,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Recommended planner-like semantic normalization entry."""
    from modules.business_logic.services.normalize import NormalizeService

    return NormalizeService.normalize_task_semantics(user_request)


def route_data_request(
    req: "DataRequest",
    *,
    context: dict[str, Any] | None = None,
) -> list["DataRoute"]:
    """Recommended business data router entry."""
    from modules.business_logic.services.data_router import DataRouterService

    return DataRouterService.route_data_request(req)


INTERNALS_NOT_RECOMMENDED = (
    "internal dedupe helpers",
    "internal ranking helpers",
    "scenario-specific result assembly details",
)

CURRENT_ENTRYPOINTS = (
    "modules.business_logic.public_api",
    "shared.schemas.normalized_result",
    "shared.schemas.final_result",
)
