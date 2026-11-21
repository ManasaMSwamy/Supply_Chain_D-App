from sqlalchemy import inspect, text
from backend.database.database import engine


def run_migration():
    inspector = inspect(engine)

    if not inspector.has_table("medicines"):
        print("[ERROR] medicines table does not exist")
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("medicines")
    }

    columns_to_add = {
        "image_cid": "VARCHAR(255) NULL",
        "packaging_image_cid": "VARCHAR(255) NULL",
        "license_image_cid": "VARCHAR(255) NULL",
    }

    with engine.begin() as connection:
        for column_name, column_definition in columns_to_add.items():
            if column_name in columns:
                print(f"[SKIP] {column_name} column already exists")
            else:
                print(f"[ADD] Adding {column_name} column...")
                connection.execute(
                    text(
                        f"ALTER TABLE medicines "
                        f"ADD COLUMN {column_name} {column_definition}"
                    )
                )

    print("[OK] IPFS CID migration completed.")


if __name__ == "__main__":
    run_migration()