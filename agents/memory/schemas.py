"""OpenAI tool schemas for the memory domain."""

from typing import Any, Dict, List

MEMORY_TOOL_SCHEMAS: List[Dict[str, Any]] = [{'type': 'function',
  'function': {'name': 'save_memory',
               'description': "Save a persistent memory/note. USE WHEN: User says 'remember', "
                              "'save', 'note this', or shares important info. DON'T USE: For "
                              'temporary data or chat messages. Key should be descriptive (e.g., '
                              "'ali_birthday', 'image_request_count').",
               'parameters': {'type': 'object',
                              'properties': {'key': {'type': 'string',
                                                     'description': 'Unique identifier (e.g., '
                                                                    "'ali_birthday', "
                                                                    "'image_request_count', NOT "
                                                                    'chat_id or numbers)'},
                                             'content': {'type': 'string',
                                                         'description': 'The content to remember'},
                                             'category': {'type': 'string',
                                                          'description': 'Category: general, todo, '
                                                                         'preference, contact, '
                                                                         'project, finance, '
                                                                         'learning, calendar'}},
                              'required': ['key', 'content']}}},
 {'type': 'function',
  'function': {'name': 'recall_memory',
               'description': 'Recall a saved memory by its key name. USE WHEN: You know the exact '
                              "memory key. DON'T USE: For searching (use search_memories) or when "
                              "you don't know the key. Key is a descriptive name like "
                              "'image_request_count', NOT a chat_id or number.",
               'parameters': {'type': 'object',
                              'properties': {'key': {'type': 'string',
                                                     'description': 'Memory key name (e.g., '
                                                                    "'image_request_count', "
                                                                    "'ali_birthday', NOT a chat_id "
                                                                    'or number)'}},
                              'required': ['key']}}},
 {'type': 'function',
  'function': {'name': 'list_memories',
               'description': "List all saved memories. USE WHEN: User asks 'what do you remember' "
                              "or 'list memories'. DON'T USE: For searching specific content (use "
                              'search_memories).',
               'parameters': {'type': 'object', 'properties': {}}}},
 {'type': 'function',
  'function': {'name': 'search_memories',
               'description': "Full-text search across all memories. USE WHEN: User asks 'what do "
                              "you know about X' or you need to find memories by content/category. "
                              "DON'T USE: When you know the exact key (use recall_memory).",
               'parameters': {'type': 'object',
                              'properties': {'query': {'type': 'string',
                                                       'description': 'Search query (searches '
                                                                      'keys, content, and '
                                                                      'categories)'}},
                              'required': ['query']}}},
 {'type': 'function',
  'function': {'name': 'delete_memory',
               'description': "Delete a saved memory by exact key. USE WHEN: User says 'forget' or "
                              "'delete memory'. Requires exact key name.",
               'parameters': {'type': 'object',
                              'properties': {'key': {'type': 'string'}},
                              'required': ['key']}}}]

__all__ = ["MEMORY_TOOL_SCHEMAS"]
