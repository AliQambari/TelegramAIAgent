"""OpenAI tool schemas for the persian domain."""

from typing import Any, Dict, List

PERSIAN_TOOL_SCHEMAS: List[Dict[str, Any]] = [{'type': 'function',
  'function': {'name': 'get_persian_date',
               'description': 'Get current Persian/Jalali date',
               'parameters': {'type': 'object', 'properties': {}}}},
 {'type': 'function',
  'function': {'name': 'get_next_holiday',
               'description': 'Get next Iranian holiday',
               'parameters': {'type': 'object', 'properties': {}}}},
 {'type': 'function',
  'function': {'name': 'get_all_upcoming_holidays',
               'description': 'Get list of upcoming Iranian holidays',
               'parameters': {'type': 'object', 'properties': {'limit': {'type': 'integer'}}}}}]

__all__ = ["PERSIAN_TOOL_SCHEMAS"]
