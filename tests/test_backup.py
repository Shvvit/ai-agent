from __future__ import annotations

import os
import sqlite3
from contextlib import closing

import pytest

from storage.backup import BackupError, create_backup, restore_backup


def _database(path, value):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE sample(value TEXT)")
        db.execute("INSERT INTO sample VALUES (?)", (value,))
        db.commit()


def test_backup_is_consistent_and_restorable(tmp_path):
    original = tmp_path / "astra.db"
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    _database(original, "before")
    assert create_backup(original, backup) == backup
    _database(restored, "placeholder")
    restore_backup(backup, restored)
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "before"


def test_backup_and_restore_escape_reserved_uri_path_characters(tmp_path):
    # '#' and '%' are legal on Windows and must be escaped in SQLite file URIs.
    original = tmp_path / "astra # 100%.db"
    backup = tmp_path / "backup # 100%.db"
    restored = tmp_path / "restored # 100%.db"
    _database(original, "path-safe")
    _database(restored, "placeholder")

    assert create_backup(original, backup) == backup
    assert restore_backup(backup, restored) == restored

    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "path-safe"


def test_backup_rejects_same_source_and_target(tmp_path):
    database = tmp_path / "astra.db"
    _database(database, "data")
    with pytest.raises(ValueError):
        create_backup(database, database)
    with pytest.raises(ValueError):
        restore_backup(database, database)


def test_restore_rejects_corrupt_backup(tmp_path):
    backup = tmp_path / "bad.db"
    backup.write_bytes(b"not sqlite")
    with pytest.raises(BackupError):
        restore_backup(backup, tmp_path / "target.db")


def test_restore_refuses_target_with_sqlite_sidecars(tmp_path):
    backup = tmp_path / "backup.db"
    target = tmp_path / "target.db"
    _database(backup, "backup")
    _database(target, "live")
    sidecar = tmp_path / "target.db-wal"
    sidecar.write_bytes(b"uncheckpointed state")

    with pytest.raises(BackupError, match="sidecar"):
        restore_backup(backup, target)

    assert sidecar.read_bytes() == b"uncheckpointed state"
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "live"


def test_private_directory_backup_is_verified_and_excludes_symlinks(tmp_path):
    import zipfile
    from storage.backup import create_directory_backup

    source = tmp_path / "order_uploads"
    source.mkdir()
    (source / "nested").mkdir()
    (source / "nested" / "reference.webp").write_bytes(b"image-data")
    archive_path = create_directory_backup(source, tmp_path / "uploads.zip")
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None
        assert archive.namelist() == ["nested/reference.webp"]
        assert archive.read("nested/reference.webp") == b"image-data"


def test_private_directory_backup_rejects_symlink_and_size_overflow(tmp_path):
    from storage.backup import create_directory_backup

    source = tmp_path / "uploads"
    source.mkdir()
    target = tmp_path / "outside.txt"
    target.write_text("private")
    link = source / "link.txt"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are unavailable for this account/platform.")
    with pytest.raises(BackupError, match="symbolicznych"):
        create_directory_backup(source, tmp_path / "bad.zip")
    link.unlink()
    (source / "large.bin").write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    with pytest.raises(BackupError, match="limity"):
        create_directory_backup(source, tmp_path / "large.zip")


@pytest.mark.skipif(os.name == "nt", reason="Windows does not permit backslashes in filenames.")
def test_private_directory_backup_rejects_windows_separator_filename(tmp_path):
    from storage.backup import create_directory_backup

    source = tmp_path / "uploads"
    source.mkdir()
    (source / r"..\\escape.txt").write_text("private", encoding="utf-8")
    archive = tmp_path / "unsafe.zip"
    with pytest.raises(BackupError, match="niebezpieczną ścieżkę"):
        create_directory_backup(source, archive)
    assert not archive.exists()


def test_private_directory_backup_restores_atomically(tmp_path):
    from storage.backup import create_directory_backup, restore_directory_backup

    source = tmp_path / "source"
    source.mkdir()
    (source / "nested").mkdir()
    (source / "nested" / "reference.jpg").write_bytes(b"reference-bytes")
    archive = create_directory_backup(source, tmp_path / "uploads.zip")
    destination = tmp_path / "order_uploads"
    destination.mkdir()
    (destination / "old.txt").write_text("old")
    assert restore_directory_backup(archive, destination) == destination
    assert not (destination / "old.txt").exists()
    assert (destination / "nested" / "reference.jpg").read_bytes() == b"reference-bytes"


