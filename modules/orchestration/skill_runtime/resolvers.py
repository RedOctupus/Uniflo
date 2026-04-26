from __future__ import annotations

from typing import Any

import httpx

from modules.orchestration.skill_runtime.llm_agent_policy import policy_service
from shared.schemas.llm_agent_policy import PolicyContext, PolicyRisk, PolicyTask


DEFAULT_GEO_TIMEOUT_SECONDS = 8.0


def resolver_declarations_from_manifest(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    resolvers = manifest.get("resolvers") if isinstance(manifest, dict) else []
    return [item for item in resolvers if isinstance(item, dict)]


async def apply_resolvers(
    *,
    inputs: dict[str, Any],
    manifest: dict[str, Any] | None = None,
    resolver_declarations: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    declarations = list(resolver_declarations or resolver_declarations_from_manifest(manifest or {}))
    resolved_inputs = dict(inputs or {})
    evidence: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for declaration in declarations:
        resolver_type = str(declaration.get("type") or "")
        if resolver_type != "geo_coordinates":
            continue
        result = await resolve_geo_coordinates(resolved_inputs, declaration)
        evidence.append(result)
        if result.get("error_code"):
            if declaration.get("required", True):
                errors.append(result)
            continue
        target_fields = [
            str(item)
            for item in (declaration.get("target_fields") or [])
            if str(item or "").strip()
        ]
        if not target_fields:
            target_fields = ["location", "latitude", "longitude", "timezone"]
        for key in target_fields:
            if result.get(key) not in (None, ""):
                resolved_inputs[key] = result[key]
        current_adapter_config = resolved_inputs.get("adapter_config")
        adapter_config = dict(current_adapter_config) if isinstance(current_adapter_config, dict) else {}
        for key in target_fields:
            if result.get(key) not in (None, ""):
                adapter_config[key] = result[key]
        if adapter_config:
            resolved_inputs["adapter_config"] = adapter_config
    return resolved_inputs, evidence, errors


async def resolve_geo_coordinates(
    inputs: dict[str, Any],
    declaration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    declaration = declaration or {}
    source_fields = list(declaration.get("source_fields") or [])
    if not source_fields:
        source_fields = [
            key
            for key, value in inputs.items()
            if key not in {"adapter_config", "resolvers", "provider_config_schema"}
            and value not in (None, "")
        ]
    explicit_lat = _float_or_none(inputs.get("latitude"))
    explicit_lon = _float_or_none(inputs.get("longitude"))
    if explicit_lat is not None and explicit_lon is not None:
        return {
            "resolver_type": "geo_coordinates",
            "source_field": "latitude,longitude",
            "input_value": f"{explicit_lat},{explicit_lon}",
            "canonical_name": str(inputs.get("location") or inputs.get("city") or ""),
            "location": str(inputs.get("location") or inputs.get("city") or ""),
            "latitude": explicit_lat,
            "longitude": explicit_lon,
            "timezone": str(inputs.get("timezone") or declaration.get("default_timezone") or "auto"),
            "confidence": 1.0,
            "source": "provided_coordinates",
            "field_sources": [],
            "alternatives": [],
            "recoverable": False,
        }
    source_field, raw_value = _first_location_value(inputs, source_fields)
    if not raw_value:
        return _resolver_error(
            "missing_resolver_input",
            "No location-like input was available for geo resolution.",
            source_field="",
            input_value="",
        )
    query, query_evidence, query_errors = await _location_query_from_contract(
        raw_value=raw_value,
        source_field=source_field,
        declaration=declaration,
        inputs=inputs,
    )
    if not query:
        if query_errors:
            return query_errors[0]
        return _resolver_error(
            "missing_resolver_input",
            "Location-like input did not contain a resolvable place.",
            source_field=source_field,
            input_value=raw_value,
        )
    timeout = float(declaration.get("timeout_seconds") or DEFAULT_GEO_TIMEOUT_SECONDS)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            result = await _resolve_with_open_meteo(client, query)
            if not result:
                result = await _resolve_with_nominatim(client, query)
    except Exception as exc:
        return _resolver_error(
            "geo_resolver_unavailable",
            f"Geo resolver failed before returning a match: {exc}",
            source_field=source_field,
            input_value=raw_value,
        )
    if not result:
        return _resolver_error(
            "geo_no_match",
            "No geographic match was found.",
            source_field=source_field,
            input_value=raw_value,
        )
    confidence = float(result.get("confidence") or 0.0)
    min_confidence = float(declaration.get("min_confidence") or 0.55)
    if confidence < min_confidence:
        result.update(
            {
                "error_code": "geo_low_confidence",
                "message": "Geographic match confidence is below the contract threshold.",
                "recoverable": True,
            }
        )
    result.update(
        {
            "resolver_type": "geo_coordinates",
            "source_field": source_field,
            "input_value": raw_value,
            "field_sources": [
                *query_evidence,
                {
                    "field": "location",
                    "source_type": "resolver",
                    "source_text_excerpt": raw_value[:120],
                    "confidence": confidence,
                }
            ],
        }
    )
    return result


async def _location_query_from_contract(
    *,
    raw_value: str,
    source_field: str,
    declaration: dict[str, Any],
    inputs: dict[str, Any],
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    if source_field != "query":
        return raw_value.strip(), [], []
    decision = await policy_service.normalize_arguments(
        PolicyContext(
            policy_task=PolicyTask.RESOLVER,
            user_text=raw_value,
            known_inputs=inputs,
            required_inputs=["location"],
            resolver_context={
                "resolver_type": declaration.get("type") or "geo_coordinates",
                "source_field": source_field,
                "source_fields": declaration.get("source_fields") or [],
                "target_fields": declaration.get("target_fields") or [],
                "provider_config_schema": declaration.get("provider_config_schema") or {},
                "instruction": (
                    "Extract only the place/location value required for geographic resolution. "
                    "Return no value when the location is ambiguous or absent."
                ),
            },
            tool_context={
                "allowed_fields": ["location", "canonical_name", "confidence"],
            },
            risk_level=PolicyRisk.MEDIUM,
        ),
        fallback_inputs={},
    )
    location = str(
        decision.normalized_inputs.get("location")
        or decision.provider_config.get("location")
        or ""
    ).strip()
    evidence = [
        item.model_dump(mode="json")
        for item in decision.field_sources
        if item.field in {"location", "canonical_name"}
    ]
    if not location:
        return "", evidence, [
            _resolver_error(
                "missing_resolver_input",
                "LLM-agent did not produce an unambiguous location for geo resolution.",
                source_field=source_field,
                input_value=raw_value,
            )
        ]
    return location, evidence, []


async def _resolve_with_open_meteo(client: httpx.AsyncClient, query: str) -> dict[str, Any] | None:
    response = await client.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": query, "count": 5, "language": "zh", "format": "json"},
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results") or []
    if not isinstance(results, list) or not results:
        return None
    ranked = sorted(
        results,
        key=lambda item: (int(item.get("population") or 0), str(item.get("feature_code") or "")),
        reverse=True,
    )
    top = ranked[0]
    population = int(top.get("population") or 0)
    confidence = 0.9 if population > 0 else 0.62
    return {
        "canonical_name": str(top.get("name") or query),
        "location": str(top.get("name") or query),
        "latitude": top.get("latitude"),
        "longitude": top.get("longitude"),
        "timezone": str(top.get("timezone") or "auto"),
        "country": str(top.get("country") or ""),
        "confidence": confidence,
        "source": "open_meteo_geocoding",
        "alternatives": [
            {
                "name": item.get("name"),
                "country": item.get("country"),
                "latitude": item.get("latitude"),
                "longitude": item.get("longitude"),
            }
            for item in ranked[1:4]
        ],
        "recoverable": False,
    }


async def _resolve_with_nominatim(client: httpx.AsyncClient, query: str) -> dict[str, Any] | None:
    response = await client.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": query, "format": "jsonv2", "limit": 5, "addressdetails": 1},
        headers={"User-Agent": "OpenUniflo/geo-resolver"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list) or not payload:
        return None
    ranked = sorted(payload, key=lambda item: float(item.get("importance") or 0.0), reverse=True)
    top = ranked[0]
    address = top.get("address") if isinstance(top.get("address"), dict) else {}
    canonical = (
        address.get("city")
        or address.get("town")
        or address.get("municipality")
        or address.get("state")
        or top.get("name")
        or top.get("display_name")
        or query
    )
    return {
        "canonical_name": str(canonical),
        "location": str(canonical),
        "latitude": _float_or_none(top.get("lat")),
        "longitude": _float_or_none(top.get("lon")),
        "timezone": "auto",
        "country": str(address.get("country") or ""),
        "confidence": min(0.9, max(0.55, float(top.get("importance") or 0.55))),
        "source": "nominatim",
        "alternatives": [
            {
                "name": item.get("name") or item.get("display_name"),
                "latitude": _float_or_none(item.get("lat")),
                "longitude": _float_or_none(item.get("lon")),
            }
            for item in ranked[1:4]
        ],
        "recoverable": False,
    }


def _first_location_value(inputs: dict[str, Any], source_fields: list[str]) -> tuple[str, str]:
    for field in source_fields:
        value = inputs.get(field)
        if value not in (None, ""):
            return field, str(value)
    adapter_config = inputs.get("adapter_config") if isinstance(inputs.get("adapter_config"), dict) else {}
    for field in source_fields:
        value = adapter_config.get(field)
        if value not in (None, ""):
            return f"adapter_config.{field}", str(value)
    return "", ""


def _resolver_error(code: str, message: str, *, source_field: str, input_value: str) -> dict[str, Any]:
    return {
        "resolver_type": "geo_coordinates",
        "source_field": source_field,
        "input_value": input_value,
        "canonical_name": "",
        "location": "",
        "latitude": None,
        "longitude": None,
        "timezone": "",
        "confidence": 0.0,
        "source": "generic_geo_resolver",
        "alternatives": [],
        "field_sources": [],
        "error_code": code,
        "message": message,
        "recoverable": True,
    }


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
