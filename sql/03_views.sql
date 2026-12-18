	USE retail_sales_analytics;
	CREATE OR REPLACE VIEW v_sales AS
	SELECT * FROM retail_lines WHERE duplicate_flag=0 AND transaction_type='sale';
	CREATE OR REPLACE VIEW v_cancellations AS
	SELECT * FROM retail_lines WHERE duplicate_flag=0 AND transaction_type='cancellation';
	CREATE OR REPLACE VIEW v_monthly AS
	SELECT DATE_FORMAT(InvoiceDate,'%Y-%m') AS sales_month,
	 SUM(CASE WHEN transaction_type='sale' THEN amount ELSE 0 END) gross_sales,
	 -SUM(CASE WHEN transaction_type='cancellation' THEN amount ELSE 0 END) cancellation_value,
	 SUM(amount) net_sales,
	 COUNT(DISTINCT CASE WHEN transaction_type='sale' THEN InvoiceNo END) orders
	FROM retail_lines WHERE duplicate_flag=0 AND transaction_type IN ('sale','cancellation')
	GROUP BY DATE_FORMAT(InvoiceDate,'%Y-%m');
USE retail_sales_analytics;

SHOW FULL TABLES
WHERE Table_type = 'VIEW';