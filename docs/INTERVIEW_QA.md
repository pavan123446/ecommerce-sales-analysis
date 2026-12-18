# Interview questions about this project (with answers)

Use these as a guide. Put the answers in your own words, and **run the project yourself and open every file once** before the interview so that you can explain it without reading.

## Be honest about the data

**Q: Where did your data come from?**
It is a sample dataset I generated with Python (`generate_data.py`) using a fixed random seed, because real company sales data is private. I built in realistic patterns such as festive-season peaks and growth, and I added deliberate mistakes like duplicates, mixed date formats and inconsistent city names so the cleaning step was real work. The findings therefore show my method, not real business results.

**Q: Why not use a public dataset such as Kaggle?**
A public dataset would also work, and the pipeline accepts any data with the same columns. I generated my own data because it let me control the structure (four related tables) and include the exact data-quality problems I wanted to practise cleaning.

## Project overview

**Q: Explain your project in one minute.**
It is an end-to-end sales analysis. I start with raw order data that has quality problems, clean it with Pandas, load it into a SQL database with proper keys and a reporting view, and answer business questions with SQL queries. Then I use Pandas for customer segmentation and cohort retention, create charts and an Excel report, and prepare files for a Power BI dashboard. The main findings are that the festive season drives about a quarter of revenue, Electronics is the biggest category but has the lowest margin, and repeat customers bring most of the revenue.

**Q: What was your role / what did you do?**
Say exactly what is true for you: for example, "I built the pipeline, wrote and tested the SQL and the analysis, and I understand every step." If you used AI tools or tutorials to help build it, say so; interviewers respect honesty and will ask you to explain the code anyway.

**Q: What tools did you use and why?**
Python and Pandas for cleaning and analysis because they handle tabular data well. SQL for the database and the main business queries because that is how analysts query company data. Matplotlib for charts, openpyxl for the Excel report, and Power BI for a dashboard that non-technical users can click through.

## Data cleaning

**Q: What data problems did you find and how did you fix them?**
Duplicate orders and customers (removed by ID), city names written in many ways (standardised, 45 spellings became 11 cities), dates in two formats (parsed with both formats), missing payment methods (labelled Unknown), invalid quantities of 0 or -1 (removed), and orders left with no valid items (removed). Every step is logged in `cleaning_report.txt`.

**Q: Why did you label missing payment methods "Unknown" instead of filling with the most common value?**
Filling with UPI would invent data and make UPI look bigger. Labelling it Unknown keeps the order for revenue analysis and is honest about the gap.

**Q: How do you handle missing values in general?**
It depends on the column and the amount. I delete rows only when the value is essential and cannot be recovered (such as an impossible quantity). I flag or label the missing value when the column is not essential (email). I fill with mean or median only for numeric columns where it will not distort the analysis, and I always report how many values were changed.

## SQL

**Q: What is the `sales_fact` view and why did you create it?**
It is a saved query with one row per sold item for delivered orders, with revenue, cost and profit already calculated. All my analysis queries use it, so the revenue rule exists in one place. If the rule changes, I update one view instead of eleven queries.

**Q: Why is revenue only for delivered orders?**
Returned and cancelled orders do not give the business money. Including them would overstate revenue. I still analyse them separately (`order_status` query) because the rate of lost orders is itself an important finding.

**Q: Explain the month-over-month growth query.**
First a CTE (`WITH monthly AS ...`) calculates revenue per month. Then `LAG(revenue) OVER (ORDER BY order_month)` gives the previous month's revenue on the same row, and growth is (this month - last month) / last month x 100.

**Q: How did you calculate the share of total revenue per category?**
`100.0 * SUM(line_revenue) / SUM(SUM(line_revenue)) OVER ()`. The inner `SUM` is the category total (because of `GROUP BY`), and the window `SUM(...) OVER ()` adds those totals across all categories to get the grand total.

**Q: How did you find the top 10 products?**
I calculated revenue per product in a CTE, ranked them with `RANK() OVER (ORDER BY revenue DESC)` in a second CTE, and kept rank 10 or less. RANK gives equal products the same rank.

**Q: What is the difference between WHERE and HAVING? Did you use them?**
WHERE filters rows before grouping, HAVING filters groups after aggregation. My view uses WHERE for the delivered filter. HAVING is useful for questions like "customers with more than 3 orders".

