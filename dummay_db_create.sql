CREATE DATABASE IF NOT EXISTS dummy_app;
USE dummy_app;

CREATE TABLE IF NOT EXISTS orders_1 (
    id INT AUTO_INCREMENT PRIMARY KEY,     -- Primary key (auto-increment)
    customer_id INT NOT NULL,              -- Business identifier
    customer_name VARCHAR(100),
    amount DECIMAL(10,2),
    status VARCHAR(20),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Clone identical structure to other tables
CREATE TABLE IF NOT EXISTS orders_2 LIKE orders_1;
CREATE TABLE IF NOT EXISTS orders_3 LIKE orders_1;
