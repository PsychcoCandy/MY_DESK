import sqlite3
from contextlib import closing
from app.database import backup_service


def create_test_database(path, value):
    with closing(sqlite3.connect(path)) as connection:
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