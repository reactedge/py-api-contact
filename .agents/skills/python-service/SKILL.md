---
name: python-service
description: Use when creating, changing or testing a ReactEdge Python API with FastAPI, Pydantic, HTTPX, uv, Ruff, mypy and pytest.
---

# Python API services

Apply the [shared API standards](../api-service/SKILL.md). Follow the [Python naming guidance](../python/SKILL.md#choose-meaningful-names) for every variable and class. Use the [Python experiment](https://github.com/reactedge/python-experiment) as a reference for patterns. Keep example endpoints, chat models and local debugging artefacts out of production services.

## Project and configuration

- Use Python 3.13 as the baseline, a `src/<package>/` layout and a separate `tests/` directory. Manage dependencies with uv. Commit `pyproject.toml`, `.python-version` and `uv.lock` together when the project is scaffolded.
- Declare every package imported at runtime as a runtime dependency, including enabled OpenTelemetry exporters. Put Ruff, mypy, pytest and Lizard in the development group.
- Configure Ruff linting and formatting, strict mypy and the Pydantic mypy plugin in `pyproject.toml`. Align their target Python versions.
- Validate environment settings with Pydantic Settings at startup. Use secret types for credentials and provide a placeholder-only `.env.example`. Exclude local environment files, virtual environments, caches, request dumps and runtime databases from Git.

## FastAPI boundaries

- Assemble the app in a factory. Use lifespan to initialise and close shared HTTPX async clients, storage and telemetry. Inject services through FastAPI dependencies so tests can substitute providers.
- Register routers with `APIRouter`. Install CORS and request observation centrally. Apply early body and traffic limits before body parsing where required. Keep preflight handling independent of submission quotas.
- Use Pydantic models for typed request and response boundaries. Preserve external field names with aliases where needed. Keep consumer-specific business rules in domain models. Never return validation exceptions as successful responses.
- Map `RequestValidationError` and domain errors to the existing HTTP contract. Avoid returning raw validation input. Test the actual status and body, including malformed JSON, unsupported media and oversized requests.
- Use asynchronous I/O for external calls. Keep blocking database and provider work off the event loop. Carry request context through the call chain without storing it on shared clients.
- Follow Python naming conventions and use explicit return types. Prefer dependency injection over static methods that read global configuration.

## Quality checks

Once the Python project exists, run these from the repository root. Check the lockfile before using frozen dependencies.

```bash
uv lock --check
uv sync --frozen --group dev
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy --strict src
uv run --frozen pytest
uv run --frozen lizard -C 10 -L 30 -w src
```

Review the 30-line limit against the source, including comments and blank lines. Keep cyclomatic complexity at or below 10 per function. For a deployable service, also verify a production-only installation can import and start the application.
