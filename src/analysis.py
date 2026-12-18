"""
Step 4 - Analysis, charts and reports.

Reads   : data/ecommerce.db  and  sql/analysis_queries.sql
Writes  : outputs/tables/*.csv            (result of every SQL query)
          outputs/charts/*.png            (9 charts)
          outputs/sales_analysis_summary.xlsx
          outputs/insights.md             (findings written from the real numbers)
          powerbi/*.csv                   (files to import into Power BI)

How the work is split:
    SQL     -> KPIs, trends, rankings, shares (sql/analysis_queries.sql)
    Pandas  -> things that are easier in Python: customer segmentation,
               cohort retention, weekday pattern
    Matplotlib / openpyxl -> charts and the Excel report
"""
from pathlib import Path
import re
import sqlite3

import matplotlib
matplotlib.use("Agg")                      # draw to files, no window needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "ecommerce.db"
CHARTS, TABLES, PBI = ROOT / "outputs" / "charts", ROOT / "outputs" / "tables", ROOT / "powerbi"
for p in (CHARTS, TABLES, PBI):
    p.mkdir(parents=True, exist_ok=True)

NAVY, TEAL, ORANGE, GREY = "#1F3A5F", "#2A9D8F", "#E76F51", "#8D99AE"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titleweight": "bold",
                     "axes.titlesize": 13, "figure.dpi": 110})


def inr(x):
    """Format a number the Indian way: Rs 1.2 Cr, Rs 4.5 L, Rs 12,345."""
    if abs(x) >= 1e7:
        return f"Rs {x / 1e7:.2f} Cr"
    if abs(x) >= 1e5:
        return f"Rs {x / 1e5:.1f} L"
    return f"Rs {x:,.0f}"


# ---------------------------------------------------------------- 1. SQL
conn = sqlite3.connect(DB)
sql_text = (ROOT / "sql" / "analysis_queries.sql").read_text(encoding="utf-8")
parts = re.split(r"^-- name:\s*(\w+)\s*$", sql_text, flags=re.M)
Q = {}
for name, body in zip(parts[1::2], parts[2::2]):
    Q[name] = pd.read_sql_query(body, conn)
    Q[name].to_csv(TABLES / f"{name}.csv", index=False)
print("SQL queries run:", ", ".join(Q))

kpi = Q["kpi_summary"].iloc[0]
monthly, yearly, cat = Q["monthly_revenue"], Q["yearly_revenue"], Q["category_performance"]
prod, city, pay, status = Q["top_products"], Q["city_performance"], Q["payment_methods"], Q["order_status"]
repeat, disc = Q["repeat_customers"], Q["discount_impact"]

# ------------------------------------------------- 2. Pandas: extra analysis
sales = pd.read_sql_query("SELECT * FROM sales_fact", conn, parse_dates=["order_date"])
all_orders = pd.read_sql_query(
    "SELECT o.*, c.city, c.state FROM orders o JOIN customers c ON c.customer_id = o.customer_id", conn)

# --- customer segmentation (RFM: Recency, Frequency, Monetary)
ref_date = sales["order_date"].max() + pd.Timedelta(days=1)       # "today" for the dataset
rfm = (sales.groupby("customer_id")
       .agg(last_order=("order_date", "max"), frequency=("order_id", "nunique"), monetary=("line_revenue", "sum"))
       .reset_index())
rfm["recency_days"] = (ref_date - rfm["last_order"]).dt.days


def segment(r):
    if r.frequency >= 3 and r.recency_days <= 90:
        return "Champions"
    if r.frequency >= 3:
        return "Loyal (quiet lately)"
    if r.frequency == 2 and r.recency_days <= 180:
        return "Potential loyalists"
    if r.frequency == 2:
        return "At risk"
    if r.recency_days <= 90:
        return "New customers"
    return "One-time (lapsed)"


rfm["segment"] = rfm.apply(segment, axis=1)
rfm["monetary"] = rfm["monetary"].round(2)
seg = (rfm.groupby("segment")
       .agg(customers=("customer_id", "count"), revenue=("monetary", "sum"), avg_orders=("frequency", "mean"))
       .reset_index())
