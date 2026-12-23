from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from contactus.config import Settings


def setup_tracing(settings: Settings) -> TracerProvider:
    resource = Resource.create(
        {"service.name": settings.otel_service_name, "service.version": "1.0.0"}
    )
    provider = TracerProvider(resource=resource, shutdown_on_exit=False)
    endpoint = settings.otel_host.rstrip("/") + "/v1/traces"
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    return provider
