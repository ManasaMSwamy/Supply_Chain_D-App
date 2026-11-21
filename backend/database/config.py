import os
from dotenv import load_dotenv

# Resolve root directory and load environment variables
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
dotenv_path = os.path.join(base_dir, ".env")
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./pharma_track.db"
)

# Warn clearly which database backend is active at startup
if DATABASE_URL.startswith("mysql"):
    print(f"[DB] Using MySQL backend: {DATABASE_URL.split('@')[-1]}")
elif DATABASE_URL.startswith("sqlite"):
    print("[DB] WARNING: Using SQLite backend. Set DATABASE_URL in .env to switch to MySQL.")
