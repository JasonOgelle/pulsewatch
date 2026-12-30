import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

INCIDENTS = [
    {"id": "INC-001", "service": "payments-api", "severity": "high", "status": "resolved"},
    {"id": "INC-002", "service": "notification-worker", "severity": "medium", "status": "open"},
    {"id": "INC-003", "service": "auth-service", "severity": "low", "status": "resolved"},
]


def get_response(path):
    path = urlsplit(path).path

    if path == "/":
        return 200, {
            "application": "OpsPulse",
            "version": "0.1.0",
            "description": "A containerized IT service monitoring API",
            "endpoints": ["/healthz", "/readyz", "/api/incidents", "/api/summary"],
        }

    if path == "/healthz":
        return 200, {"status": "healthy"}

    if path == "/readyz":
        return 200, {"status": "ready"}

    if path == "/api/incidents":
        return 200, {"incidents": INCIDENTS}

    if path == "/api/summary":
        return 200, {
            "total_incidents": len(INCIDENTS),
            "open_incidents": sum(
                incident["status"] == "open" for incident in INCIDENTS
            ),
            "resolved_incidents": sum(
                incident["status"] == "resolved" for incident in INCIDENTS
            ),
        }

    return 404, {"error": "Endpoint not found"}


class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, payload = get_response(self.path)
        body = json.dumps(payload).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), RequestHandler)
    print(f"OpsPulse running on port {port}", flush=True)
    server.serve_forever()