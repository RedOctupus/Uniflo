from __future__ import annotations

import datetime as dt
import re
from typing import Any


def schema_field_names(*schemas: dict[str, Any] | None) -> list[str]:
    fields: list[str] = []

    def add(value: Any) -> None:
        text = str(value or "").strip()
        if text and text not in fields:
            fields.append(text)

    for schema in schemas:
        if not isinstance(schema, dict):
            continue
        for key in _field_container(schema):
            add(key)
        for key in schema.get("required") or []:
            add(key)
        for group in schema.get("required_one_of") or []:
            for key in _as_list(group):
                add(_top_level_key(key))
        for keyword in ("oneOf", "anyOf"):
            for item in schema.get(keyword) or []:
                if not isinstance(item, dict):
                    continue
                for key in item.get("required") or []:
                    add(_top_level_key(key))
                for key in _field_container(item):
                    add(key)
    return fields


def required_paths(schema: dict[str, Any] | None) -> list[str]:
    if not isinstance(schema, dict):
        return []
    required: list[str] = []

    def add(value: Any) -> None:
        text = str(value or "").strip()
        if text and text not in required:
            required.append(text)

    for key in schema.get("required") or []:
        add(key)
    return required


def required_path_groups(*schemas: dict[str, Any] | None) -> list[list[str]]:
    groups: list[list[str]] = []

    def add_group(values: Any) -> None:
        group = [str(item).strip() for item in _as_list(values) if str(item or "").strip()]
        if group and group not in groups:
            groups.append(group)

    for schema in schemas:
        if not isinstance(schema, dict):
            continue
        for key in schema.get("required") or []:
            add_group([key])
    return groups


def required_alternative_groups(*schemas: dict[str, Any] | None) -> list[list[str]]:
    groups: list[list[str]] = []

    def add_group(values: Any) -> None:
        group = [str(item).strip() for item in _as_list(values) if str(item or "").strip()]
        if group and group not in groups:
            groups.append(group)

    for schema in schemas:
        if not isinstance(schema, dict):
            continue
        for group in schema.get("required_one_of") or []:
            add_group(group)
        for keyword in ("oneOf", "anyOf"):
            for item in schema.get(keyword) or []:
                if isinstance(item, dict):
                    add_group(item.get("required") or [])
    return groups


def path_exists(container: dict[str, Any], path: str) -> bool:
    value = get_path(container, path, missing=None)
    return value not in (None, "")


def get_path(container: Any, path: str, *, missing: Any = "") -> Any:
    current = container
    for part in str(path or "").split("."):
        if part == "":
            continue
        if isinstance(current, dict):
            current = current.get(part, missing)
        elif isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return missing
        else:
            return missing
        if current is missing:
            return missing
    return current


def set_path(container: dict[str, Any], path: str, value: Any) -> None:
    parts = [part for part in str(path or "").split(".") if part]
    if not parts:
        return
    current = container
    for part in parts[:-1]:
        next_value = current.get(part)
        if not isinstance(next_value, dict):
            next_value = {}
            current[part] = next_value
        current = next_value
    current[parts[-1]] = value


def apply_provider_mappings(inputs: dict[str, Any], schema: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(schema, dict):
        return inputs
    mappings = schema.get("mappings") or schema.get("provider_mappings") or []
    if not isinstance(mappings, list) or not mappings:
        return inputs
    mapped = dict(inputs)
    adapter_config = dict(mapped.get("adapter_config") or {})
    context = {**mapped, "adapter_config": adapter_config}
    for mapping in mappings:
        if not isinstance(mapping, dict):
            continue
        target = str(mapping.get("target") or "").strip()
        if not target:
            continue
        value = _mapping_value(context, mapping)
        if value in (None, ""):
            continue
        if target.startswith("adapter_config."):
            set_path(adapter_config, target[len("adapter_config.") :], value)
        else:
            set_path(mapped, target, value)
            adapter_config.setdefault(target, value)
        context = {**mapped, "adapter_config": adapter_config}
    if adapter_config:
        mapped["adapter_config"] = adapter_config
    return mapped


def requested_coverage_values(
    *,
    input_context: dict[str, Any],
    check: dict[str, Any],
) -> list[str]:
    input_spec = check.get("input") if isinstance(check, dict) else {}
    if not isinstance(input_spec, dict):
        return []
    range_spec = input_spec.get("range")
    if isinstance(range_spec, dict):
        start = get_path(input_context, str(range_spec.get("start_path") or ""), missing="")
        end = get_path(input_context, str(range_spec.get("end_path") or ""), missing="")
        if start and end and str(range_spec.get("expand") or "") == "date":
            return expand_date_range(str(start), str(end))
        return _dedupe([start, end])
    path = str(input_spec.get("path") or "").strip()
    value = get_path(input_context, path, missing="") if path else ""
    if isinstance(value, list):
        return _dedupe(value)
    return _dedupe([value])


def record_coverage_values(records: list[dict[str, Any]], check: dict[str, Any]) -> list[str]:
    record_spec = check.get("record") if isinstance(check, dict) else {}
    paths = record_spec.get("paths") if isinstance(record_spec, dict) else []
    values: list[Any] = []
    for record in records:
        if not isinstance(record, dict):
            continue
        for path in paths or []:
            values.append(get_path(record, str(path), missing=""))
    return _dedupe(values)


def expand_date_range(start: str, end: str) -> list[str]:
    try:
        start_date = dt.date.fromisoformat(start)
        end_date = dt.date.fromisoformat(end)
    except ValueError:
        return _dedupe([start, end])
    if start_date > end_date:
        return _dedupe([start, end])
    return [
        (start_date + dt.timedelta(days=offset)).isoformat()
        for offset in range((end_date - start_date).days + 1)
    ]


def extract_iso_dates(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    dates: list[str] = []
    for item in values:
        for match in re.findall(r"20\d{2}-\d{2}-\d{2}", str(item or "")):
            if match not in dates:
                dates.append(match)
    return dates


def _mapping_value(context: dict[str, Any], mapping: dict[str, Any]) -> Any:
    if "value" in mapping:
        return mapping.get("value")
    for source in mapping.get("sources") or []:
        value = get_path(context, str(source), missing="")
        if value not in (None, ""):
            return value
    return None


def _field_container(schema: dict[str, Any]) -> dict[str, Any]:
    fields = schema.get("fields")
    if isinstance(fields, dict):
        return fields
    properties = schema.get("properties")
    if isinstance(properties, dict):
        return properties
    schema_keywords = {
        "type",
        "required",
        "required_one_of",
        "oneOf",
        "anyOf",
        "fields",
        "properties",
        "mappings",
        "provider_mappings",
        "execution",
        "output_verification",
        "adapter_name",
    }
    legacy_fields = {
        key: value
        for key, value in schema.items()
        if key not in schema_keywords and isinstance(value, dict)
    }
    if legacy_fields:
        return legacy_fields
    return {}


def _top_level_key(path: Any) -> str:
    return str(path or "").split(".", 1)[0]


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def _dedupe(values: list[Any]) -> list[str]:
    out: list[str] = []
    for value in values:
        if value in (None, ""):
            continue
        text = str(value).strip()
        if text and text not in out:
            out.append(text)
    return out
