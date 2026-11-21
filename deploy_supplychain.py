"""
Real Ganache deployment script for contracts/SupplyChain.sol.

Uses:
- web3 7.14.1 (eth_sendTransaction via unlocked Ganache accounts — no private keys)
- solcx with solc 0.8.24
- Ganache at http://127.0.0.1:8545 (chain ID 1337)

Deploys SupplyChain, verifies owner(), approves a manufacturer, and verifies approval.
On full success, updates CONTRACT_ADDRESS in .env (only that line).
"""

import json
import os
import sys
import time

from eth_account import Account
from web3 import Web3

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
RPC_URL = "http://127.0.0.1:8545"
EXPECTED_CHAIN_ID = 1337
CONTRACT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contracts", "SupplyChain.sol")
ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
MANUFACTURER = "0xed184707028da9d79eced645fcfdcca2d1e80cfd"


def die(msg):
    print(f"FATAL: {msg}")
    sys.exit(1)


# ---------------------------------------------------------------------------
# 1. Compile contract with solcx (solc 0.8.24)
# ---------------------------------------------------------------------------
print("== Step 1: Compiling contracts/SupplyChain.sol ==")
try:
    import solcx
    solcx.set_solc_version("0.8.24")
except Exception as e:
    die(f"Could not set solc version: {e}")

try:
    compiled = solcx.compile_files([CONTRACT_PATH], output_values=["abi", "bin"])
    contract_key = next(iter(compiled))
    contract_data = compiled[contract_key]
    abi = contract_data["abi"]
    bytecode = contract_data["bin"]
    print(f"  Compiled OK. Contract: {contract_key}")
    print(f"  ABI entries: {len(abi)}")
    print(f"  Bytecode length: {len(bytecode)}")
except Exception as e:
    die(f"Compilation failed: {e}")

# ---------------------------------------------------------------------------
# 2. Connect to Ganache
# ---------------------------------------------------------------------------
print("\n== Step 2: Connecting to Ganache ==")
w3 = Web3(Web3.HTTPProvider(RPC_URL))
if not w3.is_connected():
    die(f"Could not connect to Ganache at {RPC_URL}")

# ---------------------------------------------------------------------------
# 3. Verify chain ID
# ---------------------------------------------------------------------------
print("\n== Step 3: Verifying chain ID ==")
chain_id = w3.eth.chain_id
print(f"  Chain ID: {chain_id}")
if chain_id != EXPECTED_CHAIN_ID:
    die(f"Chain ID mismatch: expected {EXPECTED_CHAIN_ID}, got {chain_id}")

# ---------------------------------------------------------------------------
# 4. Verify deployer account exists and has funds
# ---------------------------------------------------------------------------
print("\n== Step 4: Verifying deployer account ==")
accounts = w3.eth.accounts
print(f"  Ganache accounts: {len(accounts)}")
if not accounts:
    die("Ganache returned no unlocked accounts")

DEPLOYER = w3.to_checksum_address(accounts[0])
balance = w3.eth.get_balance(DEPLOYER)
balance_eth = w3.from_wei(balance, "ether")
print(f"  Deployer: {DEPLOYER}")
print(f"  Balance: {balance_eth} ETH")
if balance == 0:
    die("Deployer has zero balance")

# ---------------------------------------------------------------------------
# 5+6. Deploy the contract via eth_sendTransaction
# ---------------------------------------------------------------------------
print("\n== Step 5&6: Deploying SupplyChain ==")
deployer_checksum = Web3.to_checksum_address(DEPLOYER)

# Build the contract factory
ContractFactory = w3.eth.contract(abi=abi, bytecode=bytecode)

# Estimate gas for contract creation
try:
    gas_estimate = ContractFactory.constructor().estimate_gas({"from": deployer_checksum})
except Exception as e:
    die(f"Gas estimation failed: {e}")
print(f"  Estimated gas: {gas_estimate}")

nonce = w3.eth.get_transaction_count(deployer_checksum)
tx = {
    "from": deployer_checksum,
    "data": ContractFactory.constructor().data_in_transaction,
    "gas": int(gas_estimate * 1.5) + 100000,
    "gasPrice": w3.eth.gas_price,
    "nonce": nonce,
    "chainId": chain_id,
}

# Send via eth_sendTransaction (Ganache signs internally — no private key)
print(f"  Sending deployment transaction (nonce {nonce})...")
tx_hash = w3.eth.send_transaction(tx)
tx_hash_hex = w3.to_hex(tx_hash)
print(f"  Deployment tx hash: {tx_hash_hex}")

