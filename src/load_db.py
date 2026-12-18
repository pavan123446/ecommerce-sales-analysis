"""
Step 3 - Load the clean data into a SQL database.

Creates   : data/ecommerce.db   (SQLite file - no server needed)
Uses      : sql/schema.sql      (tables, keys, indexes and the sales_fact view)

The same schema.sql also runs on MySQL 8 (see docs/HOW_IT_WORKS.md).
"""
from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "ecommerce.db"
PROCESSED = ROOT / "data" / "processed"

if DB.exists():
    DB.unlink()  # always rebuild from scratch so results are repeatable

conn = sqlite3.connect(DB)
conn.execute("PRAGMA foreign_keys = ON")           # make SQLite enforce foreign keys
conn.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))

# load parents first, then children (foreign keys need the parent rows to exist)
for table in ["customers", "products", "orders", "order_items"]:
    df = pd.read_csv(PROCESSED / f"{table}.csv")
    df.to_sql(table, conn, if_exists="append", index=False)
    print(f"loaded {len(df):>6} rows into {table}")

conn.commit()
bad = conn.execute("PRAGMA foreign_key_check").fetchall()
print("foreign key problems:", len(bad))
rows = conn.execute("SELECT COUNT(*) FROM sales_fact").fetchone()[0]
print("rows in sales_fact view (delivered items):", rows)
conn.close()
print("Database ready:", DB.relative_to(ROOT))
