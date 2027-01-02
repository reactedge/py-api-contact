# Contact form observability

Configure `integrations.contactusApi.journeyUrl` with the path `/events/contact`
under the same service prefix as `/send/message`. Both POSTs require an allowed
browser Origin for correlation. Once the form is visible and the visitor has
consented to the enabled channels, the host dispatches `feature-seen` on the
mounted widget. With observability enabled, the widget posts the following
event once per mount.

```json
{"event":"feature-seen","correlationId":"0530776d-32b9-4b79-9002-968ce78bda9a","sequence":1}
```

The endpoint accepts only `feature-seen`, `feature-complete` and `feature-failed`,
a UUIDv4 correlation ID and a positive integer sequence. It returns 204
without invoking verification or email delivery. Other event names and extra
fields return 400. GA4 events `form_start` and `form_submit` go to the host's
`window.dataLayer` when analytics is enabled.

The per-client, per-process limit `JOURNEY_EVENTS_PER_MINUTE` defaults to 120
and is independent of the enquiry limit.

Send the same `correlationId` and a separate UUIDv4 `submissionId` as query
parameters on the enquiry POST. Retain both on an unchanged retry. After an
edit, generate a fresh submission ID. Send the enquiry even if the journey
endpoint fails. When observability is off, omit both IDs and events. Missing,
ambiguous or invalid IDs disable association without changing submission
validation, duplicate protection or delivery. Client IDs and browser events
are untrusted and cannot authorise requests.

## Grafana and OpenTelemetry

Set `OTEL_ENDPOINT` to an OTLP/gRPC collector connected to your trace backend.
Use the same span attributes as ListenIntent. Filter on the Contact service
and `journey.event`, then count distinct `correlation.id` values per
`contact.journey.origin` at each step. Each HTTP request has its own trace.
Use `journey.sequence` to order the browser events, which may arrive out of order.

| `journey.event` | Span name | Recorded when |
| --- | --- | --- |
| `feature-seen` | `contact.journey` | The widget receives its first consented visit signal. |
| `api-received` | `contact.request` | The API receives a tracked submission, before body validation. |
| `email-accepted` | `contact.submit` | Brevo responds with HTTP 201. This does not confirm inbox delivery. |
| `feature-complete` | `contact.journey` | The widget receives a 2xx enquiry response. |
| `feature-failed` | `contact.journey` | The widget receives a non-2xx response or the request fails. |

The widget reports one result per attempt. A failed request can reflect a lost
response after the provider accepted the email. Only the API records
`api-received` and `email-accepted`.

A successful submission records both server milestones. They live on different
spans so that acceptance cannot overwrite receipt. The `contact.submit` route
carries `submission.id` for retries and `submission.outcome` for the handler
result. Its `contact.provider` child covers the Brevo call only. Failed
verification and blocked duplicates never start a provider span.

The API retains the five named span events, the dotted diagnostic events and
the `contact.journey.id`, `contact.journey.sequence` and `contact.submission.id`
fields for existing queries. Count each milestone once using a single data
source. Requests without a valid journey have an OpenTelemetry trace ID and
no `correlation.id` or `journey.event`. The top-level HTTP span is now
`contact.request`, including for status and preflight requests.

## Correspondence with ListenIntent

The [standalone service](https://github.com/reactedge/api-listenintent/tree/86d2c0cacb35f4149a51a58374eb577d31dadc07/src)
defines the operation lifecycle. The [Café French Club service](https://github.com/reactedge/cafe-french-club/tree/b9cca69529904bba9238de4707cecc2e636311bb/listenintent-api/src)
adds journey handling. Paths below are relative to their respective source roots.

| ListenIntent | Contact API under `src/contactus/` | Responsibility |
| --- | --- | --- |
| `observability/activity.ts` | `observability/activity.py` | `OpenTelemetryObserver` creates request and child operations. |
| `observability/operation.ts` | `observability/operation.py` | `Operation` records safe status, attributes and events. Python context managers end each span once. |
| `observability/request-operation-middleware.ts` | `observability/request_operation_middleware.py` and `observability/route_trace.py` | `RouteTrace` binds `telemetry`, `request` and `route` to the active request. |
| `controller/journey-handler.ts` | `controller/journey_handler.py` and `controller/journey_event.py` | Validate browser milestones and call `TelemetryObserver.record_journey_event`. |
| `controller/evaluate-handler/telemetry-observer.ts` | `controller/contact_handler/telemetry_observer.py` | Associate trusted origin settings and validated identifiers with the route, then record the business outcome. |
| `routes/index.ts` | `routes/__init__.py` | Register route names, traffic limits and observation callbacks. |

Keep contact-specific identifiers, allowed events and acceptance criteria in
the contact handlers. The widget continues to use `correlationId` and
`submissionId` on the enquiry URL. Invalid optional identifiers disable
association and leave the existing enquiry response contract intact.

Run `uv run --frozen pytest tests/test_journey.py tests/test_tracing.py` to
exercise the five milestones, concurrent site isolation and a local OTLP
collector with fake verification and mail providers.
