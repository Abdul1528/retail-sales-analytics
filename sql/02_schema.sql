USE retail_sales_analytics;

SHOW TABLES;

DESCRIBE retail_lines;

SELECT COUNT(*) FROM retail_lines;
CREATE USER 'retail_loader'@'localhost'
IDENTIFIED BY RANDOM PASSWORD;
GRANT SELECT, INSERT
ON retail_sales_analytics.retail_lines
TO 'retail_loader'@'localhost';

SHOW GRANTS FOR 'retail_loader'@'localhost';

SELECT COUNT(*) AS total_records
FROM retail_sales_analytics.retail_lines;