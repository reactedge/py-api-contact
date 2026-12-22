---
name: api-service
description: Use when designing, implementing or reviewing ReactEdge API routes, middleware, controllers, domain logic, persistence and observability in any language.
---

# ReactEdge API services

Start by identifying the endpoint contract, consumers, side effects and failure modes. Follow the service's framework guidance for implementation.

## Request lifecycle

- Wire configuration, dependencies, telemetry and shutdown at application startup. Fail early on invalid required configuration. Close clients, stores and telemetry exporters on shutdown.
- Keep route registration declarative. Associate an operation name, traffic policy and handler with each route. Apply shared traffic middleware so strategies can evolve without changing the route logic.
- Select policies by cost and expected usage. Health checks and CORS preflights may pass through. Keep unrelated quotas independent. Share counters only where intended and account for multiple workers.
- Configure CORS centrally with explicit origins, methods and headers. Authorise operations independently. Enforce request size and media type before expensive parsing or external calls.
- Start observation before validation. Propagate correlation IDs and record the operation, outcome, duration and safe failure codes. Finish each operation once, including rejected requests and disconnects. Track outstanding side effects separately from the connection lifetime.
- Map domain and provider failures to controlled HTTP responses. Keep personal data, raw payloads, tokens, credentials and provider error bodies out of logs, spans and error responses.

## Responsibilities

| Location | Responsibility |
| --- | --- |
| `routes/` | Paths, methods, operation names, policies and injected handlers |
| `access/` | Request limits, traffic policies and access controls |
| `controller/` | Typed HTTP inputs, use-case invocation and response mapping |
| `model/<domain>/` | Domain types, business rules, workflows, persistence and provider adapters |
| `lib/` | Shared lifecycle, CORS and error handling |
| `observability/` | Request context, tracing and business events |

Group files by responsibility as the service grows. Create only the modules an implemented operation needs.

## Encapsulation and persistence

- Give each class one responsibility. Inject stable dependencies, keep state private and name public methods for the operation they perform. Keep request-specific values out of shared instances.
- Use short functions for independent transformations. Keep functions and methods within 30 lines including comments and blank lines. Split longer workflows into named operations. Use a class when those operations share dependencies, state or invariants.
- Keep SQL, parameter binding, transactions and row mapping inside dedicated persistence models. Expose typed operations. Preserve atomicity, ordering and rollback behaviour. Test concurrency and persistence against an isolated database.
- Set explicit provider timeouts. Distinguish rejection from an unknown outcome before retrying any side effect.

## Verification

Trace a request from route to provider and back. Test the public response, observable events and number of external calls on success and failure. Verify startup, shutdown and health independently. Report the checks run and any gaps.
