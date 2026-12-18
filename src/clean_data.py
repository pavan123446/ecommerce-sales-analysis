"""
Step 2 - Clean the RAW data.

Reads  : data/raw/*.csv
Writes : data/processed/*.csv   (clean tables, ready for the database)
         outputs/cleaning_report.txt (what was fixed and how many rows)

Every cleaning rule is written as a separate, commented step so it is easy to
explain in an interview ("what problems did you find and how did you fix them?").
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
REPORT = ROOT / "outputs" / "cleaning_report.txt"
OUT.mkdir(parents=True, exist_ok=True)
REPORT.parent.mkdir(parents=True, exist_ok=True)

log = []
def note(msg):
    print(msg)
    log.append(msg)

customers = pd.read_csv(RAW / "customers.csv")
products = pd.read_csv(RAW / "products.csv")
orders = pd.read_csv(RAW / "orders.csv")
items = pd.read_csv(RAW / "order_items.csv")

note("CLEANING REPORT")
note("=" * 60)
note(f"Raw rows -> customers {len(customers)}, products {len(products)}, "
     f"orders {len(orders)}, order_items {len(items)}")

# ---------------------------------------------------------------- customers
# 1) remove exact duplicate customers
before = len(customers)
customers = customers.drop_duplicates(subset="customer_id", keep="first")
note(f"[customers] duplicate rows removed: {before - len(customers)}")

# 2) standardise city names (spaces, upper/lower case, old name Bangalore)
before_unique = customers["city"].nunique()
customers["city"] = (customers["city"].str.strip().str.title()
                     .replace({"Bangalore": "Bengaluru"}))
note(f"[customers] city spellings standardised: {before_unique} -> {customers['city'].nunique()} unique values")

# 3) missing emails are kept (not needed for analysis) but flagged
missing_email = customers["email"].isna().sum()
customers["has_email"] = customers["email"].notna().astype(int)
note(f"[customers] missing emails flagged (has_email = 0): {missing_email}")

# ------------------------------------------------------------------- orders
# 4) remove duplicate orders
before = len(orders)
orders = orders.drop_duplicates(subset="order_id", keep="first")
note(f"[orders] duplicate rows removed: {before - len(orders)}")

# 5) fix mixed date formats: most are YYYY-MM-DD, some are DD-MM-YYYY
d1 = pd.to_datetime(orders["order_date"], format="%Y-%m-%d", errors="coerce")
d2 = pd.to_datetime(orders["order_date"], format="%d-%m-%Y", errors="coerce")
fixed = d1.isna() & d2.notna()
orders["order_date"] = d1.fillna(d2)
note(f"[orders] dates in DD-MM-YYYY converted: {int(fixed.sum())}; unreadable dates left: {int(orders['order_date'].isna().sum())}")
orders = orders.dropna(subset=["order_date"])
orders["order_date"] = orders["order_date"].dt.strftime("%Y-%m-%d")

# 6) missing payment method -> 'Unknown' (keeps the order, does not guess)
missing_pay = orders["payment_method"].isna().sum()
orders["payment_method"] = orders["payment_method"].fillna("Unknown")
note(f"[orders] missing payment_method filled with 'Unknown': {missing_pay}")

# 7) every order must belong to a known customer
unknown = ~orders["customer_id"].isin(customers["customer_id"])
note(f"[orders] orders with unknown customer removed: {int(unknown.sum())}")
orders = orders[~unknown]

# -------------------------------------------------------------- order items
# 8) quantity must be at least 1
bad_qty = items["quantity"] < 1
note(f"[order_items] rows with invalid quantity (<1) removed: {int(bad_qty.sum())}")
items = items[~bad_qty]

# 9) keep only items whose order and product exist
orphan = ~items["order_id"].isin(orders["order_id"]) | ~items["product_id"].isin(products["product_id"])
note(f"[order_items] orphan rows removed: {int(orphan.sum())}")
items = items[~orphan]

# 10) orders left without any valid item are useless for revenue analysis
empty_orders = ~orders["order_id"].isin(items["order_id"])
note(f"[orders] orders with no valid items removed: {int(empty_orders.sum())}")
orders = orders[~empty_orders]

note(f"Clean rows -> customers {len(customers)}, products {len(products)}, "
     f"orders {len(orders)}, order_items {len(items)}")

customers.to_csv(OUT / "customers.csv", index=False)
products.to_csv(OUT / "products.csv", index=False)
orders.to_csv(OUT / "orders.csv", index=False)
items.to_csv(OUT / "order_items.csv", index=False)

REPORT.write_text("\n".join(log) + "\n", encoding="utf-8")
note(f"Report saved to {REPORT.relative_to(ROOT)}")
