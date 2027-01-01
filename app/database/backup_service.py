
import sqlite3
import os
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .db import CURRENT_SCHEMA_VERSION, DATABASE_PATH, DATA_DIR

MAX_AUTOMATIC_BACKUPS = 10


def cleanup_old_backups(max_backups=MAX_AUTOMATIC_BACKUPS):
    """Delete old backup files, keeping only the newest max_backups."""

    backup_dir = DATA_DIR / "backups"
    if not backup_dir.exists():
        return []

    backups = sorted(
        backup_dir.glob("my_desk_backup_*.db"),
        key=lambda path: (path.stat().st_mtime_ns, path.name),
        reverse=True,
    )

    deleted = []
    for old_backup in backups[max_backups:]:
        old_backup.unlink()
        deleted.append(old_backup)

    return deleted


def create_startup_backup():
    """
    Create at most one automatic backup per day at app startup
    and delete backups older than the newest 10.
    """

    if not DATABASE_PATH.exists() or DATABASE_PATH.stat().st_size == 0:
        return None

    backup_dir = DATA_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    today_prefix = f"my_desk_backup_{datetime.now().strftime('%Y%m%d')}_"
    existing_today = list(backup_dir.glob(f"{today_prefix}*.db"))

    backup_path = None
    if not existing_today:
        backup_path = create_backup()

    cleanup_old_backups(MAX_AUTOMATIC_BACKUPS)
    return backup_path


def _validate_my_desk_database(backup_path):
    """Ensure backup_path is a valid, compatible MY DESK database."""

    if not backup_path.exists() or not backup_path.is_file():
        raise FileNotFoundError("Selected backup file was not found.")

    if backup_path.stat().st_size == 0:
        raise ValueError(
            "Selected backup file is empty and is not a valid MY DESK database."
        )

    with closing(sqlite3.connect(backup_path)) as connection:
        result = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if result is None or result[0] != "ok":
            raise sqlite3.DatabaseError(
                "Selected backup is damaged."
            )

        tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

        if "students" not in tables or "schema_version" not in tables:
            raise ValueError(
                "Selected file is not a valid MY DESK database."
            )

        version_row = connection.execute(
            "SELECT MAX(version) FROM schema_version"
        ).fetchone()
        backup_version = version_row[0] if version_row else None

        if isinstance(backup_version, bool) or not isinstance(
            backup_version, int
        ):
            raise ValueError(
                "Selected backup does not contain a valid schema version."
            )

        if backup_version > CURRENT_SCHEMA_VERSION:
            raise ValueError(
                "Selected backup was created by a newer version of MY DESK "
                "and cannot be restored."
            )


def create_backup():
    """Create and verify a safe SQLite database backup."""

    if not DATABASE_PATH.exists():
        raise FileNotFoundError("MY DESK database was not found.")

    backup_dir = DATA_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = backup_dir / f"my_desk_backup_{timestamp}.db"

    try:
        with closing(sqlite3.connect(DATABASE_PATH)) as source:
            with closing(sqlite3.connect(backup_path)) as destination:
                source.backup(destination)

                result = destination.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

                if result[0] != "ok":
                    raise sqlite3.DatabaseError(
                        "Backup integrity check failed."
                    )

        return backup_path

    except Exception:
        if backup_path.exists():
            backup_path.unlink()
        raise


def restore_backup(backup_path):
    """Safely restore a database from a verified backup."""

    backup_path = Path(backup_path)

    if not backup_path.exists() or not backup_path.is_file():
        raise FileNotFoundError("Selected backup file was not found.")

    if backup_path.resolve() == DATABASE_PATH.resolve():
        raise ValueError("Cannot restore the live database as a backup.")

    # Validate the selected backup.
    _validate_my_desk_database(backup_path)

    # Protect the current live database.
    safety_backup = create_backup()

    # Prepare the restored database separately.
    temp_path = DATA_DIR / "restore_temp.db"

    try:
        with closing(sqlite3.connect(backup_path)) as source:
            with closing(sqlite3.connect(temp_path)) as destination:
                source.backup(destination)

                result = destination.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

                if result[0] != "ok":
                    raise sqlite3.DatabaseError(
                        "Restored database integrity check failed."
                    )

        # Both connections are now closed.
        os.replace(temp_path, DATABASE_PATH)

        return safety_backup

    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise
