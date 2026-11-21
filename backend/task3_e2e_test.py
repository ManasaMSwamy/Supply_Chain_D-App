"""
Task 3 — End-to-end real Ganache transaction testing.
Runs REAL registerMedicine, storeBatch, transferOwnership transactions via the
backend blockchain module and verifies each against Ganache receipts.

Must be run from project root: python backend/task3_e2e_test.py
"""
import json
import os
import sys
import time
import uuid

# Project root on path so `backend.xxx` package imports work
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

results = []

def log(msg):
    results.append(str(msg))
    print(str(msg))

# --------------------------------------------------------------------------
log("=" * 70)
log("TASK 3 — END-TO-END REAL GANACHE TRANSACTION TEST")
log("=" * 70)

# 1. Ganache connection
log("\n--- STEP 1: GANACHE CONNECTION ---")
try:
    from backend.blockchain.blockchain import connect_to_ganache, load_deployed_contract
    from web3 import Web3

    w3 = connect_to_ganache()
    log(f"Connected: {w3.is_connected()}")
    log(f"Chain ID: {w3.eth.chain_id}")
    log(f"Latest block: {w3.eth.block_number}")

    contract = load_deployed_contract(w3)
    log(f"Contract address: {contract.address}")

    code = w3.eth.get_code(Web3.to_checksum_address(contract.address))
    log(f"Contract bytecode present: {len(code) > 2} (len={len(code)})")

    owner = contract.functions.owner().call()
    log(f"owner() => {owner}")

    # Dynamically select accounts from the CURRENT Ganache instance
    accounts = w3.eth.accounts
    log(f"Ganache accounts available: {len(accounts)}")
    if len(accounts) < 2:
        log("ERROR: Need at least 2 Ganache accounts")
        sys.exit(1)

    DEPLOYER = w3.to_checksum_address(accounts[0])
    MANUFACTURER = w3.to_checksum_address(accounts[1])
    RECIPIENT = w3.to_checksum_address(accounts[2]) if len(accounts) > 2 else MANUFACTURER

    log(f"Selected DEPLOYER: {DEPLOYER}")
    log(f"Selected MANUFACTURER: {MANUFACTURER}")
    log(f"Selected RECIPIENT: {RECIPIENT}")
    log(f"owner matches deployer: {owner.lower() == DEPLOYER.lower()}")

    # Ensure MANUFACTURER is approved
    approved = contract.functions.approvedManufacturers(MANUFACTURER).call()
    log(f"approvedManufacturers({MANUFACTURER}) => {approved}")

    if not approved:
        log("  Approving MANUFACTURER...")
        approve_tx = contract.functions.approveManufacturer(MANUFACTURER).build_transaction({
            "from": DEPLOYER,
            "nonce": w3.eth.get_transaction_count(DEPLOYER),
            "gas": 100000,
            "gasPrice": w3.eth.gas_price,
            "chainId": w3.eth.chain_id,
        })
        approve_tx_hash = w3.eth.send_transaction(approve_tx)
        approve_receipt = w3.eth.wait_for_transaction_receipt(approve_tx_hash, timeout=120)
        log(f"  Approve tx: {w3.to_hex(approve_tx_hash)}, status={approve_receipt['status']}")
        if approve_receipt["status"] != 1:
            log("ERROR: approval transaction failed")
            sys.exit(1)
        approved_after = contract.functions.approvedManufacturers(MANUFACTURER).call()
        log(f"  approved after: {approved_after}")
        if not approved_after:
            log("ERROR: manufacturer approval did not persist")
            sys.exit(1)
except Exception as e:
    log(f"Ganache connection FAILED: {e}")
    sys.exit(1)

# 2. Read-only checks (expect 'not exists' — real contract behavior)
log("\n--- STEP 2: READ-ONLY CONTRACT QUERIES (expect not-exists errors for unregistered) ---")
try:
    contract.functions.getMedicine("NONEXIST-MED").call()
    log("getMedicine(NONEXIST-MED): returned unexpectedly")
except Exception as e:
    log(f"getMedicine(NONEXIST-MED): {e} (expected real contract error)")

try:
    contract.functions.getBatch("NONEXIST-BAT").call()
    log("getBatch(NONEXIST-BAT): returned unexpectedly")
except Exception as e:
    log(f"getBatch(NONEXIST-BAT): {e} (expected real contract error)")

