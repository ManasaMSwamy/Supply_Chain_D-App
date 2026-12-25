import os
import logging
from dotenv import load_dotenv

from .contract import load_contract
from .wallet import BlockchainWallet
from .networks import (
    SEPOLIA_CHAIN_ID,
    redact_rpc_url,
    sepolia_rpc_url,
)
# NOTE: BlockchainTransaction is imported lazily inside record_transaction_hash()
# to avoid a circular import at module load time when the backend is run as package.

# Load env variables
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
dotenv_path = os.path.join(base_dir, ".env")
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

logger = logging.getLogger("blockchain_service")

try:
    from web3 import Web3
    WEB3_AVAILABLE = True
except ModuleNotFoundError:
    WEB3_AVAILABLE = False
    logger.warning("Web3 python package is not installed. Using blockchain fallbacks.")


def _is_production_mode() -> bool:
    """
    Check if running in production mode.
    Production mode requires explicit BLOCKCHAIN_RPC_URL and BLOCKCHAIN_CHAIN_ID.
    """
    env = os.getenv("ENVIRONMENT", "").lower()
    blockchain_prod = os.getenv("BLOCKCHAIN_PRODUCTION_MODE", "").lower()
    return env == "production" or blockchain_prod == "true"


def _get_blockchain_config() -> tuple[str | None, int | None, str | None]:
    """
    Get blockchain configuration from environment variables.
    Returns (rpc_url, chain_id, contract_address).
    """
    rpc_url = os.getenv("BLOCKCHAIN_RPC_URL") or os.getenv("GANACHE_RPC")
    chain_id_str = os.getenv("BLOCKCHAIN_CHAIN_ID") or os.getenv("CHAIN_ID")
    chain_id = int(chain_id_str) if chain_id_str else None
    contract_address = os.getenv("CONTRACT_ADDRESS")
    return rpc_url, chain_id, contract_address


def connect_to_blockchain(rpc_url: str = None, expected_chain_id: int = None) -> any:
    """
    Connect to a blockchain RPC endpoint with configurable chain ID validation.

    Args:
        rpc_url: RPC endpoint URL. Defaults to BLOCKCHAIN_RPC_URL or GANACHE_RPC env var.
        expected_chain_id: Expected chain ID for validation. Defaults to BLOCKCHAIN_CHAIN_ID or CHAIN_ID env var.
                          If None, chain ID validation is skipped.

    Returns a Web3 instance if successful, otherwise raises an error.

    In production mode (ENVIRONMENT=production or BLOCKCHAIN_PRODUCTION_MODE=true):
        - BLOCKCHAIN_RPC_URL must be explicitly set (no fallback to GANACHE_RPC)
        - BLOCKCHAIN_CHAIN_ID must be explicitly set (no fallback to CHAIN_ID)
        - Chain ID validation is mandatory
    """
    is_prod = _is_production_mode()

    if is_prod:
        # Production mode: require explicit configuration
        url = rpc_url or os.getenv("BLOCKCHAIN_RPC_URL")
        if not url:
            raise RuntimeError(
                "Production mode requires BLOCKCHAIN_RPC_URL to be set. "
                "Fallback to GANACHE_RPC is not allowed in production."
            )

        chain_id_str = os.getenv("BLOCKCHAIN_CHAIN_ID")
        if not chain_id_str:
            raise RuntimeError(
                "Production mode requires BLOCKCHAIN_CHAIN_ID to be set. "
                "Fallback to CHAIN_ID is not allowed in production."
            )
        expected_chain_id = int(chain_id_str)
    else:
        # Development mode: allow fallbacks
        url = rpc_url or os.getenv("BLOCKCHAIN_RPC_URL") or os.getenv("GANACHE_RPC", "http://127.0.0.1:8545")
        if expected_chain_id is None:
            chain_id_str = os.getenv("BLOCKCHAIN_CHAIN_ID") or os.getenv("CHAIN_ID")
            if chain_id_str:
                expected_chain_id = int(chain_id_str)

    if not WEB3_AVAILABLE:
        raise ImportError(f"Web3 library not available. Cannot connect to blockchain at {url}")

    try:
        w3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": (5, 15)}))
        if not w3.is_connected():
            raise ConnectionError(f"Blockchain RPC at {url} is not reachable")

        chain_id = w3.eth.chain_id
        if expected_chain_id is not None and chain_id != expected_chain_id:
            raise ValueError(f"Blockchain chain ID is {chain_id}, expected {expected_chain_id}")

        logger.info(f"Successfully connected to blockchain at {url} (chain ID: {chain_id})")
        return w3
    except Exception as e:
        raise


