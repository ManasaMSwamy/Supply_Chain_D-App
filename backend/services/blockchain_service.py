from sqlalchemy.orm import Session
from ..controllers.blockchain_controller import BlockchainController
from ..schemas.schemas import BlockchainTransactionCreate
from ..blockchain.blockchain import connect_to_blockchain
from ..blockchain.contract import load_contract

class BlockchainService:
    @staticmethod
    def get_all_transactions(db: Session):
        return BlockchainController.get_all_transactions(db)

    @staticmethod
    def record_on_chain_tx(db: Session, tx_in: BlockchainTransactionCreate):
        return BlockchainController.log_transaction(db, tx_in)

    @staticmethod
    def get_blockchain_history(db: Session, batch_id: str):
        return BlockchainController.get_batch_transactions(db, batch_id)

    @staticmethod
    def sync_ledger_state(db: Session, batch_id: str):
        # Query the actual deployed contract for blockchain state
        try:
            w3 = connect_to_blockchain()
            contract = load_contract(w3, allow_mock=False)
            # Call actual contract view functions
            batch_data = contract.functions.getBatch(batch_id).call()
            is_verified = contract.functions.verifyBatch(batch_id).call()
            return {
                "batch_number": batch_data[1],
                "smart_contract_address": contract.address,
                "verified": is_verified,
                "blockchain_status": "Verified" if is_verified else "Not Verified",
                "block_integrity": True,
                "total_verifiable_blocks": len(batch_data) if batch_data else 0,
                "source": "Blockchain Ledger"
            }
        except Exception as e:
            # Blockchain unavailable or contract error
            raise RuntimeError(f"Blockchain synchronization failed: {e}")