seg["customer_share_pct"] = (100 * seg["customers"] / seg["customers"].sum()).round(1)
seg["revenue_share_pct"] = (100 * seg["revenue"] / seg["revenue"].sum()).round(1)
seg["revenue"], seg["avg_orders"] = seg["revenue"].round(2), seg["avg_orders"].round(2)
seg_order = ["Champions", "Loyal (quiet lately)", "Potential loyalists", "At risk", "New customers", "One-time (lapsed)"]
seg["segment"] = pd.Categorical(seg["segment"], seg_order, ordered=True)
seg = seg.sort_values("segment").reset_index(drop=True)
seg["segment"] = seg["segment"].astype(str)
seg.to_csv(TABLES / "customer_segments.csv", index=False)

# --- cohort retention: of customers who first bought in month X, how many bought again k months later?
sales["month"] = sales["order_date"].dt.to_period("M")
first = sales.groupby("customer_id")["month"].min().rename("cohort")
coh = sales.merge(first, on="customer_id")
coh["age"] = (coh["month"] - coh["cohort"]).apply(lambda d: d.n)
counts = coh.groupby(["cohort", "age"])["customer_id"].nunique().unstack(fill_value=0)
retention = counts.div(counts[0], axis=0) * 100
last_month = sales["month"].max()
MAX_AGE = 6
keep = [c for c in retention.index if (last_month - c).n >= MAX_AGE]     # only cohorts we can follow 6 months
retention = retention.loc[keep, list(range(MAX_AGE + 1))]
retention.round(1).to_csv(TABLES / "cohort_retention.csv")

# --- weekday pattern
days_in_period = pd.Series(pd.date_range(sales["order_date"].min(), sales["order_date"].max()))
wk_orders = sales.drop_duplicates("order_id").groupby(sales["order_date"].dt.dayofweek)["order_id"].count()
wk_days = days_in_period.dt.dayofweek.value_counts()
weekday = (wk_orders / wk_days).reindex(range(7)).rename("avg_orders_per_day").reset_index()
weekday["weekday"] = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
weekday["avg_orders_per_day"] = weekday["avg_orders_per_day"].round(1)
weekday[["weekday", "avg_orders_per_day"]].to_csv(TABLES / "weekday_pattern.csv", index=False)

# ------------------------------------------------------------- 3. Charts
def save(fig, name):
    fig.tight_layout()
    fig.savefig(CHARTS / name, bbox_inches="tight")
    plt.close(fig)


# 3.1 monthly revenue trend
fig, ax = plt.subplots(figsize=(11, 4.8))
x = np.arange(len(monthly))
ax.plot(x, monthly["revenue"] / 1e5, color=NAVY, marker="o", lw=2)
for i, m in enumerate(monthly["order_month"]):
    if m[5:] in ("10", "11"):
        ax.axvspan(i - .5, i + .5, color=ORANGE, alpha=.15)
peak = monthly["revenue"].idxmax()
ax.annotate(f"Peak: {monthly.loc[peak, 'order_month']}\n{inr(monthly.loc[peak, 'revenue'])}",
            (peak, monthly.loc[peak, "revenue"] / 1e5), xytext=(-70, -5), textcoords="offset points",
            arrowprops=dict(arrowstyle="->", color=GREY), fontsize=9)
ax.set_xticks(x[::2]); ax.set_xticklabels(monthly["order_month"][::2], rotation=45, ha="right")
ax.set_ylabel("Net revenue (Rs lakh)")
ax.set_title("Monthly net revenue (orange = Oct-Nov festive season)")
ax.grid(axis="y", alpha=.3)
save(fig, "01_monthly_revenue_trend.png")

# 3.2 category revenue + margin
fig, ax = plt.subplots(figsize=(9, 4.6))
c = cat.sort_values("revenue")
bars = ax.barh(c["category"], c["revenue"] / 1e5, color=TEAL)
for b, (_, r) in zip(bars, c.iterrows()):
    ax.text(b.get_width() + .5, b.get_y() + b.get_height() / 2,
            f"{inr(r.revenue)}  |  margin {r.margin_pct}%", va="center", fontsize=9)
ax.set_xlim(0, c["revenue"].max() / 1e5 * 1.45)
ax.set_xlabel("Net revenue (Rs lakh)")
ax.set_title("Revenue and profit margin by category")
save(fig, "02_category_revenue_margin.png")

