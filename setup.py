"""
One-time setup: register Shopify webhooks for order events.

Run once after starting the server and getting your public URL (e.g. from ngrok).

Usage:
  python setup.py --url https://YOUR_NGROK_URL_HERE
"""
import argparse
import shopify
from config import WEBHOOK_PATH


TOPICS = [
    "orders/paid",
    "orders/cancelled",
]


def setup(public_url: str):
    base = public_url.rstrip("/")
    endpoint = f"{base}{WEBHOOK_PATH}"

    existing = shopify.list_webhooks()
    existing_addresses = {w["address"] for w in existing}

    print(f"Registering webhooks → {endpoint}\n")
    for topic in TOPICS:
        if endpoint in existing_addresses:
            print(f"  ✓ Already registered: {topic}")
            continue
        try:
            wh = shopify.register_webhook(topic, endpoint)
            print(f"  ✓ Registered: {topic} (id={wh['id']})")
        except Exception as e:
            print(f"  ✗ Failed: {topic} — {e}")

    print("\nWebhooks registered. Your server will now auto-fulfill paid orders.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Register Shopify webhooks")
    parser.add_argument("--url", required=True,
                        help="Public URL where the server is accessible (e.g. https://abc123.ngrok.io)")
    args = parser.parse_args()
    setup(args.url)
