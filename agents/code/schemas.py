"""OpenAI tool schemas for the code domain."""

from typing import Any, Dict, List

CODE_TOOL_SCHEMAS: List[Dict[str, Any]] = [{'type': 'function',
  'function': {'name': 'run_code',
               'description': 'Execute Python code and return output. Use for calculations, data '
                              'processing, generating content, etc.',
               'parameters': {'type': 'object',
                              'properties': {'code': {'type': 'string',
                                                      'description': 'Python code to execute'},
                                             'timeout_seconds': {'type': 'integer',
                                                                 'description': 'Max execution '
                                                                                'time in seconds '
                                                                                '(default 10)'}},
                              'required': ['code']}}}]

__all__ = ["CODE_TOOL_SCHEMAS"]