def test_private_directory_restore_rejects_zip_slip_and_preserves_target(tmp_path):
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "malicious.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("../escape.txt", b"no")
    destination = tmp_path / "uploads"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep")
    with pytest.raises(BackupError):
        restore_directory_backup(archive, destination)
    assert (destination / "keep.txt").read_text() == "keep"
    assert not (tmp_path / "escape.txt").exists()


def test_private_directory_restore_enforces_limits(tmp_path):
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "large.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("large.bin", b"x" * 32)
    with pytest.raises(BackupError, match="zbyt duży"):
        restore_directory_backup(archive, tmp_path / "uploads", max_file_bytes=16)

def test_private_directory_restore_rejects_symlink_entries(tmp_path):
    import stat
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "symlink.zip"
    entry = zipfile.ZipInfo("link")
    entry.create_system = 3
    entry.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr(entry, "../../outside")
    with pytest.raises(BackupError):
        restore_directory_backup(archive, tmp_path / "uploads")
    assert not (tmp_path / "outside").exists()

def test_private_directory_restore_rejects_windows_and_duplicate_paths(tmp_path):
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("C:/escape.txt", b"bad")
    with pytest.raises(BackupError):
        restore_directory_backup(archive, tmp_path / "uploads")

    duplicate = tmp_path / "duplicate.zip"
    with pytest.warns(UserWarning, match="Duplicate name"):
        with zipfile.ZipFile(duplicate, "w") as stream:
            stream.writestr("same.txt", b"one")
            stream.writestr("same.txt", b"two")
    with pytest.raises(BackupError, match="zduplikowane"):
        restore_directory_backup(duplicate, tmp_path / "uploads")

def test_private_directory_restore_enforces_total_size_and_rejects_root_target(tmp_path):
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "two-files.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("one.bin", b"12345678")
        stream.writestr("two.bin", b"abcdefgh")
    with pytest.raises(BackupError, match="całkowitego rozmiaru"):
        restore_directory_backup(archive, tmp_path / "uploads", max_total_bytes=12)
    with pytest.raises(ValueError, match="konkretny katalog"):
        restore_directory_backup(archive, tmp_path / "..")