**Q: Why did you add indexes?**
On columns used often in joins and filters (`customer_id`, `order_id`, `product_id`, `order_date`). Indexes make those lookups faster, at the cost of a little extra storage and slower inserts.

**Q: What are the primary and foreign keys in your database?**
Primary keys: customer_id, product_id, order_id, order_item_id. Foreign keys: orders.customer_id to customers, order_items.order_id to orders, order_items.product_id to products. I checked them with `PRAGMA foreign_key_check`, which returned 0 problems.

**Q: Why do you have separate `orders` and `order_items` tables?**
An order can have several products. Keeping order-level details (date, payment, status) in `orders` and product lines in `order_items` avoids repeating the same order data on every line. This is normalisation.

**Q: Would your SQL work in MySQL?**
The schema and queries use standard SQL (CTEs, window functions, `SUBSTR`, `CASE`) that MySQL 8 supports. I ran the pipeline on SQLite; for MySQL I would run the schema, import the CSVs and run the same queries. I would test it before claiming it works, because small syntax differences can appear.

## Python and Pandas

**Q: Explain the RFM segmentation.**
RFM scores each customer by Recency (days since last order), Frequency (number of orders) and Monetary value (total spent). I used simple rules to make segments: for example Champions have 3 or more orders and bought within 90 days, "At risk" customers have 2 orders but nothing for over 180 days. The segments help decide who gets which marketing action.

**Q: What is cohort retention?**
Group customers by the month of their first purchase, then see what share of each group buys again in the following months. It shows loyalty over time. In my sample, only about 15% of a cohort buys again in the next month.

**Q: Which Pandas functions did you use most?**
`read_csv`, `drop_duplicates`, `str.strip` / `str.title`, `to_datetime`, `fillna`, `groupby` with `agg`, `merge`, `value_counts`, `unstack`, and `to_sql` / `read_sql_query` to move data between Pandas and the database.

**Q: How did you handle the two date formats?**
I tried `to_datetime` with `%Y-%m-%d` and `errors="coerce"`, so wrong-format values become empty, then filled those from a second try with `%d-%m-%Y`. I checked that 0 dates stayed unreadable.

## Findings and business thinking

**Q: What are your main findings?**
(1) Oct-Nov bring about 27% of revenue. (2) Electronics is the largest category (about 46% of revenue) with the lowest margin (about 10%), while Beauty has the highest margin. (3) Repeat buyers are a bit more than half of customers but bring about 87% of revenue. (4) Discounts of 20% raise units per line from about 1.2 to 1.5 but cut margin from about 30% to 12%. (5) About 11% of orders are returned or cancelled.

**Q: What would you recommend to the business?**
Prepare stock and marketing for Oct-Nov, protect margin in Electronics because it is the biggest category, run win-back offers for "At risk" customers, investigate returns and cancellations, and test smaller discounts.

**Q: Does a discount really help?**
In this data it sells more units per line, but margin falls sharply, so whether it pays off depends on whether the extra units compensate. I would test it with real data, for example by comparing profit per order at different discount levels.

**Q: What are the limitations?**
The data is synthetic; cost is one fixed value per product; shipping fees are excluded; segmentation thresholds are simple rules; there is no forecasting.

**Q: What would you improve next?**
A forecast of future revenue, return-reason analysis, automated tests for the cleaning rules, and a published Power BI dashboard.

## Power BI and Excel

**Q: How would you build the dashboard?**
Import the CSV files from the `powerbi` folder, create relationships (sales to date table and to customer segments), add DAX measures such as Net Revenue, Margin %, AOV and Revenue YoY, and build pages for overview, products and customers. Details are in `powerbi/POWERBI_GUIDE.md`.

**Q: What is the difference between a measure and a calculated column in Power BI?**
A calculated column is computed for every row and stored. A measure is calculated when the report runs, based on the current filters, so it changes when the user clicks a slicer.

**Q: Why export an Excel report as well?**
Many business users still work in Excel. The workbook gives them the summary tables with formatting, without needing Python.

## Quick-check questions (know these cold)

- Net revenue in the sample: about Rs 4.48 crore; margin about 25.5%.
- Number of tables: 4 (customers, products, orders, order_items). Number of SQL queries: 11. Number of charts: 9.
- Order of the pipeline: generate, clean, load, analyse.
- Revenue formula: quantity x price x (1 - discount).
- Segments: Champions, Loyal, Potential loyalists, At risk, New customers, One-time (lapsed).
