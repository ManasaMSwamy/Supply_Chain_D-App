from sqlalchemy import inspect, text
from backend.database.database import engine


def run_migration():
    inspector = inspect(engine)

    if not inspector.has_table("telemetries"):
        print("[ERROR] telemetries table does not exist")
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("telemetries")
    }

    if "sensor_status" in columns:
        print("[SKIP] sensor_status column already exists")
    else:
        print("[ADD] Adding sensor_status column...")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE telemetries "
                    "ADD COLUMN sensor_status VARCHAR(20) NOT NULL DEFAULT 'OK'"
                )
            )

    print("[OK] sensor_status migration completed.")


if __name__ == "__main__":
    run_migration()
