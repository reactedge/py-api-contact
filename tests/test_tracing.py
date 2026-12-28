from concurrent.futures import ThreadPoolExecutor

import grpc
from fastapi.testclient import TestClient
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2 as messages
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2_grpc as rpc

from contactus.main import create_app


def test_otlp_grpc_flushes_on_shutdown(settings, monkeypatch) -> None:
    monkeypatch.setenv("OTEL_TRACES_SAMPLER", "always_on")
    monkeypatch.delenv("OTEL_TRACES_SAMPLER_ARG", raising=False)
    exported_spans = []

    class TraceCollector(rpc.TraceServiceServicer):
        def Export(self, request, context) -> messages.ExportTraceServiceResponse:
            exported_spans.extend(request.resource_spans)
            return messages.ExportTraceServiceResponse()

    with ThreadPoolExecutor(max_workers=1) as pool:
        server = grpc.server(pool)
        rpc.add_TraceServiceServicer_to_server(TraceCollector(), server)
        port = server.add_insecure_port("127.0.0.1:0")
        settings.otel_endpoint = f"http://127.0.0.1:{port}"
        server.start()
        try:
            with TestClient(create_app(settings)) as client:
                assert client.get("/contact/status").status_code == 200
        finally:
            server.stop(0).wait()
    (resource_spans,) = exported_spans
    resource_attributes = {
        attribute.key: attribute.value.string_value
        for attribute in resource_spans.resource.attributes
    }
    assert resource_attributes["service.name"] == settings.otel_service_name
    assert resource_attributes["service.version"] == settings.otel_version
    assert resource_spans.scope_spans[0].spans[0].events[-1].name == "contact.api.succeeded"
