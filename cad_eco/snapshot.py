import os
import shutil
import hashlib
from typing import List, Tuple

from cad_eco.models import SnapshotRecord

def compute_file_hash(file_path: str) -> str:
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def create_backup_snapshots(
    files_to_backup: List[str],
    run_id: str,
    cad_dir: str = "data/cad",
    output_dir: str = "output/runs"
) -> List[SnapshotRecord]:
    backup_dir = os.path.join(output_dir, run_id, "backup")
    os.makedirs(backup_dir, exist_ok=True)
    
    snapshots = []
    for file_name in files_to_backup:
        orig_path = os.path.join(cad_dir, file_name)
        if not os.path.exists(orig_path):
            continue
            
        dest_path = os.path.join(backup_dir, file_name)
        shutil.copy2(orig_path, dest_path)
        sha_before = compute_file_hash(orig_path)
        
        snap = SnapshotRecord(
            file_name=file_name,
            original_path=orig_path,
            backup_path=dest_path,
            sha256_before=sha_before
        )
        snapshots.append(snap)
        
    return snapshots

def update_post_change_hashes(
    snapshots: List[SnapshotRecord]
) -> List[SnapshotRecord]:
    for snap in snapshots:
        if os.path.exists(snap.original_path):
            snap.sha256_after = compute_file_hash(snap.original_path)
    return snapshots

def perform_rollback(
    snapshots: List[SnapshotRecord]
) -> Tuple[bool, List[SnapshotRecord]]:
    all_verified = True
    
    for snap in snapshots:
        if not os.path.exists(snap.backup_path):
            snap.verified = False
            all_verified = False
            continue
            
        # Restore backup to original path
        shutil.copy2(snap.backup_path, snap.original_path)
        
        # Verify SHA-256 hash of restored file
        restored_hash = compute_file_hash(snap.original_path)
        snap.rollback_sha256 = restored_hash
        snap.verified = (restored_hash == snap.sha256_before)
        
        if not snap.verified:
            all_verified = False
            
    return all_verified, snapshots
