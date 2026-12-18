# Data dictionary and database reference

[Project overview](../README.md) · [Dashboard guide](dashboard-guide.md) · [Database ER diagram](database-er.svg)

## Physical data model

MySQL 8 database `retail_sales_analytics` stores one row per source transaction line in `retail_lines`. The following definitions were checked against the live table and [Python transformation](../src/02_retail_pipeline.py). The CSV uses the same 12 fields in the same order. Eight come from the workbook. The pipeline adds line_id, duplicate_flag, amount and transaction_type.

| Field | MySQL type | Null allowed | Meaning and handling |
|---|---|---|---|
| line_id | BIGINT | No | Primary key assigned from 1 in source order. Reordering the workbook changes it. |
| InvoiceNo | VARCHAR(32) | Yes | Trimmed invoice identifier. Preserve text. A leading C, ignoring case, marks a cancellation candidate. |
| StockCode | VARCHAR(32) | Yes | Trimmed product or service code. Preserve case and leading zeros. |
| Description | VARCHAR(255) | Yes | Trimmed label. May vary for a code. Do not group products by description. |
| Quantity | INT | Yes | Signed number of units. A negative quantity alone does not establish a cancellation. |
| InvoiceDate | DATETIME | Yes | Source date and time. No timezone conversion. Invalid dates become missing. |
| UnitPrice | DECIMAL(18,6) | Yes | Source price per unit in GBP. Zero or negative values are excluded from core sales. |
| CustomerID | VARCHAR(20) | Yes | Workbook ID normalized through nullable integer to text. Missing IDs stay missing. |
| Country | VARCHAR(100) | Yes | Trimmed market label. Missing markets appear as Unspecified in the overview. |
| duplicate_flag | TINYINT(1) | No | 1 for later exact repeats of the original eight fields before trimming, 0 otherwise. |
| amount | DECIMAL(20,4) | Yes | Quantity × UnitPrice rounded to four decimals. Cancellation amounts are negative. |
| transaction_type | VARCHAR(32) | No | First matching classification below. Independent of duplicate_flag. |

### Classification order

1. **invalid** — Missing date, invoice, stock code, quantity or price.
2. **nonpositive_price** — Unit price at or below zero.
3. **cancellation** — Invoice begins with C and quantity is negative.
4. **sale** — Invoice does not begin with C and quantity is positive.
5. **adjustment** — All remaining cases, including zero quantity at positive price.

Blank trimmed strings become missing. Exact repeats are retained for audit. Excluding later occurrences is a business assumption. An identical transaction can be genuine.

### Reconciliation for the supplied workbook

| Classification | First occurrences | Flagged repeats |
|---|---:|---:|
| Sale | 524,878 | 5,226 |
| Cancellation | 9,251 | 37 |
| Nonpositive price | 2,512 | 5 |
| Invalid or adjustment | 0 | 0 |
| Total | 536,641 | 5,268 |

The two columns sum to 541,909. Missing customer (135,080 rows) and missing description (1,454) overlap the classes above. Eligible revenue includes anonymous purchases. Their gross contribution was £1,754,901.91.

## Views and relationships

![Table columns, keys and reporting views](database-er.svg)

| View | Grain and selection | Output |
|---|---|---|
| v_sales | One line where duplicate_flag = 0 and transaction_type = sale | All 12 columns |
| v_cancellations | One line where duplicate_flag = 0 and transaction_type = cancellation | All 12 columns |
| v_monthly | One row per calendar month for the two eligible classes | sales_month, gross_sales, cancellation_value, net_sales, orders |

[View SQL](../sql/03_views.sql) groups months directly from the base table. InvoiceNo identifies an order for counting purposes. A buyer can have many invoices and an invoice can contain many stock codes. A code may repeat within an invoice. The database enforces only line_id uniqueness. Joining sale and cancellation lines by product alone can multiply rows. Aggregate separately before comparing.

## Measures and populations

| Name | Calculation or scope |
|---|---|
| gross_sales | Sum of amount on eligible sales, including positive charges |
| cancellation_value | Negative of the sum of eligible cancellation amounts, reported as a positive magnitude |
| net_sales | Gross less cancellation value in the period recorded. Cancellations are not matched to earlier purchases. |
| orders / units | Distinct eligible sale invoices / sum of eligible sale quantities |
| average_order_value | Gross sales divided by sales orders |
| customers / repeat_customer_rate | Distinct known sale buyers / share of those buyers with at least two invoices |
| RFM | Days since last purchase as of the day after the cutoff, distinct invoices and gross spending. A purchase on the cutoff has recency 1. |
| Cohort retention | Distinct buyers active in month M divided by first-observed cohort size. Returns after gaps count. |
| Churn | Among buyers active in the 180-day input window, 1 if no sale occurs in the next 60 days, otherwise 0 |
| Customer value | 60-day expected gross purchases or 180-day spending divided by three. Combined value adds observed spend to the estimate. |
| Merchandise basket | Distinct positive-quantity merchandise codes on one invoice, including single-product purchases and anonymous buyers |
| Support / confidence / lift | Share containing the full set / conditional purchase rate given the starting set / confidence divided by the suggested product’s unconditional rate |

