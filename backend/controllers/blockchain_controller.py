from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..models.models import BlockchainTransaction, Batch
from ..schemas.schemas import BlockchainTransactionCreate

class BlockchainController:
    @staticmethod
    def log_transaction(db: Session, tx_in: BlockchainTransactionCreate):
        batch = db.query(Batch).filter(Batch.id == tx_in.batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

        db_tx = BlockchainTransaction(
            batch_id=tx_in.batch_id,
            tx_hash=tx_in.tx_hash,
            from_address=tx_in.from_address,
            to_address=tx_in.to_address,
            action=tx_in.action,
            block_number=tx_in.block_number,
            block_hash=tx_in.block_hash
        )
        db.add(db_tx)
        db.commit()
        db.refresh(db_tx)
        return db_tx

    @staticmethod
    def get_all_transactions(db: Session):
        return db.query(BlockchainTransaction).order_by(BlockchainTransaction.timestamp.desc()).all()

    @staticmethod
    def get_batch_transactions(db: Session, batch_id: int):
        return db.query(BlockchainTransaction).filter(BlockchainTransaction.batch_id == batch_id).order_by(BlockchainTransaction.timestamp.desc()).all()

    @staticmethod
    def get_batch_on_chain(db: Session, batch_id: str):
        """Query the deployed SupplyChain contract for actual batch data."""
        from ..blockchain.blockchain import connect_to_blockchain
        from ..blockchain.contract import load_contract
        try:
            w3 = connect_to_blockchain()
            contract = load_contract(w3, allow_mock=False)
            batch_data = contract.functions.getBatch(batch_id).call()
            return {
                "id": batch_data[0],
                "batchNumber": batch_data[1],
                "medicineCode": batch_data[2],
                "quantity": batch_data[3],
                "qrCodeValue": batch_data[4],
                "currentOwner": batch_data[5],
                "ipfsHash": batch_data[6],
                "isVerified": batch_data[7],
                "source": "Blockchain Ledger"
            }
        except Exception as e:
            raise RuntimeError(f"Failed to get batch from chain: {e}")

    @staticmethod
    def verify_batch_on_chain(batch_id: str):
        """Verify batch status by querying the deployed SupplyChain contract."""
        from ..blockchain.blockchain import connect_to_blockchain
        from ..blockchain.contract import load_contract
        try:
            w3 = connect_to_blockchain()
            contract = load_contract(w3, allow_mock=False)
            is_verified = contract.functions.verifyBatch(batch_id).call()
            batch_data = contract.functions.getBatch(batch_id).call()
            return {
                "verified": is_verified,
                "batchId": batch_data[0],
                "batchNumber": batch_data[1],
                "medicineCode": batch_data[2],
                "quantity": batch_data[3],
                "qrCodeValue": batch_data[4],
                "currentOwner": batch_data[5],
                "ipfsHash": batch_data[6],
                "source": "Blockchain Ledger"
            }
        except Exception as e:
            raise RuntimeError(f"Failed to verify batch on chain: {e}")

    @staticmethod
    def mock_blockchain_sync(db: Session, batch_id: int):
        # Business logic logic simulating Web3 syncing Solidity state to local cache
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

        return {
            "batch_number": batch.batch_number,
            "smart_contract_address": batch.smart_contract_address or "0x" + "f" * 40,
            "blockchain_status": "Synchronized",
            "block_integrity": True,
            "total_verifiable_blocks": len(batch.blockchain_transactions)
        }
