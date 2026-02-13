"""OpenAI tool schemas for the files domain."""

from typing import Any, Dict, List

FILES_TOOL_SCHEMAS: List[Dict[str, Any]] = [{'type': 'function',
  'function': {'name': 'bulk_forward_messages',
               'description': 'Forward multiple messages between chats. Can filter by keyword.',
               'parameters': {'type': 'object',
                              'properties': {'from_chat_id': {'type': ['integer', 'string']},
                                             'to_chat_id': {'type': ['integer', 'string']},
                                             'message_ids': {'type': 'array',
                                                             'items': {'type': 'integer'},
                                                             'description': 'Specific message IDs '
                                                                            'to forward'},
                                             'limit': {'type': 'integer',
                                                       'description': 'Number of recent messages '
                                                                      '(default 10)'},
                                             'keyword': {'type': 'string',
                                                         'description': 'Filter keyword(s), use + '
                                                                        'for multiple'}},
                              'required': ['from_chat_id', 'to_chat_id']}}},
 {'type': 'function',
  'function': {'name': 'download_and_send_media',
               'description': 'Download media from a message and re-send to another chat (bypasses '
                              'forward restrictions)',
               'parameters': {'type': 'object',
                              'properties': {'from_chat_id': {'type': ['integer', 'string']},
                                             'message_id': {'type': 'integer'},
                                             'to_chat_id': {'type': ['integer', 'string']},
                                             'caption': {'type': 'string'}},
                              'required': ['from_chat_id', 'message_id', 'to_chat_id']}}},
 {'type': 'function',
  'function': {'name': 'send_file',
               'description': 'Create a text/code/data file from content and send as document',
               'parameters': {'type': 'object',
                              'properties': {'chat_id': {'type': ['integer', 'string']},
                                             'content': {'type': 'string',
                                                         'description': 'File content'},
                                             'filename': {'type': 'string',
                                                          'description': 'Filename with extension '
                                                                         "(e.g. 'report.txt', "
                                                                         "'data.json', "
                                                                         "'script.py')"},
                                             'caption': {'type': 'string'}},
                              'required': ['chat_id', 'content', 'filename']}}},
 {'type': 'function',
  'function': {'name': 'export_chat_to_file',
               'description': 'Export chat history to a text file and send it',
               'parameters': {'type': 'object',
                              'properties': {'chat_id': {'type': ['integer', 'string'],
                                                         'description': 'Chat to export'},
                                             'limit': {'type': 'integer',
                                                       'description': 'Number of messages (default '
                                                                      '200)'},
                                             'send_to': {'type': ['integer', 'string'],
                                                         'description': 'Where to send the file '
                                                                        '(default: same chat)'}},
                              'required': ['chat_id']}}},
 {'type': 'function',
  'function': {'name': 'get_media_info',
               'description': 'Get media info',
               'parameters': {'type': 'object',
                              'properties': {'chat_id': {'type': ['integer', 'string']},
                                             'message_id': {'type': 'integer'}},
                              'required': ['chat_id', 'message_id']}}}]

__all__ = ["FILES_TOOL_SCHEMAS"]
