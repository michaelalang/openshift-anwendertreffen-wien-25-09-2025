import os

from tracing import *

TENANT = os.environ.get("TENANT", "ALL")
FILTER = bool(os.environ.get("FILTER", False))

if FILTER:
    attributesf = {"http.route": "/health", "x-tenant": TENANT}
else:
    attributesf = {"x-tenant": TENANT}
instrument()
tracer = trace.get_tracer("app")

ctx = get_tracecontext(forcenew=True)
with tracer.start_as_current_span(
    "link.trace",
    context=ctx,
    attributes={
        "another.span": "to include foreign spans",
    }
    | attributesf,
) as fspan:
    fspan.set_status(StatusCode.OK)


with tracer.start_as_current_span(
    "tracedemo",
    attributes={
        "hello": "world",
        "something": "else",
        "process.command_line": "password=very-secret",
    }
    | attributesf,
) as span:
    span.set_status(StatusCode.OK)
    span.add_event(
        "new event",
        attributes={
            "firstevent": True,
            "random": "here",
        }
        | attributesf,
    )
    with tracer.start_as_current_span(
        "tracedemo.child",
        attributes={
            "child": True,
            "complex": [1, 2, 3, 4, 5],
            "process.command_line": "password=very-secret",
        }
        | attributesf,
    ) as cspan:
        try:
            1 / 0
        except ZeroDivisionError as err:
            cspan.record_exception(err)
            cspan.set_status(StatusCode.ERROR)
        with tracer.start_as_current_span(
            "tracedemo.child.child",
            attributes={
                "child": True,
                "complex": "Expected one of ['bool', 'str', 'bytes', 'int', 'float'] or a sequence of those types",
                "a": 1,
                "b": 2,
                "process.command_line": "password=very-secret",
            }
            | attributesf,
        ) as ccspan:
            ccspan.set_status(StatusCode.OK)
            ccspan.add_link(span.context)
            ccspan.add_link(fspan.context)
        traceid = get_traceparent(ccspan)
print(traceid.traceid)
