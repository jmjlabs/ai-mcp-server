"""Lightweight JSON-Schema validator for MCP tool call arguments."""

from __future__ import annotations

from typing import Any


def validate_json_schema(
    instance: Any,
    schema: dict[str, Any],
    path: str = "$",
) -> None:
    """Validate instance against a JSON-Schema subset; raise ValueError on mismatch."""
    expected_type = schema.get("type")
    if expected_type == "object":
        if not isinstance(instance, dict):
            raise ValueError(f"{path}: expected object, got {type(instance).__name__}")
        required = schema.get("required") or []
        for req_key in required:
            if req_key not in instance:
                raise ValueError(f"{path}: missing required property {req_key}")
        props = schema.get("properties") or {}
        for key, val in instance.items():
            if key in props:
                validate_json_schema(val, props[key], f"{path}.{key}")
    elif expected_type == "string":
        if not isinstance(instance, str):
            raise ValueError(f"{path}: expected string, got {type(instance).__name__}")
        enum_vals = schema.get("enum")
        if enum_vals and instance not in enum_vals:
            raise ValueError(f"{path}: {instance} not in allowed {enum_vals}")
    elif expected_type == "integer":
        if isinstance(instance, bool) or not isinstance(instance, int):
            raise ValueError(f"{path}: expected integer, got {type(instance).__name__}")
        minimum = schema.get("minimum")
        if minimum is not None and instance < int(minimum):
            raise ValueError(f"{path}: {instance} < minimum {minimum}")
    elif expected_type == "number":
        if isinstance(instance, bool) or not isinstance(instance, (int, float)):
            raise ValueError(f"{path}: expected number, got {type(instance).__name__}")
    elif expected_type == "boolean":
        if not isinstance(instance, bool):
            raise ValueError(f"{path}: expected boolean, got {type(instance).__name__}")
    elif expected_type == "array":
        if not isinstance(instance, list):
            raise ValueError(f"{path}: expected array, got {type(instance).__name__}")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, elem in enumerate(instance):
                validate_json_schema(elem, item_schema, f"{path}[{idx}]")
