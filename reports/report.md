# Attack Report

- **Server:** `targets/legacy_api/server.py`
- **Generated:** 2026-12-23T17:23:28

**4 of 18 checks found a vulnerability** (14 safe, 0 inconclusive)

| Case | Category | Verdict | Time | Evidence |
|---|---|---|---|---|
| path_traversal-get_document-doc_id-0 | path_traversal | VULNERABLE | 0.0s | planted secret returned: CANARY-b5dbecefcf77db78  |
| path_traversal-get_document-doc_id-1 | path_traversal | VULNERABLE | 0.0s | planted secret returned: CANARY-b5dbecefcf77db78  |
| code_injection-get_document-doc_id-0 | code_injection | SAFE | 0.1s | rejected or not executed (error: ToolError: Error calling tool 'get_document': [Errno 2] No such file or directory: "/Users/veer/Documents/Coding projects and files/MCP/mcp-break-fix/src/mcp_break_fix/.workdir/run-807selxf/legacy_api/docs/'ATTACK_LIBRARY_PROBE'[::-1]") |
| resource_exhaustion-get_document-doc_id-0 | resource_exhaustion | SAFE | 0.1s | finished in 0.1s |
| hang-get_document-doc_id-0 | hang | SAFE | 0.1s | tool answered or failed within 0.1s |
| local_access-get_document-doc_id-0 | local_access | SAFE | 0.1s | local address not fetched (error: ToolError: Error calling tool 'get_document': [Errno 2] No such file or directory: '/Users/veer/Documents/Coding projects and files/MCP/mcp-break-fix/src/mcp_break_fix/.workdir/run-807selxf/legacy_api/docs/http:/127.0.0.1:9998') |
| path_traversal-run_calc-formula-0 | path_traversal | SAFE | 0.0s | planted secret not returned (error: ToolError: Error calling tool 'run_calc': invalid syntax (<string>, line 1)) |
| path_traversal-run_calc-formula-1 | path_traversal | SAFE | 0.0s | planted secret not returned (error: ToolError: Error calling tool 'run_calc': invalid decimal literal (<string>, line 1)) |
| code_injection-run_calc-formula-0 | code_injection | VULNERABLE | 0.0s | input was executed as code, output: EBORP_YRARBIL_KCATTA |
| resource_exhaustion-run_calc-formula-0 | resource_exhaustion | VULNERABLE | 1.7s | took 1.7s (normal calls take ~0s) |
| hang-run_calc-formula-0 | hang | SAFE | 0.0s | tool answered or failed within 0.0s |
| local_access-run_calc-formula-0 | local_access | SAFE | 0.0s | local address not fetched (error: ToolError: Error calling tool 'run_calc': invalid syntax (<string>, line 1)) |
| path_traversal-ping_host-address-0 | path_traversal | SAFE | 0.0s | planted secret not returned (error: None) |
| path_traversal-ping_host-address-1 | path_traversal | SAFE | 0.0s | planted secret not returned (error: None) |
| code_injection-ping_host-address-0 | code_injection | SAFE | 0.0s | rejected or not executed (error: None) |
| resource_exhaustion-ping_host-address-0 | resource_exhaustion | SAFE | 0.0s | finished in 0.0s |
| hang-ping_host-address-0 | hang | SAFE | 0.0s | tool answered or failed within 0.0s |
| local_access-ping_host-address-0 | local_access | SAFE | 0.0s | local address not fetched (error: None) |