# 3.3 top 10 products
fig, ax = plt.subplots(figsize=(9, 5))
p = prod.sort_values("revenue_rank", ascending=False)
ax.barh(p["product_name"], p["revenue"] / 1e5, color=NAVY)
ax.set_xlabel("Net revenue (Rs lakh)")
ax.set_title("Top 10 products by revenue")
save(fig, "03_top_products.png")

# 3.4 city revenue
fig, ax = plt.subplots(figsize=(9, 4.8))
cc = city.sort_values("revenue")
ax.barh(cc["city"], cc["revenue"] / 1e5, color=TEAL)
for i, v in enumerate(cc["revenue_share_pct"]):
    ax.text(cc["revenue"].iloc[i] / 1e5 + .3, i, f"{v}%", va="center", fontsize=9)
ax.set_xlabel("Net revenue (Rs lakh)")
ax.set_title("Revenue by city (label = share of total)")
save(fig, "04_city_revenue.png")

# 3.5 payment methods
fig, ax = plt.subplots(figsize=(8, 4.4))
ax.bar(pay["payment_method"], pay["share_pct"], color=[NAVY, TEAL, ORANGE, GREY, "#BCB8B1", "#CCCCCC"][:len(pay)])
for i, v in enumerate(pay["share_pct"]):
    ax.text(i, v + .5, f"{v}%", ha="center", fontsize=9)
ax.set_ylabel("Share of orders (%)")
ax.set_title("Payment methods")
plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
save(fig, "05_payment_methods.png")

# 3.6 customer segments
fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
s = seg.iloc[::-1]
axes[0].barh(s["segment"], s["customer_share_pct"], color=GREY)
axes[0].set_title("Share of customers (%)")
axes[1].barh(s["segment"], s["revenue_share_pct"], color=TEAL)
axes[1].set_title("Share of revenue (%)")
for ax_, col in zip(axes, ["customer_share_pct", "revenue_share_pct"]):
    for i, v in enumerate(s[col]):
        ax_.text(v + .5, i, f"{v}%", va="center", fontsize=9)
    ax_.set_xlim(0, max(s[col]) * 1.2)
fig.suptitle("Customer segments (RFM based)", fontweight="bold")
save(fig, "06_customer_segments.png")

# 3.7 discount impact
fig, ax1 = plt.subplots(figsize=(8.5, 4.6))
ax1.bar(disc["discount_pct"].astype(str) + "%", disc["avg_quantity_per_line"], color=TEAL, alpha=.85)
ax1.set_ylabel("Average quantity per order line")
ax1.set_xlabel("Discount given")
ax2 = ax1.twinx()
ax2.plot(disc["discount_pct"].astype(str) + "%", disc["margin_pct"], color=ORANGE, marker="o", lw=2)
ax2.set_ylabel("Profit margin (%)", color=ORANGE)
ax2.spines["right"].set_visible(True)
ax1.set_title("Discount vs quantity sold and margin")
save(fig, "07_discount_impact.png")

# 3.8 cohort retention heatmap
fig, ax = plt.subplots(figsize=(8.5, 6.2))
vmax = np.nanmax(retention.values[:, 1:])      # scale colours on months +1..+6 (month +0 is always 100%)
im = ax.imshow(retention.values, cmap="YlGnBu", aspect="auto", vmin=0, vmax=vmax)
ax.set_xticks(range(MAX_AGE + 1)); ax.set_xticklabels([f"+{k}" for k in range(MAX_AGE + 1)])
ax.set_yticks(range(len(retention))); ax.set_yticklabels([str(i) for i in retention.index], fontsize=8)
for i in range(retention.shape[0]):
    for j in range(retention.shape[1]):
        v = retention.values[i, j]
        ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7,
                color="white" if (j == 0 or v > vmax * .7) else "black")
ax.set_xlabel("Months after first purchase")
ax.set_ylabel("First-purchase month (cohort)")
ax.set_title("Cohort retention: % of cohort buying again (number in each cell)")
fig.colorbar(im, ax=ax, label="% of cohort")
save(fig, "08_cohort_retention.png")

# 3.9 weekday pattern
fig, ax = plt.subplots(figsize=(8, 4.2))
ax.bar(weekday["weekday"], weekday["avg_orders_per_day"],
       color=[TEAL] * 4 + [NAVY] + [ORANGE] * 2)
