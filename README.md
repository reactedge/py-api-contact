# ReactEdge Contact API

A Python 3.13 port of the enquiry service used by [Trade Club](https://github.com/reactedge/trade-club/tree/main/contact-api), [Café French Club](https://github.com/reactedge/cafe-french-club/tree/main/contact-api) and [My Florist](https://github.com/reactedge/florist-casestudy/tree/main/contact-api). One process serves multiple websites. It verifies Turnstile challenges, claims each enquiry in SQLite and submits it to Brevo.

## Run locally

Install uv and run the following in a fresh checkout.

```sh
uv sync --frozen --group dev
cp -n .env.example .env
# Edit .env using the settings below before starting the service.
uv run --frozen contact-api
```

Check `curl http://127.0.0.1:8001/status` with the sample's empty prefix. For local startup only, set `CONTACT_ALLOWED_ORIGINS=localhost`, use `http://localhost:3000` for `FRONTEND_URL`, set both provider credentials to `replace-me`, and use `sender@example.org` and `owner@example.org` for the sender and administrator. Remove `OTEL_HOST` if no collector is running. Use the offline tests for submissions.

[capability.json](capability.json) maps current behaviour to tests and describes the remaining migration and recovery targets.

## Widget contract

Point the Contact Us contract's `data.endpoint` at the deployed service prefix followed by `/send/message`. Send a JSON POST with the following shape.

```json
{
  "origin": "flowers.test",
  "category": "delivery",
  "fields": {
    "name": "Example",
    "email": "visitor@example.org",
    "message": "Do you deliver on Sundays?"
  },
  "turnstileToken": "<fresh token>"
}
```

A successful submission returns HTTP 200 and `{"status":"ok"}` after Brevo accepts the request with HTTP 201. This does not confirm inbox delivery.

| Status | Meaning |
| --- | --- |
| 400 | Invalid input, unknown category or missing token |
| 403 | Origin or verification rejected |
| 409 | Duplicate delivery attempt within 15 minutes |
| 413 / 415 | Body over 32 KiB, unsupported media type or encoding |
| 429 | Submission quota exceeded |
| 500 | Internal failure, including unavailable storage |
| 502 / 504 | Provider rejection, outage or uncertain delivery |

Errors include `error` and may include `reason` and allowlisted verification `errors`. A message is limited to 2,000 UTF-8 bytes after cleanup. The service sends only the configured template parameters. Use escaped text substitutions in your Brevo template.

## Migrating a site

### One configuration shared by a site's hostnames

[.env.example](.env.example) matches the [Trade Club Node sample](https://github.com/reactedge/trade-club/blob/main/contact-api/.env.sample) exactly. Replace the example hostname list and blank credentials before startup. Use comma-separated hostnames in `CONTACT_ALLOWED_ORIGINS` and exact comma-separated browser origins in `FRONTEND_URL`. Python checks that each hostname has a matching origin and vice versa. All aliases share the same credentials and routing.

The default category list follows Trade Club. Set `CONTACT_CATEGORIES` to a JSON array to match another site's form. For My Florist use `CONTACT_CATEGORIES='["","general","bouquet","delivery","availability","privacy"]'`. Supply `CONTACT_CATEGORY_RECIPIENTS` as a JSON object keyed by allowed category. Set an absolute `CONTACT_SUBMISSIONS_DB` path to reuse the intended database regardless of working directory.

### Multiple independent websites

An explicit nonempty `CONSUMERS` object takes precedence over flat site settings. Use lowercase hostname keys without ports. Each object requires the settings below, including its own category list. The optional `template_id` defaults to 1. Inject secrets through the deployment environment. Do not commit credentials or expose provider keys to the widget.

| Existing setting | New location |
| --- | --- |
| CONTACT_ALLOWED_ORIGINS | One entry per hostname in CONSUMERS |
| FRONTEND_URL | Site's `origins` array of exact browser origins including scheme and optional port |
| CLOUDFLARE_TURNSTILE_SECRET | `turnstile_secret` |
| BREVO_API_KEY | `brevo_api_key` |
| CONTACT_SENDER_EMAIL / ADMIN_EMAIL | `sender` / `recipient` |
| CONTACT_CATEGORY_RECIPIENTS | `category_recipients` object |
| Previously hardcoded categories | Site's `categories` array. Include an empty string for uncategorised forms. |

Check the site's widget category values before switching. A category without a recipient override uses the site's default recipient. The sender and destination never come from the visitor. Browser Origin, when supplied, must belong to the selected host. Server-side Turnstile verification must return the same hostname. Provider URLs are fixed. The previous custom Brevo endpoint override is not used.

## Operations

- Run `uv sync --frozen --no-dev --no-editable` and launch `.venv/bin/contact-api` from the configured working directory. Use a single process per instance. The listener defaults to loopback port 8001.
- Configure a writable persistent file via `CONTACT_SUBMISSIONS_DB`. The schema and hashes follow the existing Node service. For a single-site cutover, stop writes and back up the database before reusing it. For separate old databases, drain outstanding attempts for 15 minutes before switching to a new shared file. Do not split live submissions across separate stores.
- A claim precedes the delivery attempt and survives failures, timeouts and restarts. There is no automatic resend. The database holds digests and expiry timestamps. Expired claims are removed on the next claim.
- `SUBMISSIONS_PER_MINUTE` defaults to 30 attempts per client IP per fixed minute across sites in each process. Health and preflight requests are exempt. Configure trusted proxy forwarding and a shared upstream quota before scaling horizontally.
- Use `OTEL_HOST` for OTLP/HTTP (the exporter appends `/v1/traces`). For existing Python deployments, `OTEL_ENDPOINT` takes precedence and selects an OTLP/gRPC collector, for example `http://localhost:4317` for local development. Without either setting, export is disabled. Set `OTEL_SERVICE_NAME` and `OTEL_VERSION` to identify the deployment. Traces record outcomes and correlation IDs without submitted text or credentials.

## Verification

```sh
uv lock --check
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy --strict src
uv run --frozen lizard -C 10 -L 30 -w src
uv run --frozen pytest
```

Tests use isolated databases, mocked provider requests and an in-process OTLP receiver. Before switching traffic, verify one staging hostname, its allowed categories and a controlled test mailbox. Keep the existing service available for rollback.
