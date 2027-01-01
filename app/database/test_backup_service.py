import os
import sqlite3
from contextlib import closing
import pytest
from app.database import backup_service, db


def create_test_database(
    path,
    value,
    schema_version=db.CURRENT_SCHEMA_VERSION,
):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT)"
        )
        connection.execute(
            "CREATE TABLE schema_version (version INTEGER NOT NULL)"
        )
        connection.execute(
            "INSERT INTO schema_version (version) VALUES (?)",
            (schema_version,),
        )
        connection.execute(
            "CREATE TABLE test_data (value TEXT)"
        )
        connection.execute(
            "INSERT INTO test_data (value) VALUES (?)",
            (value,),
        )
        connection.commit()


def read_test_database(path):
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute(
            "SELECT value FROM test_data"
        ).fetchone()[0]


def read_test_database(path):
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT value FROM test_data"
        ).fetchone()[0]


def test_create_backup(tmp_path, monkeypatch):
    database_path = tmp_path / "my_desk.db"

    create_test_database(database_path, "original data")

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    backup_path = backup_service.create_backup()

    assert backup_path.exists()
    assert read_test_database(backup_path) == "original data"


def test_restore_backup_creates_safety_backup(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "my_desk.db"
    selected_backup = tmp_path / "selected_backup.db"

    create_test_database(database_path, "current data")
    create_test_database(selected_backup, "backup data")

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    safety_backup = backup_service.restore_backup(
        selected_backup
    )

    assert database_path.exists()
    assert read_test_database(database_path) == "backup data"

    assert safety_backup.exists()
    assert read_test_database(safety_backup) == "current data"


def test_restore_backup_rejects_empty_file(tmp_path, monkeypatch):
    database_path = tmp_path / "my_desk.db"
    empty_backup = tmp_path / "empty_backup.db"

    create_test_database(database_path, "current data")
    empty_backup.write_bytes(b"")

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    with pytest.raises(ValueError):
        backup_service.restore_backup(empty_backup)

    assert read_test_database(database_path) == "current data"


def test_restore_backup_rejects_random_file(tmp_path, monkeypatch):
    database_path = tmp_path / "my_desk.db"
    random_file = tmp_path / "random.txt"

    create_test_database(database_path, "current data")
    random_file.write_bytes(b"not a valid sqlite database")

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        backup_service.restore_backup(random_file)

    assert read_test_database(database_path) == "current data"


def test_restore_backup_rejects_missing_my_desk_tables(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "my_desk.db"
    unrelated_db = tmp_path / "unrelated.db"

    create_test_database(database_path, "current data")
    with closing(sqlite3.connect(unrelated_db)) as connection:
        connection.execute("CREATE TABLE unrelated (id INTEGER)")
        connection.commit()

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    with pytest.raises(ValueError):
        backup_service.restore_backup(unrelated_db)

    assert read_test_database(database_path) == "current data"


def test_restore_backup_rejects_newer_schema_version(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "my_desk.db"
    newer_backup = tmp_path / "newer_backup.db"

    create_test_database(database_path, "current data")
    create_test_database(
        newer_backup,
        "future data",
        schema_version=db.CURRENT_SCHEMA_VERSION + 1,
    )

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    with pytest.raises(ValueError):
        backup_service.restore_backup(newer_backup)

    assert read_test_database(database_path) == "current data"


def test_create_startup_backup_keeps_at_most_one_per_day(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "my_desk.db"

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    # First run before database exists does nothing safely.
    assert backup_service.create_startup_backup() is None

    create_test_database(database_path, "original data")

    first_backup = backup_service.create_startup_backup()
    second_backup = backup_service.create_startup_backup()

    assert first_backup is not None
    assert first_backup.exists()
    assert second_backup is None

    backup_files = list((tmp_path / "backups").glob("my_desk_backup_*.db"))
    assert len(backup_files) == 1


def test_cleanup_old_backups_keeps_only_newest_ten(
    tmp_path, monkeypatch
):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    database_path = tmp_path / "my_desk.db"

    create_test_database(database_path, "current data")

    monkeypatch.setattr(
        backup_service, "DATABASE_PATH", database_path
    )
    monkeypatch.setattr(
        backup_service, "DATA_DIR", tmp_path
    )

    base_time = 1_700_000_000
    for day in range(1, 15):
        backup_path = (
            backup_dir / f"my_desk_backup_202612{day:02d}_100000_000000.db"
        )
        backup_path.write_bytes(b"backup")
        os.utime(backup_path, (base_time + day, base_time + day))

    deleted = backup_service.cleanup_old_backups()

    assert len(deleted) == 4

    remaining = sorted(
        path.name for path in backup_dir.glob("my_desk_backup_*.db")
    )
    expected = [
        f"my_desk_backup_202612{day:02d}_100000_000000.db"
        for day in range(5, 15)
    ]
    assert remaining == expected

    # Creating today's startup backup also keeps total capped at 10.
    startup_backup = backup_service.create_startup_backup()
    assert startup_backup is not None

    remaining_after_startup = sorted(
        path.name for path in backup_dir.glob("my_desk_backup_*.db")
    )
    assert len(remaining_after_startup) == 10
    assert startup_backup.name in remaining_after_startup
    assert "my_desk_backup_20261205_100000_000000.db" not in remaining_after_startup