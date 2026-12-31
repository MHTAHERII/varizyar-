"""Local HMAC-SHA256 webhook verifier server for Phase 4 Playwright E2E."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
RUNTIME_DIR = REPO_ROOT / ".tmp_e2e"
SECRET_FILE = RUNTIME_DIR / "webhook_secret.txt"
WEBHOOK_LOG = RUNTIME_DIR / "webhooks.jsonl"

sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import verify_webhook_signature  # noqa: E402


class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        sig = self.headers.get("X-VarizYar-Signature", "")
        secret = SECRET_FILE.read_text(encoding="utf-8").strip()
        valid = verify_webhook_signature(body, secret, sig)
        record = {
            "path": self.path,
            "valid_hmac": valid,
            "payload": json.loads(body.decode("utf-8")),
        }
        with WEBHOOK_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        resp_bytes = json.dumps({"status": "ok" if valid else "invalid"}).encode("utf-8")
        self.send_response(200 if valid else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp_bytes)))
        self.end_headers()
        self.wfile.write(resp_bytes)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8099), WebhookHandler).serve_forever()
