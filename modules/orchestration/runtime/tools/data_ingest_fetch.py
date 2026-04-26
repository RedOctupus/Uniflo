from __future__ import annotations

import json
from typing import Any, Dict, Optional

from modules.business_logic.models import DataRequest
from modules.business_logic.public_api import route_data_request
from modules.data_ingest import fetch
from modules.orchestration.runtime.tools.base import BaseTool, ToolResult
from modules.orchestration.skill_runtime.input_normalization import normalize_tool_args_with_policy
from modules.orchestration.skill_runtime.contract_schema import (
    record_coverage_values,
    requested_coverage_values,
)


class DataIngestFetchTool(BaseTool):
    name: str = "data_ingest_fetch"
    description: str = (
        "Fetch public platform data through the unified data-ingest layer and return a DataResult JSON object. "
        "For user-facing travel, attraction ticket, hotel, restaurant, leisure, shop, or local-life requests, "
        "prefer business mode with domain/resource instead of guessing a concrete platform. "
        "Use domain='travel', resource='attraction' for scenic spots, tickets, POIs, and tour packages; "
        "domain='travel', resource='hotel' for hotels; domain='local_life', resource='food' for restaurants. "
        "Business mode routes Meituan travel/local-life requests to the preset meituan-travel skill when appropriate."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "platform": {
                "type": "string",
                "description": "Concrete provider for provider mode only, e.g. taobao, ctrip, meituan, xiaohongshu, weather. Do not put business domains like travel/china here.",
            },
            "category": {
                "type": "string",
                "description": "Concrete provider category for provider mode only, e.g. product, hotel, attraction, food, content, forecast.",
            },
            "domain": {
                "type": "string",
                "description": "Business domain for business mode. Use travel for trips, hotels, attractions, tickets, POIs, tour packages; local_life for restaurants, shops, leisure, group-buying; weather for forecasts.",
            },
            "resource": {
                "type": "string",
                "description": "Business resource for business mode. Use attraction for tickets/POIs/scenic spots, hotel for lodging, food for restaurants, shop/product/leisure for local life.",
            },
            "query": {"type": "string"},
            "constraints": {"type": "object"},
            "ttl_seconds": {"type": "integer", "default": 1800},
            "force_refresh": {"type": "boolean", "default": False},
            "max_retries": {"type": "integer", "default": 2},
            "min_interval_seconds": {"type": "number", "default": 0},
            "adapter_name": {"type": "string", "default": "mock"},
            "adapter_config": {"type": "object"},
        },
        "required": ["query"],
    }

    async def execute(
        self,
        platform: Optional[str] = None,
        category: Optional[str] = None,
        domain: Optional[str] = None,
        resource: Optional[str] = None,
        query: str = "",
        constraints: Optional[Dict[str, Any]] = None,
        ttl_seconds: int = 1800,
        force_refresh: bool = False,
        max_retries: int = 2,
        min_interval_seconds: float = 0.0,
        adapter_name: str = "mock",
        adapter_config: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> ToolResult:
        from shared.schemas.errors import ErrorCodes

        normalized_args, policy_evidence = await normalize_tool_args_with_policy(
            tool_name=self.name,
            args={
                "platform": platform,
                "category": category,
                "domain": domain,
                "resource": resource,
                "query": query,
                "constraints": constraints or {},
                "ttl_seconds": ttl_seconds,
                "force_refresh": force_refresh,
                "max_retries": max_retries,
                "min_interval_seconds": min_interval_seconds,
                "adapter_name": adapter_name,
                "adapter_config": adapter_config or {},
                "resolvers": kwargs.get("resolvers") or [],
                "provider_config_schema": kwargs.get("provider_config_schema") or {},
            },
            user_inputs={
                "query": query,
                **(constraints or {}),
                "adapter_config": adapter_config or {},
            },
        )
        blocking_policy_reason = self._blocking_policy_reason(policy_evidence)
        if blocking_policy_reason:
            res = self.fail_response(
                msg=blocking_policy_reason,
                summary="Tool argument policy did not produce required provider inputs.",
            )
            res.error_code = ErrorCodes.INVALID_ARGUMENTS
            res.status = "failed"
            res.metadata.update(
                {
                    "mode": "business" if bool(domain and resource) else "provider",
                    "policy_evidence": policy_evidence,
                }
            )
            return res
        platform = normalized_args.get("platform") or platform
        category = normalized_args.get("category") or category
        domain = normalized_args.get("domain") or domain
        resource = normalized_args.get("resource") or resource
        query = normalized_args.get("query") or query
        constraints = normalized_args.get("constraints") or constraints
        ttl_seconds = normalized_args.get("ttl_seconds", ttl_seconds)
        force_refresh = normalized_args.get("force_refresh", force_refresh)
        max_retries = normalized_args.get("max_retries", max_retries)
        min_interval_seconds = normalized_args.get(
            "min_interval_seconds", min_interval_seconds
        )
        adapter_name = normalized_args.get("adapter_name") or adapter_name
        adapter_config = normalized_args.get("adapter_config") or adapter_config
        provider_config_schema = kwargs.get("provider_config_schema") or {}

        use_business_mode = bool(domain and resource)

        if not use_business_mode and not (platform and category and query):
            res = self.fail_response(
                msg="Either (platform, category, query) or (domain, resource, query) must be provided.",
                summary="Invalid arguments for data_ingest_fetch.",
            )
            res.error_code = ErrorCodes.INVALID_ARGUMENTS
            res.status = "failed"
            return res

        resolved_platform = platform
        resolved_category = category
        resolved_adapter = adapter_name
        router_reason = None
        fallback_routes = []
        resolved_adapter_config = dict(adapter_config or {})
        if isinstance(provider_config_schema, dict):
            execution_contract = provider_config_schema.get("execution")
            if isinstance(execution_contract, dict):
                resolved_adapter_config["_provider_execution_contract"] = execution_contract
        if not use_business_mode and constraints:
            resolved_adapter_config = {
                **(constraints or {}),
                **resolved_adapter_config,
            }

        if use_business_mode:
            req = DataRequest(
                domain=domain or "",
                resource=resource or "",
                query=query,
                constraints=constraints or {},
            )
            routes = route_data_request(req)
            if not routes:
                res = self.fail_response(
                    msg=f"No route found for domain='{domain}' resource='{resource}'.",
                    summary="Data router could not resolve a provider route.",
                )
                res.error_code = ErrorCodes.ROUTING_ERROR
                res.status = "failed"
                return res

            selected = sorted(routes, key=lambda r: r.priority)[0]
            resolved_platform = selected.platform
            resolved_category = selected.category
            resolved_adapter = selected.adapter_name or adapter_name
            resolved_adapter_config = {
                **(constraints or {}),
                **resolved_adapter_config,
            }
            router_reason = selected.reason
            fallback_routes = [f.model_dump(mode="json") for f in selected.fallbacks]

        # Compatibility path guardrails for explicit provider mode only.
        misrouted_domains = {"travel", "shopping", "research", "ecommerce", "local_life"}
        if not use_business_mode and resolved_platform and resolved_platform.lower() in misrouted_domains:
            res = self.fail_response(
                msg=f"Invalid platform '{resolved_platform}'. It appears to be a business domain.",
                summary=f"'{resolved_platform}' is not a concrete data platform. Use 'taobao', 'ctrip', 'xiaohongshu', 'weather', etc.",
            )
            res.error_code = ErrorCodes.ROUTING_ERROR
            res.status = "failed"
            return res

        try:
            result = await fetch(
                platform=resolved_platform or "",
                category=resolved_category or "",
                query=query,
                context={
                    "ttl_seconds": ttl_seconds,
                    "force_refresh": force_refresh,
                    "max_retries": max_retries,
                    "min_interval_seconds": min_interval_seconds,
                    "adapter_name": resolved_adapter,
                    "adapter_config": resolved_adapter_config,
                },
            )
            payload = result.model_dump(mode="json")
            unsafe_reason = self._unsafe_provider_payload(
                payload,
                adapter_name=resolved_adapter,
                adapter_config=resolved_adapter_config,
                provider_config_schema=provider_config_schema,
            )
            if unsafe_reason:
                res = self.fail_response(
                    msg=unsafe_reason,
                    summary="Provider output did not satisfy the tool argument policy safety contract.",
                )
                res.error_code = ErrorCodes.FETCH_ERROR
                res.status = "failed"
                res.metadata.update(
                    {
                        "mode": "business" if use_business_mode else "provider",
                        "resolved_platform": resolved_platform,
                        "resolved_category": resolved_category,
                        "resolved_adapter_name": resolved_adapter,
                        "policy_evidence": {
                            "policy_source": "deterministic_guardrail",
                            "safety_blocks": [
                                {
                                    "code": "provider_contract_violation",
                                    "message": unsafe_reason,
                                    "recoverable": True,
                                }
                            ],
                        },
                    }
                )
                return res
            res = self.success_response(payload)
            res.status = "completed"
            res.metadata.update(
                {
                    "mode": "business" if use_business_mode else "provider",
                    "resolved_platform": resolved_platform,
                    "resolved_category": resolved_category,
                    "resolved_adapter_name": resolved_adapter,
                    "policy_evidence": {
                        **policy_evidence,
                        "normalized_inputs": {
                            "platform": resolved_platform,
                            "category": resolved_category,
                            "domain": domain,
                            "resource": resource,
                            "query": query,
                            "constraints": constraints or {},
                            "adapter_config": resolved_adapter_config,
                        },
                    },
                }
            )
            if router_reason:
                res.metadata["router_reason"] = router_reason
            if fallback_routes:
                res.metadata["fallback_routes"] = fallback_routes
            return res
        except ValueError as e:
            # Catch enum errors like Platform(...) throwing ValueError
            res = self.fail_response(
                msg=str(e),
                summary="Please ensure platform and category are correct concrete values.",
            )
            res.error_code = ErrorCodes.INVALID_ARGUMENTS
            res.status = "failed"
            return res
        except Exception as e:
            res = self.fail_response(
                msg=str(e),
                summary=f"Data ingest fetch failed: {e}",
            )
            res.error_code = ErrorCodes.FETCH_ERROR
            res.status = "failed"
            return res

    @staticmethod
    def _unsafe_provider_payload(
        payload: dict[str, Any],
        *,
        adapter_name: str,
        adapter_config: dict[str, Any] | None = None,
        provider_config_schema: dict[str, Any] | None = None,
    ) -> str:
        adapter = (adapter_name or "").lower()
        errors = payload.get("errors") or []
        if errors:
            return f"Provider returned errors: {errors[0]}"
        records = payload.get("records") or []
        provider_backed = bool(adapter and adapter != "mock")
        if provider_backed and not records:
            return "Provider-backed result returned no usable records."
        contract_blocker = DataIngestFetchTool._contract_coverage_blocker(
            records=records,
            adapter_config=adapter_config or {},
            provider_config_schema=provider_config_schema or {},
        )
        if provider_backed and contract_blocker:
            return contract_blocker
        text = json.dumps(payload, ensure_ascii=False).lower()
        for marker in ("mock", "demo", "placeholder", "usage:", "command not found"):
            if provider_backed and marker in text:
                return f"Provider output contains unsafe marker: {marker}"
        return ""

    @staticmethod
    def _blocking_policy_reason(policy_evidence: dict[str, Any]) -> str:
        for block in policy_evidence.get("safety_blocks") or []:
            code = str(block.get("code") or "")
            if code in {"missing_required_input", "schema_mismatch"}:
                return str(block.get("message") or code)
        return ""

    @staticmethod
    def _contract_coverage_blocker(
        *,
        records: list[dict[str, Any]],
        adapter_config: dict[str, Any],
        provider_config_schema: dict[str, Any],
    ) -> str:
        verification = provider_config_schema.get("output_verification")
        if not isinstance(verification, dict):
            return ""
        coverage = verification.get("coverage")
        if not isinstance(coverage, list):
            return ""
        input_context = {"adapter_config": adapter_config}
        for check in coverage:
            if not isinstance(check, dict):
                continue
            requested = requested_coverage_values(input_context=input_context, check=check)
            if not requested:
                continue
            returned = record_coverage_values(records, check)
            missing = [item for item in requested if item not in returned]
            if missing:
                return (
                    "Provider output coverage mismatch: missing requested value(s) "
                    + ", ".join(missing)
                )
        return ""