def connect_to_ganache(rpc_url: str = None) -> any:
    """
    Connect to the Ganache RPC endpoint (legacy function for backward compatibility).
    Returns a Web3 instance if successful, otherwise raises an error.

    Ganache is expected to be running at http://127.0.0.1:8545 with chain ID 1337.

    DEVELOPMENT ONLY. Never used as a production fallback.
    """
    # Use the new configurable function with Ganache defaults
    return connect_to_blockchain(rpc_url, expected_chain_id=1337)


def connect_to_sepolia(rpc_url: str = None) -> any:
    """
    Connect to the Sepolia public testnet with strict chain-id validation.

    - Requires BLOCKCHAIN_RPC_URL (no Ganache fallback in production).
    - Enforces chain id 11155111.
    - Logs only a redacted RPC URL (never credentials).

    Returns a Web3 instance. Raises on misconfiguration or chain mismatch.
    """
    url = rpc_url or sepolia_rpc_url()
    if not url:
        raise RuntimeError("Sepolia RPC URL is not configured (set BLOCKCHAIN_RPC_URL)")
    if not WEB3_AVAILABLE:
        raise ImportError(f"Web3 library not available. Cannot connect to Sepolia at {redact_rpc_url(url)}")

    w3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": (5, 15)}))
    if not w3.is_connected():
        raise ConnectionError(f"Sepolia RPC at {redact_rpc_url(url)} is not reachable")

    chain_id = w3.eth.chain_id
    if chain_id != SEPOLIA_CHAIN_ID:
        raise ValueError(
            f"Sepolia chain ID mismatch: connected {chain_id}, expected {SEPOLIA_CHAIN_ID}"
        )
    logger.info("Connected to Sepolia (chain ID %s) via %s", chain_id, redact_rpc_url(url))
    return w3


def validate_contract_bytecode(w3: any, address: str) -> bytes:
    """Return the deployed bytecode at ``address`` or raise if none exists."""
    from .contract import assert_contract_has_code

    return assert_contract_has_code(w3, address)


def load_deployed_contract(w3: any = None, address: str = None, allow_mock: bool = False) -> any:
    """
    Load the deployed smart contract on the blockchain.

    Production safety: in production (``ENVIRONMENT=production`` /
    ``BLOCKCHAIN_PRODUCTION_MODE=true``) ``allow_mock`` is forced to False so a
    missing/invalid deployment raises a clear configuration error instead of
    silently returning a mock. Never falls back to Ganache.
    """
    from .networks import is_production_mode

    if is_production_mode():
        allow_mock = False
    if w3 is None:
        w3 = connect_to_blockchain()
    return load_contract(w3, address, allow_mock=allow_mock)


