from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from uuid import uuid4

import grpc
import httpx
from fastapi.testclient import TestClient
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2 as messages
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2_grpc as rpc

from contactus.main import create_app


@contextmanager
def collect_otlp(settings, monkeypatch):
    monkeypatch.setenv("OTEL_TRACES_SAMPLER", "always_on")
    monkeypatch.delenv("OTEL_TRACES_SAMPLER_ARG", raising=False)
    batches = []

    class Collector(rpc.TraceServiceServicer):
        def Export(self, request, context) -> messages.ExportTraceServiceResponse:
            batches.extend(request.resource_spans)
            return messages.ExportTraceServiceResponse()

    with ThreadPoolExecutor(max_workers=1) as pool:
        server = grpc.server(pool)
        rpc.add_TraceServiceServicer_to_server(Collector(), server)
        port = server.add_insecure_port("127.0.0.1:0")
        settings.otel_endpoint = f"http://127.0.0.1:{port}"
        server.start()
        try:
            yield batches
        finally:
            server.stop(0).wait()


def test_otlp_grpc_flushes_on_shutdown(settings, monkeypatch) -> None:
    with collect_otlp(settings, monkeypatch) as batches:
        with TestClient(create_app(settings)) as client:
            assert client.get("/contact/status").status_code == 200
    (resource,) = batches
    attrs = {item.key: item.value.string_value for item in resource.resource.attributes}
    assert attrs["service.name"] == settings.otel_service_name
    assert attrs["service.version"] == settings.otel_version
    assert resource.scope_spans[0].spans[0].events[-1].name == "contact.api.succeeded"


def test_exported_journey(settings, providers, payload, monkeypatch) -> None:
    ids = {"correlationId": str(uuid4()), "submissionId": str(uuid4())}
    headers = {"origin": "https://flowers.test"}

    def record(client: TestClient, event: str, sequence: int) -> None:
        body = {"event": event, "sequence": sequence, "correlationId": ids["correlationId"]}
        assert client.post("/contact/events/contact", json=body).status_code == 204

    with collect_otlp(settings, monkeypatch) as batches:
        app = create_app(settings, transport=httpx.MockTransport(providers.dispatch))
        with TestClient(app, headers=headers) as client:
            record(client, "feature-seen", 1)
            providers.verification = httpx.Response(200, json={"success": False})
            assert client.post("/contact/send/message", params=ids, json=payload).status_code == 403
            record(client, "feature-failed", 2)
            providers.verification = None
            retry = {**payload, "turnstileToken": "fresh-token"}
            assert client.post("/contact/send/message", params=ids, json=retry).status_code == 200
            record(client, "feature-complete", 3)
    assert len(providers.tokens) == 2 and len(providers.emails) == 1
    assert payload["turnstileToken"] not in str(batches)
    assert retry["turnstileToken"] not in str(batches)
    assert_exported_milestones(batches, ids)


def assert_exported_milestones(batches, ids) -> None:
    milestones = []
    for batch in batches:
        for scope in batch.scope_spans:
            for span in scope.spans:
                attrs = {entry.key: entry.value.string_value for entry in span.attributes}
                assert attrs["correlation.id"] == ids["correlationId"]
                if "journey.event" in attrs:
                    milestones.append((attrs["journey.event"], span.name))
                if span.name == "contact.submit":
                    assert attrs["submission.id"] == ids["submissionId"]
    assert sorted(milestones) == [
        ("api-received", "contact.request"),
        ("api-received", "contact.request"),
        ("email-accepted", "contact.submit"),
        ("feature-complete", "contact.journey"),
        ("feature-failed", "contact.journey"),
        ("feature-seen", "contact.journey"),
    ]
