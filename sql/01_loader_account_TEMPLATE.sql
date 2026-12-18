-- Run as administrator AFTER schema creation. Replace placeholder privately;
-- do not save real passwords in Git or pass them to Codex.
CREATE USER 'retail_loader'@'localhost' IDENTIFIED BY 'REPLACE_WITH_UNIQUE_PASSWORD';
GRANT SELECT, INSERT ON retail_sales_analytics.retail_lines TO 'retail_loader'@'localhost';
SHOW GRANTS FOR 'retail_loader'@'localhost';