def _send_unlocked_transaction(w3, transaction: dict, sender_address: str) -> str:
    """Send through Ganache's unlocked-account RPC path and require success."""
    sender = w3.to_checksum_address(sender_address)
    transaction["from"] = sender
    transaction["nonce"] = w3.eth.get_transaction_count(sender)
    transaction["chainId"] = w3.eth.chain_id
    # String-heavy Solidity calls can exceed the legacy fixed limits used by
    # the original integration. Estimate against the live Ganache contract.
    transaction.pop("gas", None)
    transaction["gas"] = int(w3.eth.estimate_gas(transaction) * 1.2) + 10_000
    tx_hash = w3.eth.send_transaction(transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    if receipt["status"] != 1:
        raise RuntimeError(f"Ganache transaction failed: {w3.to_hex(tx_hash)}")
    return w3.to_hex(tx_hash)


def _get_receipt(w3, tx_hash: str) -> dict:
    """Return normalized receipt fields from a confirmed transaction hash."""
    receipt = w3.eth.get_transaction_receipt(tx_hash)
    if receipt["status"] != 1:
        raise RuntimeError(f"Blockchain transaction failed: {tx_hash}")
    return {
        "tx_hash": tx_hash,
        "block_number": receipt["blockNumber"],
        "block_hash": w3.to_hex(receipt["blockHash"]),
        "gas_used": receipt["gasUsed"],
        "from_address": receipt["from"],
        "to_address": receipt["to"],
    }


def _first_unlocked_account(w3) -> str:
    accounts = w3.eth.accounts
    if not accounts:
        raise RuntimeError("Ganache did not return an unlocked account")
    return w3.to_checksum_address(accounts[0])

def store_batch(
    batch_id: str,
    batch_number: str,
    medicine_code: str,
    quantity: int,
    qr_code_value: str,
    ipfs_hash: str,
    from_private_key: str = None
) -> dict:
    """
    Store batch details on-chain.
    Returns receipt metadata dict with tx_hash, block_number, block_hash,
    gas_used, from_address, to_address, status.
    """
    w3 = connect_to_ganache()
    contract = load_deployed_contract(w3)
    if WEB3_AVAILABLE and w3 is not None and hasattr(contract, "functions") and not hasattr(contract, "address") == "mock":
        try:
            approved_sender = next(
                (w3.to_checksum_address(account) for account in w3.eth.accounts
                 if contract.functions.approvedManufacturers(
                    w3.to_checksum_address(account)
                 ).call()),
                None,
            )
            if approved_sender is None:
                owner_address = contract.functions.owner().call()
                if owner_address.lower() in {acc.lower() for acc in w3.eth.accounts}:
                    approve_txn = contract.functions.approveManufacturer(
                        w3.to_checksum_address(owner_address)
                    ).build_transaction({
                        "from": w3.to_checksum_address(owner_address),
                        "gas": 200000,
                        "gasPrice": w3.eth.gas_price
                    })
                    _send_unlocked_transaction(w3, approve_txn, owner_address)
                    approved_sender = w3.to_checksum_address(owner_address)
                else:
                    raise RuntimeError("No unlocked Ganache account is an approved manufacturer")

            txn = contract.functions.storeBatch(
                batch_id,
                batch_number,
                medicine_code,
                int(quantity),
                qr_code_value,
                ipfs_hash
            ).build_transaction({
                "from": approved_sender,
                "gas": 300000,
                "gasPrice": w3.eth.gas_price
            })
            tx_hash = _send_unlocked_transaction(w3, txn, approved_sender)
            receipt = w3.eth.get_transaction_receipt(tx_hash)
            return {
                "tx_hash": tx_hash,
                "block_number": receipt["blockNumber"],
                "block_hash": w3.to_hex(receipt["blockHash"]),
                "gas_used": receipt["gasUsed"],
                "from_address": receipt["from"],
                "to_address": receipt["to"],
                "status": "success" if receipt["status"] == 1 else "failed",
            }
        except Exception as e:
            logger.error(f"Failed to store batch on blockchain: {e}")
            raise
    else:
        logger.error(f"Cannot store batch: Web3 available but contract interaction failed")
        raise RuntimeError("Blockchain operation failed: Web3 available but contract interaction failed")

def transfer_ownership(
    batch_id: str,
    new_owner_address: str,
    from_private_key: str = None,
    w3=None
) -> dict:
    """
    Transfer batch ownership on-chain.
    Returns receipt metadata dict with tx_hash, block_number, block_hash,
    gas_used, from_address, to_address, status.
    """
    if w3 is None:
        w3 = connect_to_ganache()
    contract = load_deployed_contract(w3)
    if WEB3_AVAILABLE and w3 is not None and hasattr(contract, "functions") and not hasattr(contract, "address") == "mock":
        try:
            current_owner = contract.functions.getBatch(batch_id).call()[5]
            unlocked_accounts = {account.lower() for account in w3.eth.accounts}
            if current_owner.lower() not in unlocked_accounts:
                raise RuntimeError("The batch's current on-chain owner is not an unlocked Ganache account")
            checksum_sender = w3.to_checksum_address(current_owner)
            checksum_recipient = w3.to_checksum_address(new_owner_address)

            txn = contract.functions.transferOwnership(
                batch_id,
                checksum_recipient
            ).build_transaction({
                "from": checksum_sender,
                "gas": 200000,
                "gasPrice": w3.eth.gas_price
            })
            tx_hash = _send_unlocked_transaction(w3, txn, checksum_sender)
            receipt = w3.eth.get_transaction_receipt(tx_hash)
            return {
                "tx_hash": tx_hash,
                "block_number": receipt["blockNumber"],
                "block_hash": w3.to_hex(receipt["blockHash"]),
                "gas_used": receipt["gasUsed"],
                "from_address": receipt["from"],
                "to_address": receipt["to"],
                "status": "success" if receipt["status"] == 1 else "failed",
            }
        except Exception as e:
            logger.error(f"Failed to transfer ownership on blockchain: {e}")
            raise
    else:
        logger.error(f"Cannot transfer ownership: Web3 available but contract interaction failed")
        raise RuntimeError("Blockchain operation failed: Web3 available but contract interaction failed")

def verify_batch(batch_id: str) -> dict:
    """
    Verify batch details from blockchain.
    """
    w3 = connect_to_blockchain()
    contract = load_deployed_contract(w3, allow_mock=False)

    if WEB3_AVAILABLE and w3 is not None and hasattr(contract, "functions"):
        try:
            # Call view function
            batch_data = contract.functions.getBatch(batch_id).call()
            is_verified = contract.functions.verifyBatch(batch_id).call()
            return {
                "verified": is_verified,
                "batch_id": batch_data[0],
                "batch_number": batch_data[1],
                "medicine_code": batch_data[2],
                "quantity": batch_data[3],
                "qr_code_value": batch_data[4],
                "current_owner": batch_data[5],
                "ipfs_hash": batch_data[6],
                "source": "Blockchain Ledger"
            }
        except Exception as e:
            logger.error(f"Failed to verify batch from blockchain: {e}")
            raise
    else:
        raise RuntimeError("Blockchain unavailable — cannot verify batch from chain")

def register_medicine(_code: str, _name: str, _description: str, from_private_key: str = None) -> dict:
    """
    Register a new medicine on the blockchain.
    Calls the deployed SupplyChain contract's registerMedicine() function.
    Returns dict with tx_hash, block_number, gas_used, status.
    """
    w3 = connect_to_ganache()
    contract = load_deployed_contract(w3)
    checksum_sender = next(
        (w3.to_checksum_address(account) for account in w3.eth.accounts
         if contract.functions.approvedManufacturers(
            w3.to_checksum_address(account)
         ).call()),
        None,
    )
    if checksum_sender is None:
        raise RuntimeError("No unlocked Ganache account is an approved manufacturer")

    # Build transaction
    txn = contract.functions.registerMedicine(
        _code,
        _name,
        _description
    ).build_transaction({
        "from": checksum_sender,
        "gas": 200000,
        "gasPrice": w3.eth.gas_price
    })
    tx_hash = _send_unlocked_transaction(w3, txn, checksum_sender)
    receipt = w3.eth.get_transaction_receipt(tx_hash)

    return {
        "tx_hash": tx_hash,
        "block_number": receipt["blockNumber"],
        "gas_used": receipt["gasUsed"],
        "status": "success" if receipt["status"] == 1 else "failed",
        "action": "RegisterMedicine"
    }

def reconcile_batch_on_blockchain(batch_id: str, batch_number: str, medicine_code: str, quantity: int, qr_code_value: str, ipfs_hash: str) -> dict:
    """
    Reconcile a single batch against the deployed contract.

    Returns a structured result:
    {
        "batch_id": ...,
        "batch_number": ...,
        "action": "already_registered" | "registered" | "failed",
        "tx_hash": ... | None,
        "block_number": ... | None,
        "detail": ...
    }
    """
    w3 = connect_to_ganache()
    contract = load_deployed_contract(w3)

    try:
        batch_data = contract.functions.getBatch(batch_id).call()
        is_verified = contract.functions.verifyBatch(batch_id).call()
        return {
            "batch_id": batch_id,
            "batch_number": batch_number,
            "action": "already_registered",
            "tx_hash": None,
            "block_number": None,
            "detail": "Batch is already registered on-chain.",
            "on_chain_verified": is_verified,
        }
    except Exception as error:
        if "Batch does not exist" not in str(error):
            return {
                "batch_id": batch_id,
                "batch_number": batch_number,
                "action": "failed",
                "tx_hash": None,
                "block_number": None,
                "detail": f"Blockchain lookup failed: {error}",
            }

    try:
        store_result = store_batch(
            batch_id=batch_id,
            batch_number=batch_number,
            medicine_code=medicine_code,
            quantity=quantity,
            qr_code_value=qr_code_value,
            ipfs_hash=ipfs_hash,
            from_private_key=None,
        )
        return {
            "batch_id": batch_id,
            "batch_number": batch_number,
            "action": "registered",
            "tx_hash": store_result.get("tx_hash"),
            "block_number": store_result.get("block_number"),
            "detail": "Batch successfully registered on-chain.",
            "on_chain_verified": True,
        }
    except Exception as store_error:
        return {
            "batch_id": batch_id,
            "batch_number": batch_number,
            "action": "failed",
            "tx_hash": None,
            "block_number": None,
            "detail": f"Registration failed: {store_error}",
        }

def record_transaction_hash(
    db_session,
    batch_id: str,
    tx_hash: str,
    from_address: str,
    to_address: str,
    action: str,
    block_number: int = None
):
    """
    Record transaction hash in the local SQL database for tracking.
    """
    try:
        # Lazy import to avoid circular import at module load time
        from ..models.blockchain_transaction import BlockchainTransaction

        w3 = connect_to_ganache()
        receipt = w3.eth.get_transaction_receipt(tx_hash)
        if receipt["status"] != 1:
            raise RuntimeError(f"Cannot record failed blockchain transaction: {tx_hash}")
        if block_number is None:
            block_number = receipt["blockNumber"]
        block_hash = w3.to_hex(receipt["blockHash"])

        blockchain_tx = BlockchainTransaction(
            batch_id=batch_id,
            tx_hash=tx_hash,
            block_hash=block_hash,
            from_address=from_address,
            to_address=to_address,
            action=action,
            block_number=block_number
        )
        db_session.add(blockchain_tx)
        db_session.commit()
        db_session.refresh(blockchain_tx)
        logger.info(f"Recorded blockchain transaction in DB: {tx_hash}")
        return blockchain_tx
    except Exception as e:
        logger.error(f"Failed to record transaction in database: {e}")
        db_session.rollback()
        raise e