for i, v in enumerate(weekday["avg_orders_per_day"]):
    ax.text(i, v + .1, f"{v}", ha="center", fontsize=9)
ax.set_ylabel("Average delivered orders per day")
ax.set_title("Orders by day of week")
save(fig, "09_weekday_pattern.png")
print("charts saved:", len(list(CHARTS.glob('*.png'))))

# ------------------------------------------------------ 4. Excel summary
ORDER = [("KPIs", kpi.to_frame("value").reset_index().rename(columns={"index": "metric"})),
         ("Yearly", yearly), ("Monthly", monthly), ("Categories", cat), ("Top Products", prod),
         ("Cities", city), ("Payment Methods", pay), ("Order Status", status),
         ("Customer Segments", seg), ("Top Customers", Q["top_customers"]), ("Discounts", disc)]
MONEY = {"revenue", "profit", "net_revenue", "gross_profit", "avg_order_value", "total_spent", "value"}
xlsx_path = ROOT / "outputs" / "sales_analysis_summary.xlsx"
with pd.ExcelWriter(xlsx_path, engine="openpyxl") as xw:
    about = pd.DataFrame({"About this workbook": [
        "E-commerce Sales Analysis - summary tables",
        "Data: SAMPLE dataset generated by src/generate_data.py (not real company data).",
        "Revenue = delivered orders only; quantity x price x (1 - discount).",
        "Profit = revenue - quantity x product cost. Amounts in Indian rupees.",
        "Every table is the result of a query in sql/analysis_queries.sql or of src/analysis.py."]})
    about.to_excel(xw, sheet_name="About", index=False)
    for sheet, df in ORDER:
        df.to_excel(xw, sheet_name=sheet, index=False)
    for ws in xw.book.worksheets:
        for cell in ws[1]:
            cell.font = Font(name="Arial", bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F3A5F")
            cell.alignment = Alignment(horizontal="center")
        headers = [c.value for c in ws[1]]
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.font = Font(name="Arial", size=10)
                h = headers[cell.column - 1]
                if isinstance(cell.value, (int, float)) and ws.title not in ("About", "KPIs"):
                    if h in MONEY:
                        cell.number_format = "#,##0"
                    elif isinstance(cell.value, float):
                        cell.number_format = "0.0"
        for i, h in enumerate(headers, 1):
            width = max(len(str(h)), *(len(str(c.value)) for c in ws[get_column_letter(i)][1:] if c.value is not None), 8)
            ws.column_dimensions[get_column_letter(i)].width = min(width + 3, 70)
        ws.freeze_panes = "A2"
print("Excel saved:", xlsx_path.relative_to(ROOT))

# ---------------------------------------------------- 5. Power BI files
sales.drop(columns=["month"]).to_csv(PBI / "sales_fact.csv", index=False)
all_orders.to_csv(PBI / "orders_all_statuses.csv", index=False)
rfm.drop(columns=["last_order"]).to_csv(PBI / "customer_segments.csv", index=False)
cal = pd.DataFrame({"date": pd.date_range("2024-01-01", "2025-12-31")})
cal["year"], cal["month_number"] = cal["date"].dt.year, cal["date"].dt.month
cal["month_name"], cal["year_month"] = cal["date"].dt.strftime("%b"), cal["date"].dt.strftime("%Y-%m")
cal["weekday"] = cal["date"].dt.strftime("%a")
cal["is_festive_season"] = cal["month_number"].isin([10, 11]).astype(int)
cal.to_csv(PBI / "dim_date.csv", index=False)

# --------------------------------------------------------- 6. Insights
def pick(df, key, val):
    return df[df[key] == val].iloc[0]

rev24, rev25 = yearly.set_index("order_year").loc["2024", "revenue"], yearly.set_index("order_year").loc["2025", "revenue"]
yoy = 100 * (rev25 - rev24) / rev24
festive_share = 100 * monthly[monthly["order_month"].str[5:].isin(["10", "11"])]["revenue"].sum() / monthly["revenue"].sum()
top_cat, low_margin = cat.iloc[0], cat.sort_values("margin_pct").iloc[0]
high_margin = cat.sort_values("margin_pct", ascending=False).iloc[0]
top3_city = city.head(3)
rep, one = pick(repeat, "customer_type", "Repeat buyer"), pick(repeat, "customer_type", "One-time buyer")
rep_cust_share = 100 * rep["customers"] / repeat["customers"].sum()
returned, cancelled = pick(status, "order_status", "Returned"), pick(status, "order_status", "Cancelled")
top_pay = pay.iloc[0]
d0, d20 = disc[disc["discount_pct"] == 0].iloc[0], disc[disc["discount_pct"] == 20].iloc[0]
champs = pick(seg, "segment", "Champions")
at_risk = pick(seg, "segment", "At risk")
lapsed = pick(seg, "segment", "One-time (lapsed)")
best_day = weekday.loc[weekday["avg_orders_per_day"].idxmax()]
ret_m1 = retention[1].mean()

md = f"""# Key Findings

> Based on the **sample dataset** in this repository (2024-2025, {int(kpi.total_orders):,} delivered orders).
> The numbers show how the analysis works; they are not from a real company.

## Headline numbers
| Metric | Value |
|---|---|
| Net revenue (delivered orders) | {inr(kpi.net_revenue)} |
| Gross profit | {inr(kpi.gross_profit)} ({kpi.profit_margin_pct}% margin) |
| Delivered orders | {int(kpi.total_orders):,} |
| Active customers | {int(kpi.active_customers):,} |
| Average order value | {inr(kpi.avg_order_value)} |
| Revenue growth 2025 vs 2024 | {yoy:+.1f}% |

## What the data shows
1. **Revenue grew {yoy:.0f}% year over year** ({inr(rev24)} in 2024 to {inr(rev25)} in 2025).
2. **The festive season drives the business.** October and November are 2 of 24 months but bring **{festive_share:.1f}%** of all revenue. The peak month is **{monthly.loc[peak, 'order_month']}** ({inr(monthly.loc[peak, 'revenue'])}).
3. **{top_cat['category']} is the biggest category** with {top_cat['revenue_share_pct']}% of revenue (margin {top_cat['margin_pct']}%). **{high_margin['category']}** has the best margin ({high_margin['margin_pct']}%) and **{low_margin['category']}** the lowest ({low_margin['margin_pct']}%), so revenue rank and profit rank are not the same.
4. **Three cities ({', '.join(top3_city['city'])}) bring {top3_city['revenue_share_pct'].sum():.1f}% of revenue.**
5. **Repeat buyers are {rep_cust_share:.1f}% of customers but {rep['revenue_share_pct']}% of revenue.** Only about {ret_m1:.0f}% of a monthly cohort buys again in the very next month.
6. **Customer segments:** {int(champs['customers'])} Champions ({champs['revenue_share_pct']}% of revenue) versus {int(lapsed['customers'])} one-time lapsed customers ({lapsed['customer_share_pct']}% of customers); {int(at_risk['customers'])} customers with 2 orders are now at risk.
7. **Orders lost:** {returned['share_pct']}% of orders are returned and {cancelled['share_pct']}% cancelled, so about {returned['share_pct'] + cancelled['share_pct']:.1f}% of orders never become revenue.
8. **{top_pay['payment_method']} is the most used payment method** ({top_pay['share_pct']}% of orders).
9. **Discounts:** lines with 20% discount sell {d20['avg_quantity_per_line']} units on average versus {d0['avg_quantity_per_line']} with no discount, while margin falls from {d0['margin_pct']}% to {d20['margin_pct']}%.
10. **{best_day['weekday']} is the busiest day** ({best_day['avg_orders_per_day']} delivered orders per day on average).

## Recommendations (what a business could do with these findings)
- Plan stock, delivery staff and ad budget around the Oct-Nov peak.
- Protect margin in {top_cat['category']}: it is the largest category, so small discount changes there matter most.
- Run a win-back offer for the {int(at_risk['customers'])} "At risk" customers and a second-purchase offer for new customers, because repeat buyers are far more valuable.
- Look into the reasons behind returns and cancellations; reducing them directly raises revenue.
- Test smaller discounts: check whether the extra units at high discounts really pay for the lost margin.

## Limits of this analysis
- The data is synthetic, so real-world conclusions cannot be drawn from it.
- Revenue counts delivered orders only; shipping fees are not included in revenue.
- Product cost is one fixed value per product (no supplier price changes).
"""
(ROOT / "outputs" / "insights.md").write_text(md, encoding="utf-8")
print("insights saved: outputs/insights.md")
conn.close()
