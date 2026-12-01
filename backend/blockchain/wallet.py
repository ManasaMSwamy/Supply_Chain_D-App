import hashlib
import os
import logging
from dotenv import load_dotenv

# Load env variables
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
dotenv_path = os.path.join(base_dir, ".env")
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

logger = logging.getLogger("blockchain_wallet")

try:
    from eth_account import Account
    from web3 import Web3
    WEB3_AVAILABLE = True
except ModuleNotFoundError:
    WEB3_AVAILABLE = False
    logger.warning("Web3 or eth_account is not installed. Blockchain wallet features will use fallbacks.")

# Ganache deployer address (development default)
DEPLOYER_ADDRESS = os.getenv("DEPLOYER_ADDRESS", "0x90a1f16a601d48f89b496cc4f6dc7c81cdeacb05")

class BlockchainWallet:
    def __init__(self, private_key: str = None):
        # In Ganache development mode, use the deployer address directly
        # No private key needed — Ganache signs eth_send_transaction internally
        if private_key:
            self.private_key = private_key
        else:
            # Use deployer address from env; no ephemeral key generation
            self.private_key = DEPLOYER_ADDRESS
    
    def get_address(self) -> str:
        """
        Get the public address associated with the deployer account.
        """
        return DEPLOYER_ADDRESS
    
    def sign_transaction(self, tx_dict: dict) -> dict:
        """
        Sign a raw transaction dict.
        
        For Ganache unlocked accounts, transactions are sent via
        w3.eth.send_transaction({"from": address}) without raw signing.
        This method is kept for compatibility but send_transaction_path()
        is preferred.
        """
        if not WEB3_AVAILABLE:
            return {"rawTransaction": b"dummy_raw_tx", "hash": b"dummy_hash"}
        # If a private key is provided, sign normally
        if self.private_key and self.private_key != DEPLOYER_ADDRESS:
            try:
                account = Account.from_key(self.private_key)
                signed_tx = account.sign_transaction(tx_dict)
                return signed_tx
            except Exception as e:
                logger.error(f"Failed to sign transaction: {e}")
                raise e
        # Ganache unlocked account path: return tx dict for send_transaction
        return tx_dict

@staticmethod
def send_transaction_path(w3, from_address, txn_dict):
    """
    Send a transaction using Ganache's unlocked-account eth_sendTransaction.
    No private key needed. Ganache signs internally.
    
    Returns the transaction hash.
    """
    if not WEB3_AVAILABLE:
        raise RuntimeError("Web3 not available")
    txn_dict["from"] = Web3.to_checksum_address(from_address)
    txn_dict["nonce"] = w3.eth.get_transaction_count(from_address)
    txn_dict["chainId"] = w3.eth.chain_id
    tx_hash = w3.eth.send_transaction(txn_dict)
    return w3.to_hex(tx_hash)

def generate_new_wallet() -> dict:
    """
    Generate a new wallet (address and private key).
    """
    if not WEB3_AVAILABLE:
        import uuid
        fake_pk = "0x" + uuid.uuid4().hex + uuid.uuid4().hex
        fake_addr = "0x" + uuid.uuid4().hex[:40]
        return {
            "address": fake_addr,
            "private_key": fake_pk
        }
    account = Account.create()
    return {
        "address": account.address,
        "private_key": account.key.hex()
    }


def _keccak256(data: bytes) -> bytes:
    """Compute keccak256 (Ethereum pre-SHA3) of data; fallback to sha3_256 if eth_hash unavailable."""
    try:
        from eth_utils import keccak
        return keccak(data)
    except Exception:
        # Fallback: sha3_256 is NIST SHA3, not keccak. Only used when eth_utils is missing.
        return hashlib.sha3_256(data).digest()


def _user_address_seed(user) -> str:
    """Build a stable, non-empty seed string for a User-like object."""
    for attr in ("id", "username", "email"):
        val = getattr(user, attr, None)
        if val:
            return f"{getattr(user, '__class__', type(user)).__name__}:{attr}:{val}"
    raise ValueError("Cannot resolve blockchain address: user has no id, username, or email")


