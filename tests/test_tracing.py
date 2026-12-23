from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from fastapi.testclient import TestClient
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

from contactus.main import create_app


def test_otlp_http_flushes_on_shutdown(settings, monkeypatch):
    monkeypatch.setenv("OTEL_TRACES_SAMPLER", "always_on")
    monkeypatch.delenv("OTEL_TRACES_SAMPLER_ARG", raising=False)
    requests = []

    class Collector(BaseHTTPRequestHandler):
        def do_POST(self):
            data = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, ExportTraceServiceRequest.FromString(data)))
            self.send_response(200)
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Collector) as server:
        settings.otel_host = f"http://127.0.0.1:{server.server_port}/"
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            with TestClient(create_app(settings)) as client:
                assert client.get("/contact/status").status_code == 200
        finally:
            server.shutdown()
            thread.join()
    ((path, batch),) = requests
    assert path == "/v1/traces"
    (resource,) = batch.resource_spans
    attrs = {item.key: item.value.string_value for item in resource.resource.attributes}
    assert attrs["service.name"] == settings.otel_service_name
    assert resource.scope_spans[0].spans[0].events[-1].name == "contact.api.succeeded"
