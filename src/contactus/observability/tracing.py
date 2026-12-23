from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter as HTTPExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from contactus.config import Settings


def setup_tracing(settings: Settings) -> TracerProvider:
    resource = Resource.create(
        {"service.name": settings.otel_service_name, "service.version": settings.otel_version}
    )
    provider = TracerProvider(resource=resource, shutdown_on_exit=False)
    if settings.otel_endpoint:
        exporter = OTLPSpanExporter(
            endpoint=settings.otel_endpoint, insecure=settings.otel_endpoint.startswith("http://")
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
    elif settings.otel_host:
        endpoint = settings.otel_host.rstrip("/") + "/v1/traces"
        provider.add_span_processor(BatchSpanProcessor(HTTPExporter(endpoint=endpoint)))
    return provider
