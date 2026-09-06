"""Mistral function-calling schemas and dispatcher."""
from __future__ import annotations

import json

from . import tools

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "catalog_search",
            "description": "Search the real product catalog. Only returns items "
                           "that exist. Filter by category, style, room type, and "
                           "max price. Out-of-stock items excluded by default.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string",
                                 "description": "e.g. Sofa, Coffee Table, TV Unit, Rug, Floor Lamp"},
                    "style": {"type": "string", "description": "e.g. Scandinavian"},
                    "room_type": {"type": "string", "description": "e.g. Living Room"},
                    "max_price": {"type": "integer", "description": "max price in INR"},
                    "in_stock_only": {"type": "boolean"},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "budget_calculator",
            "description": "Sum chosen item_ids and compare to budget. Reports "
                           "total, remaining, and flags unpriced/missing/out-of-stock items.",
            "parameters": {
                "type": "object",
                "properties": {
                    "item_ids": {"type": "array", "items": {"type": "string"}},
                    "budget_inr": {"type": "integer"},
                },
                "required": ["item_ids", "budget_inr"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "layout_fit_check",
            "description": "Check whether chosen item_ids physically fit the room "
                           "with circulation space. Returns fits true/false.",
            "parameters": {
                "type": "object",
                "properties": {
                    "item_ids": {"type": "array", "items": {"type": "string"}},
                    "length_cm": {"type": "integer"},
                    "width_cm": {"type": "integer"},
                },
                "required": ["item_ids", "length_cm", "width_cm"],
            },
        },
    },
]

_DISPATCH = {
    "catalog_search": tools.catalog_search,
    "budget_calculator": tools.budget_calculator,
    "layout_fit_check": tools.layout_fit_check,
}


def run_tool(name: str, arguments: str | dict) -> dict | list:
    args = json.loads(arguments) if isinstance(arguments, str) else arguments
    if name not in _DISPATCH:
        return {"error": f"unknown tool {name}"}
    return _DISPATCH[name](**args)
