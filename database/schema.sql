-- PharmaTrack Supply Chain IoT & Blockchain Database Schema
-- Compatible with MySQL / MariaDB

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_role CHECK (role IN ('Admin', 'Manufacturer', 'Distributor', 'Pharmacy', 'Hospital'))
);

CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);

-- 2. Medicines Table
CREATE TABLE IF NOT EXISTS medicines (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    code VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    min_temp FLOAT NOT NULL,
    max_temp FLOAT NOT NULL,
    min_humidity FLOAT NOT NULL,
    max_humidity FLOAT NOT NULL,
    qr_code_value VARCHAR(255) UNIQUE,
    manufacturer_id VARCHAR(36),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_medicine_manufacturer FOREIGN KEY (manufacturer_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX idx_medicines_code ON medicines(code);
CREATE INDEX idx_medicines_qr_code ON medicines(qr_code_value);

-- 3. Batches Table
CREATE TABLE IF NOT EXISTS batches (
    id VARCHAR(36) PRIMARY KEY,
    batch_number VARCHAR(100) UNIQUE NOT NULL,
    medicine_id VARCHAR(36) NOT NULL,
    manufacturer_id VARCHAR(36) NOT NULL,
    current_owner_id VARCHAR(36) NOT NULL,
    quantity INT NOT NULL,
    manufacture_date DATETIME NOT NULL,
    expiry_date DATETIME NOT NULL,
    status VARCHAR(50) DEFAULT 'Created',
    qr_code_hash VARCHAR(255),
    ipfs_hash VARCHAR(255),
    smart_contract_address VARCHAR(255),
    parent_batch_id VARCHAR(36),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_batch_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
    CONSTRAINT fk_batch_manufacturer FOREIGN KEY (manufacturer_id) REFERENCES users(id),
    CONSTRAINT fk_batch_current_owner FOREIGN KEY (current_owner_id) REFERENCES users(id),
    CONSTRAINT fk_batch_parent FOREIGN KEY (parent_batch_id) REFERENCES batches(id) ON DELETE SET NULL,
    CONSTRAINT chk_quantity CHECK (quantity >= 0)
);

CREATE INDEX idx_batches_batch_number ON batches(batch_number);
CREATE INDEX idx_batches_medicine_id ON batches(medicine_id);
CREATE INDEX idx_batches_current_owner_id ON batches(current_owner_id);

-- 4. Telemetry Table
CREATE TABLE IF NOT EXISTS telemetry (
    id VARCHAR(36) PRIMARY KEY,
    batch_id VARCHAR(36) NOT NULL,
    temperature FLOAT NOT NULL,
    humidity FLOAT NOT NULL,
    gps_latitude FLOAT,
    gps_longitude FLOAT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    device_id VARCHAR(100) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_telemetry_batch FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE
);

CREATE INDEX idx_telemetry_batch_id ON telemetry(batch_id);
CREATE INDEX idx_telemetry_timestamp ON telemetry(timestamp);

-- 5. Alerts Table
CREATE TABLE IF NOT EXISTS alerts (
    id VARCHAR(36) PRIMARY KEY,
    batch_id VARCHAR(36) NOT NULL,
    telemetry_id VARCHAR(36),
    type VARCHAR(50) NOT NULL,
    severity VARCHAR(50) NOT NULL,
    message TEXT NOT NULL,
    status VARCHAR(50) DEFAULT 'Active',
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_alert_batch FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE,
    CONSTRAINT fk_alert_telemetry FOREIGN KEY (telemetry_id) REFERENCES telemetry(id) ON DELETE SET NULL,
    CONSTRAINT chk_severity CHECK (severity IN ('Low', 'Medium', 'High', 'Critical')),
    CONSTRAINT chk_status CHECK (status IN ('Active', 'Resolved', 'Ignored'))
);

CREATE INDEX idx_alerts_batch_id ON alerts(batch_id);
CREATE INDEX idx_alerts_status ON alerts(status);

-- 6. Audit Logs Table
CREATE TABLE IF NOT EXISTS audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36),
    action VARCHAR(255) NOT NULL,
    table_name VARCHAR(100),
    record_id VARCHAR(36),
    old_value TEXT,
    new_value TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX idx_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_timestamp ON audit_logs(timestamp);

-- 7. Blockchain Transactions Table
CREATE TABLE IF NOT EXISTS blockchain_transactions (
    id VARCHAR(36) PRIMARY KEY,
    batch_id VARCHAR(36) NOT NULL,
    tx_hash VARCHAR(255) UNIQUE NOT NULL,
    from_address VARCHAR(255) NOT NULL,
    to_address VARCHAR(255),
    action VARCHAR(100) NOT NULL,
    block_number INT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_tx_batch FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE
);

CREATE INDEX idx_tx_hash ON blockchain_transactions(tx_hash);
CREATE INDEX idx_tx_batch_id ON blockchain_transactions(batch_id);

-- 8. Redistribution Suggestions Table
CREATE TABLE IF NOT EXISTS redistribution_suggestions (
    id VARCHAR(36) PRIMARY KEY,
    batch_id VARCHAR(36) NOT NULL,
    source_owner_id VARCHAR(36) NOT NULL,
    target_owner_id VARCHAR(36) NOT NULL,
    suggested_quantity INT NOT NULL,
    reason TEXT,
    ai_confidence_score FLOAT NOT NULL,
    status VARCHAR(50) DEFAULT 'Pending',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_suggest_batch FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE,
    CONSTRAINT fk_suggest_source FOREIGN KEY (source_owner_id) REFERENCES users(id),
    CONSTRAINT fk_suggest_target FOREIGN KEY (target_owner_id) REFERENCES users(id),
    CONSTRAINT chk_suggest_status CHECK (status IN ('Pending', 'Accepted', 'Rejected', 'Completed')),
    CONSTRAINT chk_suggest_quantity CHECK (suggested_quantity >= 0)
);

CREATE INDEX idx_suggest_batch_id ON redistribution_suggestions(batch_id);
CREATE INDEX idx_suggest_source_owner ON redistribution_suggestions(source_owner_id);
CREATE INDEX idx_suggest_target_owner ON redistribution_suggestions(target_owner_id);
