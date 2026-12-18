# Power BI dashboard guide

The `.pbix` file is not included because Power BI Desktop is a Windows application. This guide gives you everything needed to build the dashboard in about 45 minutes, and you can then save it as `powerbi/Ecommerce_Sales_Dashboard.pbix` and add a screenshot to the README.

## 1. Files to import

Run `python src/run_all.py` first, then in Power BI Desktop: **Home > Get data > Text/CSV** and load:

| File | Content |
|---|---|
| `sales_fact.csv` | One row per sold item (delivered orders) with revenue, cost, profit, city, category |
| `orders_all_statuses.csv` | Every order with status (delivered, returned, cancelled) |
| `customer_segments.csv` | Recency, frequency, monetary value and segment per customer |
| `dim_date.csv` | Calendar table (date, year, month, weekday, festive-season flag) |

In Power Query check the data types: dates as **Date**, `line_revenue`, `line_cost`, `line_profit` as **Fixed decimal number**, quantity as **Whole number**.

## 2. Relationships (Model view)

| From (many) | To (one) | Column |
|---|---|---|
| `sales_fact` | `dim_date` | `order_date` -> `date` |
| `orders_all_statuses` | `dim_date` | `order_date` -> `date` |
| `sales_fact` | `customer_segments` | `customer_id` -> `customer_id` |

Mark `dim_date` as the date table (**Table tools > Mark as date table**, column `date`). Sort `month_name` by `month_number`.

## 3. DAX measures

Create a table for measures (**Home > Enter data**, name it `Measures`) and add:

```DAX
Net Revenue = SUM ( sales_fact[line_revenue] )

Gross Profit = SUM ( sales_fact[line_profit] )

Margin % = DIVIDE ( [Gross Profit], [Net Revenue] )

Orders = DISTINCTCOUNT ( sales_fact[order_id] )

Customers = DISTINCTCOUNT ( sales_fact[customer_id] )

Avg Order Value = DIVIDE ( [Net Revenue], [Orders] )

Units Sold = SUM ( sales_fact[quantity] )

Revenue LY = CALCULATE ( [Net Revenue], SAMEPERIODLASTYEAR ( dim_date[date] ) )

Revenue YoY % = DIVIDE ( [Net Revenue] - [Revenue LY], [Revenue LY] )

Revenue Previous Month = CALCULATE ( [Net Revenue], DATEADD ( dim_date[date], -1, MONTH ) )

Revenue MoM % = DIVIDE ( [Net Revenue] - [Revenue Previous Month], [Revenue Previous Month] )

Festive Revenue = CALCULATE ( [Net Revenue], dim_date[is_festive_season] = 1 )

Festive Share % = DIVIDE ( [Festive Revenue], CALCULATE ( [Net Revenue], ALL ( dim_date ) ) )

Total Orders All Statuses = COUNTROWS ( orders_all_statuses )

Return Rate % =
DIVIDE (
    CALCULATE ( COUNTROWS ( orders_all_statuses ), orders_all_statuses[order_status] = "Returned" ),
    [Total Orders All Statuses]
)

Cancel Rate % =
DIVIDE (
    CALCULATE ( COUNTROWS ( orders_all_statuses ), orders_all_statuses[order_status] = "Cancelled" ),
    [Total Orders All Statuses]
)

Revenue Share % = DIVIDE ( [Net Revenue], CALCULATE ( [Net Revenue], ALLSELECTED () ) )
```

Format the measures: currency for revenue and profit, percentage for the `%` measures.

## 4. Dashboard pages

**Page 1 - Overview**
- Cards: Net Revenue, Gross Profit, Margin %, Orders, Avg Order Value, Revenue YoY %
- Line chart: Net Revenue by `dim_date[year_month]`
- Column chart: Net Revenue by category
- Map or bar chart: Net Revenue by city
- Slicers: year, category, city

**Page 2 - Products and discounts**
- Bar chart: top 10 products by Net Revenue (Top N filter)
- Table: category, Units Sold, Net Revenue, Gross Profit, Margin %
- Scatter chart: Net Revenue (x), Margin % (y), details = category
- Column chart: average quantity by `discount_pct`

**Page 3 - Customers**
- Donut or bar: Customers by `segment`
- Bar: Net Revenue by segment
- Table: top customers (customer_id, orders, revenue)
- Cards: Return Rate %, Cancel Rate %

**Page 4 - Time patterns**
- Column chart: orders by weekday
- Line chart: Revenue MoM %
- Card: Festive Share %

## 5. Design tips

- Use one colour theme (for example navy and teal, as in the charts).
- Put the most important numbers at the top left.
- Give every visual a clear title that states what it shows.
- Add a text box with the data note: "Sample dataset generated for this project".
- Save a screenshot of each page into `powerbi/screenshots/` and show them in the main README.
