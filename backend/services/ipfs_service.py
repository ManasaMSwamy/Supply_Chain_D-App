from sqlalchemy.orm import Session
from ..controllers.ipfs_controller import IPFSController

class IPFSService:
    @staticmethod
    def pin_manifest_to_ipfs(db: Session, batch_id: str, ipfs_hash: str):
        return IPFSController.update_ipfs_hash(db, batch_id, ipfs_hash)

    @staticmethod
    def resolve_ipfs_manifest(db: Session, batch_id: str):
        return IPFSController.fetch_ipfs_metadata(db, batch_id)

    @staticmethod
    def get_all_ipfs_files(db: Session):
        return IPFSController.get_all_ipfs_files(db)

    @staticmethod
    def add_uploaded_file(name: str, category: str, content: str, size: str, ipfs_hash: str):
        return IPFSController.add_uploaded_file(name, category, content, size, ipfs_hash)
