CREATE DATABASE IF NOT EXISTS ai_customer_service
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS customer_service_business
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

GRANT ALL PRIVILEGES ON ai_customer_service.* TO 'ai_app'@'%';
GRANT ALL PRIVILEGES ON customer_service_business.* TO 'ai_app'@'%';
FLUSH PRIVILEGES;
