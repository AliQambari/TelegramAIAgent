"""OpenAI tool schemas for the drive domain."""

from typing import Any, Dict, List

DRIVE_TOOL_SCHEMAS: List[Dict[str, Any]] = [{'type': 'function',
  'function': {'name': 'upload_to_drive',
               'description': 'Upload media from a Telegram message directly to Google Drive. '
                              'Automatically downloads from Telegram, uploads to Drive, and cleans '
                              'up temp files.',
               'parameters': {'type': 'object',
                              'properties': {'message_id': {'type': 'integer',
                                                            'description': 'Telegram message ID '
                                                                           'containing media to '
                                                                           'upload'},
                                             'chat_id': {'type': ['integer', 'string'],
                                                         'description': 'Chat ID where the message '
                                                                        'is located'},
                                             'folder': {'type': 'string',
                                                        'description': 'Subfolder in Telegram/ '
                                                                       "(e.g. 'Photos', 'Videos'). "
                                                                       'Optional, defaults to '
                                                                       'Telegram/ root'}},
                              'required': ['message_id', 'chat_id']}}},
 {'type': 'function',
  'function': {'name': 'download_from_drive',
               'description': 'Download file from Google Drive and optionally send to Telegram '
                              'chat',
               'parameters': {'type': 'object',
                              'properties': {'filename': {'type': 'string',
                                                          'description': 'File name in Drive'},
                                             'folder': {'type': 'string',
                                                        'description': 'Subfolder in Telegram/ '
                                                                       '(optional)'},
                                             'chat_id': {'type': ['integer', 'string'],
                                                         'description': 'Send to this chat '
                                                                        '(optional)'}},
                              'required': ['filename']}}},
 {'type': 'function',
  'function': {'name': 'list_drive_files',
               'description': 'List files in Google Drive folder (Telegram/ parent)',
               'parameters': {'type': 'object',
                              'properties': {'folder': {'type': 'string',
                                                        'description': 'Subfolder in Telegram/ '
                                                                       '(None = root)'}}}}},
 {'type': 'function',
  'function': {'name': 'list_drive_folders',
               'description': 'List all folders in Telegram/ parent folder',
               'parameters': {'type': 'object', 'properties': {}}}},
 {'type': 'function',
  'function': {'name': 'delete_drive_folder',
               'description': 'Delete empty folder from Google Drive Telegram/ parent',
               'parameters': {'type': 'object',
                              'properties': {'folder_name': {'type': 'string',
                                                             'description': 'Folder name to '
                                                                            'delete'}},
                              'required': ['folder_name']}}},
 {'type': 'function',
  'function': {'name': 'delete_from_drive',
               'description': 'Delete file from Google Drive',
               'parameters': {'type': 'object',
                              'properties': {'filename': {'type': 'string',
                                                          'description': 'File name to delete'},
                                             'folder': {'type': 'string',
                                                        'description': 'Subfolder in Telegram/ '
                                                                       '(optional)'}},
                              'required': ['filename']}}},
 {'type': 'function',
  'function': {'name': 'cleanup_temp_files',
               'description': 'Clean up temporary upload files. ALWAYS call this after '
                              'upload_to_drive to free disk space.',
               'parameters': {'type': 'object', 'properties': {}}}}]

__all__ = ["DRIVE_TOOL_SCHEMAS"]
