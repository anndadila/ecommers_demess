CREATE DATABASE demess_db;
USE demess_db;
\-- 1. Tabel users (sesuai model Python)
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100),
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(200) NOT NULL,
    phone VARCHAR(20),
    address TEXT,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- 2. Tabel orders (sesuai model Python - PERBAIKAN DI SINI)
CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_number VARCHAR(50) UNIQUE NOT NULL,
    user_id INT NOT NULL,
    total FLOAT NOT NULL,                   
    subtotal FLOAT,                          
    discount_amount FLOAT DEFAULT 0,        
    shipping_cost FLOAT DEFAULT 0,          
    payment_method VARCHAR(50),
    shipping_method VARCHAR(50),
    shipping_address TEXT,
    delivery_message TEXT,
    status VARCHAR(50) DEFAULT 'Pending Payment',
    proof_data TEXT,                         
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT,
    product_name VARCHAR(200) NOT NULL,
    price FLOAT NOT NULL,                   
    quantity INT NOT NULL DEFAULT 1,
    size VARCHAR(10),
    image VARCHAR(500),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);
-- 4. Tabel products (sesuai model Python)
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price FLOAT NOT NULL,                  
    original_price FLOAT,                   
    category VARCHAR(50),
    image_url VARCHAR(500),
    description TEXT,
    stock INT DEFAULT 0,
    is_discount BOOLEAN DEFAULT FALSE,
    sizes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
-- 5. Insert admin user
INSERT INTO users (name, email, password, is_admin) 
VALUES ('Admin Demess', 'admin@demess.com', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', TRUE);
-- 6. Insert sample products
INSERT INTO products (name, category, price, original_price, image_url, stock, is_discount) VALUES
('boba tea Mariba Rust Brown', 'tees', 150000, 350000, 'images/produk_shop/tee1.png', 10, TRUE),
('mask t-shirt', 'tees', 150000, 350000, 'images/produk_shop/tee2.png', 5, TRUE),
('bomber jacket', 'outerwear', 250000, 250000, 'images/produk_shop/jacket1.jpeg', 3, FALSE);
-- 7. Create indexes
CREATE INDEX idx_user_email ON users(email);
CREATE INDEX idx_order_user ON orders(user_id);
CREATE INDEX idx_order_number ON orders(order_number);
CREATE INDEX idx_product_category ON products(category);