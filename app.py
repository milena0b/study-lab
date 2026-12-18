import json
import logging
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import perf_counter

from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter

resource = Resource.create({"service.name": "study"})
provider = TracerProvider(resource=resource)
tracer = provider.get_tracer("study")
logs = LoggerProvider(resource=resource)
logger = logging.getLogger("study")
logger.setLevel(logging.INFO)
logger.addHandler(logging.StreamHandler())
if os.getenv("TELEMETRY"):
    provider.add_span_processor(BatchSpanProcessor(
        OTLPSpanExporter(endpoint="http://jaeger:4318/v1/traces")))
    logs.add_log_record_processor(BatchLogRecordProcessor(
        OTLPLogExporter(endpoint="http://loki:3100/otlp/v1/logs")))
    logger.addHandler(LoggingHandler(logger_provider=logs))

requests = Counter("study_requests", "Business requests")
errors = Counter("study_errors", "Failed requests")
duration = Histogram("study_duration_seconds", "Request latency")
active = Gauge("study_active", "Concurrent requests")
lock = threading.Lock()
count = 0


def sessions(increment):
    global count
    with tracer.start_as_current_span("sessions"):
        if os.getenv("PGHOST"):
            import psycopg
            with psycopg.connect(connect_timeout=3) as db:
                db.execute("CREATE TABLE IF NOT EXISTS progress (id int PRIMARY KEY, n int)")
                row = db.execute(
                    "INSERT INTO progress VALUES (1,%s) ON CONFLICT(id) "
                    "DO UPDATE SET n=progress.n+excluded.n RETURNING n",
                    (int(increment),))
                return row.fetchone()[0]
        with lock:
            count += int(increment)
            return count


class Handler(BaseHTTPRequestHandler):
    def send(self, code, payload, mime="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/metrics":
            return self.send(200, generate_latest(), CONTENT_TYPE_LATEST)
        if self.path == "/health":
            return self.send(200, {"ok": True})
        self.handle_api()

    def do_POST(self):
        self.handle_api()

    def handle_api(self):
        start = perf_counter()
        requests.inc()
        with active.track_inprogress(), tracer.start_as_current_span("study.request") as span:
            route = (self.command, self.path)
            code, body = 404, {"error": "unknown route"}
            try:
                if route in [("GET", "/"), ("POST", "/session")]:
                    code, body = 200, {"sessions": sessions(self.command == "POST"),
                                       "instance": socket.gethostname()}
            except Exception as exc:
                span.record_exception(exc)
                code, body = 503, {"error": "storage unavailable"}
            if code >= 400:
                errors.inc()
            span.set_attribute("http.response.status_code", code)
            trace_id = format(span.get_span_context().trace_id, "032x")
            logger.info("method=%s status=%s trace_id=%s", self.command, code, trace_id)
            duration.observe(perf_counter() - start)
            self.send(code, body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8000"))), Handler).serve_forever()
