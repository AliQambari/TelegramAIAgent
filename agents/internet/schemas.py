"""OpenAI tool schemas for the internet domain."""

from typing import Any, Dict, List

INTERNET_TOOL_SCHEMAS: List[Dict[str, Any]] = [{'type': 'function',
  'function': {'name': 'search_and_send_images',
               'description': 'Search for images and send them to the CURRENT chat. USE WHEN: User '
                              "asks for images/photos/pictures. DON'T USE: For web search (use "
                              "quick_search). ALWAYS check memories for 'image_request_count' "
                              'preference first. Default to 1 image if no preference found.',
               'parameters': {'type': 'object',
                              'properties': {'chat_id': {'type': ['integer', 'string'],
                                                         'description': 'Use the chat_id from the '
                                                                        'context message'},
                                             'query': {'type': 'string',
                                                       'description': 'Image search query'},
                                             'num_images': {'type': 'integer',
                                                            'description': 'Number of images '
                                                                           '(1-5). Use value from '
                                                                           'memories if available, '
                                                                           'otherwise default to '
                                                                           '1.'}},
                              'required': ['chat_id', 'query']}}},
 {'type': 'function',
  'function': {'name': 'quick_search',
               'description': 'Search the web and return titles + URLs. USE WHEN: User asks for '
                              "news, current events, or web search. DON'T USE: For images (use "
                              'search_and_send_images). CRITICAL: For news/articles/explanations, '
                              'ALWAYS follow with fetch_webpage on the first result URL to get '
                              'actual content.',
               'parameters': {'type': 'object',
                              'properties': {'query': {'type': 'string',
                                                       'description': 'Search query'},
                                             'num_results': {'type': 'integer',
                                                             'description': '1-5 results (default '
                                                                            '3)'}},
                              'required': ['query']}}},
 {'type': 'function',
  'function': {'name': 'fetch_webpage',
               'description': 'Read any webpage and extract clean text content. USE WHEN: After '
                              "quick_search to read articles, OR when user provides a URL. DON'T "
                              'USE: For search (use quick_search first). ALWAYS use this when user '
                              'asks about news, current events, explanations, or tutorials.',
               'parameters': {'type': 'object',
                              'properties': {'url': {'type': 'string',
                                                     'description': 'URL to read'},
                                             'max_chars': {'type': 'integer',
                                                           'description': 'Max chars (default '
                                                                          '4000)'}},
                              'required': ['url']}}},
 {'type': 'function',
  'function': {'name': 'http_request',
               'description': 'Call any REST API endpoint. USE WHEN: User needs API data (crypto '
                              "prices, stock data, weather APIs, webhooks). DON'T USE: For web "
                              'pages (use fetch_webpage) or search (use quick_search).',
               'parameters': {'type': 'object',
                              'properties': {'url': {'type': 'string'},
                                             'method': {'type': 'string',
                                                        'description': 'GET, POST, PUT, DELETE '
                                                                       '(default GET)'},
                                             'headers': {'type': 'object'},
                                             'body': {'type': 'string',
                                                      'description': 'JSON string for POST/PUT'}},
                              'required': ['url']}}}]

__all__ = ["INTERNET_TOOL_SCHEMAS"]
