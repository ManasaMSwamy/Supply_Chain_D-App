import sqlalchemy
from sqlalchemy import inspect, text
from backend.database.database import engine


def run_migration():
    inspector = inspect(engine)

    if not inspector.has_table("batch_transfers"):
        print("[CREATE] Creating batch_transfers table...")
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS batch_transfers (
                        id VARCHAR(36) PRIMARY KEY,
                        batch_id VARCHAR(36) NOT NULL,
                        sender_id VARCHAR(36),
                        receiver_id VARCHAR(36),
                        from_role VARCHAR(50),
                        to_role VARCHAR(50),
                        from_location VARCHAR(255),
                        to_location VARCHAR(255),
                        status VARCHAR(50) NOT NULL DEFAULT 'IN_TRANSIT',
                        dispatched_at DATETIME,
                        received_at DATETIME,
                        quantity INT,
                        blockchain_tx_hash VARCHAR(255),
                        current_temperature FLOAT,
                        current_humidity FLOAT,
                        cold_chain_status VARCHAR(50),
                        notes VARCHAR(500),
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        CONSTRAINT fk_transfer_batch FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE,
                        CONSTRAINT fk_transfer_sender FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE SET NULL,
                        CONSTRAINT fk_transfer_receiver FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE SET NULL
                    )
                    """
                )
            )
        print("[OK] batch_transfers table created.")
    else:
        print("[SKIP] batch_transfers table already exists.")

    with engine.begin() as connection:
        existing_indexes = {row[0] for row in connection.execute(text("SHOW INDEX FROM batch_transfers WHERE Key_name != 'PRIMARY'")).fetchall()}
        if "idx_batch_transfers_batch_id" not in existing_indexes:
            print("[ADD] Adding index on batch_id...")
            connection.execute(
                text(
                    "CREATE INDEX idx_batch_transfers_batch_id ON batch_transfers(batch_id)"
                )
            )
        if "idx_batch_transfers_status" not in existing_indexes:
            print("[ADD] Adding index on status...")
            connection.execute(
                text(
                    "CREATE INDEX idx_batch_transfers_status ON batch_transfers(status)"
                )
            )

    print("[OK] batch_transfers migration completed.")


if __name__ == "__main__":
    run_migration()
