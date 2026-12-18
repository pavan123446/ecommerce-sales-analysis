# How the project works (step by step)

This document explains every part of the project in simple words: what the data looks like, what each step does, why it is done that way, and how to explain it.

## 1. The business problem

An online store wants to understand its sales. The owner asks:

1. Is the business growing? When do we sell the most?
2. Which categories, products and cities make the most revenue and profit?
3. Who are our best customers, and who is about to leave?
4. What do discounts do to sales and to profit?
5. How many orders are lost to returns and cancellations?

The project answers these with SQL, Python and Excel/Power BI.

## 2. The data (4 tables)

| Table | One row is... | Important columns |
|---|---|---|
| `customers` | one customer | customer_id, city, state, signup_date, email |
| `products` | one product | product_id, category, unit_price, unit_cost |
| `orders` | one order | order_id, customer_id, order_date, payment_method, order_status, shipping_fee |
| `order_items` | one product line inside an order | order_id, product_id, quantity, unit_price, discount_pct |

```
customers 1 --- * orders 1 --- * order_items * --- 1 products
```

One customer can place many orders, one order has one or more items, and each item is one product. This is why `orders` and `order_items` are separate tables: an order with 3 products has 1 row in `orders` and 3 rows in `order_items`.

**Where does the data come from?** From `src/generate_data.py`. Real sales data is private, so the script generates a sample dataset (6,500 customers, 60 products, about 9,500 orders, 2024-2025) using a fixed random seed (`SEED = 42`), so the result is the same on every computer. The generator builds in realistic patterns: festive-season peaks in Oct-Nov, yearly growth, busier weekends, bigger discounts in the festive season, and a small share of returns and cancellations. Then it adds deliberate mistakes (next section).

## 3. Step 1 - generate the raw data (`generate_data.py`)

The raw files contain the kind of problems real data has:

| Problem put in the raw data | Why it matters |
|---|---|
| About 1% duplicate orders and customers | Duplicates would double count revenue |
| City written as `BENGALURU`, `bengaluru`, `  Bengaluru `, `Bangalore` | The same city would appear as 4 different cities in a report |
| About 1% of dates written `DD-MM-YYYY` instead of `YYYY-MM-DD` | Dates would be read wrongly or fail |
| About 2% missing payment method | Gaps in payment analysis |
| About 3% missing customer emails | Missing values |
| Order lines with quantity 0 or -1 | Impossible values that break revenue |

## 4. Step 2 - clean the data (`clean_data.py`)

Each rule is a separate commented block, and the script prints and saves a report (`outputs/cleaning_report.txt`).

| Rule | Method | Result on this data |
|---|---|---|
| Remove duplicate customers | `drop_duplicates(subset="customer_id")` | 65 removed |
| Standardise city names | `str.strip().str.title()` and map Bangalore to Bengaluru | 45 spellings become 11 cities |
| Flag missing emails | new column `has_email` (kept, not deleted, because email is not needed for the analysis) | 195 flagged |
| Remove duplicate orders | `drop_duplicates(subset="order_id")` | 95 removed |
| Fix mixed date formats | try `YYYY-MM-DD`, then `DD-MM-YYYY` | 95 converted, 0 left unreadable |
| Missing payment method | fill with `Unknown` (do not guess) | 190 filled |
| Invalid quantity (below 1) | remove the row | 47 removed |
| Orphan rows | remove items whose order or product does not exist | 0 found |
| Orders with no valid items | remove | 7 removed |

**Design choices to explain:** missing payment methods are labelled `Unknown` instead of guessed, because guessing would invent data. Missing emails are only flagged, because deleting those customers would lose valid orders.

## 5. Step 3 - build the SQL database (`load_db.py` and `sql/schema.sql`)

- `schema.sql` creates the four tables with **primary keys**, **foreign keys** and **indexes** on the columns used for joins and date filters.
- `load_db.py` loads the clean CSVs in the right order (parents first: customers and products, then orders, then order_items) and then runs `PRAGMA foreign_key_check` to confirm that no row points to a missing parent (result: 0 problems).
- The database is a single SQLite file, so the project runs without installing a server. The schema uses plain SQL types and works on MySQL 8 as well.

### The `sales_fact` view (the most important design choice)

```sql
CREATE VIEW sales_fact AS
SELECT ... line_revenue, line_cost, line_profit ...
FROM order_items JOIN orders JOIN customers JOIN products
WHERE order_status = 'Delivered';
```

A **view** is a saved query that behaves like a table. `sales_fact` has **one row per sold item, for delivered orders only**, with revenue, cost and profit already calculated. Every analysis query reads from it, so the definition of revenue is written in **one place**. If the business rule changes (for example, include shipping fees), you change the view once and every report updates.

- `line_revenue = quantity x unit_price x (1 - discount_pct / 100)`
- `line_cost = quantity x product cost`
- `line_profit = line_revenue - line_cost`

