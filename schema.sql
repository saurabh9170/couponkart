-- CouponKart Database Schema
-- Run this file to set up your database

CREATE DATABASE IF NOT EXISTS couponkart CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE couponkart;

-- Users
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    role ENUM('user','admin') DEFAULT 'user',
    wallet_balance DECIMAL(10,2) DEFAULT 0.00,
    is_active TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Categories
CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    icon VARCHAR(50) DEFAULT 'tag',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Coupons
CREATE TABLE IF NOT EXISTS coupons (
    id INT AUTO_INCREMENT PRIMARY KEY,
    seller_id INT NOT NULL,
    category_id INT NOT NULL,
    title VARCHAR(200) NOT NULL,
    brand VARCHAR(100) NOT NULL,
    description TEXT,
    coupon_code VARCHAR(100) NOT NULL,
    discount_percent DECIMAL(5,2) NOT NULL,
    original_price DECIMAL(10,2) NOT NULL,
    selling_price DECIMAL(10,2) NOT NULL,
    expiry_date DATE NOT NULL,
    image_url VARCHAR(500),
    status ENUM('active','sold','inactive','expired') DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (seller_id) REFERENCES users(id),
    FOREIGN KEY (category_id) REFERENCES categories(id)
);

-- Orders
CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    buyer_id INT NOT NULL,
    coupon_id INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    payment_method VARCHAR(50) DEFAULT 'card',
    status ENUM('pending','completed','cancelled','refunded') DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (buyer_id) REFERENCES users(id),
    FOREIGN KEY (coupon_id) REFERENCES coupons(id)
);

-- Wishlist
CREATE TABLE IF NOT EXISTS wishlist (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    coupon_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_wishlist (user_id, coupon_id),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (coupon_id) REFERENCES coupons(id)
);

-- Cart
CREATE TABLE IF NOT EXISTS cart (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    coupon_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_cart (user_id, coupon_id),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (coupon_id) REFERENCES coupons(id)
);

-- Reviews
CREATE TABLE IF NOT EXISTS reviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    coupon_id INT NOT NULL,
    user_id INT NOT NULL,
    rating TINYINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (coupon_id) REFERENCES coupons(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Notifications
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    type VARCHAR(50) DEFAULT 'info',
    is_read TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Seed: Categories
INSERT INTO categories (name, icon) VALUES
('Fashion & Clothing', 'tshirt'),
('Electronics', 'laptop'),
('Food & Dining', 'utensils'),
('Travel', 'plane'),
('Beauty & Health', 'heart'),
('Books & Education', 'book'),
('Home & Living', 'home'),
('Sports & Fitness', 'dumbbell'),
('Entertainment', 'film'),
('Others', 'tag');

-- Seed: Admin user (password: Admin@123)
INSERT INTO users (name, email, password, role, wallet_balance) VALUES
('Admin', 'admin@couponkart.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMRJbrOy4jg6pMQn.0K/PVVkHi', 'admin', 1000.00),
('John Doe', 'john@example.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMRJbrOy4jg6pMQn.0K/PVVkHi', 'user', 250.00),
('Jane Smith', 'jane@example.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMRJbrOy4jg6pMQn.0K/PVVkHi', 'user', 150.00);

-- Seed: Sample Coupons
INSERT INTO coupons (seller_id, category_id, title, brand, description, coupon_code, discount_percent, original_price, selling_price, expiry_date, status) VALUES
(2, 1, 'Myntra Flat 40% Off on Fashion', 'Myntra', 'Get flat 40% discount on all clothing and accessories at Myntra.', 'MYN40OFF', 40, 100, 60, DATE_ADD(CURDATE(), INTERVAL 30 DAY), 'active'),
(2, 2, 'Amazon Electronics 20% Off', 'Amazon', 'Save 20% on electronics and gadgets at Amazon India.', 'AMAZELEC20', 20, 150, 120, DATE_ADD(CURDATE(), INTERVAL 45 DAY), 'active'),
(3, 3, 'Swiggy Rs.150 Off on Orders Above Rs.300', 'Swiggy', 'Use this coupon to get Rs.150 off on your food order.', 'SWIG150', 50, 80, 40, DATE_ADD(CURDATE(), INTERVAL 15 DAY), 'active'),
(3, 4, 'MakeMyTrip 30% Off on Hotels', 'MakeMyTrip', 'Get 30% off on hotel bookings across India.', 'MMT30HOTEL', 30, 200, 140, DATE_ADD(CURDATE(), INTERVAL 60 DAY), 'active'),
(2, 5, 'Nykaa 25% Off Beauty Products', 'Nykaa', 'Save 25% on all beauty and skincare products.', 'NYK25BEAUTY', 25, 120, 90, DATE_ADD(CURDATE(), INTERVAL 20 DAY), 'active'),
(3, 6, 'Udemy Course 80% Off', 'Udemy', 'Get any premium course at 80% off on Udemy.', 'UDE80COURSE', 80, 50, 10, DATE_ADD(CURDATE(), INTERVAL 7 DAY), 'active');

-- Newsletter subscribers table
CREATE TABLE IF NOT EXISTS newsletter_subscribers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(150) UNIQUE NOT NULL,
    subscribed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active TINYINT(1) DEFAULT 1
);

