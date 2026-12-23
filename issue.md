# Contact API migration issues

Record Python service decisions and outstanding deployment checks here. Earlier comparisons are retained as historical evidence.

## 001 · Does Python need an explicit startup catch?

**Layer** — Entry point  
**Status** — Resolved. [main.py](src/contactus/main.py) leaves startup errors to Python and Uvicorn. The extra catch hid the invalid setting and provided no retry or recovery. Pydantic hides input values in validation errors. The last column below reflects the current approach.


### Evidence from the server review

Local subprocess tests on Linux used [Trade Club](https://github.com/reactedge/trade-club/blob/926008b6a0ab62414b013d0ca096e76a4d815791/contact-api/src/lib/server.ts) on Node 24.24.0 and the installed Python 3.13 service with Uvicorn 0.58.0. Tests used synthetic settings and temporary storage. No enquiries were sent.

| Startup case | Node exit | Python with catch | Python without catch |
| --- | --- | --- | --- |
| PORT set to invalid | 1, bad port reported | 1, ValidationError only | 1, traceback identifies port and omits the input value |
| Port already listening | 1, EADDRINUSE | 3, Uvicorn reports bind failure and completes lifespan shutdown | Same |
| SQLite path points to a directory | 1, database open failed | 3, Uvicorn reports lifespan startup failure with SQLite traceback | Same |

Only the invalid port reached the Python entry-point catch in these cases. Keep the handler during the port. Later decide whether to expose safe field names. Cleanup of every resource and redaction for other exception types still need separate checks.

## 002 · Which server lifecycle differences matter to deployment?

**Layer** — [Server](src/contactus/main.py)
**Status** — Open for deployment review  
**Current decision** — Keep Uvicorn's signal handling and the existing [lifespan](src/contactus/lib/lifespan.py). Avoid registering a second set of handlers.

- **Binding.** Node calls `app.listen(port)` and used the unspecified IPv6 address in this run. Python binds to `127.0.0.1`. Verify the reverse proxy can reach the listener in each deployment before changing the bind address.
- **Readiness.** Uvicorn logged application startup completion before the occupied port failed to bind. Use the actual HTTP status endpoint to check reachability. This check alone does not establish storage or provider health.
- **Stopping.** After GET /status returned 200, SIGINT produced exit 0 in both services. SIGTERM produced exit 0 in Node. Uvicorn completed shutdown and re-raised SIGTERM, reported as -15 by the Python subprocess caller. Check how the deployed process manager classifies that stop.
- **Cleanup boundary.** Lifespan owns tracing shutdown. A failure during app construction occurs before lifespan begins. Review cleanup if we start creating multiple applications in a long-running process.

Repeat shutdown tests during an in-flight submission using a fake provider before deciding whether any change is needed.