# Deterministic role → Ganache account index mapping.
# These indices are stable across Ganache restarts when using the fixed
# development mnemonic, so each dev role always resolves to an actually
# unlocked Ganache account.
_ROLE_ACCOUNT_INDEX = {
    "Manufacturer": 1,
    "Distributor": 2,
    "Pharmacy": 3,
    "Hospital": 4,
}


def resolve_blockchain_address(user, w3=None) -> str:
    """
    Resolve a deterministic, EIP-55-checksummed 0x address for any user.

    Strategy:
      * When a live Ganache connection (w3) is provided and the user has a
        known dev role, return the actual unlocked Ganache account at the
        deterministic index for that role.  This ensures transaction senders
        and recipients are always real Ganache accounts that can sign.
      * Otherwise, fall back to a stable hash-derived address for unknown
        roles or when no live connection is available (e.g. offline tests).

    Returns:
        EIP-55 checksummed 0x-prefixed 20-byte address string.
    """
    if user is None:
        raise ValueError("Cannot resolve blockchain address: user is None")

    if isinstance(user, dict):
        user_id = user.get("id") or user.get("user_id")
        if not user_id:
            user_id = user.get("username") or user.get("email")
        role = user.get("role")
    else:
        user_id = getattr(user, "id", None) or getattr(user, "user_id", None)
        if not user_id:
            user_id = getattr(user, "username", None) or getattr(user, "email", None)
        role = getattr(user, "role", None)

    if not user_id:
        raise ValueError("Cannot resolve blockchain address: user has no id, username, or email")

    if w3 is not None and WEB3_AVAILABLE and role:
        idx = _ROLE_ACCOUNT_INDEX.get(role)
        if idx is not None:
            accounts = w3.eth.accounts
            if idx < len(accounts):
                return w3.to_checksum_address(accounts[idx])

    seed = f"pharma-supply-chain:user:{user_id}".encode("utf-8")
    digest = _keccak256(seed)
    raw_address = digest[-20:]
    return Web3.to_checksum_address("0x" + raw_address.hex())


# ---------------------------------------------------------------------------
# Stage 2: wallet-ownership verification helpers
# ---------------------------------------------------------------------------
def normalize_address(value: str) -> str:
    """Return the EIP-55 checksummed address or raise ValueError.

    Accepts only a 0x-prefixed 20-byte hex address. The caller must treat any
    client-supplied address as untrusted until a signature is recovered.
    """
    if not isinstance(value, str):
        raise ValueError("address must be a string")
    candidate = value.strip()
    if not candidate.startswith("0x") or len(candidate) != 42:
        raise ValueError("address must be a 0x-prefixed 20-byte hex string")
    if not WEB3_AVAILABLE:
        raise RuntimeError("Web3 is not available; cannot normalize address")
    return Web3.to_checksum_address(candidate)


def build_wallet_login_message(
    *,
    user_id: str,
    address: str,
    chain_id: int,
    nonce: str,
    issued_at: str,
    expires_at: str,
    domain: str = "pharmatrack.local",
    uri: str = "https://pharmatrack.local",
) -> str:
    """Build an EIP-4361 (Sign-In With Ethereum) compatible message.

    The message binds the nonce to the user id, wallet address, and chain id so a
    signature cannot be replayed for a different user, address, or network.
    """
    return (
        f"{domain} wants you to sign in with your Ethereum account:\n"
        f"{address}\n\n"
        "By signing this message you prove ownership of the wallet.\n\n"
        f"Domain: {domain}\n"
        f"URI: {uri}\n"
        f"User ID: {user_id}\n"
        f"Chain ID: {chain_id}\n"
        f"Nonce: {nonce}\n"
        f"Issued At: {issued_at}\n"
        f"Expiration Time: {expires_at}\n"
    )


def verify_wallet_signature(message: str, signature: str, expected_address: str) -> bool:
    """Recover the signer of an EIP-191 personal_sign message.

    Returns True only when the recovered address matches ``expected_address``
    (case-insensitive). Never raises on malformed input — returns False instead.
    """
    if not message or not signature:
        return False
    try:
        from eth_account import Account
        from eth_account.messages import encode_defunct

        recovered = Account.recover_message(
            encode_defunct(text=message), signature=signature
        )
    except Exception:
        return False
    return recovered.lower() == expected_address.lower()