Note that `unit_price` is stored on the order item (the price at the time of the order) so later price changes do not change history.

## 6. Step 4 - analysis (`analysis_queries.sql` and `analysis.py`)

### 6.1 SQL queries (11 named blocks)

`analysis.py` reads the SQL file, splits it by the `-- name:` tags and runs every query with `pd.read_sql_query`.

| Query | Question answered | SQL ideas used |
|---|---|---|
| `kpi_summary` | Headline numbers | `COUNT(DISTINCT)`, `SUM`, `ROUND` |
| `yearly_revenue` | Year over year | `GROUP BY` |
| `monthly_revenue` | Monthly trend and month-over-month growth | CTE (`WITH`), `LAG()` window function |
| `category_performance` | Revenue, profit, margin, share per category | `SUM(SUM(x)) OVER ()` for share of total |
| `top_products` | Top 10 products | CTE, `RANK() OVER` |
| `city_performance` | Revenue by city | `GROUP BY`, share of total |
| `payment_methods` | Payment mix | `COUNT(*)`, window total |
| `order_status` | Delivered / returned / cancelled | Uses all orders, not just delivered |
| `top_customers` | 10 best customers | `JOIN`, `ORDER BY`, `LIMIT` |
| `repeat_customers` | One-time vs repeat buyers | CTE, `CASE WHEN` |
| `discount_impact` | Discount vs quantity and margin | `GROUP BY discount_pct` |

### 6.2 Pandas analysis (things that are easier in Python)

**Customer segmentation (RFM).** For every customer: **R**ecency (days since last order), **F**requency (number of orders), **M**onetary (total spent). Rules:

| Segment | Rule |
|---|---|
| Champions | 3 or more orders and last order within 90 days |
| Loyal (quiet lately) | 3 or more orders, last order older than 90 days |
| Potential loyalists | 2 orders, last order within 180 days |
| At risk | 2 orders, last order older than 180 days |
| New customers | 1 order within 90 days |
| One-time (lapsed) | 1 order, older than 90 days |

"Today" for the dataset is the day after the last order date (`ref_date`).

**Cohort retention.** Customers are grouped by the month of their first purchase (their cohort). The heatmap shows what % of each cohort bought again 1, 2, ... 6 months later. Only cohorts that can be followed for 6 full months are shown.

**Weekday pattern.** Average delivered orders per day for each weekday (total orders divided by the number of such weekdays in the period, so the comparison is fair).

### 6.3 Outputs

| Output | Where |
|---|---|
| Result of every SQL query as CSV | `outputs/tables/` |
| 9 charts (PNG) | `outputs/charts/` |
| Excel report (11 formatted table sheets plus an About sheet) | `outputs/sales_analysis_summary.xlsx` |
| Written findings, calculated from the real numbers | `outputs/insights.md` |
| Files for a Power BI dashboard | `powerbi/` |

`insights.md` is **generated by code from the results**, so the text always matches the data after any change.

## 7. Business rules and definitions

| Term | Definition |
|---|---|
| Net revenue | Sum of `line_revenue` for Delivered orders |
| Gross profit | Net revenue minus product cost |
| Profit margin | Gross profit divided by net revenue |
| Average order value (AOV) | Net revenue divided by number of delivered orders |
| Returned / cancelled | Order status; these orders are excluded from revenue |
| Repeat buyer | Customer with 2 or more delivered orders |
| Festive season | October and November |

## 8. Power BI

The `powerbi/` folder has the files to import (`sales_fact.csv`, `dim_date.csv`, `customer_segments.csv`, `orders_all_statuses.csv`), the table relationships, ready-to-paste DAX measures and a page-by-page dashboard layout. See `powerbi/POWERBI_GUIDE.md`.

## 9. Using MySQL instead of SQLite

1. In MySQL Workbench create a database: `CREATE DATABASE ecommerce; USE ecommerce;`
2. Run `sql/schema.sql` (it works on MySQL 8).
3. Import the four files from `data/processed/` in this order: `customers.csv`, `products.csv`, `orders.csv`, `order_items.csv` (Workbench: right-click the table, **Table Data Import Wizard**).
4. Run the queries from `sql/analysis_queries.sql` (without the `-- name:` lines they are normal SQL).

The queries use only standard SQL features that exist in both databases (CTEs, window functions, `SUBSTR`, `CASE`). MySQL 8 or newer is needed for the window functions. The Python pipeline itself was run on SQLite; the MySQL steps above are the way to repeat it on MySQL.

## 10. Limitations (be honest about these)

- The data is **synthetic**, so the findings demonstrate the method and cannot be used to make real business decisions.
- Product cost is one fixed number per product.
- Shipping fees are not included in revenue.
- The segmentation thresholds (90 and 180 days) are simple rules chosen for clarity, not tuned values.
- There is no forecasting yet.
