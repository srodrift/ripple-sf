"""OpenTelemetry spans for each activity execution, exported over OTLP/HTTP.

Point OTEL_EXPORTER_OTLP_ENDPOINT (and OTEL_EXPORTER_OTLP_HEADERS if needed) at
Nasiko's collector. Every span carries ripple.sim_id = the Diagrid workflow
instance ID, so traces can be matched to the workflow. Unset = tracing off.
"""
import contextlib
import os

_tracer = None


def _init():
    global _tracer
    if _tracer is not None or not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return _tracer
    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor

    provider = TracerProvider(resource=Resource.create(
        {"service.name": os.environ.get("OTEL_SERVICE_NAME", "ripple")}))
    # Simple (synchronous) export, so the span before a crash is sent before os._exit.
    provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer("ripple")
    return _tracer


@contextlib.contextmanager
def span(name: str, sim_id: str, **attrs):
    t = _init()
    if t is None:
        yield None
        return
    with t.start_as_current_span(name) as s:
        s.set_attribute("ripple.sim_id", sim_id)
        s.set_attribute("ripple.pid", os.getpid())
        for k, v in attrs.items():
            s.set_attribute(f"ripple.{k}", v)
        yield s
