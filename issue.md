# Contact API migration issues

During the port, reproduce the Node.js service faithfully. Record differences as we review each layer. Keep the current decision and the evidence needed to revisit it together. When a question is settled, add the outcome here.

## 001 · Does Python need an explicit startup catch?

**Layer** — Entry point  
**Status** — Open for review after parity testing  
**Current decision** — Keep the explicit handler in [main.py](src/contactus/main.py) while we compare the two runtimes.

### What differs

| Scenario | Node.js | Python |
| --- | --- | --- |
| Failure reaches the entry point | [Trade Club's index.ts](https://github.com/reactedge/trade-club/blob/main/contact-api/src/index.ts) catches a rejected startup promise, writes the error to stderr and sets `process.exitCode = 1`. | `run()` catches `Exception`, writes the exception type to stderr and raises `SystemExit(1)`. |
| No explicit handler | An unhandled rejection follows the Node runtime's rejection policy. | An uncaught ordinary exception normally prints a traceback and terminates with a non-zero status. |
| Server controls termination | [server.ts](https://github.com/reactedge/trade-club/blob/main/contact-api/src/lib/server.ts) registers shutdown handlers and handles tracing cleanup separately. | Uvicorn can handle startup errors itself. `SystemExit` and `KeyboardInterrupt` pass through the catch. |

### Why revisit this?

The catch reports a failure and controls termination. Neither implementation retries startup or restores availability. A supervisor can restart the process, but invalid configuration still requires correction.

Python's type-only message avoids printing raw configuration values. It can also leave an operator unable to identify which setting failed. For example, an invalid port produced `Contact API failed to start: ValidationError` and exit code 1.

### Evidence needed before changing the handler

- [ ] Compare invalid configuration, a port already in use and unavailable SQLite storage in both services. Record stderr, exit status, resource cleanup and which layer handled each failure.
- [ ] Repeat the Python cases without the catch in an isolated test. Check whether an operator can identify the cause without exposing credentials.
- [ ] Decide whether to retain, narrow or remove the catch. Document the reason and preserve the agreed behaviour in [startup tests](tests/test_startup.py).

### Evidence from the server review

Local subprocess tests on Linux used [Trade Club](https://github.com/reactedge/trade-club/blob/926008b6a0ab62414b013d0ca096e76a4d815791/contact-api/src/lib/server.ts) on Node 24.24.0 and the installed Python 3.13 service with Uvicorn 0.58.0. Tests used synthetic settings and temporary storage. No enquiries were sent.

| Startup case | Node exit | Python exit | Python calling start_server() directly |
| --- | --- | --- | --- |
| PORT set to invalid | 1, bad port reported | 1, ValidationError only | 1, traceback identifies port and omits the input value |
| Port already listening | 1, EADDRINUSE | 3, Uvicorn reports bind failure and completes lifespan shutdown | Same |
| SQLite path points to a directory | 1, database open failed | 3, Uvicorn reports lifespan startup failure with SQLite traceback | Same |

Only the invalid port reached the Python entry-point catch in these cases. Keep the handler during the port. Later decide whether to expose safe field names. Cleanup of every resource and redaction for other exception types still need separate checks.

## 002 · Which server lifecycle differences matter to deployment?

**Layer** — [Server](src/contactus/lib/server.py)  
**Status** — Open for deployment review  
**Current decision** — Keep Uvicorn's signal handling and the existing [lifespan](src/contactus/lib/lifespan.py). Avoid registering a second set of handlers.

- **Binding.** Node calls `app.listen(port)` and used the unspecified IPv6 address in this run. Python binds to `127.0.0.1`. Verify the reverse proxy can reach the listener in each deployment before changing the bind address.
- **Readiness.** Uvicorn logged application startup completion before the occupied port failed to bind. Use the actual HTTP status endpoint to check reachability. This check alone does not establish storage or provider health.
- **Stopping.** After GET /status returned 200, SIGINT produced exit 0 in both services. SIGTERM produced exit 0 in Node. Uvicorn completed shutdown and re-raised SIGTERM, reported as -15 by the Python subprocess caller. Check how the deployed process manager classifies that stop.
- **Cleanup boundary.** Node explicitly shuts down tracing on initialisation failure. Python's lifespan finally block covers failures once lifespan starts. The server now shuts down tracing it created if FastAPI construction or application configuration fails. In that case the caller retains ownership of an injected provider. See [startup tests](tests/test_startup.py).

Repeat shutdown tests during an in-flight submission using a fake provider before deciding whether any change is needed.
