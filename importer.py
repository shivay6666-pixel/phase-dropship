"""
Product importer: AliExpress → Shopify.

Usage:
  python importer.py search "cooling neck wrap menopause" --limit 10
  python importer.py import 1234567890
  python importer.py bulk-import keywords.txt
"""
import argparse
import json
import sys

import aliexpress as ali
import shopify
from config import DEFAULT_MARKUP_MULTIPLIER, DEFAULT_COMPARE_MULTIPLIER


# Tags to auto-add based on product title/description keywords
SYMPTOM_TAG_MAP = {
    "hot flash": "hot-flashes",
    "cooling": "hot-flashes",
    "night sweat": "hot-flashes",
    "sleep": "sleep",
    "insomnia": "sleep",
    "melatonin": "sleep",
    "magnesium": "sleep",
    "mood": "mood",
    "anxiety": "mood",
    "stress": "mood",
    "adaptogen": "mood",
    "ashwagandha": "mood",
    "brain fog": "mood",
    "focus": "mood",
    "joint": "body",
    "muscle": "body",
    "cbd": "body",
    "intimate": "intimate",
    "vaginal": "intimate",
    "libido": "intimate",
    "skin": "skin",
    "collagen": "skin",
    "retinol": "skin",
}

FEATURED_KEYWORDS = ["cooling", "magnesium", "sleep", "adaptogen", "balance"]


def _infer_tags(title: str, description: str) -> list:
    text = (title + " " + description).lower()
    tags = {"menopause", "perimenopause", "womens-health"}
    for kw, tag in SYMPTOM_TAG_MAP.items():
        if kw in text:
            tags.add(tag)
    for kw in FEATURED_KEYWORDS:
        if kw in text:
            tags.add("featured")
            break
    return list(tags)


def _infer_type(tags: list) -> str:
    type_map = {
        "hot-flashes": "Cooling",
        "sleep": "Sleep Support",
        "mood": "Mood & Calm",
        "body": "Body Care",
        "intimate": "Intimate Wellness",
        "skin": "Skin",
    }
    for tag, ptype in type_map.items():
        if tag in tags:
            return ptype
    return "Wellness"


def _build_shopify_product(ali_product: dict) -> dict:
    """Convert an AliExpress product dict to a Shopify product payload."""
    title = ali_product.get("subject", ali_product.get("title", "Phase Product"))
    description = ali_product.get("detail", ali_product.get("product_detail_url", ""))
    sale_price = float(ali_product.get("sale_price", ali_product.get("target_sale_price", 0)) or 0)
    original_price = float(ali_product.get("original_price", ali_product.get("target_original_price", sale_price * 1.4)) or 0)

    shopify_price = round(sale_price * DEFAULT_MARKUP_MULTIPLIER, 2)
    compare_price = round(original_price * DEFAULT_COMPARE_MULTIPLIER, 2)

    tags = _infer_tags(title, str(description))
    product_type = _infer_type(tags)

    sku = f"ALI-{ali_product.get('product_id', ali_product.get('productId', 'UNKNOWN'))}"

    # Build variants from AliExpress SKU info if available
    sku_props = ali_product.get("aeop_ae_product_s_k_us", {})
    sku_list = sku_props.get("aeop_ae_product_sku", []) if isinstance(sku_props, dict) else []

    if sku_list:
        variants = []
        for sku_item in sku_list[:100]:
            sku_attr = sku_item.get("sku_attr", "")
            sku_price = float(sku_item.get("offer_sale_price", shopify_price) or shopify_price)
            variants.append({
                "title": sku_attr or "Default",
                "price": str(round(sku_price * DEFAULT_MARKUP_MULTIPLIER, 2)),
                "compare_at_price": str(compare_price),
                "sku": f"{sku}-{sku_item.get('sku_id', '')}",
                "inventory_management": None,
                "fulfillment_service": "manual",
            })
    else:
        variants = [{
            "price": str(shopify_price),
            "compare_at_price": str(compare_price),
            "sku": sku,
            "inventory_management": None,
            "fulfillment_service": "manual",
        }]

    # Images
    images = []
    image_urls = ali_product.get("image_urls", "")
    if isinstance(image_urls, str) and image_urls:
        for url in image_urls.split(";")[:8]:
            url = url.strip()
            if url:
                images.append({"src": url})
    main_image = ali_product.get("product_main_image_url", ali_product.get("image_url", ""))
    if main_image and not images:
        images = [{"src": main_image}]

    payload = {
        "title": title,
        "body_html": str(description),
        "vendor": "Phase",
        "product_type": product_type,
        "tags": ", ".join(tags),
        "variants": variants,
        "images": images,
        "metafields_global_title_tag": title,
        "status": "draft",  # set to "active" when ready to publish
    }

    # Store AliExpress product ID as metafield later
    payload["_ali_product_id"] = str(ali_product.get("product_id", ali_product.get("productId", "")))
    return payload


