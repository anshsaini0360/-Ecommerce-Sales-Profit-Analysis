# Power BI guide: E-commerce sales and profit dashboard

Build time: about 60 to 75 minutes in Power BI Desktop (Windows). Sources: the five CSV files in `data/`.

## 1. Load the data

Home → **Get data** → **Text/CSV**, and load all five files: `customers.csv`, `products.csv`, `orders.csv`, `order_items.csv`, `returns.csv`. In Power Query set these types:

| Table | Column | Type |
|---|---|---|
| orders | `order_date`, `ship_date` | Date |
| customers | `signup_date` | Date |
| order_items | `quantity`, `discount_pct` | Whole number |
| order_items | `unit_price`, `sales`, `cost`, `profit` | Fixed decimal number |
| products | `list_price`, `unit_cost` | Fixed decimal number |
| returns | `return_date` | Date |

Rename the tables to `customers`, `products`, `orders`, `order_items` and `returns`, then **Close & Apply**.

In `order_items`, add a calculated column for the discount band (Modeling → New column):

```DAX
Discount Band =
SWITCH (
    TRUE (),
    order_items[discount_pct] = 0, "0%",
    order_items[discount_pct] <= 10, "1-10%",
    order_items[discount_pct] <= 20, "11-20%",
    "21%+"
)

Is Loss Line = IF ( order_items[profit] < 0, 1, 0 )
```

## 2. Date table

Modeling → **New table**:

```DAX
Date =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2025, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "Year", YEAR ( [Date] ),
    "Quarter", "Q" & QUARTER ( [Date] ),
    "Month No", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "mmm" ),
    "Month Year", FORMAT ( [Date], "mmm yy" ),
    "Year Month", YEAR ( [Date] ) * 100 + MONTH ( [Date] )
)
```

Sort `Month` by `Month No`, and `Month Year` by `Year Month`. Mark the table as a date table (Table tools → Mark as date table, using `Date[Date]`).

## 3. Data model (Model view)

A star schema with `order_items` at the centre. Create these relationships, all one-to-many with a single filter direction (the "one" side filters the "many" side), except the last:

| From (one) | To (many) |
|---|---|
| `Date[Date]` | `orders[order_date]` |
| `customers[customer_id]` | `orders[customer_id]` |
| `orders[order_id]` | `order_items[order_id]` |
| `products[product_id]` | `order_items[product_id]` |
| `orders[order_id]` | `returns[order_id]` (one-to-one, both directions) |

Filters flow from Date and customers through `orders` into `order_items`, and from `products` into `order_items`, so every sales measure responds to every slicer.

## 4. Measures

Create an empty table called `_Measures` (Home → Enter data) and add these:

```DAX
Sales = SUM ( order_items[sales] )

Profit = SUM ( order_items[profit] )

Profit Margin % = DIVIDE ( [Profit], [Sales] )

Orders = DISTINCTCOUNT ( order_items[order_id] )

Customers = DISTINCTCOUNT ( orders[customer_id] )

Units = SUM ( order_items[quantity] )

Avg Order Value = DIVIDE ( [Sales], [Orders] )

Avg Discount % = AVERAGE ( order_items[discount_pct] ) / 100

Loss Lines % = DIVIDE ( SUM ( order_items[Is Loss Line] ), COUNTROWS ( order_items ) )

Returned Orders = DISTINCTCOUNT ( returns[order_id] )

Return Rate % = DIVIDE ( [Returned Orders], [Orders] )

-- Year over year
Sales PY = CALCULATE ( [Sales], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )

Profit PY = CALCULATE ( [Profit], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )

Sales YoY % = DIVIDE ( [Sales] - [Sales PY], [Sales PY] )

Profit YoY % = DIVIDE ( [Profit] - [Profit PY], [Profit PY] )

-- Running total of profit within the year
Profit YTD = TOTALYTD ( [Profit], 'Date'[Date] )

-- Share of the whole, for the category and region visuals
Sales Share % = DIVIDE ( [Sales], CALCULATE ( [Sales], ALLSELECTED () ) )

-- Customer value: sales from the top 10 customers
Top 10 Customer Sales =
SUMX ( TOPN ( 10, VALUES ( customers[customer_id] ), [Sales], DESC ), [Sales] )
```

