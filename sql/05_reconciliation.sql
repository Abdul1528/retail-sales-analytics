USE retail_sales_analytics;

-- totals
SELECT COUNT(*), COUNT(DISTINCT line_id), SUM(CASE WHEN duplicate_flag=1 THEN 1 ELSE 0 END) FROM retail_lines;

-- sales
SELECT SUM(amount),COUNT(DISTINCT InvoiceNo),COUNT(DISTINCT CustomerID),SUM(Quantity),COUNT(*) FROM v_sales;

-- cancellations
SELECT -SUM(amount),COUNT(DISTINCT InvoiceNo),COUNT(*) FROM v_cancellations;

-- monthly
SELECT DATE_FORMAT(InvoiceDate,'%Y-%m'), SUM(CASE WHEN transaction_type='sale' THEN amount ELSE 0 END), -SUM(CASE WHEN transaction_type='cancellation' THEN amount ELSE 0 END), SUM(amount),COUNT(DISTINCT CASE WHEN transaction_type='sale' THEN InvoiceNo END),SUM(CASE WHEN transaction_type='sale' THEN Quantity ELSE 0 END) FROM retail_lines WHERE duplicate_flag=0 AND transaction_type IN ('sale','cancellation') GROUP BY DATE_FORMAT(InvoiceDate,'%Y-%m');

-- country
SELECT Country,SUM(CASE WHEN transaction_type='sale' THEN amount ELSE 0 END),-SUM(CASE WHEN transaction_type='cancellation' THEN amount ELSE 0 END),SUM(amount),COUNT(DISTINCT CASE WHEN transaction_type='sale' THEN InvoiceNo END) FROM retail_lines WHERE duplicate_flag=0 AND transaction_type IN ('sale','cancellation') GROUP BY Country;

-- product
SELECT StockCode,SUM(CASE WHEN transaction_type='sale' THEN amount ELSE 0 END),-SUM(CASE WHEN transaction_type='cancellation' THEN amount ELSE 0 END),SUM(amount),SUM(CASE WHEN transaction_type='sale' THEN Quantity ELSE 0 END) FROM retail_lines WHERE duplicate_flag=0 AND transaction_type IN ('sale','cancellation') GROUP BY StockCode;

-- rfm
SELECT CustomerID, DATEDIFF((SELECT MAX(InvoiceDate) FROM retail_lines),MAX(InvoiceDate))+1,COUNT(DISTINCT InvoiceNo),SUM(amount) FROM v_sales WHERE CustomerID IS NOT NULL GROUP BY CustomerID;

-- cohort
WITH first_purchase AS (SELECT CustomerID,MIN(InvoiceDate) first_date FROM v_sales WHERE CustomerID IS NOT NULL GROUP BY CustomerID),
 activity AS (SELECT s.CustomerID,DATE_FORMAT(f.first_date,'%Y-%m') cohort, (YEAR(s.InvoiceDate)-YEAR(f.first_date))*12+MONTH(s.InvoiceDate)-MONTH(f.first_date) month_offset FROM v_sales s JOIN first_purchase f ON s.CustomerID=f.CustomerID),
 sizes AS (SELECT cohort,COUNT(DISTINCT CustomerID) cohort_size FROM activity WHERE month_offset=0 GROUP BY cohort)
 SELECT a.cohort,a.month_offset,COUNT(DISTINCT a.CustomerID),z.cohort_size FROM activity a JOIN sizes z ON a.cohort=z.cohort GROUP BY a.cohort,a.month_offset,z.cohort_size;
