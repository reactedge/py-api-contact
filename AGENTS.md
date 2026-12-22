# ReactEdge Contact API

Start with [capability.json](capability.json) for observable behaviour. For a behaviour change, update the relevant use case and its pytest references, then demonstrate the change with a failing test before implementing it. Keep implementation guidance in the service skills.

For service implementation, review and tests, follow both [shared API standards](.agents/skills/api-service/SKILL.md) and [Python service guidance](.agents/skills/python-service/SKILL.md). For documentation-only changes, check the affected instructions and links.

## Contact API compatibility

Use the existing [Trade Club](https://github.com/reactedge/trade-club/tree/main/contact-api), [Café French Club](https://github.com/reactedge/cafe-french-club/tree/main/contact-api) and [My Florist](https://github.com/reactedge/florist-casestudy/tree/main/contact-api) implementations and their tests as behaviour references. Extract patterns without copying the applications. Preserve the following unless a change is explicitly requested.

- Keep the configurable service prefix, `GET /status` and `POST /send/message`. Both successful responses use `{"status":"ok"}`. Preserve existing error statuses and response fields.
- Accept `origin`, `category`, `fields` and `turnstileToken`. Enforce the 32 KiB JSON body limit and the 2,000-byte UTF-8 limit on the cleaned message. Cover malformed, oversized and unsupported requests.
- Configure allowed origins, hostnames, categories, recipients and credentials per consumer on the server. Keep CORS origins distinct from hostnames. Treat the submitted hostname as a claim. Verify the Turnstile result and expected hostname before dispatch. Never accept a delivery address from the request as the recipient.
- Atomically claim each verified enquiry before attempting delivery. Preserve the 15-minute duplicate window across concurrent requests and restarts, including uncertain delivery outcomes. Keep consumers isolated. Return success only after provider acceptance.
- Use synthetic inputs, isolated storage and fake providers in tests. Cover tenant isolation, missing or rejected verification, provider outages, duplicate attempts and client disconnects. Never send live enquiries as part of routine verification.
