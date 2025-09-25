__all__ = [
    "get_tracecontext",
    "instrument",
    "StatusCode",
    "trace",
    "params_to_trace",
    "TraceContextTextMapPropagator",
    "get_traceparent",
    "Context",
    "Link",
]
import logging
import os
from collections import namedtuple
from typing import Dict
from urllib.parse import urlparse

import opentelemetry.sdk.trace.id_generator as idg
from multidict import MultiDict
from opentelemetry import context, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.context.context import Context
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import \
    OTLPSpanExporter as grpcOTLPSpanExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import \
    OTLPSpanExporter as httpOTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import (SERVICE_NAME, SERVICE_NAMESPACE,
                                         SERVICE_VERSION, Resource)
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (BatchSpanProcessor,
                                            ConsoleSpanExporter,
                                            SimpleSpanProcessor)
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
from opentelemetry.trace import (Link, NonRecordingSpan, Span, SpanContext,
                                 TraceFlags)
from opentelemetry.trace.propagation.tracecontext import \
    TraceContextTextMapPropagator
from opentelemetry.trace.status import StatusCode

traceparent = namedtuple("Traceparent", ["ctx", "header", "traceid"])


def get_tracecontext(
    custom: str = False, headers: dict = {}, forcenew: bool = False
) -> Context:
    def create_random():
        while True:
            span_id = hex(idg.RandomIdGenerator().generate_span_id())
            if len(span_id) == 18:
                break
        return (
            f"00-{hex(idg.RandomIdGenerator().generate_trace_id())[2:]}"
            + f"-{span_id[2:]}-01"
        )

    if any([custom == False, forcenew == True]):
        if forcenew:
            carrier = {"traceparent": create_random()}
        else:
            carrier = {"traceparent": headers.get("traceparent", create_random())}
    else:
        carrier = {"traceparent": custom}
    ctx = TraceContextTextMapPropagator().extract(carrier)
    if ctx == {}:
        ctx = context.get_current()
    return ctx


def get_traceparent(_ctx):
    if isinstance(_ctx, str):
        _ctx = get_tracecontext(_ctx)
    try:
        span = _ctx.get(list(_ctx)[0]).get_span_context()
    except:
        try:
            span = _ctx.get_span_context()
        except:
            span = _ctx
    try:
        tp = f"00-{hex(span.trace_id)[2:]}-{hex(span.span_id)[2:]}-0{hex(span.trace_flags)[2:]}"
        tid = hex(span.trace_id)[2:]
    except Exception as err:
        tp = ""
        tid = ""
    return traceparent(_ctx, tp, tid)


def params_to_trace(reqparams: Dict = {}) -> Dict:
    params = {}
    for p in reqparams:
        if isinstance(reqparams[p], (dict, MultiDict)):
            params[p] = str(dict(reqparams[p]))
        else:
            params[p] = reqparams[p]
    return params


def instrument(*args, **kwargs):

    service_name = os.environ.get("OTEL_SPAN_SERVICE", os.environ.get("HOSTNAME"))
    service_version = os.environ.get("VERSION", "v1.0.0")
    service_namespace = os.environ.get("NAMESPACE", "tracedemo")

    otel_headers = os.environ.get(
        "OTEL_EXPORTER_OTLP_HEADERS",
        os.environ.get("OTEL_EXPORTER_OTLP_TRACES_HEADERS", ""),
    )
    otel_headers = list(map(lambda x: tuple(x.split("=", 1)), otel_headers.split(",")))
    if otel_headers == [("",)]:
        otel_headers = []

    # according to https://opentelemetry.io/docs/specs/otel/protocol/exporter/#specify-protocol
    # http/protobuf should be the default and w should support grpc
    if os.environ.get("OTEL_EXPORTER_OTLP_PROTOCOL", "http") == "grpc":
        OTLPSpanExporter = grpcOTLPSpanExporter
    elif os.environ.get("OTEL_EXPORTER_OTLP_PROTOCOL", "http") in (
        "http",
        "http/protobuf",
    ):
        OTLPSpanExporter = httpOTLPSpanExporter
    elif os.environ.get("OTEL_EXPORTER_OTLP_PROTOCOL", "http") in ("http", "http/json"):
        # http/json is only may which is why we fallback to http/protobuf
        OTLPSpanExporter = httpOTLPSpanExporter

    # according to https://opentelemetry.io/docs/specs/otel/protocol/exporter/#endpoint-urls-for-otlphttp
    # none signal specific configuration needs to append /v1/traces
    otel_endpoint = os.environ.get(
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        os.environ.get(
            "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "http://127.0.0.1:80/v1/traces"
        ),
    )

    if not all(
        [
            isinstance(OTLPSpanExporter, httpOTLPSpanExporter),
            urlparse(otel_endpoint).path.endswith("/v1/traces"),
        ]
    ):
        otel_endpoint += "/v1/traces"

    otel_insecure = bool(
        os.environ.get(
            "OTEL_EXPORTER_OTLP_INSECURE",
            os.environ.get("OTEL_EXPORTER_OTLP_TRACES_INSECURE", False),
        )
    )

    # we should leave this to the collector to decide
    otel_sample_arg = float(os.environ.get("OTEL_TRACES_SAMPLER_ARG", 1.0))

    resource = Resource.create(
        attributes={
            SERVICE_NAME: service_name,
            SERVICE_NAMESPACE: service_namespace,
            SERVICE_VERSION: service_version,
        }
    )

    sampler = TraceIdRatioBased(otel_sample_arg)

    provider = TracerProvider(
        resource=resource,
        sampler=sampler,
    )

    processor = SimpleSpanProcessor(
        OTLPSpanExporter(
            endpoint=otel_endpoint,
            headers=otel_headers,
        )
    )

    provider.add_span_processor(processor)
    provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)

    return
