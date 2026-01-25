CREATE DATABASE IF NOT EXISTS hotel_booking_system;
USE hotel_booking_system;


CREATE TABLE IF NOT EXISTS currencies (
    currency_code VARCHAR(3) PRIMARY KEY, 
    rate_to_gbp DECIMAL(10, 4) NOT NULL  
);


CREATE TABLE IF NOT EXISTS hotels (
    hotel_id INT AUTO_INCREMENT PRIMARY KEY,
    city VARCHAR(100) NOT NULL,
    capacity INT NOT NULL,
    peak_price DECIMAL(10, 2) NOT NULL,
    offpeak_price DECIMAL(10, 2) NOT NULL
);


INSERT IGNORE INTO hotels (city, capacity, peak_price, offpeak_price) VALUES 
('Aberdeen', 90, 140.00, 70.00),
('Belfast', 80, 130.00, 70.00),
('Birmingham', 110, 150.00, 75.00),
('Bristol', 100, 140.00, 70.00),
('Cardiff', 90, 130.00, 70.00),
('Edinburgh', 120, 160.00, 80.00),
('Glasgow', 140, 150.00, 75.00),
('London', 160, 200.00, 100.00),
('Manchester', 150, 180.00, 90.00),
('New Castle', 90, 120.00, 70.00),
('Norwich', 90, 130.00, 70.00),
('Nottingham', 110, 130.00, 70.00),
('Oxford', 90, 180.00, 90.00),
('Plymouth', 80, 180.00, 90.00),
('Swansea', 70, 130.00, 70.00),
('Bournemouth', 90, 130.00, 70.00),
('Kent', 100, 140.00, 80.00);


CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL, 
    password VARCHAR(255) NOT NULL, 
    role ENUM('customer', 'admin') DEFAULT 'customer'
);


CREATE TABLE IF NOT EXISTS bookings (
    booking_id INT AUTO_INCREMENT PRIMARY KEY,
    booking_code VARCHAR(10) UNIQUE NOT NULL, 
    user_id INT NOT NULL,
    hotel_id INT NOT NULL,
    room_type ENUM('single', 'double', 'family') NOT NULL,
    guests INT NOT NULL,
    checkin_date DATE NOT NULL,
    checkout_date DATE NOT NULL,
    booking_date DATE NOT NULL,
    total_price DECIMAL(10, 2) NOT NULL,
    discount DECIMAL(5, 2) DEFAULT 0.00,
    status ENUM('booked', 'cancelled') DEFAULT 'booked',
    cancellation_charge DECIMAL(10, 2) DEFAULT 0.00,
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    FOREIGN KEY (hotel_id) REFERENCES hotels(hotel_id)
);