def test_private_directory_backup_and_restore_reject_symlink_sources(tmp_path):
    from storage.backup import create_directory_backup, restore_directory_backup

    real = tmp_path / "real"
    real.mkdir()
    (real / "file.txt").write_text("private")
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(real, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are unavailable for this account/platform.")
    with pytest.raises(BackupError, match="dowiązaniem symbolicznym"):
        create_directory_backup(alias, tmp_path / "backup.zip")

    archive = create_directory_backup(real, tmp_path / "valid.zip")
    archive_alias = tmp_path / "alias.zip"
    try:
        archive_alias.symlink_to(archive)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks are unavailable for this account/platform.")
    with pytest.raises(BackupError, match="dowiązaniem symbolicznym"):
        restore_directory_backup(archive_alias, tmp_path / "restored")


def test_sqlite_backup_rejects_symlink_source_and_destination(tmp_path):
    from storage.backup import create_backup

    real = tmp_path / "real.db"
    _database(real, "private")
    source_link = tmp_path / "source-link.db"
    destination_link = tmp_path / "destination-link.db"
    try:
        source_link.symlink_to(real)
        destination_link.symlink_to(real)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks are unavailable for this account/platform.")

    with pytest.raises(BackupError, match="dowiązaniami symbolicznymi"):
        create_backup(source_link, tmp_path / "backup.db")
    with pytest.raises(BackupError, match="dowiązaniami symbolicznymi"):
        create_backup(real, destination_link)
    with closing(sqlite3.connect(real)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "private"


def test_sqlite_restore_rejects_symlink_source_and_target(tmp_path):
    from storage.backup import restore_backup

    backup = tmp_path / "backup.db"
    target = tmp_path / "target.db"
    _database(backup, "backup")
    _database(target, "keep")
    source_link = tmp_path / "backup-link.db"
    target_link = tmp_path / "target-link.db"
    try:
        source_link.symlink_to(backup)
        target_link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks are unavailable for this account/platform.")

    with pytest.raises(BackupError, match="dowiązaniami symbolicznymi"):
        restore_backup(source_link, tmp_path / "restored.db")
    with pytest.raises(BackupError, match="dowiązaniami symbolicznymi"):
        restore_backup(backup, target_link)
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "keep"


def test_directory_backup_rejects_symlink_destination(tmp_path):
    from storage.backup import create_directory_backup

    source = tmp_path / "uploads"
    source.mkdir()
    (source / "file.txt").write_text("private")
    real_target = tmp_path / "real.zip"
    real_target.write_bytes(b"keep")
    link = tmp_path / "alias.zip"
    try:
        link.symlink_to(real_target)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks are unavailable for this account/platform.")

    with pytest.raises(BackupError, match="dowiązaniem symbolicznym"):
        create_directory_backup(source, link)
    assert real_target.read_bytes() == b"keep"


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits are not portable.")
def test_directory_backup_publishes_private_archive_permissions(tmp_path):
    import stat
    from storage.backup import create_directory_backup

    source = tmp_path / "source"
    source.mkdir()
    (source / "file.txt").write_text("private")
    archive = create_directory_backup(source, tmp_path / "private.zip")
    assert stat.S_IMODE(archive.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits are not portable.")
def test_directory_restore_publishes_private_directory_permissions(tmp_path):
    import stat
    from storage.backup import create_directory_backup, restore_directory_backup

    source = tmp_path / "source"
    source.mkdir()
    (source / "file.txt").write_text("private")
    archive = create_directory_backup(source, tmp_path / "private.zip")
    destination = tmp_path / "restored"
    restore_directory_backup(archive, destination)
    assert stat.S_IMODE(destination.stat().st_mode) == 0o700
    assert stat.S_IMODE((destination / "file.txt").stat().st_mode) == 0o600


def test_private_directory_backup_rejects_non_regular_entries(tmp_path):
    import os
    from storage.backup import BackupError, create_directory_backup

    source = tmp_path / "uploads"
    source.mkdir()
    fifo = source / "named-pipe"
    if not hasattr(os, "mkfifo"):
        pytest.skip("Named pipes are unavailable on this platform.")
    os.mkfifo(fifo)
    with pytest.raises(BackupError, match="plik specjalny"):
        create_directory_backup(source, tmp_path / "backup.zip")


@pytest.mark.parametrize("entry_name", [
    "CON", "con.txt", "nested/PRN.css", "AUX.data", "nul.log",
    "COM1", "com9.txt", "LPT1.csv", "lpt9.bin",
    "COM¹.txt", "com²", "LPT³.log", "CONIN$", "CONOUT$.txt",
    "nested/file.txt:alternate-stream", "trailing./file.txt", "space /file.txt",
    "nested//file.txt", "nested/./file.txt", "nested/../escape.txt",
    "control\x01name.txt",
])
def test_private_directory_restore_rejects_nonportable_windows_paths(tmp_path, entry_name):
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "nonportable.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr(entry_name, b"unsafe")
    destination = tmp_path / "uploads"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(BackupError, match="niedozwoloną ścieżkę"):
        restore_directory_backup(archive, destination)
    assert (destination / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_private_directory_restore_rejects_casefolded_path_collisions(tmp_path):
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "case-collision.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("Assets/Logo.svg", b"first")
        stream.writestr("assets/logo.SVG", b"second")
    destination = tmp_path / "uploads"
    with pytest.raises(BackupError, match="zduplikowane"):
        restore_directory_backup(archive, destination)
    assert not destination.exists()


@pytest.mark.skipif(os.name == "nt", reason="Windows does not permit reserved device filenames.")
@pytest.mark.parametrize("filename", ["CON.txt", "PRN", "AUX.data", "COM1.log", "LPT¹.txt", "file:stream"])
def test_private_directory_backup_rejects_nonportable_windows_filenames(tmp_path, filename):
    from storage.backup import create_directory_backup

    source = tmp_path / "uploads"
    source.mkdir()
    (source / filename).write_text("unsafe", encoding="utf-8")
    archive = tmp_path / "unsafe.zip"
    with pytest.raises(BackupError, match="niebezpieczną ścieżkę"):
        create_directory_backup(source, archive)
    assert not archive.exists()



def test_private_directory_restore_rejects_unicode_normalization_collisions(tmp_path):
    import unicodedata
    import zipfile
    from storage.backup import restore_directory_backup

    composed = "café.txt"
    decomposed = unicodedata.normalize("NFD", composed)
    assert composed != decomposed
    archive = tmp_path / "unicode-collision.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr(composed, b"first")
        stream.writestr(decomposed, b"second")

    destination = tmp_path / "uploads"
    with pytest.raises(BackupError, match="zduplikowane"):
        restore_directory_backup(archive, destination)
    assert not destination.exists()


def test_archive_path_validator_rejects_unpaired_unicode_surrogate():
    from storage.backup import _safe_archive_name

    assert _safe_archive_name("valid/é.txt")
    assert not _safe_archive_name("invalid/\ud800.txt")


@pytest.mark.skipif(os.name == "nt", reason="Windows nie pozwala na równoległe nazwy różniące się wielkością liter.")
@pytest.mark.parametrize("names", [
    ("Logo.svg", "logo.SVG"),
    ("café.txt", "cafe\u0301.txt"),
])
def test_private_directory_backup_rejects_normalized_name_collisions(tmp_path, names):
    from storage.backup import create_directory_backup

    source = tmp_path / "uploads"
    source.mkdir()
    first, second = (source / name for name in names)
    first.write_text("first", encoding="utf-8")
    second.write_text("second", encoding="utf-8")
    if len(list(source.iterdir())) != 2:
        pytest.skip("System plików scala równoważne nazwy.")

    archive = tmp_path / "collision.zip"
    with pytest.raises(BackupError, match="kolizję nazw"):
        create_directory_backup(source, archive)
    assert not archive.exists()



def test_directory_restore_rejects_fifo_archive_without_blocking(tmp_path):
    import os
    import subprocess
    import sys

    if not hasattr(os, "mkfifo"):
        pytest.skip("Named pipes are unavailable on this platform.")
    archive = tmp_path / "archive.fifo"
    os.mkfifo(archive)
    destination = tmp_path / "uploads"
    code = (
        "from storage.backup import restore_directory_backup; "
        "from pathlib import Path; import sys; "
        "restore_directory_backup(Path(sys.argv[1]), Path(sys.argv[2]))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(archive), str(destination)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert "zwykłym plikiem" in result.stderr
    assert not destination.exists()


def test_directory_restore_enforces_archive_size_before_opening_zip(tmp_path):
    import zipfile
    from storage.backup import restore_directory_backup

    archive = tmp_path / "large-container.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("file.txt", b"small payload")
    destination = tmp_path / "uploads"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(BackupError, match="limit rozmiaru"):
        restore_directory_backup(archive, destination, max_archive_bytes=archive.stat().st_size - 1)
    assert (destination / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_directory_restore_rejects_archive_inside_replaced_target(tmp_path):
    import zipfile
    from storage.backup import restore_directory_backup

    destination = tmp_path / "uploads"
    destination.mkdir()
    archive = destination / "backup.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("restored.txt", b"restored")
    (destination / "keep.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(BackupError, match="wewnątrz przywracanego katalogu"):
        restore_directory_backup(archive, destination)
    assert archive.is_file()
    assert (destination / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_full_local_restore_rehearsal_preserves_proposal_decisions_and_scope_revisions(tmp_path):
    from business.pipeline import BusinessPipeline
    from business.proposals import ProposalManager
    from storage.backup import create_directory_backup, restore_directory_backup

    database = tmp_path / "source" / "astra.db"
    workspace = tmp_path / "source" / "workspace"
    database.parent.mkdir(parents=True)
    business = BusinessPipeline(database, workspace=workspace)
    lead_id = business.add_lead("Restore rehearsal", "Static application")
    proposals = ProposalManager(database, workspace=workspace)
    original_id, original_artifact = proposals.create(
        lead_id, title="Offer v1", scope="Approved scope v1",
        deliverables="Static application v1", price_minor=25000,
    )
    proposals.update_status(original_id, "approved", confirmation="APPROVE")
    revision_id, revision_artifact = proposals.create_revision(
        original_id, change_summary="Rehearsal: one additional page",
        title="Offer v2", scope="Approved scope v2",
        deliverables="Static application v2", price_minor=30000,
    )

    database_backup = create_backup(database, tmp_path / "backup" / "astra.db")
    workspace_backup = create_directory_backup(workspace, tmp_path / "backup" / "workspace.zip")
    restored_database = tmp_path / "restored" / "astra.db"
    restored_workspace = tmp_path / "restored" / "workspace"
    restore_backup(database_backup, restored_database)
    restore_directory_backup(workspace_backup, restored_workspace)

    restored = ProposalManager(restored_database, workspace=restored_workspace)
    assert restored.verify_decision(original_id) is True
    assert restored.get(original_id)["scope"] == "Approved scope v1"
    assert restored.get(original_id)["status"] == "approved"
    assert restored.get(revision_id)["scope"] == "Approved scope v2"
    assert restored.get(revision_id)["status"] == "draft"
    revisions = restored.list_revisions(original_id)
    assert len(revisions) == 1
    assert revisions[0]["new_proposal_id"] == revision_id
    assert (restored_workspace / original_artifact).is_file()
    assert (restored_workspace / revision_artifact).is_file()

    with closing(sqlite3.connect(restored_database)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute(
            "SELECT COUNT(*) FROM lead_events WHERE lead_id=? AND event_type='proposal.approved'",
            (lead_id,),
        ).fetchone()[0] == 1
