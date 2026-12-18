USE retail_sales_analytics;
-- KPI reconciliation
SELECT SUM(amount) gross_sales, COUNT(DISTINCT InvoiceNo) orders,
 COUNT(DISTINCT CustomerID) customers, SUM(Quantity) units,
 SUM(amount)/NULLIF(COUNT(DISTINCT InvoiceNo),0) average_order_value FROM v_sales;
SELECT -SUM(amount) cancellation_value, COUNT(DISTINCT InvoiceNo) cancellation_invoices FROM v_cancellations;
SELECT * FROM v_monthly ORDER BY sales_month;
-- Growth: December 2011 is incomplete; do not compare it to full months.
WITH lagged AS (
 SELECT *, LAG(net_sales) OVER(ORDER BY sales_month) previous_month FROM v_monthly
)
SELECT *, CASE WHEN sales_month = DATE_FORMAT((SELECT MAX(InvoiceDate) FROM retail_lines), '%Y-%m')
 AND DAY((SELECT MAX(InvoiceDate) FROM retail_lines)) <> DAY(LAST_DAY((SELECT MAX(InvoiceDate) FROM retail_lines)))
 THEN NULL ELSE 100*(net_sales-previous_month)/NULLIF(previous_month,0) END growth_pct
FROM lagged ORDER BY sales_month;
-- Market ranking
WITH markets AS (SELECT Country,SUM(amount) revenue FROM v_sales GROUP BY Country)
SELECT *, DENSE_RANK() OVER(ORDER BY revenue DESC) revenue_rank FROM markets;
-- Repeat customers
WITH orders AS (SELECT CustomerID,COUNT(DISTINCT InvoiceNo) frequency FROM v_sales WHERE CustomerID IS NOT NULL GROUP BY CustomerID)
SELECT COUNT(*) customers, SUM(frequency>=2) repeat_customers, AVG(frequency>=2) repeat_rate FROM orders;
-- RFM raw features (gross purchase value, not lifetime profit)
SELECT CustomerID, DATEDIFF((SELECT DATE_ADD(DATE(MAX(InvoiceDate)),INTERVAL 1 DAY) FROM retail_lines),MAX(InvoiceDate)) recency,
 COUNT(DISTINCT InvoiceNo) frequency,SUM(amount) monetary
FROM v_sales WHERE CustomerID IS NOT NULL GROUP BY CustomerID;
-- Product cancellation value, not linked to original order
SELECT StockCode,SUM(-amount) cancellation_value FROM v_cancellations GROUP BY StockCode ORDER BY cancellation_value DESC LIMIT 20;
-- Data quality reconciliation
SELECT duplicate_flag,transaction_type,COUNT(*) rows_count,SUM(amount) signed_amount FROM retail_lines GROUP BY duplicate_flag,transaction_type;
