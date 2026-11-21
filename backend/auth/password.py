import bcrypt

def hash_password(password: str) -> str:
    # Hash a password using native bcrypt
    # Truncate to 72 bytes to avoid bcrypt's limit and ValueError
    pwd_bytes = password.encode('utf-8')[:72]
    hashed = bcrypt.hashpw(pwd_bytes, bcrypt.gensalt())
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Verify a password using native bcrypt
    # Truncate to 72 bytes to match the hashing logic
    try:
        pwd_bytes = plain_password.encode('utf-8')[:72]
        return bcrypt.checkpw(pwd_bytes, hashed_password.encode('utf-8'))
    except Exception:
        return False