Dashboard SQL converts monetary totals to integer units of £0.0001 for reconciliation. Models and charts convert back to pounds. Displayed currency is rounded to two decimals. Never add distinct buyer or invoice counts across overlapping groups.

The basket query excludes POST, DOT, M, C2, BANK CHARGES, AMAZONFEE, S, B and codes beginning GIFT_ using case-insensitive exclusion checks. It preserves merchandise code case. That leaves 19,773 baskets and 3,908 merchandise codes. The broader product page contains 3,938 codes including services and cancellation-only items.

## Processed files

All outputs are under `data/processed/`. The pipeline regenerates them together.

| File | Grain and fields |
|---|---|
| retail_lines.csv | All source lines, fields listed above |
| monthly.csv | month (YYYY-MM), gross_sales, orders, units, cancellation_value, net_sales, partial_month. The flag checks the last observed month against calendar month-end. |
| country.csv | Country, gross_sales, orders, cancellation_value, net_sales |
| product.csv | StockCode, description (first sales label), gross_sales, units, cancellation_value, net_sales. The dashboard uses a representative monthly label. |
| customer_rfm.csv | CustomerID, last_purchase, frequency, monetary, recency, recency_score, frequency_score, monetary_score, segment |
| cohort.csv | cohort (YYYY-MM), month_offset (zero-based), active_customers, cohort_size, retention (0–1). The dashboard fills observable gaps with zero and leaves future months blank. |
| metrics.json | raw_rows, duplicate_rows, missing_customer, missing_description, negative_quantity, zero_price, negative_price, min_date, max_date, sale_rows, cancellation_rows, excluded_other_rows, cancellation_invoice_count and the aggregate sales and customer measures above |

### Segment definitions

For each dimension, multiply the average percentile rank by five and round up. Fewer recency days and higher frequency or spending earn higher scores. The first matching rule wins.

| Source | Rules in order |
|---|---|
| Pipeline customer_rfm.csv | Champions if R, F and M ≥ 4. At risk if R ≤ 2 and F ≥ 3. Repeat if at least two invoices. Remaining buyers are Single order. |
| Customer analytics and clustering | Champions if all three ≥ 4. At risk if R ≤ 2 and either F or M ≥ 4. Dormant if R ≤ 2. Loyal if F ≥ 4. Recent first purchase if R ≥ 4 and one invoice. Remaining buyers are Other active. |
| Customer lifetime value | Same six dashboard rules recomputed among active buyers using the most recent 180 days. |

## Empty database setup

For a **new installation only**, have an administrator review this DDL captured from the local schema. Skip creation and loading on the configured system. The existing [02_schema.sql](../sql/02_schema.sql) assumes the table exists and includes account operations. Do not execute it as a bootstrap script.

```sql
CREATE DATABASE retail_sales_analytics CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE retail_sales_analytics;
CREATE TABLE retail_lines (
  line_id BIGINT NOT NULL,
  InvoiceNo VARCHAR(32),
  StockCode VARCHAR(32),
  Description VARCHAR(255),
  Quantity INT,
  InvoiceDate DATETIME,
  UnitPrice DECIMAL(18,6),
  CustomerID VARCHAR(20),
  Country VARCHAR(100),
  duplicate_flag TINYINT(1) NOT NULL,
  amount DECIMAL(20,4),
  transaction_type VARCHAR(32) NOT NULL,
  PRIMARY KEY (line_id),
  KEY idx_type_date (transaction_type, InvoiceDate),
  KEY idx_customer_date (CustomerID, InvoiceDate),
  KEY idx_stock (StockCode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

The [loader](../src/03_load_mysql.py) expects a dedicated local loader with SELECT and INSERT on this table. Provision it privately and use its interactive prompt. After loading, create the three views. The dashboard expects the existing local read-only CLI profile named `retail_ai` and matching local account, with SELECT on the table and views. Use the local MySQL configuration editor to provision the profile privately. Never commit a populated account script.

### Read-only cross-check after setup

```sql
SELECT COUNT(*) AS lines, COUNT(DISTINCT line_id) AS unique_lines
FROM retail_sales_analytics.retail_lines;

SELECT ROUND(SUM(gross_sales),2) AS gross,
       ROUND(SUM(cancellation_value),2) AS cancellations,
       ROUND(SUM(net_sales),2) AS net
FROM retail_sales_analytics.v_monthly;
```

Expected results are 541,909 for both line counts and £10,642,110.80, £893,979.73 and £9,748,131.07 respectively. Return to the [README](../README.md) for the full reconciliation command.