-- Contact queries table
CREATE TABLE IF NOT EXISTS contact_queries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    subject VARCHAR(150) NOT NULL,
    message TEXT NOT NULL,
    status ENUM('new','read','replied') DEFAULT 'new',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Wallet transactions (deposit, withdrawal, sale credit, purchase debit)
CREATE TABLE IF NOT EXISTS wallet_transactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    type ENUM('deposit','withdrawal','sale_credit','purchase_debit') NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    status ENUM('pending','completed','rejected') DEFAULT 'completed',
    description VARCHAR(255),
    reference_id INT DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Withdrawal requests (need admin approval since no real payment gateway)
CREATE TABLE IF NOT EXISTS withdrawal_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    method ENUM('upi','bank') NOT NULL,
    upi_id VARCHAR(100) DEFAULT NULL,
    bank_account_name VARCHAR(100) DEFAULT NULL,
    bank_account_number VARCHAR(30) DEFAULT NULL,
    bank_ifsc VARCHAR(20) DEFAULT NULL,
    status ENUM('pending','approved','rejected') DEFAULT 'pending',
    admin_note VARCHAR(255) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP NULL DEFAULT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Razorpay payment orders tracking
CREATE TABLE IF NOT EXISTS payment_orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    razorpay_order_id VARCHAR(100) UNIQUE NOT NULL,
    razorpay_payment_id VARCHAR(100) DEFAULT NULL,
    razorpay_signature VARCHAR(255) DEFAULT NULL,
    amount DECIMAL(10,2) NOT NULL,
    currency VARCHAR(10) DEFAULT 'INR',
    purpose ENUM('wallet_deposit','coupon_purchase') NOT NULL,
    status ENUM('created','paid','failed') DEFAULT 'created',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Razorpay payout tracking for withdrawals
CREATE TABLE IF NOT EXISTS payout_orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    withdrawal_request_id INT NOT NULL,
    user_id INT NOT NULL,
    razorpay_payout_id VARCHAR(100) DEFAULT NULL,
    amount DECIMAL(10,2) NOT NULL,
    status ENUM('pending','processing','processed','failed') DEFAULT 'pending',
    failure_reason VARCHAR(255) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (withdrawal_request_id) REFERENCES withdrawal_requests(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- OTP verification table (for registration + forgot password)
CREATE TABLE IF NOT EXISTS otp_verifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(150) NOT NULL,
    otp VARCHAR(6) NOT NULL,
    purpose ENUM('register','forgot_password') NOT NULL,
    is_used TINYINT(1) DEFAULT 0,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_email_purpose (email, purpose)
);