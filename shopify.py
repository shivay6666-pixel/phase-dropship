"""
Shopify Admin API client (REST, 2024-04).
"""
import requests
from config import SHOPIFY_STORE, SHOPIFY_TOKEN

BASE = f"https://{SHOPIFY_STORE}/admin/api/2024-04"
HEADERS = {
    "X-Shopify-Access-Token": SHOPIFY_TOKEN,
    "Content-Type": "application/json",
}


def _get(path: str, params: dict = None) -> dict:
    r = requests.get(f"{BASE}{path}", headers=HEADERS, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def _post(path: str, body: dict) -> dict:
    r = requests.post(f"{BASE}{path}", headers=HEADERS, json=body, timeout=30)
    r.raise_for_status()
    return r.json()


def _put(path: str, body: dict) -> dict:
    r = requests.put(f"{BASE}{path}", headers=HEADERS, json=body, timeout=30)
    r.raise_for_status()
    return r.json()


# ── Products ──────────────────────────────────────────────────────────────────

def create_product(payload: dict) -> dict:
    return _post("/products.json", {"product": payload})["product"]


def update_product(product_id: str, payload: dict) -> dict:
    return _put(f"/products/{product_id}.json", {"product": payload})["product"]


def get_product(product_id: str) -> dict:
    return _get(f"/products/{product_id}.json")["product"]


def list_products(limit: int = 50) -> list:
    return _get("/products.json", {"limit": limit})["products"]


def upload_image(product_id: str, src: str, alt: str = "") -> dict:
    return _post(f"/products/{product_id}/images.json", {
        "image": {"src": src, "alt": alt}
    })["image"]


def add_metafield(product_id: str, namespace: str, key: str, value: str, type_: str = "single_line_text_field") -> dict:
    return _post(f"/products/{product_id}/metafields.json", {
        "metafield": {
            "namespace": namespace,
            "key": key,
            "value": value,
            "type": type_,
        }
    })["metafield"]


# ── Orders ────────────────────────────────────────────────────────────────────

def get_order(order_id: str) -> dict:
    return _get(f"/orders/{order_id}.json")["order"]


def list_unfulfilled_orders(limit: int = 50) -> list:
    return _get("/orders.json", {
        "fulfillment_status": "unfulfilled",
        "financial_status": "paid",
        "limit": limit,
    })["orders"]


def create_fulfillment(order_id: str, tracking_number: str,
                       tracking_company: str, line_item_ids: list) -> dict:
    return _post(f"/orders/{order_id}/fulfillments.json", {
        "fulfillment": {
            "tracking_number": tracking_number,
            "tracking_company": tracking_company,
            "notify_customer": True,
            "line_items": [{"id": lid} for lid in line_item_ids],
        }
    })["fulfillment"]


def add_order_note(order_id: str, note: str) -> dict:
    return _put(f"/orders/{order_id}.json", {
        "order": {"id": order_id, "note": note}
    })["order"]


# ── Webhooks ──────────────────────────────────────────────────────────────────

def register_webhook(topic: str, address: str) -> dict:
    return _post("/webhooks.json", {
        "webhook": {"topic": topic, "address": address, "format": "json"}
    })["webhook"]


def list_webhooks() -> list:
    return _get("/webhooks.json")["webhooks"]