# Wait for receipt
print("  Waiting for receipt...")
receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120, poll_latency=1)
print(f"  Receipt status: {receipt['status']}")
if receipt["status"] != 1:
    die("Deployment transaction failed (status != 1)")

contract_address = receipt["contractAddress"]
block_number = receipt["blockNumber"]
gas_used = receipt["gasUsed"]

print(f"  Contract address: {contract_address}")
print(f"  Block number: {block_number}")
print(f"  Gas used: {gas_used}")

deployed_code = w3.eth.get_code(Web3.to_checksum_address(contract_address))
if len(deployed_code) == 0:
    die("No bytecode found at deployed contract address")
print(f"  Bytecode length: {len(deployed_code)}")

# ---------------------------------------------------------------------------
# 8. Verify owner()
# ---------------------------------------------------------------------------
print("\n== Step 8: Verifying owner() ==")
contract = w3.eth.contract(address=Web3.to_checksum_address(contract_address), abi=abi)
try:
    owner = contract.functions.owner().call()
except Exception as e:
    die(f"owner() call failed: {e}")
print(f"  owner() returned: {owner}")
if owner.lower() != DEPLOYER.lower():
    die(f"owner mismatch: expected {DEPLOYER}, got {owner}")
print(f"  owner() == deployer: TRUE")

# ---------------------------------------------------------------------------
# 9. approveManufacturer via eth_sendTransaction from owner
# ---------------------------------------------------------------------------
print("\n== Step 9: Approving manufacturer ==")
manufacturer_checksum = Web3.to_checksum_address(MANUFACTURER)

approve_tx = contract.functions.approveManufacturer(manufacturer_checksum).build_transaction({
    "from": deployer_checksum,
    "nonce": w3.eth.get_transaction_count(deployer_checksum),
    "gas": 100000,
    "gasPrice": w3.eth.gas_price,
    "chainId": chain_id,
})
approve_tx_hash = w3.eth.send_transaction(approve_tx)
approve_tx_hash_hex = w3.to_hex(approve_tx_hash)
print(f"  Approve tx hash: {approve_tx_hash_hex}")

approve_receipt = w3.eth.wait_for_transaction_receipt(approve_tx_hash, timeout=120, poll_latency=1)
print(f"  Approve receipt status: {approve_receipt['status']}")
if approve_receipt["status"] != 1:
    die("approveManufacturer transaction failed (status != 1)")

# ---------------------------------------------------------------------------
# 11. Verify approvedManufacturers(manufacturer)
# ---------------------------------------------------------------------------
print("\n== Step 11: Verifying approvedManufacturers ==")
is_approved = contract.functions.approvedManufacturers(manufacturer_checksum).call()
print(f"  approvedManufacturers({MANUFACTURER}) = {is_approved}")
if not is_approved:
    die("Manufacturer NOT approved — verification failed")

# ---------------------------------------------------------------------------
# 12+13. Update .env — ONLY the CONTRACT_ADDRESS line
# ---------------------------------------------------------------------------
print("\n== Step 12&13: Updating .env ==")
if not os.path.exists(ENV_PATH):
    die(f".env not found at {ENV_PATH}")

with open(ENV_PATH, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
updated = False
for line in lines:
    stripped = line.strip()
    if stripped.startswith("CONTRACT_ADDRESS="):
        new_lines.append(f"CONTRACT_ADDRESS={contract_address}\n")
        updated = True
    else:
        new_lines.append(line)

if not updated:
    die("CONTRACT_ADDRESS not found in .env — aborting without modifying .env")

with open(ENV_PATH, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print(f"  .env updated: CONTRACT_ADDRESS={contract_address}")

# ---------------------------------------------------------------------------
# Final report
# ---------------------------------------------------------------------------
print("\n" + "=" * 60)
print("DEPLOYMENT SUCCESS")
print("=" * 60)
print(f"RPC: {RPC_URL}")
print(f"Chain ID: {chain_id}")
print(f"Deployer: {DEPLOYER}")
print(f"Manufacturer (approved): {MANUFACTURER}")
print(f"Contract address: {contract_address}")
print(f"Deployment tx hash: {tx_hash_hex}")
print(f"Approval tx hash: {approve_tx_hash_hex}")
print(f"Deployment block number: {block_number}")
print(f"Gas used (deployment): {gas_used}")
print(f"owner() == deployer: {owner.lower() == DEPLOYER.lower()}")
print(f"approvedManufacturers(manufacturer): {is_approved}")
print("=" * 60)