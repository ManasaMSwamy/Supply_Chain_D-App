-- ============================================================
-- PharmaTrack MySQL Setup Script
-- Run this in SQLyog before starting the backend.
-- Tables are created in foreign-key dependency order.
-- Application seed data is handled by backend/database/seed.py
-- ============================================================

CREATE DATABASE IF NOT EXISTS pharmatrack_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE pharmatrack_db;

-- ============================================================
-- 1. users
--    (no FK dependencies)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id              VARCHAR(36)  NOT NULL,
    username        VARCHAR(100) NOT NULL,
    email           VARCHAR(100) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role            VARCHAR(50)  NOT NULL,
    is_active       TINYINT(1)   NOT NULL DEFAULT 1,
    created_at      DATETIME     NULL,
    updated_at      DATETIME     NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_username (username),
    UNIQUE KEY uq_users_email    (email),
    KEY idx_users_username (username),
    KEY idx_users_email    (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 2. medicines
--    FK → users(id)
-- ============================================================
CREATE TABLE IF NOT EXISTS medicines (
    id                VARCHAR(36)  NOT NULL,
    name              VARCHAR(255) NOT NULL,
    code              VARCHAR(100) NOT NULL,
    description       TEXT         NULL,
    min_temp          FLOAT        NOT NULL,
    max_temp          FLOAT        NOT NULL,
    min_humidity      FLOAT        NOT NULL,
    max_humidity      FLOAT        NOT NULL,
    qr_code_value     VARCHAR(255) NULL,
    manufacturer_id   VARCHAR(36)  NULL,
    generic_name      VARCHAR(255) NULL,
    brand_name        VARCHAR(255) NULL,
    manufacturer_name VARCHAR(255) NULL,
    license_number    VARCHAR(100) NULL,
    dosage_form       VARCHAR(100) NULL,
    strength          VARCHAR(100) NULL,
    shelf_life        VARCHAR(100) NULL,
    image_data        LONGTEXT     NULL,
    created_at        DATETIME     NULL,
    updated_at        DATETIME     NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_medicines_code          (code),
    UNIQUE KEY uq_medicines_qr_code_value (qr_code_value),
    KEY idx_medicines_code          (code),
    KEY idx_medicines_qr_code_value (qr_code_value),
    CONSTRAINT fk_medicine_manufacturer
        FOREIGN KEY (manufacturer_id) REFERENCES users (id)
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 3. batches
--    FK → medicines(id), users(id) x2
-- ============================================================
CREATE TABLE IF NOT EXISTS batches (
    id                      VARCHAR(36)  NOT NULL,
    batch_number            VARCHAR(100) NOT NULL,
    medicine_id             VARCHAR(36)  NOT NULL,
    manufacturer_id         VARCHAR(36)  NOT NULL,
    current_owner_id        VARCHAR(36)  NOT NULL,
    quantity                INT          NOT NULL,
    manufacture_date        DATETIME     NOT NULL,
    expiry_date             DATETIME     NOT NULL,
    status                  VARCHAR(50)  NULL DEFAULT 'Created',
    qr_code_hash            VARCHAR(255) NULL,
    ipfs_hash               VARCHAR(255) NULL,
    smart_contract_address  VARCHAR(255) NULL,
    parent_batch_id         VARCHAR(36)  NULL,
    ai_decision_status      VARCHAR(50)  NULL,
    ai_decision_priority    VARCHAR(20)  NULL,
    ai_recommendation_msg   VARCHAR(500) NULL,
    ai_last_analyzed        DATETIME     NULL,
    created_at              DATETIME     NULL,
    updated_at              DATETIME     NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_batches_batch_number (batch_number),
    KEY idx_batches_batch_number    (batch_number),
    KEY idx_batches_medicine_id     (medicine_id),
    KEY idx_batches_current_owner   (current_owner_id),
    CONSTRAINT fk_batch_medicine
        FOREIGN KEY (medicine_id)      REFERENCES medicines (id) ON DELETE CASCADE,
    CONSTRAINT fk_batch_manufacturer
        FOREIGN KEY (manufacturer_id)  REFERENCES users (id),
    CONSTRAINT fk_batch_current_owner
        FOREIGN KEY (current_owner_id) REFERENCES users (id),
    CONSTRAINT fk_batch_parent
        FOREIGN KEY (parent_batch_id) REFERENCES batches (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 4. telemetries
--    FK → batches(id)
-- ============================================================
CREATE TABLE IF NOT EXISTS telemetries (
    id            VARCHAR(36)  NOT NULL,
    batch_id      VARCHAR(36)  NOT NULL,
    temperature   FLOAT        NOT NULL,
    humidity      FLOAT        NOT NULL,
    gps_latitude  FLOAT        NULL,
    gps_longitude FLOAT        NULL,
    timestamp     DATETIME     NULL,
    device_id     VARCHAR(100) NOT NULL,
    created_at    DATETIME     NULL,
    updated_at    DATETIME     NULL,
    PRIMARY KEY (id),
    KEY idx_telemetries_batch_id  (batch_id),
    KEY idx_telemetries_timestamp (timestamp),
    CONSTRAINT fk_telemetry_batch
        FOREIGN KEY (batch_id) REFERENCES batches (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 5. alerts
--    FK → batches(id), telemetries(id)
-- ============================================================
CREATE TABLE IF NOT EXISTS alerts (
    id           VARCHAR(36) NOT NULL,
    batch_id     VARCHAR(36) NOT NULL,
    telemetry_id VARCHAR(36) NULL,
    type         VARCHAR(50) NOT NULL,
    severity     VARCHAR(50) NOT NULL,
    message      TEXT        NOT NULL,
    status       VARCHAR(50) NULL DEFAULT 'Active',
    timestamp    DATETIME    NULL,
    created_at   DATETIME    NULL,
    updated_at   DATETIME    NULL,
    PRIMARY KEY (id),
    KEY idx_alerts_batch_id (batch_id),
    KEY idx_alerts_status   (status),
    CONSTRAINT fk_alert_batch
        FOREIGN KEY (batch_id)     REFERENCES batches    (id) ON DELETE CASCADE,
    CONSTRAINT fk_alert_telemetry
        FOREIGN KEY (telemetry_id) REFERENCES telemetries (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 6. audit_logs
--    FK → users(id)
-- ============================================================
CREATE TABLE IF NOT EXISTS audit_logs (
    id         VARCHAR(36)  NOT NULL,
    user_id    VARCHAR(36)  NULL,
    action     VARCHAR(255) NOT NULL,
    table_name VARCHAR(100) NULL,
    record_id  VARCHAR(36)  NULL,
    old_value  TEXT         NULL,
    new_value  TEXT         NULL,
    timestamp  DATETIME     NULL,
    created_at DATETIME     NULL,
    updated_at DATETIME     NULL,
    PRIMARY KEY (id),
    KEY idx_audit_logs_user_id   (user_id),
    KEY idx_audit_logs_timestamp (timestamp),
    CONSTRAINT fk_audit_user
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 7. blockchain_transactions
--    FK → batches(id)
-- ============================================================
CREATE TABLE IF NOT EXISTS blockchain_transactions (
    id           VARCHAR(36)  NOT NULL,
    batch_id     VARCHAR(36)  NOT NULL,
    tx_hash      VARCHAR(255) NOT NULL,
    from_address VARCHAR(255) NOT NULL,
    to_address   VARCHAR(255) NULL,
    action       VARCHAR(100) NOT NULL,
    block_number INT          NULL,
    block_hash   VARCHAR(255) NULL,
    timestamp    DATETIME     NULL,
    created_at   DATETIME     NULL,
    updated_at   DATETIME     NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_blockchain_tx_hash (tx_hash),
    KEY idx_tx_hash     (tx_hash),
    KEY idx_tx_batch_id (batch_id),
    CONSTRAINT fk_tx_batch
        FOREIGN KEY (batch_id) REFERENCES batches (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 8. redistribution_suggestions
--    FK → batches(id), users(id) x2
-- ============================================================
CREATE TABLE IF NOT EXISTS redistribution_suggestions (
    id                  VARCHAR(36) NOT NULL,
    batch_id            VARCHAR(36) NOT NULL,
    source_owner_id     VARCHAR(36) NOT NULL,
    target_owner_id     VARCHAR(36) NOT NULL,
    suggested_quantity  INT         NOT NULL,
    reason              TEXT        NULL,
    ai_confidence_score FLOAT       NOT NULL,
    status              VARCHAR(50) NULL DEFAULT 'Pending',
    created_at          DATETIME    NULL,
    updated_at          DATETIME    NULL,
    PRIMARY KEY (id),
    KEY idx_suggest_batch_id      (batch_id),
    KEY idx_suggest_source_owner  (source_owner_id),
    KEY idx_suggest_target_owner  (target_owner_id),
    CONSTRAINT fk_suggest_batch
        FOREIGN KEY (batch_id)        REFERENCES batches (id) ON DELETE CASCADE,
    CONSTRAINT fk_suggest_source
        FOREIGN KEY (source_owner_id) REFERENCES users   (id),
    CONSTRAINT fk_suggest_target
        FOREIGN KEY (target_owner_id) REFERENCES users   (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- Done. Start the FastAPI backend — seed.py will populate
-- users, medicines, and batches automatically on first run.
-- ============================================================
