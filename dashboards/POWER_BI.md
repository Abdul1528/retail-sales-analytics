# Dashboard implementation guide
Import monthly.csv, country.csv, product.csv, customer_rfm.csv and cohort.csv from data/processed. These are separate aggregates at different grains; do not join them together or sum order counts across products/countries without verifying granularity. For interactive cross-filtering across raw attributes, import retail_lines.csv, filter duplicate_flag=False, and use measures below on retail_lines. Date slicers use a date dimension; partial last month must be identified.
```dax
Gross Sales = CALCULATE(SUM(retail_lines[amount]), retail_lines[transaction_type]="sale", retail_lines[duplicate_flag]=FALSE())
Cancellation Value = -CALCULATE(SUM(retail_lines[amount]), retail_lines[transaction_type]="cancellation", retail_lines[duplicate_flag]=FALSE())
Net Sales = [Gross Sales] - [Cancellation Value]
Orders = CALCULATE(DISTINCTCOUNT(retail_lines[InvoiceNo]), retail_lines[transaction_type]="sale", retail_lines[duplicate_flag]=FALSE())
AOV = DIVIDE([Gross Sales], [Orders])
Known Customers = CALCULATE(DISTINCTCOUNTNOBLANK(retail_lines[CustomerID]), retail_lines[transaction_type]="sale", retail_lines[duplicate_flag]=FALSE())
```
Pages: executive overview (KPI cards, monthly net trend, country bar chart); product/cancellation (top products, cancellation value); customer intelligence (RFM group counts, cohort matrix with retention conditional formatting). RFM and cohort are fixed snapshot analyses, not dynamically recalculated by transaction date filters. Format revenue GBP. Verify totals against metrics JSON. 
