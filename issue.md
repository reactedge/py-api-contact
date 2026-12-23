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