def search(keywords: str, limit: int = 20):
    """Search AliExpress and print results."""
    print(f"\nSearching AliExpress for: {keywords!r}\n")
    result = ali.search_products(keywords, page_size=limit)
    products = result["products"]
    if not products:
        print("No results found.")
        return []
    for p in products:
        pid = p.get("product_id") or p.get("productId")
        title = p.get("subject") or p.get("title", "—")
        price = p.get("target_sale_price") or p.get("sale_price", "?")
        shopify_price = round(float(price or 0) * DEFAULT_MARKUP_MULTIPLIER, 2)
        print(f"  [{pid}] {title[:60]}")
        print(f"        AliExpress: ${price}  →  Phase price: ${shopify_price}\n")
    return products


def import_product(ali_product_id: str, publish: bool = False) -> dict:
    """Import a single AliExpress product into Shopify."""
    print(f"\nFetching AliExpress product {ali_product_id}...")
    ali_prod = ali.get_product(ali_product_id)

    payload = _build_shopify_product(ali_prod)
    ali_id = payload.pop("_ali_product_id")

    if publish:
        payload["status"] = "active"

    print(f"Creating Shopify product: {payload['title'][:60]}")
    shopify_prod = shopify.create_product(payload)
    shopify_id = shopify_prod["id"]

    # Store AliExpress ID as metafield so fulfillment can find it
    shopify.add_metafield(shopify_id, "phase_dropship", "ali_product_id", ali_id)
    print(f"✓ Created Shopify product #{shopify_id} (AliExpress: {ali_id})")
    print(f"  Tags: {shopify_prod.get('tags', '')}")
    print(f"  Type: {shopify_prod.get('product_type', '')}")
    print(f"  Variants: {len(shopify_prod.get('variants', []))}")
    return shopify_prod


def bulk_import(keywords_file: str, limit_per_keyword: int = 5, publish: bool = False):
    """Import products for each keyword in a text file (one per line)."""
    with open(keywords_file) as f:
        keywords = [line.strip() for line in f if line.strip()]

    print(f"Bulk importing for {len(keywords)} keyword(s), {limit_per_keyword} products each...\n")
    total = 0
    for kw in keywords:
        results = ali.search_products(kw, page_size=limit_per_keyword)
        for p in results.get("products", []):
            pid = str(p.get("product_id") or p.get("productId", ""))
            if not pid:
                continue
            try:
                import_product(pid, publish=publish)
                total += 1
            except Exception as e:
                print(f"  ✗ Failed {pid}: {e}")

    print(f"\nDone. Imported {total} products.")


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase AliExpress Product Importer")
    sub = parser.add_subparsers(dest="command")

    s = sub.add_parser("search", help="Search AliExpress products")
    s.add_argument("keywords", help="Search keywords")
    s.add_argument("--limit", type=int, default=20)

    i = sub.add_parser("import", help="Import a single product by AliExpress product ID")
    i.add_argument("product_id")
    i.add_argument("--publish", action="store_true", help="Publish immediately (default: draft)")

    b = sub.add_parser("bulk-import", help="Import products for all keywords in a file")
    b.add_argument("keywords_file")
    b.add_argument("--limit", type=int, default=5, help="Products per keyword")
    b.add_argument("--publish", action="store_true")

    args = parser.parse_args()

    if args.command == "search":
        search(args.keywords, args.limit)
    elif args.command == "import":
        import_product(args.product_id, publish=args.publish)
    elif args.command == "bulk-import":
        bulk_import(args.keywords_file, args.limit, args.publish)
    else:
        parser.print_help()
