"""
Step 1 - Generate the RAW sample data.

Why this file exists:
    Real company sales data is private, so this project uses a SAMPLE dataset
    that is generated with a fixed random seed (so everyone gets the same data).
    The raw files are deliberately a little messy (duplicates, missing values,
    mixed city spellings, mixed date formats, invalid quantities) so that the
    cleaning step (clean_data.py) has real work to do.

Output: data/raw/customers.csv, products.csv, orders.csv, order_items.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

START, END = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-12-31")

# ---------------------------------------------------------------- customers
CITIES = {  # city: (state, weight)
    "Bengaluru": ("Karnataka", 0.20), "Mumbai": ("Maharashtra", 0.15),
    "Delhi": ("Delhi", 0.14), "Hyderabad": ("Telangana", 0.11),
    "Chennai": ("Tamil Nadu", 0.09), "Pune": ("Maharashtra", 0.08),
    "Kolkata": ("West Bengal", 0.07), "Ahmedabad": ("Gujarat", 0.05),
    "Jaipur": ("Rajasthan", 0.04), "Hubballi": ("Karnataka", 0.04),
    "Mysuru": ("Karnataka", 0.03),
}
FIRST = ["Aarav", "Vivaan", "Aditya", "Arjun", "Sai", "Rohan", "Karthik", "Pavan", "Rahul", "Manoj",
         "Ananya", "Diya", "Priya", "Sneha", "Kavya", "Meera", "Isha", "Divya", "Pooja", "Nisha"]
LAST = ["Sharma", "Patil", "Reddy", "Nair", "Gowda", "Kulkarni", "Iyer", "Singh", "Rao", "Shetty",
        "Joshi", "Desai", "Mehta", "Das", "Naik", "Hegde", "Kumar", "Verma", "Pillai", "Bhat"]

N_CUST = 6500
city_names = list(CITIES)
city_w = np.array([CITIES[c][1] for c in city_names]); city_w /= city_w.sum()
cust_city = rng.choice(city_names, N_CUST, p=city_w)
signup = START - pd.Timedelta(days=200) + pd.to_timedelta(rng.integers(0, 200 + 700, N_CUST), unit="D")
customers = pd.DataFrame({
    "customer_id": [f"C{i:04d}" for i in range(1, N_CUST + 1)],
    "customer_name": [f"{rng.choice(FIRST)} {rng.choice(LAST)}" for _ in range(N_CUST)],
    "city": cust_city,
    "state": [CITIES[c][0] for c in cust_city],
    "signup_date": signup.strftime("%Y-%m-%d"),
})
customers["email"] = (customers["customer_name"].str.lower().str.replace(" ", ".", regex=False)
                      + customers["customer_id"].str[1:] + "@example.com")

# ----------------------------------------------------------------- products
CATALOG = {  # category: (price_low, price_high, cost_ratio_low, cost_ratio_high, popularity)
    "Electronics":     (1500, 28000, 0.78, 0.88, 0.17),
    "Fashion":         (400, 4000,   0.45, 0.60, 0.28),
    "Home & Kitchen":  (300, 8000,   0.55, 0.70, 0.18),
    "Beauty":          (150, 2500,   0.35, 0.50, 0.14),
    "Books":           (120, 900,    0.55, 0.68, 0.08),
    "Sports":          (500, 9000,   0.55, 0.72, 0.12),
}
NAMES = {
    "Electronics": ["Wireless Earbuds", "Smart Watch", "Bluetooth Speaker", "Power Bank", "Tablet",
                    "Gaming Mouse", "Laptop Stand", "Webcam", "LED Monitor", "Smartphone"],
    "Fashion": ["Cotton T-Shirt", "Denim Jeans", "Running Shoes", "Kurta Set", "Hoodie",
                "Handbag", "Sunglasses", "Formal Shirt", "Sneakers", "Jacket"],
    "Home & Kitchen": ["Air Fryer", "Mixer Grinder", "Non-stick Cookware", "Bedsheet Set", "Water Bottle",
                       "Vacuum Cleaner", "Dinner Set", "Storage Box", "Table Lamp", "Induction Cooktop"],
    "Beauty": ["Face Wash", "Moisturiser", "Sunscreen", "Hair Serum", "Perfume",
               "Lipstick", "Shampoo", "Face Mask", "Beard Trimmer", "Body Lotion"],
    "Books": ["Python Basics", "Data Structures Guide", "Aptitude Practice Book", "Business Classics", "Fiction Bestseller",
              "SQL Handbook", "Self-Help Journal", "History of India", "Interview Prep Guide", "Kids Story Set"],
    "Sports": ["Yoga Mat", "Cricket Bat", "Football", "Dumbbell Set", "Badminton Racket",
               "Skipping Rope", "Gym Bag", "Cycling Helmet", "Resistance Bands", "Protein Shaker"],
}
rows = []
pid = 1
for cat, (plo, phi, clo, chi, _) in CATALOG.items():
    prices = np.sort(np.exp(rng.uniform(np.log(plo), np.log(phi), 10)).round(-1))
    for name, price in zip(NAMES[cat], prices):
        price = max(float(price), 99.0)
        cost = round(price * rng.uniform(clo, chi), 2)
        rows.append((f"P{pid:03d}", name, cat, price, cost))
        pid += 1
products = pd.DataFrame(rows, columns=["product_id", "product_name", "category", "unit_price", "unit_cost"])

# ------------------------------------------------------------------- orders
# Month weights: festive season (Oct-Nov) and year-end are strongest, Jan-Feb weakest.
MONTH_W = {1: .80, 2: .78, 3: .90, 4: .92, 5: .95, 6: .90, 7: .95, 8: 1.00, 9: 1.05, 10: 1.55, 11: 1.45, 12: 1.20}
days = pd.date_range(START, END, freq="D")
growth = np.linspace(1.0, 1.45, len(days))  # business grows ~45% over two years
dow_w = np.array([0.95, 0.90, 0.92, 0.95, 1.05, 1.20, 1.15])  # weekends a bit busier
day_w = np.array([MONTH_W[d.month] * growth[i] * dow_w[d.dayofweek] for i, d in enumerate(days)])
day_w /= day_w.sum()

N_ORD = 9500
order_dates = rng.choice(days, N_ORD, p=day_w)
order_dates = pd.to_datetime(np.sort(order_dates))

# customers differ in how often they buy (a few buy a lot - realistic "heavy tail")
cust_activity = rng.gamma(shape=0.35, scale=1.0, size=N_CUST) + 0.02
signup_ts = pd.to_datetime(customers["signup_date"]).values
cust_ids = customers["customer_id"].values
order_cust = []
for d in order_dates.values:
    eligible = signup_ts <= d
    w = cust_activity * eligible
    order_cust.append(cust_ids[rng.choice(N_CUST, p=w / w.sum())])

PAY = ["UPI", "Credit Card", "Debit Card", "Cash on Delivery", "Net Banking"]
PAY_W = [0.45, 0.20, 0.15, 0.15, 0.05]
status = rng.choice(["Delivered", "Returned", "Cancelled"], N_ORD, p=[0.89, 0.06, 0.05])

orders = pd.DataFrame({
    "order_id": [f"O{i:05d}" for i in range(1, N_ORD + 1)],
    "customer_id": order_cust,
    "order_date": order_dates.strftime("%Y-%m-%d"),
    "payment_method": rng.choice(PAY, N_ORD, p=PAY_W),
    "order_status": status,
})

# ------------------------------------------------------------- order items
pop = np.array([CATALOG[c][4] for c in products["category"]])
pop = pop / pop.sum()
items = []
item_id = 1
for oid, odate in zip(orders["order_id"], order_dates):
    n_lines = rng.choice([1, 2, 3, 4], p=[0.55, 0.28, 0.13, 0.04])
    chosen = rng.choice(len(products), n_lines, replace=False, p=pop)
    festive = odate.month in (10, 11)
    for idx in chosen:
        p = products.iloc[idx]
        # bigger discounts during the festive season
        disc = int(rng.choice([0, 5, 10, 15, 20], p=[.15, .20, .25, .25, .15] if festive else [.45, .25, .18, .09, .03]))
        # higher discount -> customers buy slightly more units of the same item
        p2, p3 = 0.12 + disc * 0.008, 0.03 + disc * 0.004
        qty = int(rng.choice([1, 2, 3], p=[1 - p2 - p3, p2, p3]))
        items.append((f"I{item_id:06d}", oid, p["product_id"], qty, p["unit_price"], disc))
        item_id += 1
order_items = pd.DataFrame(items, columns=["order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_pct"])

# shipping fee depends on basket value: free above Rs 999
basket = (order_items.assign(v=order_items.quantity * order_items.unit_price * (1 - order_items.discount_pct / 100))
          .groupby("order_id")["v"].sum())
orders["shipping_fee"] = orders["order_id"].map(lambda o: 0 if basket[o] >= 999 else 49)

# ----------------------------------------------- make the RAW data messy
messy_orders = orders.copy()
messy_customers = customers.copy()
messy_items = order_items.copy()

# 1) missing payment method (2%)
messy_orders.loc[rng.choice(N_ORD, int(N_ORD * .02), replace=False), "payment_method"] = np.nan
# 2) some dates written as DD-MM-YYYY (1%)
idx = rng.choice(N_ORD, int(N_ORD * .01), replace=False)
messy_orders.loc[idx, "order_date"] = pd.to_datetime(messy_orders.loc[idx, "order_date"]).dt.strftime("%d-%m-%Y")
# 3) duplicated order rows (1%)
messy_orders = pd.concat([messy_orders, messy_orders.sample(int(N_ORD * .01), random_state=1)], ignore_index=True)
# 4) inconsistent city text: lowercase, extra spaces, old names
c_idx = rng.choice(N_CUST, int(N_CUST * .12), replace=False)
messy_customers.loc[c_idx, "city"] = messy_customers.loc[c_idx, "city"].map(
    lambda s: rng.choice([s.upper(), s.lower(), f"  {s} ", "Bangalore" if s == "Bengaluru" else s]))
# 5) missing emails (3%) and duplicated customers (1%)
messy_customers.loc[rng.choice(N_CUST, int(N_CUST * .03), replace=False), "email"] = np.nan
messy_customers = pd.concat([messy_customers, messy_customers.sample(int(N_CUST * .01), random_state=2)], ignore_index=True)
# 6) invalid quantities (zero or negative) - about 0.3% of lines
bad = rng.choice(len(messy_items), int(len(messy_items) * .003), replace=False)
messy_items.loc[bad, "quantity"] = rng.choice([0, -1], len(bad))

messy_customers.to_csv(RAW / "customers.csv", index=False)
products.to_csv(RAW / "products.csv", index=False)
messy_orders.to_csv(RAW / "orders.csv", index=False)
messy_items.to_csv(RAW / "order_items.csv", index=False)

print("Raw data written to", RAW)
print(f"  customers : {len(messy_customers):>6}")
print(f"  products  : {len(products):>6}")
print(f"  orders    : {len(messy_orders):>6}")
print(f"  order_items: {len(messy_items):>5}")
