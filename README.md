# ReactEdge Contact API

A Python 3.13 port of the enquiry service used by [Trade Club](https://github.com/reactedge/trade-club/tree/main/contact-api), [Café French Club](https://github.com/reactedge/cafe-french-club/tree/main/contact-api) and [My Florist](https://github.com/reactedge/florist-casestudy/tree/main/contact-api). Each deployment uses one set of credentials and recipient rules. It verifies Turnstile challenges, claims each enquiry in SQLite and submits it to Brevo.

## Run locally

Install uv and run the following in a fresh checkout.

```sh
uv sync --frozen --group dev
cp -n .env.example .env
# Edit .env using the settings below before starting the service.
uv run --frozen contact-api
```

Check `curl http://127.0.0.1:8001/status` with the sample's empty prefix. For local startup only, set `CONTACT_ALLOWED_ORIGINS=localhost`, use `http://localhost:3000` for `FRONTEND_URL`, set both provider credentials to `replace-me`, and use `sender@example.org` and `owner@example.org` for the sender and administrator. The default trace collector is at `http://localhost:4318`. Use the offline tests for submissions.

[capability.json](capability.json) maps current behaviour to tests and describes the remaining migration and recovery targets.

## Widget contract

Point the Contact Us contract's `data.endpoint` at the deployed service prefix followed by `/send/message`. Send a JSON POST with the following shape.

```json
{
  "origin": "flowers.test",
  "category": "listing",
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

Use one flat `.env` per deployment. The [example](.env.example) matches the [Trade Club Node sample](https://github.com/reactedge/trade-club/blob/main/contact-api/.env.sample) and Café French Club sample byte for byte. Replace the sample domains and empty values before starting.

- `FRONTEND_URL` lists exact browser origins, including scheme and optional port. `CONTACT_ALLOWED_ORIGINS` lists lowercase hostnames. Both accept comma-separated values. For browser submissions, the origin must be listed and its hostname must match the submitted hostname. Turnstile must confirm that hostname.
- Set `CLOUDFLARE_TURNSTILE_SECRET`, `BREVO_API_KEY`, `CONTACT_SENDER_EMAIL` and `ADMIN_EMAIL` on the server. All allowed hostnames share these values and Brevo template 1. The optional `BREVO_ENDPOINT` overrides the Brevo URL and takes precedence over the legacy spelling `BREVO_ENDOINT`.
- `CONTACT_CATEGORY_RECIPIENTS` maps known categories to addresses as JSON. Unmapped categories use `ADMIN_EMAIL`. Check the [Trade Club category list](src/contactus/config.py) before switching a site. My Florist uses additional categories such as `bouquet` and `delivery` that this baseline rejects.

## Operations

- Run `uv sync --frozen --no-dev --no-editable` and launch `.venv/bin/contact-api` from the configured working directory. Use a single process per instance. The listener defaults to loopback port 8001.
- Configure a writable persistent file via `CONTACT_SUBMISSIONS_DB`. The schema and hashes follow the existing Node service. For a single-site cutover, stop writes and back up the database before reusing it. Use an absolute path to avoid changing databases when the working directory changes.
- A claim precedes the delivery attempt and survives failures, timeouts and restarts. There is no automatic resend. The database holds digests and expiry timestamps. Expired claims are removed on the next claim.
- The existing submission limit is 30 attempts per client IP per fixed minute per process. Health and preflight requests are exempt.
- Set `OTEL_HOST` and `OTEL_SERVICE_NAME` for OTLP/HTTP. The exporter appends `/v1/traces` to the collector URL.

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