# 3. REAL registerMedicine transaction
log("\n--- STEP 3: REAL registerMedicine() TRANSACTION ---")
IMPORTANT_TX_HASHES = {}
try:
    from backend.blockchain.blockchain import register_medicine
    test_code = f"TEST-MED-{int(time.time())}"
    reg_result = register_medicine(
        _code=test_code,
        _name="Task3 Test Medicine",
        _description="End-to-end integration test medicine",
        from_private_key=None
    )
    log(f"registerMedicine tx_hash: {reg_result['tx_hash']}")
    log(f"  status: {reg_result['status']}")
    log(f"  block_number: {reg_result['block_number']}")
    log(f"  gas_used: {reg_result['gas_used']}")
    txh = reg_result["tx_hash"]
    IMPORTANT_TX_HASHES["registerMedicine"] = txh

    # Verify on chain directly
    tx = w3.eth.get_transaction(txh)
    receipt = w3.eth.get_transaction_receipt(txh)
    log(f"  STRICT VERIFY: tx exists: {tx is not None}, status: {receipt['status']}, from: {tx['from']}, to: {tx['to']} (contract={contract.address.lower()})")
    log(f"  STRICT VERIFY: receipt blockNumber: {receipt['blockNumber']}, gasUsed: {receipt['gasUsed']}")

    # Verify getMedicine now works
    med = contract.functions.getMedicine(test_code).call()
    log(f"  getMedicine({test_code}) => code={med[0]}, name={med[1]}, manufacturer={med[2]}")
except Exception as e:
    log(f"registerMedicine FAILED: {e}")

# 4. REAL storeBatch transaction
log("\n--- STEP 4: REAL storeBatch() TRANSACTION ---")
try:
    from backend.blockchain.blockchain import store_batch
    test_batch_id = f"BAT-TASK3-{int(time.time())}"

    # Ensure deployer is approved as manufacturer for storeBatch
    deployer_approved = contract.functions.approvedManufacturers(DEPLOYER).call()
    log(f"  Deployer approved as manufacturer: {deployer_approved}")
    if not deployer_approved:
        log("  Approving deployer as manufacturer (needed for storeBatch test)...")
        approve_tx = contract.functions.approveManufacturer(DEPLOYER).build_transaction({
            "from": DEPLOYER,
            "nonce": w3.eth.get_transaction_count(DEPLOYER),
            "gas": 100000,
            "gasPrice": w3.eth.gas_price,
            "chainId": w3.eth.chain_id,
        })
        approve_tx_hash = w3.eth.send_transaction(approve_tx)
        approve_receipt = w3.eth.wait_for_transaction_receipt(approve_tx_hash, timeout=120)
        log(f"  Approve deployer tx: {w3.to_hex(approve_tx_hash)}, status={approve_receipt['status']}")
        if approve_receipt["status"] != 1:
            log("ERROR: deployer approval failed")
            sys.exit(1)
        deployer_approved_after = contract.functions.approvedManufacturers(DEPLOYER).call()
        log(f"  Deployer approved after: {deployer_approved_after}")
        if not deployer_approved_after:
            log("ERROR: deployer approval did not persist")
            sys.exit(1)

    store_result = store_batch(
        batch_id=test_batch_id,
        batch_number=f"BAT-TASK3-{int(time.time())}-0001",
        medicine_code=test_code,
        quantity=100,
        qr_code_value=f"QR-TASK3-{test_batch_id}",
        ipfs_hash=f"Qm{uuid.uuid4().hex[:20]}",
        from_private_key=None
    )
    store_tx_hash = store_result["tx_hash"]
    log(f"storeBatch tx_hash: {store_tx_hash}")
    IMPORTANT_TX_HASHES["storeBatch"] = store_tx_hash
    tx = w3.eth.get_transaction(store_tx_hash)
    receipt = w3.eth.get_transaction_receipt(store_tx_hash)
    log(f"  STRICT VERIFY: tx exists: {tx is not None}")
    if tx:
        log(f"  from: {tx['from']}, to: {tx['to']} (contract={contract.address.lower()}), status: {receipt['status']}")
        log(f"  blockNumber: {receipt['blockNumber']}, gasUsed: {receipt['gasUsed']}, blockHash: {receipt['blockHash']}")

    # getBatch now returns real data
    batch_data = contract.functions.getBatch(test_batch_id).call()
    log(f"  getBatch({test_batch_id}) => id={batch_data[0]}, batchNumber={batch_data[1]}, currentOwner={batch_data[5]}, isVerified={batch_data[7]}")

    # verifyBatch
    v = contract.functions.verifyBatch(test_batch_id).call()
    log(f"  verifyBatch({test_batch_id}) => {v}")

    # getBatchHistory
    h = contract.functions.getBatchHistory(test_batch_id).call()
    log(f"  getBatchHistory({test_batch_id}) => {len(h)} record(s): {[(rec[0], rec[1], rec[4]) for rec in h]}")
