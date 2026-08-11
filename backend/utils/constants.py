"""Platform and system constants."""

# Supported platforms
PLATFORMS = ["flipkart", "amazon", "myntra", "ajio"]

# Pipeline modes
PIPELINE_MODES = ["AUTO_BUY", "MANUAL_APPROVE", "LIST_ONLY"]

# Group purchase modes
GROUP_MODES = ["AUTO_GROUP", "MANUAL_APPROVE_GROUP", "DISABLED"]

# Order statuses
ORDER_STATUSES = ["PLACED", "CANCELLED", "SHIPPED", "DELIVERED", "FAILED"]

# Purchase failure reasons
FAILURE_REASONS = [
    "STOCK_SOLD_OUT",
    "PRICE_CHANGED",
    "PIN_CODE_NOT_SERVICEABLE",
    "PAYMENT_ERROR",
    "CART_TOTAL_EXCEEDED",
    "RATE_LIMIT",
    "TIMEOUT",
    "AUTH_EXPIRED",
    "OUT_OF_STOCK",
    "COUPON_FAILED",
    "COD_STRIPPED",
    "COD_VELOCITY_BLOCKED",
]

# Retryable failure reasons
RETRYABLE_REASONS = {"STOCK_SOLD_OUT", "RATE_LIMIT", "TIMEOUT", "OUT_OF_STOCK"}

# Cancellation windows per platform (minutes)
CANCEL_WINDOWS = {
    "flipkart": 5,
    "amazon": 30,
    "myntra": 15,
    "ajio": 10,
}

# TWA (Time-Weighted Average) filter window - days before sale to clear
TWA_CLEAR_DAYS = 7

# Default request timeout (seconds)
REQUEST_TIMEOUT = 3.0

# Dashboard paths
STATIC_DIR = "public"
TEMPLATE_DIR = "templates"

# Storage files
DATA_DIR = "data"
ORDERS_FILE = "data/orders.json"
PRODUCTS_FILE = "data/products.json"
ERRORS_FILE = "data/errors.json"
HISTORY_FILE = "data/price_history.json"
WISHLIST_FILE = "data/wishlist.json"
