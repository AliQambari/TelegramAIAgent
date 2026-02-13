"""OpenAI tool schemas for the utility domain."""

from typing import Any, Dict, List

UTILITY_TOOL_SCHEMAS: List[Dict[str, Any]] = [{'type': 'function',
  'function': {'name': 'summarize_chat',
               'description': 'Summarize recent messages in a chat using AI. Highlights key '
                              'topics, decisions, and action items.',
               'parameters': {'type': 'object',
                              'properties': {'chat_id': {'type': ['integer', 'string'],
                                                         'description': 'Chat to summarize'},
                                             'limit': {'type': 'integer',
                                                       'description': 'Number of recent messages '
                                                                      'to analyze (default 50, max '
                                                                      '200)'},
                                             'language': {'type': 'string',
                                                          'description': 'Language for summary '
                                                                         '(default: same as chat). '
                                                                         'e.g. English, Persian, '
                                                                         'French'}},
                              'required': ['chat_id']}}},
 {'type': 'function',
  'function': {'name': 'translate_text',
               'description': 'Translate text between languages. Codes: en, fa, fr, de, es, ar, '
                              'zh, ja, ko, ru, tr, it, pt, etc.',
               'parameters': {'type': 'object',
                              'properties': {'text': {'type': 'string',
                                                      'description': 'Text to translate'},
                                             'target_lang': {'type': 'string',
                                                             'description': 'Target language code '
                                                                            "(e.g. 'en', 'fa', "
                                                                            "'fr')"},
                                             'source_lang': {'type': 'string',
                                                             'description': 'Source language code '
                                                                            "(default: 'auto')"}},
                              'required': ['text', 'target_lang']}}},
 {'type': 'function',
  'function': {'name': 'get_weather',
               'description': 'Get current weather and 3-day forecast for any city worldwide',
               'parameters': {'type': 'object',
                              'properties': {'city': {'type': 'string',
                                                      'description': "City name (e.g. 'Tehran', "
                                                                     "'London', 'New York')"}},
                              'required': ['city']}}},
 {'type': 'function',
  'function': {'name': 'get_dashboard',
               'description': 'Get unified overview of all memories, scheduled tasks, and channel '
                              "schedules in one call. USE WHEN: User asks 'show me everything', "
                              "'what do I have', 'my dashboard', 'overview', or wants to see all "
                              'saved data at once.',
               'parameters': {'type': 'object', 'properties': {}}}}]

__all__ = ["UTILITY_TOOL_SCHEMAS"]