except Exception as e:
    log(f"storeBatch FAILED: {e}")

# 5. REAL transferOwnership transaction
log("\n--- STEP 5: REAL transferOwnership() TRANSACTION ---")
try:
    from backend.blockchain.blockchain import transfer_ownership
    # Transfer to the selected recipient account
    transfer_result = transfer_ownership(
        batch_id=test_batch_id,
        new_owner_address=RECIPIENT,
        from_private_key=None
    )
    transfer_tx_hash = transfer_result["tx_hash"]
    log(f"transferOwnership tx_hash: {transfer_tx_hash}")
    IMPORTANT_TX_HASHES["transferOwnership"] = transfer_tx_hash
    tx = w3.eth.get_transaction(transfer_tx_hash)
    receipt = w3.eth.get_transaction_receipt(transfer_tx_hash)
    log(f"  STRICT VERIFY: tx exists: {tx is not None}")
    if tx:
        log(f"  from: {tx['from']}, to: {tx['to']} (contract={contract.address.lower()}), status: {receipt['status']}")
        log(f"  blockNumber: {receipt['blockNumber']}, gasUsed: {receipt['gasUsed']}, blockHash: {receipt['blockHash']}")

    # Verify ownership changed
    batch_after = contract.functions.getBatch(test_batch_id).call()
    log(f"  getBatch after transfer: currentOwner={batch_after[5]}, expected={RECIPIENT} -> {batch_after[5].lower() == RECIPIENT.lower()}")

    # getBatchHistory
    h = contract.functions.getBatchHistory(test_batch_id).call()
    log(f"  getBatchHistory after transfer => {len(h)} record(s): {[(rec[0], rec[1], rec[4]) for rec in h]}")
except Exception as e:
    log(f"transferOwnership FAILED: {e}")

# 6. tx.hash format checks
log("\n--- STEP 6: TRANSACTION DATA VALIDATION ---")
for name, txh in IMPORTANT_TX_HASHES.items():
    valid_prefix = isinstance(txh, str) and txh.startswith("0x") and len(txh) == 66
    log(f"  {name}: {txh} | starts with 0x: {valid_prefix}")
    if valid_prefix:
        tx = w3.eth.get_transaction(txh)
        receipt = w3.eth.get_transaction_receipt(txh)
        log(f"    exists: {tx is not None} | status: {receipt['status'] if receipt else 'N/A'}")
        log(f"    from: {tx['from'] if tx else 'N/A'} | to: {tx['to'] if tx else 'N/A'}")
        log(f"    blockNumber: {receipt['blockNumber'] if receipt else 'N/A'} | gasUsed: {receipt['gasUsed'] if receipt else 'N/A'}")
        log(f"    blockHash: {receipt['blockHash'] if receipt else 'N/A'}")

# 7. Failure behavior test (Ganache running)
log("\n--- STEP 7: FAILURE TEST (INVALID BATCH QUERY) ---")
try:
    contract.functions.getBatch("DOES-NOT-EXIST").call()
    log("  getBatch(DOES-NOT-EXIST): returned unexpectedly")
except Exception as e:
    log(f"  getBatch(DOES-NOT-EXIST) raised (correct): {e}")

# --------------------------------------------------------------------------
log("")
log("=" * 70)
log("FINAL SUMMARY")
log("=" * 70)
log(json.dumps({
    "chain_id": w3.eth.chain_id,
    "contract_address": contract.address,
    "owner": owner,
    "deployer": DEPLOYER,
    "manufacturer": MANUFACTURER,
    "recipient": RECIPIENT,
    "transactions": {k: v for k, v in IMPORTANT_TX_HASHES.items()}
}, indent=2))

with open("task3_e2e_results.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(results))
print("\n[+] Results saved to backend/task3_e2e_results.txt")
