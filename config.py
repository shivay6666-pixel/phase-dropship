import os
from dotenv import load_dotenv

load_dotenv()

# AliExpress DS API
ALI_APP_KEY    = os.getenv("ALI_APP_KEY", "")
ALI_APP_SECRET = os.getenv("ALI_APP_SECRET", "")
ALI_ACCESS_TOKEN = os.getenv("ALI_ACCESS_TOKEN", "")  # OAuth token for order placement
ALI_API_URL    = "https://api-sg.aliexpress.com/sync"

# Shopify
SHOPIFY_STORE    = os.getenv("SHOPIFY_STORE", "")        # e.g. forge-finds-2.myshopify.com
SHOPIFY_TOKEN    = os.getenv("SHOPIFY_TOKEN", "")        # Admin API token
SHOPIFY_SECRET   = os.getenv("SHOPIFY_WEBHOOK_SECRET", "") # Webhook HMAC secret

# Shipping / fulfillment defaults
DEFAULT_SHIPPING_CARRIER  = os.getenv("DEFAULT_SHIPPING_CARRIER", "CAINIAO_STANDARD")
DEFAULT_COUNTRY_CODE      = os.getenv("DEFAULT_COUNTRY_CODE", "US")
DEFAULT_MARKUP_MULTIPLIER = float(os.getenv("DEFAULT_MARKUP_MULTIPLIER", "2.5"))
DEFAULT_COMPARE_MULTIPLIER = float(os.getenv("DEFAULT_COMPARE_MULTIPLIER", "3.5"))

# Webhook server
WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "8000"))
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/webhooks/shopify/orders")
