import os

SECRET_KEY = os.environ["SHOP_SECRET"]
CACHE_KEY = bytes.fromhex(os.environ["SHOP_CACHE_KEY"])
DB_PATH = os.environ.get("SHOP_DB", "/srv/shop/shop.db")
IMPORT_ROOT = "/srv/shop/catalog"
EXPORT_TABLES = {"orders", "products"}
RESET_TTL = 1800
