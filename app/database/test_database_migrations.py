from app.database import db


def test_initialize_database_creates_latest_schema(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "test_my_desk.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()

    with db.get_connection() as connection:
        version = connection.execute(
            "SELECT MAX(version) FROM schema_version"
        ).fetchone()[0]

        tables = {
            row["name"]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

    assert version == 8
    assert "students" in tables
    assert "finance_transactions" in tables
    assert "class_cancellations" in tables

def test_initialize_database_preserves_existing_data(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "test_my_desk.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO students (
                name,
                joining_date
            )
            VALUES (?, ?)
            """,
            ("Test Student", "2026-01-01"),
        )

    db.initialize_database()

    with db.get_connection() as connection:
        student = connection.execute(
            "SELECT name FROM students"
        ).fetchone()

    assert student["name"] == "Test Student"

def test_initialize_database_upgrades_version_6_to_7(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "test_my_desk.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()

    with db.get_connection() as connection:
        connection.execute(
            "INSERT INTO students (name, joining_date) VALUES (?, ?)",
            ("Upgrade Test Student", "2026-01-01"),
        )

        connection.execute(
            "UPDATE schema_version SET version = 6"
        )

        connection.execute("DROP TABLE class_cancellations")

    db.initialize_database()

    with db.get_connection() as connection:
        version = connection.execute(
            "SELECT MAX(version) FROM schema_version"
        ).fetchone()[0]

        student = connection.execute(
            "SELECT name FROM students"
        ).fetchone()

        cancellation_table = connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            AND name = 'class_cancellations'
            """
        ).fetchone()

    assert version == 8
    assert student["name"] == "Upgrade Test Student"
    assert cancellation_table is not None


def test_initialize_database_upgrades_version_7_to_8(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "test_my_desk.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO students (name, joining_date)
            VALUES (?, ?)
            """,
            ("Finance Migration Student", "2026-01-01"),
        )

        connection.execute(
            "UPDATE schema_version SET version = 7"
        )

    db.initialize_database()

    with db.get_connection() as connection:
        version = connection.execute(
            "SELECT MAX(version) FROM schema_version"
        ).fetchone()[0]

        student = connection.execute(
            "SELECT name FROM students"
        ).fetchone()

        tables = {
            row["name"]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

    assert version == 8
    assert student["name"] == "Finance Migration Student"
    assert "finance_accounts" in tables
    assert "finance_account_transfers" in tables
    assert "finance_investments" in tables

