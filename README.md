# ReactEdge Contact API

A Python 3.13 port of the enquiry service used by [Trade Club](https://github.com/reactedge/trade-club/tree/main/contact-api), [Café French Club](https://github.com/reactedge/cafe-french-club/tree/main/contact-api) and [My Florist](https://github.com/reactedge/florist-casestudy/tree/main/contact-api). One deployment can serve multiple websites with independent credentials and recipient rules. It verifies Turnstile challenges, claims each enquiry in SQLite and submits it to Brevo.

## Run locally

Install uv and run the following in a fresh checkout.

```sh
uv sync --frozen --group dev
cp -n .env.example .env
# Edit .env using the settings below before starting the service.
uv run --frozen contact-api
```

Check `curl http://127.0.0.1:8001/status` with the sample's empty prefix. The example uses placeholder credentials for startup and health checks. Tracing export is disabled by default. Use the offline tests for submissions.

[capability.json](capability.json) maps each capability available to a Next.js app to the tests that verify it. For example, run `uv run --frozen pytest tests/test_routes.py::test_prefix_and_status` to check service status.

For optional [Contactus observability](JOURNEY.md), use `POST /events/contact` under the same service prefix as `POST /send/message`. The widget sends visit and submission results to the API. The host handles GA4 analytics separately.

## Try sending a message with curl

Start the [local test server](tests/curl_server.py) from the repository root. It uses fake Turnstile and Brevo responses, so no email leaves your machine. It listens on port 8002 and discards its temporary database when stopped.

```sh
uv run --frozen python tests/curl_server.py
```

Run the following requests in a second terminal. The test token works only with the fake verifier.

### send_message

```sh
curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8002/send/message \
  -H 'Content-Type: application/json' \
  -H 'Origin: https://flowers.test' \
  -d '{
    "origin": "flowers.test",
    "category": "delivery",
    "fields": {"name": "Alex", "email": "alex@example.org", "message": "Do you deliver on Sundays?"},
    "turnstileToken": "test-token"
  }'
```

Expect HTTP 200 and `{"status":"ok"}`. Repeating this request within 15 minutes returns HTTP 409. Restart the test server to reset duplicate protection.

### send_message_with_additional_fields

Include extra string fields such as `Delivery date` and `Bouquet` alongside the required fields.

```sh
curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8002/send/message \
  -H 'Content-Type: application/json' \
  -H 'Origin: https://flowers.test' \
  -d '{
    "origin": "flowers.test",
    "category": "delivery",
    "fields": {
      "name": "Alex",
      "email": "alex@example.org",
      "message": "Can you deliver before noon?",
      "Delivery date": "Sunday",
      "Bouquet": "Pink roses"
    },
    "turnstileToken": "test-token-extra"
  }'
```

Expect HTTP 200 and `{"status":"ok"}`. The service sends the following message to the fake email provider.

```text
Can you deliver before noon?

Delivery date: Sunday
Bouquet: Pink roses
```

### send_message_with_invalid_payload

The request omits the required `fields` object.

```sh
curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8002/send/message \
  -H 'Content-Type: application/json' \
  -H 'Origin: https://flowers.test' \
  -d '{
    "origin": "flowers.test",
    "category": "delivery",
    "turnstileToken": "test-token"
  }'
```

Expect HTTP 400 and `{"error":"Invalid payload","reason":"invalid-payload"}`.

### send_message_from_forbidden_origin

The browser origin differs from the website named in the payload.

```sh
curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8002/send/message \
  -H 'Content-Type: application/json' \
  -H 'Origin: https://other.test' \
  -d '{
    "origin": "flowers.test",
    "category": "delivery",
    "fields": {"name": "Alex", "email": "alex@example.org", "message": "Do you deliver on Sundays?"},
    "turnstileToken": "test-token"
  }'
```

Expect HTTP 403 and `{"error":"Forbidden","reason":"forbidden-origin"}`.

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

Add any extra string fields alongside `name`, `email` and `message`. The service appends them to the email message in submission order, one line per field (for example, `Delivery date: Sunday`). It strips markup, flattens line breaks and skips empty labels. Extra fields do not affect routing or duplicate detection.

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

## Configuring websites

Keep one complete `CONSUMERS` JSON object per environment on the Python server. Never place it in Next.js settings, `NEXT_PUBLIC_*`, browser code or a client response. The widget needs the public Turnstile site key. The API holds the verification secret and Brevo key.

Use the [example](.env.example) for development. Give staging and production separate secrets, hostnames, recipients and persistent database paths. Inject settings through the deployment environment or mount the selected file as `.env` in the API working directory. To select a local file explicitly, run `uv run --frozen --env-file .env.staging contact-api` from a directory without a shared `.env`. An exported `CONSUMERS` replaces the entire file value. Keep real files out of Git.

To onboard a site, add a lowercase hostname key, fill in its settings and restart the API. Add a separate entry for each hostname, including www aliases. When migrating from flat settings, move the following values into each entry before deploying. The API requires `CONSUMERS` at startup.

| Consumer field | Value |
| --- | --- |
| `origins` | Exact HTTP or HTTPS browser origins from `FRONTEND_URL` for this hostname, including any non-default port. Omit paths and trailing slashes. |
| `categories` | Allowed enquiry strings. Include `""` only if uncategorised enquiries are accepted. |
| `turnstile_secret`, `brevo_api_key` | Server credentials previously set as `CLOUDFLARE_TURNSTILE_SECRET` and `BREVO_API_KEY`. |
| `sender`, `recipient` | Brevo sender and default destination, previously `CONTACT_SENDER_EMAIL` and `ADMIN_EMAIL`. |
| `category_recipients` | Optional address overrides from `CONTACT_CATEGORY_RECIPIENTS` for allowed categories. |
| `template_id` | Optional positive Brevo template ID, default 1. |

The hostname keys replace `CONTACT_ALLOWED_ORIGINS`. The API checks any browser Origin against the selected entry and requires Turnstile to confirm the submitted hostname. The deployment-wide `BREVO_ENDPOINT` overrides the Brevo URL and takes precedence over the legacy spelling `BREVO_ENDOINT`.

## Operations

- Run `uv sync --frozen --no-dev --no-editable` and launch `.venv/bin/contact-api` from the configured working directory. Use a single process per instance. The listener defaults to loopback port 8001.
- Configure a writable persistent file via `CONTACT_SUBMISSIONS_DB`. The schema and hashes follow the existing Node service. For a single-site cutover, stop writes and back up the database before reusing it. Use an absolute path to avoid changing databases when the working directory changes.
- A claim precedes the delivery attempt and survives failures, timeouts and restarts. There is no automatic resend. The database holds digests and expiry timestamps. Expired claims are removed on the next claim.
- The existing submission limit is 30 attempts per client IP per fixed minute per process. Health and preflight requests are exempt.
- Set `HOST`, `PORT` and `SUBMISSIONS_PER_MINUTE` as needed. For optional OTLP/gRPC export, replace the previous `OTEL_HOST` setting with `OTEL_ENDPOINT` (for example `http://localhost:4317`). Configure `OTEL_SERVICE_NAME` and `OTEL_VERSION` for identification.

## Deploying with GitHub Actions

The deployment workflow (`.github/workflows/deploy.yml`) runs on `v*` tags or manually after the reusable checks pass. It stages the release under `/var/www/${{ github.event.repository.name }}/releases/` and calls `deploy/activate.sh`. Keep the production `.env` and persistent SQLite database outside release directories. The deployment user must have `uv`, Python 3.13 and PM2 available.

Configure the **reactedge** GitHub Actions environment with `WIDGET_SSH_HOST`, `WIDGET_SSH_USER`, `WIDGET_SSH_KEY`, and `WIDGET_SSH_KNOWN_HOSTS`. To establish the last secret:

1. From a trusted administrative machine, obtain the server's SSH public host key (for example `ssh-keyscan -t ed25519 YOUR_SSH_HOST > known_hosts`).
2. **Verify its fingerprint independently** against the server's authoritative SSH host public key or a previously trusted fingerprint. Use `ssh-keygen -lf known_hosts` to display the scanned fingerprint; a scan alone is not authentication.
3. After verification, copy the exact `known_hosts` line(s) into the GitHub environment secret `WIDGET_SSH_KNOWN_HOSTS`, preserving the hostname used by `WIDGET_SSH_HOST`. For a non-default SSH port, use the matching `[hostname]:port` format.
4. The workflow writes the secret to `~/.ssh/known_hosts` and uses `StrictHostKeyChecking=yes`. Rotate the secret when the server's verified SSH host key changes.

Do not collect host keys with `ssh-keyscan` inside the deployment workflow: that would silently trust whichever server answered at deployment time. The SSH **host** public key is distinct from the deployment user's SSH **client** private key.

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
