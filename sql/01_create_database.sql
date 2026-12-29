-- Setup S1: Create Brew & Bite MySQL 8.0+ database and user
-- Run as MySQL root user (MySQL Workbench or mysql CLI).
-- Replace <YOUR_PASSWORD> with a strong password and put the SAME password in .env.

CREATE DATABASE IF NOT EXISTS cafe_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- Create dedicated app user for both localhost and 127.0.0.1
CREATE USER IF NOT EXISTS 'cafe_user'@'localhost' IDENTIFIED BY '<YOUR_PASSWORD>';
CREATE USER IF NOT EXISTS 'cafe_user'@'127.0.0.1' IDENTIFIED BY '<YOUR_PASSWORD>';

-- Grant privileges on cafe_db and test_cafe_db (needed by `python manage.py test`)
GRANT ALL PRIVILEGES ON cafe_db.* TO 'cafe_user'@'localhost';
GRANT ALL PRIVILEGES ON test_cafe_db.* TO 'cafe_user'@'localhost';

GRANT ALL PRIVILEGES ON cafe_db.* TO 'cafe_user'@'127.0.0.1';
GRANT ALL PRIVILEGES ON test_cafe_db.* TO 'cafe_user'@'127.0.0.1';

FLUSH PRIVILEGES;

-- Verify grants
SHOW GRANTS FOR 'cafe_user'@'localhost';
SHOW GRANTS FOR 'cafe_user'@'127.0.0.1';
