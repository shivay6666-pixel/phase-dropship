"""
Webhook server — listens for Shopify order events and auto-fulfills.

Run with:
  python server.py

Expose publicly with ngrok for testing:
  ngrok http 8000
Then register the webhook in Shopify (or run setup.py).
"""
import hashlib
import hmac
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from config import SHOPIFY_SECRET, WEBHOOK_PATH, WEBHOOK_PORT
from fulfillment import fulfill_order

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("phase-webhook")


def _verify_hmac(body: bytes, signature_header: str) -> bool:
    """Verify Shopify webhook HMAC-SHA256 signature."""
    if not SHOPIFY_SECRET:
        log.warning("SHOPIFY_WEBHOOK_SECRET not set — skipping HMAC verification")
        return True
    mac = hmac.new(SHOPIFY_SECRET.encode("utf-8"), body, hashlib.sha256)
    expected = mac.hexdigest()
    return hmac.compare_digest(expected, signature_header or "")


class WebhookHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        log.info(f"{self.address_string()} - {format % args}")

    def do_GET(self):
        if self.path == "/health":
            self._respond(200, {"status": "ok", "service": "phase-dropship"})
        else:
            self._respond(404, {"error": "not found"})

    def do_POST(self):
        if self.path != WEBHOOK_PATH:
            self._respond(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        sig = self.headers.get("X-Shopify-Hmac-SHA256", "")
        if not _verify_hmac(body, sig):
            log.warning("Invalid HMAC signature — rejecting webhook")
            self._respond(401, {"error": "unauthorized"})
            return

        topic = self.headers.get("X-Shopify-Topic", "")
        log.info(f"Webhook received: {topic}")

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            self._respond(400, {"error": "invalid json"})
            return

        # Respond immediately — Shopify requires < 5s response
        self._respond(200, {"status": "queued"})

        # Process in background thread
        thread = threading.Thread(
            target=self._handle_topic,
            args=(topic, payload),
            daemon=True,
        )
        thread.start()

    def _handle_topic(self, topic: str, payload: dict):
        try:
            if topic == "orders/paid":
                order_id = str(payload.get("id", ""))
                order_name = payload.get("name", order_id)
                log.info(f"Order {order_name} paid — starting fulfillment")
                result = fulfill_order(order_id)
                log.info(f"Fulfillment result for {order_name}: {result}")

            elif topic == "orders/cancelled":
                order_id = str(payload.get("id", ""))
                log.info(f"Order {order_id} cancelled — no action taken (AliExpress cancellation is manual)")

            else:
                log.info(f"Unhandled topic: {topic}")

        except Exception as e:
            log.error(f"Error handling {topic}: {e}", exc_info=True)

    def _respond(self, status: int, body: dict):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run():
    server = HTTPServer(("0.0.0.0", WEBHOOK_PORT), WebhookHandler)
    log.info(f"Phase dropship server running on port {WEBHOOK_PORT}")
    log.info(f"Webhook endpoint: POST {WEBHOOK_PATH}")
    log.info(f"Health check:     GET  /health")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down.")
        server.shutdown()


if __name__ == "__main__":
    run()
