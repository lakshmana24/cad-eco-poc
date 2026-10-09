import os
import shutil
import pytest

from cad_eco.snapshot import (
    create_backup_snapshots,
    update_post_change_hashes,
    perform_rollback,
    compute_file_hash
)

def test_snapshot_and_rollback(tmp_path):
    # Setup temporary files
    cad_dir = tmp_path / "cad"
    output_dir = tmp_path / "output"
    cad_dir.mkdir()
    output_dir.mkdir()
    
    file1 = cad_dir / "Bracket.FCStd"
    file1.write_text("Original CAD Content v1")
    
    run_id = "test_run_123"
    snapshots = create_backup_snapshots(["Bracket.FCStd"], run_id, str(cad_dir), str(output_dir))
    
    assert len(snapshots) == 1
    orig_hash = snapshots[0].sha256_before
    
    # Modify original file
    file1.write_text("MODIFIED CAD Content v2")
    snapshots = update_post_change_hashes(snapshots)
    assert snapshots[0].sha256_after != orig_hash
    
    # Perform rollback
    success, restored_snaps = perform_rollback(snapshots)
    assert success is True
    assert restored_snaps[0].verified is True
    assert file1.read_text() == "Original CAD Content v1"
    assert compute_file_hash(str(file1)) == orig_hash
