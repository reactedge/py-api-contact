from concurrent.futures import ThreadPoolExecutor

import grpc
from fastapi.testclient import TestClient
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2 as messages
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2_grpc as rpc

from contactus.main import create_app


def test_otlp_grpc_flushes_on_shutdown(settings, monkeypatch):
    monkeypatch.setenv("OTEL_TRACES_SAMPLER", "always_on")
    monkeypatch.delenv("OTEL_TRACES_SAMPLER_ARG", raising=False)
    batches = []

    class Collector(rpc.TraceServiceServicer):
        def Export(self, request, context):
            batches.extend(request.resource_spans)
            return messages.ExportTraceServiceResponse()

    with ThreadPoolExecutor(max_workers=1) as pool:
        server = grpc.server(pool)
        rpc.add_TraceServiceServicer_to_server(Collector(), server)
        port = server.add_insecure_port("127.0.0.1:0")
        settings.otel_endpoint = f"http://127.0.0.1:{port}"
        server.start()
        try:
            with TestClient(create_app(settings)) as client:
                assert client.get("/contact/status").status_code == 200
        finally:
            server.stop(0).wait()
    (resource,) = batches
    attrs = {item.key: item.value.string_value for item in resource.resource.attributes}
    assert attrs["service.name"] == settings.otel_service_name
    assert attrs["service.version"] == settings.otel_version
    assert resource.scope_spans[0].spans[0].events[-1].name == "contact.api.succeeded"


def test_node_http_endpoint(settings, monkeypatch):
    from unittest.mock import patch

    from contactus.observability.tracing import setup_tracing

    settings.otel_host = "http://localhost:4318/"
    with patch("contactus.observability.tracing.HTTPExporter") as exporter:
        setup_tracing(settings).shutdown()
        exporter.assert_called_once_with(endpoint="http://localhost:4318/v1/traces")
