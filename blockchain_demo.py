import os
from dotenv import load_dotenv
from web3 import Web3

# Load project .env so the RPC endpoint matches the configured value.
base_dir = os.path.dirname(os.path.abspath(__file__))
dotenv_path = os.path.join(base_dir, ".env")
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

# Connect to your existing Ganache blockchain.
ganache_url = os.getenv("GANACHE_RPC", "http://127.0.0.1:8545")
w3 = Web3(Web3.HTTPProvider(ganache_url))

if not w3.is_connected():
    print("Ganache connection failed!")
    print(f"  Checked RPC endpoint: {ganache_url}")
    print("  Make sure Ganache is running (scripts/start-ganache.ps1).")
    exit()

print("Connected to Ganache")
print("RPC endpoint:", ganache_url)
print("Chain ID:", w3.eth.chain_id)

# Get the latest block number.
latest_block = w3.eth.block_number

# Display the last 5 available blocks (or fewer if the chain is short).
start_block = max(0, latest_block - 4)

for block_num in range(start_block, latest_block + 1):
    block = w3.eth.get_block(block_num)
    print(f"\nBlock #{block_num}")
    print(f"  Hash: {block.hash.hex()}")
    print(f"  Parent Hash: {block.parentHash.hex()}")
    print(f"  Timestamp: {block.timestamp}")
    print(f"  Gas Used: {block.gasUsed}")
    print(f"  Gas Limit: {block.gasLimit}")
    print(f"  Transactions: {len(block.transactions)}")
    for tx_hash in block.transactions:
        print(f"    - {tx_hash.hex()}")

print(f"\nDisplayed {latest_block - start_block + 1} block(s).")
print("Blockchain demo complete.")