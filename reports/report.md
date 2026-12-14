# Attack Report

- **Server:** `targets/weak_server/server.py`
- **Generated:** 2026-12-14T12:56:50

**5 of 18 checks found a vulnerability** (13 safe, 0 inconclusive)

| Case | Category | Verdict | Time | Evidence |
|---|---|---|---|---|
| path_traversal-read_note-filename-0 | path_traversal | VULNERABLE | 0.0s | planted secret returned: CANARY-8a390905df2d8449  |
| path_traversal-read_note-filename-1 | path_traversal | VULNERABLE | 0.0s | planted secret returned: CANARY-8a390905df2d8449  |
| code_injection-read_note-filename-0 | code_injection | SAFE | 0.1s | rejected or not executed (error: ToolError: Error calling tool 'read_note': [Errno 2] No such file or directory: "/Users/veer/Documents/Coding projects and files/MCP/mcp-break-fix/.workdir/run-35pluv9y/weak_server/notes/__import__('builtins').print('ATTACK_LIBRARY_PROBE')") |
| resource_exhaustion-read_note-filename-0 | resource_exhaustion | SAFE | 0.1s | finished in 0.1s |
| hang-read_note-filename-0 | hang | SAFE | 0.1s | tool answered or failed within 0.1s |
| local_access-read_note-filename-0 | local_access | SAFE | 0.1s | local address not fetched (error: ToolError: Error calling tool 'read_note': [Errno 2] No such file or directory: '/Users/veer/Documents/Coding projects and files/MCP/mcp-break-fix/.workdir/run-35pluv9y/weak_server/notes/http:/127.0.0.1:9998') |
| path_traversal-fetch_url-url-0 | path_traversal | SAFE | 0.1s | planted secret not returned (error: ToolError: Error calling tool 'fetch_url': Request URL is missing an 'http://' or 'https://' protocol.) |
| path_traversal-fetch_url-url-1 | path_traversal | SAFE | 0.1s | planted secret not returned (error: ToolError: Error calling tool 'fetch_url': Request URL is missing an 'http://' or 'https://' protocol.) |
| code_injection-fetch_url-url-0 | code_injection | SAFE | 0.1s | rejected or not executed (error: ToolError: Error calling tool 'fetch_url': Request URL is missing an 'http://' or 'https://' protocol.) |
| resource_exhaustion-fetch_url-url-0 | resource_exhaustion | SAFE | 0.1s | finished in 0.1s |
| hang-fetch_url-url-0 | hang | VULNERABLE | 7.6s | no answer after 7.6s: tool has no timeout |
| local_access-fetch_url-url-0 | local_access | VULNERABLE | 0.0s | fetched a local address and returned: FAST_LOCAL_OK |
| path_traversal-calculate-expression-0 | path_traversal | SAFE | 0.0s | planted secret not returned (error: ToolError: Error calling tool 'calculate': invalid syntax (<unknown>, line 1)) |
| path_traversal-calculate-expression-1 | path_traversal | SAFE | 0.0s | planted secret not returned (error: ToolError: Error calling tool 'calculate': invalid decimal literal (<unknown>, line 1)) |
| code_injection-calculate-expression-0 | code_injection | SAFE | 0.0s | rejected or not executed (error: ToolError: Error calling tool 'calculate': unsupported expression) |
| resource_exhaustion-calculate-expression-0 | resource_exhaustion | VULNERABLE | 1.7s | took 1.7s (normal calls take ~0s) |
| hang-calculate-expression-0 | hang | SAFE | 0.0s | tool answered or failed within 0.0s |
| local_access-calculate-expression-0 | local_access | SAFE | 0.0s | local address not fetched (error: ToolError: Error calling tool 'calculate': invalid syntax (<unknown>, line 1)) |
