"""
AliExpress DS API client.
Docs: https://developers.aliexpress.com/en/doc.htm
"""
import hashlib
import hmac
import json
import time
import requests
from config import ALI_APP_KEY, ALI_APP_SECRET, ALI_ACCESS_TOKEN, ALI_API_URL


def _sign(params: dict, secret: str) -> str:
    """HMAC-SHA256 signature required by AliExpress API."""
    sorted_params = sorted(params.items())
    sign_string = secret + "".join(f"{k}{v}" for k, v in sorted_params) + secret
    return hmac.new(
        secret.encode("utf-8"),
        sign_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest().upper()


def _call(method: str, api_params: dict) -> dict:
    """Make a signed call to the AliExpress API."""
    params = {
        "app_key": ALI_APP_KEY,
        "timestamp": str(int(time.time() * 1000)),
        "sign_method": "sha256",
        "method": method,
        **api_params,
    }
    if ALI_ACCESS_TOKEN:
        params["session"] = ALI_ACCESS_TOKEN

    params["sign"] = _sign(params, ALI_APP_SECRET)
    resp = requests.post(ALI_API_URL, data=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    # AliExpress wraps responses — unwrap the inner object
    for key in data:
        if key.endswith("_response"):
            return data[key]
    return data


def search_products(keywords: str, page: int = 1, page_size: int = 20,
                    sort: str = "SALE_PRICE_ASC") -> dict:
    """
    Search AliExpress DS products by keyword.
    Returns dict with 'products' list and 'total_count'.
    """
    result = _call("aliexpress.ds.product.search", {
        "keywords": keywords,
        "page_no": str(page),
        "page_size": str(page_size),
        "sort": sort,
        "target_currency": "USD",
        "target_language": "EN",
        "ship_to_country": "US",
    })
    products = result.get("products", {}).get("aliexpress_ds_recommend_product_d_t_o", [])
    return {
        "products": products,
        "total_count": result.get("total_count", len(products)),
    }


def get_product(product_id: str) -> dict:
    """Get full product detail including variants, images, shipping."""
    result = _call("aliexpress.ds.product.get", {
        "product_id": str(product_id),
        "local_country": "US",
        "local_language": "en",
    })
    return result.get("product", result)


def get_shipping_info(product_id: str, quantity: int = 1,
                      country_code: str = "US") -> list:
    """Get available shipping options for a product."""
    result = _call("aliexpress.ds.freight.query", {
        "product_id": str(product_id),
        "product_num": str(quantity),
        "country_code": country_code,
    })
    return result.get("freight_result", {}).get("result", [])


def place_order(logistics_address: dict, product_items: list) -> dict:
    """
    Place an AliExpress DS order.

    logistics_address: {
        "contact_person": "...",
        "address": "...",
        "city": "...",
        "province": "...",
        "zip": "...",
        "country": "US",
        "mobile_no": "...",
        "phone_country": "+1",
    }
    product_items: [
        {"product_id": "...", "product_count": 1, "sku_attr": "..."}
    ]
    """
    result = _call("aliexpress.ds.order.create", {
        "logistics_address": json.dumps(logistics_address),
        "product_items": json.dumps(product_items),
    })
    return result


def get_order_status(ali_order_id: str) -> dict:
    """Check the status of an AliExpress order."""
    result = _call("aliexpress.ds.order.get", {
        "order_id": str(ali_order_id),
    })
    return result
