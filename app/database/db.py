
from contextlib import contextmanager
import sqlite3
from pathlib import Path
import sys
import os


PROJECT_ROOT = Path(__file__).resolve().parents[2]

if getattr(sys, "frozen", False):
    DATA_DIR = Path(os.environ["LOCALAPPDATA"]) / "MY_DESK"
else:
    DATA_DIR = PROJECT_ROOT / "data"

DATABASE_PATH = DATA_DIR / "my_desk.db"
CURRENT_SCHEMA_VERSION = 8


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


        if current_version < 4:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS student_attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    student_id INTEGER NOT NULL,

                    attendance_date TEXT NOT NULL,

                    status TEXT NOT NULL
                        CHECK (
                            status IN ('present', 'absent', 'leave')
                        ),

                    notes TEXT,

                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (student_id)
                        REFERENCES students(id) ON DELETE RESTRICT,

                    UNIQUE (student_id, attendance_date)
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_student_attendance_date
                ON student_attendance(attendance_date)
            """)

            connection.execute(
                "UPDATE schema_version SET version = 4"
            )

        if current_version < 5:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1
                        CHECK (is_active IN (0, 1)),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS batch_working_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                        CHECK (weekday BETWEEN 0 AND 6),

                    FOREIGN KEY (batch_id)
                        REFERENCES batches(id) ON DELETE CASCADE,

                    UNIQUE (batch_id, weekday)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT,

                    FOREIGN KEY (student_id)
                        REFERENCES students(id) ON DELETE RESTRICT,

                    FOREIGN KEY (batch_id)
                        REFERENCES batches(id) ON DELETE RESTRICT,

                    CHECK (
                        end_date IS NULL
                        OR end_date > start_date
                    )
                )
            """)

            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_student_one_current_batch
                ON student_batch_history(student_id)
                WHERE end_date IS NULL
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_student_batch_history_dates
                ON student_batch_history(
                    student_id,
                    start_date,
                    end_date
                )
            """)

            connection.execute(
                "UPDATE schema_version SET version = 5"
            )

        if current_version < 6:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS batch_schedule_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT,

                    FOREIGN KEY (batch_id)
                        REFERENCES batches(id) ON DELETE RESTRICT,

                    CHECK (
                        end_date IS NULL
                        OR end_date > start_date
                    )
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS batch_schedule_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                        CHECK (weekday BETWEEN 0 AND 6),

                    FOREIGN KEY (period_id)
                        REFERENCES batch_schedule_periods(id)
                        ON DELETE CASCADE,

                    UNIQUE (period_id, weekday)
                )
            """)

            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_batch_one_current_schedule
                ON batch_schedule_periods(batch_id)
                WHERE end_date IS NULL
            """)

            # Preserve schedules of any batches already created.
            connection.execute("""
                INSERT INTO batch_schedule_periods (
                    batch_id,
                    start_date
                )
                SELECT
                    b.id,
                    DATE(b.created_at)
                FROM batches b
                WHERE EXISTS (
                    SELECT 1
                    FROM batch_working_days w
                    WHERE w.batch_id = b.id
                )
            """)

            connection.execute("""
                INSERT INTO batch_schedule_days (
                    period_id,
                    weekday
                )
                SELECT
                    p.id,
                    w.weekday
                FROM batch_schedule_periods p
                JOIN batch_working_days w
                    ON w.batch_id = p.batch_id
            """)

            connection.execute(
                "UPDATE schema_version SET version = 6"
            )


        if current_version < 7:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    cancellation_type TEXT NOT NULL
                        CHECK (
                            cancellation_type IN (
                                'holiday',
                                'teacher_leave',
                                'batch_cancelled'
                            )
                        ),

                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,

                    batch_id INTEGER,

                    reason TEXT,

                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (batch_id)
                        REFERENCES batches(id)
                        ON DELETE RESTRICT,

                    CHECK (end_date >= start_date),

                    CHECK (
                        (
                            cancellation_type IN (
                                'holiday',
                                'teacher_leave'
                            )
                            AND batch_id IS NULL
                        )
                        OR
                        (
                            cancellation_type = 'batch_cancelled'
                            AND batch_id IS NOT NULL
                        )
                    )
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_class_cancellations_dates
                ON class_cancellations(start_date, end_date)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_class_cancellations_batch_dates
                ON class_cancellations(
                    batch_id,
                    start_date,
                    end_date
                )
            """)

            connection.execute(
                "UPDATE schema_version SET version = 7"
            )


        if current_version < 8:

            # Finance Manager accounts.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS finance_accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    account_name TEXT NOT NULL,

                    account_type TEXT NOT NULL
                        CHECK (
                            account_type IN ('cash', 'bank')
                        ),

                    opening_balance INTEGER NOT NULL DEFAULT 0
                        CHECK (opening_balance >= 0),

                    is_active INTEGER NOT NULL DEFAULT 1
                        CHECK (is_active IN (0, 1)),

                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Transfers between financial accounts.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS finance_account_transfers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    from_account_id INTEGER NOT NULL,
                    to_account_id INTEGER NOT NULL,

                    amount INTEGER NOT NULL
                        CHECK (amount > 0),

                    transfer_date TEXT NOT NULL,

                    description TEXT,

                    is_deleted INTEGER NOT NULL DEFAULT 0
                        CHECK (is_deleted IN (0, 1)),

                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (from_account_id)
                        REFERENCES finance_accounts(id)
                        ON DELETE RESTRICT,

                    FOREIGN KEY (to_account_id)
                        REFERENCES finance_accounts(id)
                        ON DELETE RESTRICT,

                    CHECK (from_account_id != to_account_id)
                )
            """)


            # Link income and expense transactions to accounts.
            existing_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(finance_transactions)"
                ).fetchall()
            }

            if "account_id" not in existing_columns:
                connection.execute("""
                    ALTER TABLE finance_transactions
                    ADD COLUMN account_id INTEGER
                    REFERENCES finance_accounts(id)
                    ON DELETE RESTRICT
                """)

            if "is_deleted" not in existing_columns:
                connection.execute("""
                    ALTER TABLE finance_transactions
                    ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0
                    CHECK (is_deleted IN (0, 1))
                """)

            # Individual investment holdings.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS finance_investments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    investment_type TEXT NOT NULL
                        CHECK (
                            investment_type IN (
                                'stocks',
                                'mutual_funds',
                                'fixed_deposit',
                                'other'
                            )
                        ),

                    investment_name TEXT NOT NULL,

                    description TEXT,

                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Purchase and sale history for investments.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS finance_investment_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    investment_id INTEGER NOT NULL,
                    account_id INTEGER NOT NULL,

                    transaction_type TEXT NOT NULL
                        CHECK (
                            transaction_type IN ('purchase', 'sale')
                        ),

                    quantity REAL NOT NULL
                        CHECK (quantity > 0),

                    amount INTEGER NOT NULL
                        CHECK (amount > 0),

                    realized_profit_loss INTEGER NOT NULL DEFAULT 0,

                    transaction_date TEXT NOT NULL,

                    description TEXT,

                    is_deleted INTEGER NOT NULL DEFAULT 0
                        CHECK (is_deleted IN (0, 1)),

                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (investment_id)
                        REFERENCES finance_investments(id)
                        ON DELETE RESTRICT,

                    FOREIGN KEY (account_id)
                        REFERENCES finance_accounts(id)
                        ON DELETE RESTRICT,

                    CHECK (
                        transaction_type = 'sale'
                        OR realized_profit_loss = 0
                    )
                )
            """)

            # Manual investment valuation history.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS finance_investment_valuations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    investment_id INTEGER NOT NULL,

                    current_value INTEGER NOT NULL
                        CHECK (current_value >= 0),

                    valuation_date TEXT NOT NULL,

                    notes TEXT,

                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (investment_id)
                        REFERENCES finance_investments(id)
                        ON DELETE RESTRICT
                )
            """)

            connection.execute(
                "UPDATE schema_version SET version = 8"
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
