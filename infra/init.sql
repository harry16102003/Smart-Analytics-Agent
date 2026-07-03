CREATE DATABASE IF NOT EXISTS smart_analytics;
USE smart_analytics;

CREATE TABLE IF NOT EXISTS ecommerce_transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    status ENUM('cleared', 'flagged_fraud', 'pending') NOT NULL,
    transaction_date DATE NOT NULL,
    INDEX idx_status (status),
    INDEX idx_transaction_date (transaction_date)
);

INSERT INTO ecommerce_transactions (user_id, amount, status, transaction_date) VALUES
    (1001, 79.99, 'cleared', CURRENT_DATE - INTERVAL 4 DAY),
    (1002, 1450.00, 'flagged_fraud', CURRENT_DATE - INTERVAL 3 DAY),
    (1003, 42.50, 'pending', CURRENT_DATE - INTERVAL 2 DAY),
    (1004, 199.95, 'cleared', CURRENT_DATE - INTERVAL 1 DAY),
    (1005, 3200.00, 'flagged_fraud', CURRENT_DATE);

CREATE USER IF NOT EXISTS 'analytics_reader'@'%' IDENTIFIED BY 'local-readonly-password';
GRANT SELECT ON smart_analytics.ecommerce_transactions TO 'analytics_reader'@'%';
FLUSH PRIVILEGES;