Format `Sales`, `Profit` and `Avg Order Value` as Currency (₹, English India). Format every `%` measure as a percentage with one decimal. `SAMEPERIODLASTYEAR` returns blank for the first twelve months, which is correct.

## 5. Report pages

### Page 1: Overview

| Area | Visual | Fields |
|---|---|---|
| Top left | **Slicer** (dropdown) | `Date[Year]` |
| Next to it | **Slicer** (dropdown) | `customers[region]` |
| Next to it | **Slicer** (dropdown) | `customers[segment]` |
| Top row | 5 **Card** visuals | `Sales`, `Profit`, `Profit Margin %`, `Orders`, `Avg Order Value`. Use the "Reference labels" on cards to show `Sales YoY %` and `Profit YoY %` |
| Row 2, left (wide) | **Line chart** | X: `Date[Month Year]`, Y: `Sales` and `Profit` |
| Row 2, right | **Donut or bar chart** | Legend: `products[category]`, Values: `Profit`. Tooltip: `Profit Margin %` |
| Row 3, left | **Map or bar chart** | Region: `customers[region]` (bars if a map is unavailable), Values: `Sales`, Tooltip: `Profit Margin %` |
| Row 3, right | **Clustered column** | X: `Date[Quarter]`, Y: `Sales` and `Sales PY` |

### Page 2: Products and discounts (the profit story)

| Area | Visual | Fields |
|---|---|---|
| Top left | **Bar chart** | Y: `products[sub_category]`, X: `Profit`. Sort descending. Add `Profit Margin %` as a data label or tooltip |
| Top right | **Column chart** | X: `order_items[Discount Band]`, Y: `Profit Margin %`. Use conditional colour: red when below 0 |
| Middle | **Scatter chart** | X: `Sales`, Y: `Profit Margin %`, Details: `products[sub_category]`, Size: `Orders` |
| Bottom left | **Matrix** | Rows: `products[sub_category]`, Columns: `Discount Band`, Values: `Profit Margin %`. Conditional formatting → Background color → Rules or Gradient (red below 0, blue above) |
| Bottom right | **Table** | `products[product_name]`, `Sales`, `Profit`, `Profit Margin %`, `Loss Lines %`. Sort by `Profit` ascending to show the weakest products first |

### Page 3: Customers and returns

| Area | Visual | Fields |
|---|---|---|
| Top row | **Cards** | `Customers`, `Return Rate %`, `Top 10 Customer Sales` |
| Left | **Bar chart** | Y: `customers[segment]`, X: `Sales`, Tooltip: `Orders`, `Profit Margin %` |
| Right | **Bar chart** | Y: `products[category]`, X: `Return Rate %` |
| Bottom left | **Table** | `customers[customer_name]`, `customers[segment]`, `Orders`, `Sales`, `Profit`. Filter to Top N 10 by `Sales` |
| Bottom right | **Decomposition tree** | Analyze: `Profit`. Explain by: `products[category]`, `customers[region]`, `customers[segment]` |

Page tips:
- Use one blue for sales and one orange for profit on every page. Use red only for losses.
- Give each visual a plain title, for example "Profit by sub-category", not "Sum of profit by sub_category".
- Add a small text box at the bottom: "Sample data generated for this project. Not real sales."
- Turn on **Sync slicers** (View → Sync slicers) so the year and region slicers carry across pages.

## 6. Check your work

With no slicers selected, these cards should match `output/kpis.csv`:

| Measure | Expected |
|---|---|
| Sales | ₹19.17 Cr (191,666,129) |
| Profit | ₹2.67 Cr (26,664,188) |
| Profit Margin % | 13.9% |
| Orders | 24,463 |
| Customers | 6,950 |
| Avg Order Value | ₹7,835 |
| Return Rate % | 4.2% |

If `Orders` is too high, check that you used `DISTINCTCOUNT` and not `COUNT` (an order has several lines). If the YoY cards are blank, check that `Date[Date]` is marked as the date table and that the relationship to `orders[order_date]` is active.

## 7. Questions the dashboard answers

1. Is the business growing, and is profit growing as fast as sales? (monthly line, YoY cards)
2. Which categories and sub-categories make the money, and which have thin margins? (page 2 bars and scatter)
3. What do discounts do to profit? (discount band columns and matrix)
4. Which regions and customer segments are most valuable? (page 1 and page 3)
5. How concentrated is revenue among customers, and where do returns come from? (page 3)
