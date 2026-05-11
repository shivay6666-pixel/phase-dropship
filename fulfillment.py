"""
Order fulfillment: Shopify order → AliExpress DS order.

Called automatically by the webhook server when a Shopify order is paid,
or manually via CLI:
  python fulfillment.py fulfill <shopify_order_id>
  python fulfillment.py catch-up   # fulfill all pending paid orders
"""
import argparse
import json
import time

import aliexpress as ali
import shopify
from config import DEFAULT_SHIPPING_CARRIER


def _get_ali_product_id(shopify_product_id: str, shopify_variant_id: str) -> tuple[str, str]:
    """
    Look up the AliExpress product_id and sku_attr stored as metafields
    on the Shopify product.
    Returns (ali_product_id, sku_attr).
    """
    try:
        metas = shopify._get(f"/products/{shopify_product_id}/metafields.json").get("metafields", [])
        ali_id = ""
        sku_attr = ""
        for m in metas:
            if m["namespace"] == "phase_dropship" and m["key"] == "ali_product_id":
                ali_id = m["value"]
            if m["namespace"] == "phase_dropship" and m["key"] == f"sku_attr_{shopify_variant_id}":
                sku_attr = m["value"]
        return ali_id, sku_attr
    except Exception:
        return "", ""


def _build_logistics_address(order: dict) -> dict:
    """Convert a Shopify order's shipping address to AliExpress format."""
    addr = order.get("shipping_address") or order.get("billing_address", {})
    customer = order.get("customer", {})
    name = addr.get("name") or f"{addr.get('first_name', '')} {addr.get('last_name', '')}".strip()
    phone = addr.get("phone") or customer.get("phone") or order.get("phone", "")
    return {
        "contact_person": name,
        "address": addr.get("address1", ""),
        "address2": addr.get("address2", ""),
        "city": addr.get("city", ""),
        "province": addr.get("province_code") or addr.get("province", ""),
        "zip": addr.get("zip", ""),
        "country": addr.get("country_code", "US"),
        "mobile_no": phone.replace("+1", "").replace("-", "").replace(" ", "").replace("(", "").replace(")", ""),
        "phone_country": "+1",
    }


def fulfill_order(shopify_order_id: str) -> dict:
    """
    Fulfill a single Shopify order:
    1. Get order details from Shopify
    2. For each line item, look up the AliExpress product ID
    3. Place the AliExpress order
    4. Mark the Shopify order as fulfilled with tracking info
    """
    print(f"\nFulfilling Shopify order #{shopify_order_id}...")
    order = shopify.get_order(shopify_order_id)

    if order.get("fulfillment_status") == "fulfilled":
        print(f"  Order #{shopify_order_id} already fulfilled. Skipping.")
        return {}

    logistics = _build_logistics_address(order)
    line_items = order.get("line_items", [])

    # Group line items by AliExpress product
    ali_items = []
    shopify_line_ids = []

    for item in line_items:
        shopify_product_id = str(item.get("product_id", ""))
        shopify_variant_id = str(item.get("variant_id", ""))
        quantity = item.get("quantity", 1)

        ali_product_id, sku_attr = _get_ali_product_id(shopify_product_id, shopify_variant_id)
        if not ali_product_id:
            print(f"  ⚠ No AliExpress ID for line item {item.get('name')} — skipping")
            continue

        ali_items.append({
            "product_id": ali_product_id,
            "product_count": quantity,
            "sku_attr": sku_attr,
            "logistics_service_name": DEFAULT_SHIPPING_CARRIER,
        })
        shopify_line_ids.append(item["id"])

    if not ali_items:
        note = f"⚠ Order {shopify_order_id}: no AliExpress-linked products found. Manual fulfillment required."
        shopify.add_order_note(shopify_order_id, note)
        print(f"  {note}")
        return {"error": "no_ali_items"}

    # Place the AliExpress order
    print(f"  Placing AliExpress order for {len(ali_items)} item(s)...")
    try:
        ali_result = ali.place_order(logistics, ali_items)
    except Exception as e:
        note = f"❌ AliExpress order failed for Shopify order {shopify_order_id}: {e}"
        shopify.add_order_note(shopify_order_id, note)
        print(f"  {note}")
        return {"error": str(e)}

    ali_order_id = ali_result.get("order_id") or ali_result.get("orderId", "")
    print(f"  ✓ AliExpress order placed: {ali_order_id}")

    # Store the AliExpress order ID on the Shopify order note
    note = f"AliExpress order ID: {ali_order_id} | Items: {json.dumps(ali_items)}"
    shopify.add_order_note(shopify_order_id, note)

    # Create initial fulfillment (tracking will be added when AliExpress ships)
    tracking_number = ali_result.get("tracking_number", "")
    carrier = ali_result.get("carrier", "AliExpress Standard Shipping")

    if tracking_number:
        print(f"  Creating Shopify fulfillment with tracking: {tracking_number}")
        fulfillment = shopify.create_fulfillment(
            shopify_order_id, tracking_number, carrier, shopify_line_ids
        )
        print(f"  ✓ Shopify fulfillment created: #{fulfillment['id']}")
        return fulfillment
    else:
        print(f"  ℹ Tracking not yet available. Order noted. Will need manual fulfillment update.")
        return {"ali_order_id": ali_order_id, "status": "pending_tracking"}


def catch_up():
    """Fulfill all paid but unfulfilled Shopify orders."""
    print("Checking for unfulfilled paid orders...")
    orders = shopify.list_unfulfilled_orders(limit=50)
    if not orders:
        print("No unfulfilled orders found.")
        return
    print(f"Found {len(orders)} order(s) to fulfill.\n")
    for order in orders:
        try:
            fulfill_order(str(order["id"]))
        except Exception as e:
            print(f"  ✗ Error fulfilling order #{order['id']}: {e}")
        time.sleep(1)  # rate limit courtesy


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase Order Fulfillment")
    sub = parser.add_subparsers(dest="command")

    f = sub.add_parser("fulfill", help="Fulfill a specific Shopify order")
    f.add_argument("order_id")

    sub.add_parser("catch-up", help="Fulfill all pending paid orders")

    args = parser.parse_args()

    if args.command == "fulfill":
        fulfill_order(args.order_id)
    elif args.command == "catch-up":
        catch_up()
    else:
        parser.print_help()
