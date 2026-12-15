
import sqlite3
import os
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .db import DATABASE_PATH, DATA_DIR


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

    if not backup_path.exists():
        raise FileNotFoundError("Selected backup file was not found.")

    if backup_path.resolve() == DATABASE_PATH.resolve():
        raise ValueError("Cannot restore the live database as a backup.")

    # Validate the selected backup.
    with closing(sqlite3.connect(backup_path)) as connection:
        result = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if result[0] != "ok":
            raise sqlite3.DatabaseError(
                "Selected backup is damaged."
            )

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
