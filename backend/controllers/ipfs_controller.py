import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..models.models import Batch

class IPFSController:
    uploaded_files = []

    @classmethod
    def add_uploaded_file(cls, name: str, category: str, content: str, size: str, ipfs_hash: str):
        file_obj = {
            "id": f"upload-{len(cls.uploaded_files) + 1}",
            "name": name,
            "category": category,
            "ipfs_hash": ipfs_hash,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "size": size,
            "content": content
        }
        cls.uploaded_files.append(file_obj)
        return file_obj

    @staticmethod
    def update_ipfs_hash(db: Session, batch_id: str, ipfs_hash: str):
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
        
        batch.ipfs_hash = ipfs_hash
        db.commit()
        db.refresh(batch)
        return {
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "ipfs_hash": batch.ipfs_hash,
            "status": "IPFS metadata associated successfully"
        }

    @staticmethod
    def fetch_ipfs_metadata(db: Session, batch_id: str):
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
        
        if not batch.ipfs_hash:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No IPFS metadata hash associated with this batch"
            )
        
        from ..ipfs.ipfs import get_file
        try:
            file_content = get_file(batch.ipfs_hash)
            manifest = json.loads(file_content.decode('utf-8'))
            return {
                "ipfs_hash": batch.ipfs_hash,
                "manifest": manifest
            }
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"Could not resolve CID from IPFS: {e}")

    @staticmethod
    def get_all_ipfs_files(db: Session):
        batches = db.query(Batch).all()
        files = []
        for batch in batches:
            if batch.ipfs_hash:
                files.append({
                    "id": f"rep-{batch.id}",
                    "name": f"Quality_Assurance_Report_{batch.batch_number}.pdf",
                    "category": "report",
                    "ipfs_hash": batch.ipfs_hash,
                    "batch_id": batch.id,
                    "batch_number": batch.batch_number,
                    "timestamp": batch.created_at.isoformat() if batch.created_at else None,
                    "size": "2.4 MB",
                })

        return files + IPFSController.uploaded_files
