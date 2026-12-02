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

# Defensive: strip a single pair of surrounding quotes if the value was stored
# quoted (some .env files / dashboard inputs keep the literal quotes, which
# would otherwise corrupt the URL scheme/host and break TLS/host parsing).
if (
    len(DATABASE_URL) >= 2
    and DATABASE_URL[0] == DATABASE_URL[-1]
    and DATABASE_URL[0] in ("'", '"')
):
    DATABASE_URL = DATABASE_URL[1:-1]

# Warn clearly which database backend is active at startup
if DATABASE_URL.startswith("mysql"):
    print(f"[DB] Using MySQL backend: {DATABASE_URL.split('@')[-1]}")
elif DATABASE_URL.startswith("sqlite"):
    print("[DB] WARNING: Using SQLite backend. Set DATABASE_URL in .env to switch to MySQL.")
