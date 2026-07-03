-- Run this script against the external MySQL database selected for deployment.
-- It intentionally does not create users because hosted-provider permissions differ.

CREATE TABLE IF NOT EXISTS ecommerce_transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    status ENUM('cleared', 'flagged_fraud', 'pending') NOT NULL,
    transaction_date DATE NOT NULL,
    INDEX idx_status (status),
    INDEX idx_transaction_date (transaction_date)
);

INSERT INTO ecommerce_transactions (user_id, amount, status, transaction_date)
SELECT * FROM (
    SELECT 1001, 79.99, 'cleared', CURRENT_DATE - INTERVAL 4 DAY UNION ALL
    SELECT 1002, 1450.00, 'flagged_fraud', CURRENT_DATE - INTERVAL 3 DAY UNION ALL
    SELECT 1003, 42.50, 'pending', CURRENT_DATE - INTERVAL 2 DAY UNION ALL
    SELECT 1004, 199.95, 'cleared', CURRENT_DATE - INTERVAL 1 DAY UNION ALL
    SELECT 1005, 3200.00, 'flagged_fraud', CURRENT_DATE
) AS seed_rows
WHERE NOT EXISTS (SELECT 1 FROM ecommerce_transactions LIMIT 1);
