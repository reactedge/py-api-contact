# Contact form journey

The optional browser endpoint is `POST /events/contact` under the same service
prefix as `POST /send/message`. Both require the configured browser Origin for
journey tracking. Only send events after analytics consent. The client must
keep sending enquiries if analytics is unavailable.

Example JSON body for the first visit

```json
{"event":"form-visited","correlationId":"0530776d-32b9-4b79-9002-968ce78bda9a","sequence":1}
```

The events endpoint accepts only `form-visited`, `form-started` and
`form-submitted`, a UUIDv4 and a positive integer sequence. It returns 204
and never invokes verification or email delivery. Extra fields are rejected.
The per-client, per-process limit `JOURNEY_EVENTS_PER_MINUTE` defaults to 120
and is independent of the enquiry limit.

Send the same `correlationId` and a separate UUIDv4 `submissionId` as query
parameters on the enquiry POST. Retain both on an unchanged retry. Missing,
ambiguous or invalid IDs disable association without changing submission
validation, duplicate protection or delivery. Client IDs and browser events
are untrusted analytics data and cannot authorise requests.

Set `OTEL_ENDPOINT` to an OTLP/gRPC collector connected to your trace backend.
In Grafana, select the three browser event names on `contact.journey` spans and
the two server events on `contact.submit` spans. Count distinct
`contact.journey.id` per `contact.journey.origin` for each step. Each request
has its own trace. Browser event arrival may differ from
`contact.journey.sequence` order. Submission spans also carry
`contact.submission.id`.

The server records `api-received` on tracked enquiry receipt, even if later
validation fails. It records `email-accepted` only after Brevo returns 201.
This does not prove inbox delivery. Existing dotted diagnostic events remain
available independently of the journey.

Run `uv run --frozen pytest tests/test_journey.py` for isolated tests with
fake providers and an in-memory trace exporter.
