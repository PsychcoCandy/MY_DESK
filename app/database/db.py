
from contextlib import contextmanager
import sqlite3
from pathlib import Path


# Project root: MY_DESK/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Database location: MY_DESK/data/my_desk.db
DATA_DIR = PROJECT_ROOT / "data"
DATABASE_PATH = DATA_DIR / "my_desk.db"


@contextmanager
def get_connection():
    """Provide a database connection and always close it."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    """Create tables and apply database schema migrations."""

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                class_name TEXT,
                school TEXT,
                subjects TEXT,
                phone TEXT,
                monthly_fee INTEGER NOT NULL DEFAULT 0,
                joining_date TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS student_subjects (
                student_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                PRIMARY KEY (student_id, subject_id),
                FOREIGN KEY (student_id)
                    REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY (subject_id)
                    REFERENCES subjects(id) ON DELETE RESTRICT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tuition_payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                fee_month TEXT NOT NULL,
                amount INTEGER NOT NULL CHECK (amount > 0),
                payment_date TEXT NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (student_id)
                    REFERENCES students(id) ON DELETE RESTRICT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tuition_fee_dues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                fee_month TEXT NOT NULL,
                amount_due INTEGER NOT NULL CHECK (amount_due >= 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (student_id)
                    REFERENCES students(id) ON DELETE RESTRICT,
                UNIQUE (student_id, fee_month)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS finance_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_type TEXT NOT NULL
                    CHECK (transaction_type IN ('income', 'expense')),
                amount INTEGER NOT NULL CHECK (amount > 0),
                category TEXT NOT NULL,
                description TEXT,
                transaction_date TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS student_fee_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                monthly_fee INTEGER NOT NULL CHECK (monthly_fee >= 0),
                effective_from TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (student_id)
                    REFERENCES students(id) ON DELETE RESTRICT,
                UNIQUE (student_id, effective_from)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER NOT NULL
            )
        """)

        connection.execute("""
            INSERT INTO schema_version (version)
            SELECT 2
            WHERE NOT EXISTS (
                SELECT 1 FROM schema_version
            )
        """)

        current_version = connection.execute(
            "SELECT MAX(version) FROM schema_version"
        ).fetchone()[0]

        if current_version < 2:
            connection.execute(
                "UPDATE schema_version SET version = 2"
            )

        if current_version < 3:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS tuition_payment_allocations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    payment_id INTEGER NOT NULL,
                    due_id INTEGER NOT NULL,
                    amount_allocated INTEGER NOT NULL
                        CHECK (amount_allocated > 0),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (payment_id)
                        REFERENCES tuition_payments(id) ON DELETE RESTRICT,

                    FOREIGN KEY (due_id)
                        REFERENCES tuition_fee_dues(id) ON DELETE RESTRICT,

                    UNIQUE (payment_id, due_id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS tuition_fee_waivers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    due_id INTEGER NOT NULL,
                    amount_waived INTEGER NOT NULL
                        CHECK (amount_waived > 0),
                    reason TEXT,
                    waived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (due_id)
                        REFERENCES tuition_fee_dues(id) ON DELETE RESTRICT
                )
            """)

            connection.execute(
                "UPDATE schema_version SET version = 3"
            )


def check_database():
    """Return the names of all database tables."""

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """).fetchall()

    return [row["name"] for row in rows]
