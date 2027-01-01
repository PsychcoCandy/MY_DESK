
import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

from app.database import db
from app import main as app_main
from app.modules.tuition import payment_service
from app.modules.tuition.payment_service import (
    generate_monthly_dues,
    generate_past_monthly_dues,
    get_payment_dashboard_data,
    record_payment,
    record_payment,
    repair_payment_allocations,
    get_student_fee_summary,
    list_student_fee_summaries,
    waive_monthly_fees,
    preview_missing_past_dues,
    preview_monthly_fee_waiver,
    list_student_payment_history
)

class MonthlyDuesTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    joining_date TEXT NOT NULL,
                    monthly_fee INTEGER NOT NULL DEFAULT 0,
                    is_active INTEGER DEFAULT 1
                );

                CREATE TABLE student_fee_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    monthly_fee INTEGER NOT NULL,
                    effective_from TEXT NOT NULL,
                    UNIQUE (student_id, effective_from),
                    FOREIGN KEY (student_id) REFERENCES students(id)
                );

                CREATE TABLE tuition_payment_allocations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    payment_id INTEGER NOT NULL,
                    due_id INTEGER NOT NULL,
                    amount_allocated INTEGER NOT NULL
                        CHECK (amount_allocated > 0),
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (payment_id)
                        REFERENCES tuition_payments(id),

                    FOREIGN KEY (due_id)
                        REFERENCES tuition_fee_dues(id),

                    UNIQUE (payment_id, due_id)
                );

                CREATE TABLE tuition_fee_waivers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    due_id INTEGER NOT NULL,
                    amount_waived INTEGER NOT NULL
                        CHECK (amount_waived > 0),
                    reason TEXT,
                    waived_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (due_id)
                        REFERENCES tuition_fee_dues(id)
                );

                CREATE TABLE tuition_fee_dues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    fee_month TEXT NOT NULL,
                    amount_due INTEGER NOT NULL,
                    UNIQUE (student_id, fee_month),
                    FOREIGN KEY (student_id) REFERENCES students(id)
                );


                CREATE TABLE tuition_payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    fee_month TEXT NOT NULL,
                    amount INTEGER NOT NULL CHECK (amount > 0),
                    payment_date TEXT NOT NULL,
                    notes TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (student_id) REFERENCES students(id)
                );

            """)
        self.connection_patch = patch(
            "app.modules.tuition.payment_service.get_connection",
            self._connection
        )
        self.connection_patch.start()

    def tearDown(self):
        self.connection_patch.stop()
        self.temp_dir.cleanup()

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(self.db_path)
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

    def add_student(
        self,
        name,
        joining_date,
        monthly_fee,
        effective_from,
        is_active=1
    ):
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO students (
                    name,
                    joining_date,
                    monthly_fee,
                    is_active
                )
                VALUES (?, ?, ?, ?)
                """,
                (name, joining_date, monthly_fee, is_active)
            )

            student_id = cursor.lastrowid

            connection.execute(
                """
                INSERT INTO student_fee_history (
                    student_id,
                    monthly_fee,
                    effective_from
                )
                VALUES (?, ?, ?)
                """,
                (student_id, monthly_fee, effective_from)
            )

        return student_id

    def test_generates_dues_for_active_students(self):
        self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        self.add_student(
            "Priya", "2026-11-01", 1000, "2026-11"
        )

        result = payment_service.generate_monthly_dues("2026-12")

        self.assertEqual(result, 2)

        with self._connection() as connection:
            rows = connection.execute(
                "SELECT amount_due FROM tuition_fee_dues"
            ).fetchall()

        self.assertEqual(
            sorted(row["amount_due"] for row in rows),
            [800, 1000]
        )

    def test_does_not_generate_dues_for_inactive_students(self):
        self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11",
            is_active=0
        )

        result = payment_service.generate_monthly_dues("2026-12")

        self.assertEqual(result, 0)

    def test_does_not_charge_before_joining_month(self):
        self.add_student(
            "Rahul", "2027-01-15", 800, "2027-01"
        )

        result = payment_service.generate_monthly_dues("2026-12")

        self.assertEqual(result, 0)

    def test_uses_historical_monthly_fee(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_fee_history (
                    student_id,
                    monthly_fee,
                    effective_from
                )
                VALUES (?, ?, ?)
                """,
                (student_id, 1000, "2027-01")
            )

        payment_service.generate_monthly_dues("2026-12")
        payment_service.generate_monthly_dues("2027-01")

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT fee_month, amount_due
                FROM tuition_fee_dues
                ORDER BY fee_month
                """
            ).fetchall()

        self.assertEqual(
            [(row["fee_month"], row["amount_due"]) for row in rows],
            [("2026-12", 800), ("2027-01", 1000)]
        )

    def test_does_not_duplicate_existing_dues(self):
        self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        first = payment_service.generate_monthly_dues("2026-12")
        second = payment_service.generate_monthly_dues("2026-12")

        self.assertEqual(first, 1)
        self.assertEqual(second, 0)

    def test_generates_zero_fee_dues(self):
        self.add_student(
            "Rahul", "2026-11-01", 0, "2026-11"
        )

        result = payment_service.generate_monthly_dues("2026-12")

        self.assertEqual(result, 1)

        with self._connection() as connection:
            row = connection.execute(
                "SELECT amount_due FROM tuition_fee_dues"
            ).fetchone()

        self.assertEqual(row["amount_due"], 0)

    def test_rejects_invalid_month(self):
        with self.assertRaises(ValueError):
            payment_service.generate_monthly_dues("2026-13")



    def create_due(self, student_id, fee_month, amount_due):
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tuition_fee_dues (
                    student_id,
                    fee_month,
                    amount_due
                )
                VALUES (?, ?, ?)
                """,
                (student_id, fee_month, amount_due)
            )

            return cursor.lastrowid


    def create_payment(self, student_id, fee_month, amount):
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tuition_payments (
                    student_id,
                    fee_month,
                    amount,
                    payment_date
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    student_id,
                    fee_month,
                    amount,
                    f"{fee_month}-01"
                )
            )

            payment_id = cursor.lastrowid

            payment_service._reallocate_student_payments(
                connection,
                student_id
            )

            return payment_id



    def test_records_payment_successfully(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )
        self.create_due(student_id, "2026-12", 800)

        payment_id = payment_service.record_payment(
            student_id, 300,
            "2026-12-01", "First installment"
        )

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT amount, notes, payment_date
                FROM tuition_payments
                WHERE id = ?
                """,
                (payment_id,)
            ).fetchone()

        self.assertEqual(row["amount"], 300)
        self.assertEqual(row["notes"], "First installment")
        self.assertEqual(row["payment_date"], "2026-12-01")



    def test_allows_multiple_partial_payments(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )
        self.create_due(student_id, "2026-12", 800)

        payment_service.record_payment(student_id, 300)
        payment_service.record_payment(student_id, 200)

        with self._connection() as connection:
            total = connection.execute(
                """
                SELECT SUM(amount)
                FROM tuition_payments
                WHERE student_id = ?
                """,
                (student_id,)
            ).fetchone()[0]

            allocated = connection.execute(
                """
                SELECT SUM(a.amount_allocated)
                FROM tuition_payment_allocations a
                JOIN tuition_payments p ON p.id = a.payment_id
                WHERE p.student_id = ?
                """,
                (student_id,)
            ).fetchone()[0]

        self.assertEqual(total, 500)
        self.assertEqual(allocated, 500)


    def test_allows_payment_exceeding_balance_as_advance(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )
        self.create_due(student_id, "2026-12", 800)

        payment_id = payment_service.record_payment(
            student_id, 1100
        )

        with self._connection() as connection:
            allocated = connection.execute(
                """
                SELECT COALESCE(SUM(amount_allocated), 0)
                FROM tuition_payment_allocations
                WHERE payment_id = ?
                """,
                (payment_id,)
            ).fetchone()[0]

            received = connection.execute(
                """
                SELECT amount
                FROM tuition_payments
                WHERE id = ?
                """,
                (payment_id,)
            ).fetchone()["amount"]

        self.assertEqual(received, 1100)
        self.assertEqual(allocated, 800)
        self.assertEqual(received - allocated, 300)

    def test_rejects_zero_payment(self):
        with self.assertRaises(ValueError):
            payment_service.record_payment(
                1, "2026-12", 0
            )

    def test_rejects_negative_payment(self):
        with self.assertRaises(ValueError):
            payment_service.record_payment(
                1, "2026-12", -100
            )

    def test_rejects_invalid_payment_date(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )
        self.create_due(student_id, "2026-12", 800)

        with self.assertRaises(ValueError):
            payment_service.record_payment(
                student_id, "2026-12", 100, "invalid-date"
            )

    def test_rejects_payment_without_monthly_due(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        with self.assertRaises(ValueError):
            payment_service.record_payment(
                student_id, "2026-12", 100
            )


    def test_summary_for_student_with_no_dues(self):
        student_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )

        summary = get_student_fee_summary(student_id)

        self.assertEqual(summary["total_dues"], 0)
        self.assertEqual(summary["total_paid"], 0)
        self.assertEqual(summary["outstanding"], 0)
        self.assertEqual(summary["status"], "No dues")


    def test_summary_for_unpaid_student(self):
        student_id = self.add_student(
            "Bob", "2026-12-01", 1000, "2026-12"
        )
        self.create_due(student_id, "2026-12", 1000)

        summary = get_student_fee_summary(student_id)

        self.assertEqual(summary["total_dues"], 1000)
        self.assertEqual(summary["total_paid"], 0)
        self.assertEqual(summary["outstanding"], 1000)
        self.assertEqual(summary["status"], "Unpaid")


    def test_summary_for_partially_paid_student(self):
        student_id = self.add_student(
            "Charlie", "2026-12-01", 1000, "2026-12"
        )
        self.create_due(student_id, "2026-12", 1000)
        self.create_payment(student_id, "2026-12", 400)

        summary = get_student_fee_summary(student_id)

        self.assertEqual(summary["total_dues"], 1000)
        self.assertEqual(summary["total_paid"], 400)
        self.assertEqual(summary["outstanding"], 600)
        self.assertEqual(summary["status"], "Partial")


    def test_summary_for_fully_paid_student(self):
        student_id = self.add_student(
            "David", "2026-12-01", 1000, "2026-12"
        )
        self.create_due(student_id, "2026-12", 1000)
        self.create_payment(student_id, "2026-12", 1000)

        summary = get_student_fee_summary(student_id)

        self.assertEqual(summary["total_dues"], 1000)
        self.assertEqual(summary["total_paid"], 1000)
        self.assertEqual(summary["outstanding"], 0)
        self.assertEqual(summary["status"], "Paid")


    def test_summary_rejects_invalid_student_id(self):
        with self.assertRaises(ValueError):
            get_student_fee_summary(0)


    def test_summary_returns_none_for_missing_student(self):
        summary = get_student_fee_summary(999)

        self.assertIsNone(summary)


    def test_lists_all_student_fee_summaries(self):
        alice_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )
        bob_id = self.add_student(
            "Bob", "2026-12-01", 1500, "2026-12"
        )

        self.create_due(alice_id, "2026-12", 1000)
        self.create_payment(alice_id, "2026-12", 1000)
        self.create_due(bob_id, "2026-12", 1500)

        summaries = list_student_fee_summaries()

        self.assertEqual(len(summaries), 2)
        self.assertEqual(summaries[0]["name"], "Alice")
        self.assertEqual(summaries[0]["status"], "Paid")
        self.assertEqual(summaries[1]["name"], "Bob")
        self.assertEqual(summaries[1]["status"], "Unpaid")


    def test_includes_inactive_students(self):
        active_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )
        inactive_id = self.add_student(
            "Bob", "2026-12-01", 1000, "2026-12",
            is_active=0
        )

        self.create_due(inactive_id, "2026-12", 1000)

        summaries = list_student_fee_summaries()

        self.assertEqual(len(summaries), 2)
        self.assertTrue(summaries[0]["is_active"])
        self.assertFalse(summaries[1]["is_active"])
        self.assertEqual(summaries[1]["outstanding"], 1000)


    def test_returns_empty_list_when_no_students_exist(self):
        summaries = list_student_fee_summaries()

        self.assertEqual(summaries, [])


    def test_allocates_payments_oldest_month_first(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        self.create_due(student_id, "2026-11", 800)
        self.create_due(student_id, "2026-12", 1000)
        self.create_due(student_id, "2027-01", 1200)

        payment_id = self.record_test_payment(
            student_id, 2300
        )

        with self._connection() as connection:
            payment = connection.execute(
                "SELECT id FROM tuition_payments WHERE id = ?",
                (payment_id,)
            ).fetchone()

            allocations = connection.execute(
                """
                SELECT d.fee_month, a.amount_allocated
                FROM tuition_payment_allocations a
                JOIN tuition_fee_dues d ON d.id = a.due_id
                WHERE a.payment_id = ?
                ORDER BY d.fee_month
                """,
                (payment["id"],)
            ).fetchall()

        self.assertEqual(
            [(row["fee_month"], row["amount_allocated"])
             for row in allocations],
            [
                ("2026-11", 800),
                ("2026-12", 1000),
                ("2027-01", 500),
            ]
        )

    def test_leaves_unallocated_money_as_advance(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        self.create_due(student_id, "2026-12", 800)

        payment_id = self.record_test_payment(
            student_id, 1200
        )

        with self._connection() as connection:
            allocated = connection.execute(
                """
                SELECT COALESCE(SUM(amount_allocated), 0)
                FROM tuition_payment_allocations
                WHERE payment_id = ?
                """,
                (payment_id,)
            ).fetchone()[0]

        self.assertEqual(allocated, 800)
        self.assertEqual(1200 - allocated, 400)

    def test_does_not_allocate_to_fully_waived_due(self):
        student_id = self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        self.create_due(student_id, "2026-11", 800)
        self.create_due(student_id, "2026-12", 1000)

        with self._connection() as connection:
            november = connection.execute(
                """
                SELECT id FROM tuition_fee_dues
                WHERE student_id = ? AND fee_month = ?
                """,
                (student_id, "2026-11")
            ).fetchone()

            connection.execute(
                """
                INSERT INTO tuition_fee_waivers (
                    due_id, amount_waived
                )
                VALUES (?, ?)
                """,
                (november["id"], 800)
            )

        payment_id = self.record_test_payment(
            student_id, 500
        )

        with self._connection() as connection:
            allocations = connection.execute(
                """
                SELECT d.fee_month, a.amount_allocated
                FROM tuition_payment_allocations a
                JOIN tuition_fee_dues d ON d.id = a.due_id
                WHERE a.payment_id = ?
                """,
                (payment_id,)
            ).fetchall()

        self.assertEqual(len(allocations), 1)
        self.assertEqual(allocations[0]["fee_month"], "2026-12")
        self.assertEqual(allocations[0]["amount_allocated"], 500)

    def record_test_payment(self, student_id, amount):
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tuition_payments (
                    student_id, fee_month, amount, payment_date
                )
                VALUES (?, ?, ?, ?)
                """,
                (student_id, "2026-12", amount, "2026-12-01")
            )

            payment_id = cursor.lastrowid

            payment_service._reallocate_student_payments(
                connection, student_id
            )

        return payment_id


    def test_waives_student_fee_successfully(self):
        student_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )
        self.create_due(student_id, "2026-12", 1000)

        waiver_id = payment_service.waive_student_fee(
            student_id, "2026-12", "Long leave"
        )

        with self._connection() as connection:
            waiver = connection.execute(
                """
                SELECT amount_waived, reason
                FROM tuition_fee_waivers
                WHERE id = ?
                """,
                (waiver_id,)
            ).fetchone()

        self.assertEqual(waiver["amount_waived"], 1000)
        self.assertEqual(waiver["reason"], "Long leave")

        summary = payment_service.get_student_fee_summary(student_id)

        self.assertEqual(summary["total_waived"], 1000)
        self.assertEqual(summary["outstanding"], 0)


    def test_waiver_reallocates_payment_to_next_month(self):
        student_id = self.add_student(
            "Bob", "2026-12-01", 1000, "2026-12"
        )

        december_id = self.create_due(
            student_id, "2026-12", 1000
        )
        january_id = self.create_due(
            student_id, "2027-01", 1000
        )

        self.record_test_payment(student_id, 1500)

        payment_service.waive_student_fee(
            student_id, "2026-12"
        )

        with self._connection() as connection:
            allocations = connection.execute(
                """
                SELECT due_id, amount_allocated
                FROM tuition_payment_allocations
                ORDER BY due_id
                """
            ).fetchall()

        self.assertEqual(len(allocations), 1)
        self.assertEqual(allocations[0]["due_id"], january_id)
        self.assertEqual(allocations[0]["amount_allocated"], 1000)

        summary = payment_service.get_student_fee_summary(student_id)

        self.assertEqual(summary["total_received"], 1500)
        self.assertEqual(summary["total_allocated"], 1000)
        self.assertEqual(summary["advance_balance"], 500)
        self.assertEqual(summary["outstanding"], 0)


    def test_rejects_duplicate_full_waiver(self):
        student_id = self.add_student(
            "Charlie", "2026-12-01", 1000, "2026-12"
        )
        self.create_due(student_id, "2026-12", 1000)

        payment_service.waive_student_fee(
            student_id, "2026-12"
        )

        with self.assertRaises(ValueError):
            payment_service.waive_student_fee(
                student_id, "2026-12"
            )


    def test_rejects_waiver_without_existing_due(self):
        student_id = self.add_student(
            "David", "2026-12-01", 1000, "2026-12"
        )

        with self.assertRaises(ValueError):
            payment_service.waive_student_fee(
                student_id, "2026-12"
            )

    def test_bulk_waives_fees_for_all_active_students(self):
        alice_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )

        bob_id = self.add_student(
            "Bob", "2026-12-01", 1500, "2026-12"
        )

        result = waive_monthly_fees(
            "2026-12",
            "School holiday"
        )

        self.assertEqual(result["students_waived"], 2)
        self.assertEqual(result["total_waived"], 2500)
        self.assertEqual(result["dues_generated"], 2)

        alice_summary = get_student_fee_summary(alice_id)
        bob_summary = get_student_fee_summary(bob_id)

        self.assertEqual(alice_summary["outstanding"], 0)
        self.assertEqual(bob_summary["outstanding"], 0)
        self.assertEqual(alice_summary["total_waived"], 1000)
        self.assertEqual(bob_summary["total_waived"], 1500)

    def test_bulk_waiver_skips_inactive_students(self):
        active_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )

        inactive_id = self.add_student(
            "Bob", "2026-12-01", 1500, "2026-12",
            is_active=0
        )

        self.create_due(inactive_id, "2026-12", 1500)

        result = waive_monthly_fees("2026-12")

        self.assertEqual(result["students_waived"], 1)
        self.assertEqual(result["total_waived"], 1000)

        active_summary = get_student_fee_summary(active_id)
        inactive_summary = get_student_fee_summary(inactive_id)

        self.assertEqual(active_summary["outstanding"], 0)
        self.assertEqual(inactive_summary["outstanding"], 1500)
        self.assertEqual(inactive_summary["total_waived"], 0)
    def test_bulk_waiver_reallocates_existing_payments(self):
        student_id = self.add_student(
            "Rahul", "2026-12-01", 1000, "2026-12"
        )

        january_id = self.create_due(
            student_id, "2027-01", 1000
        )

        # Generate December's due and record a payment of ₹1,500.
        payment_service.generate_monthly_dues("2026-12")
        self.record_test_payment(student_id, 1500)

        result = waive_monthly_fees("2026-12")

        self.assertEqual(result["students_waived"], 1)
        self.assertEqual(result["total_waived"], 1000)

        with self._connection() as connection:
            allocations = connection.execute(
                """
                SELECT due_id, amount_allocated
                FROM tuition_payment_allocations
                WHERE payment_id IN (
                    SELECT id
                    FROM tuition_payments
                    WHERE student_id = ?
                )
                """,
                (student_id,)
            ).fetchall()

        self.assertEqual(len(allocations), 1)
        self.assertEqual(allocations[0]["due_id"], january_id)
        self.assertEqual(allocations[0]["amount_allocated"], 1000)

        summary = get_student_fee_summary(student_id)

        self.assertEqual(summary["total_received"], 1500)
        self.assertEqual(summary["total_waived"], 1000)
        self.assertEqual(summary["total_allocated"], 1000)
        self.assertEqual(summary["advance_balance"], 500)
        self.assertEqual(summary["outstanding"], 0)

    def test_bulk_waiver_does_not_duplicate_existing_waivers(self):
        student_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )

        first = waive_monthly_fees("2026-12")
        second = waive_monthly_fees("2026-12")

        self.assertEqual(first["students_waived"], 1)
        self.assertEqual(first["total_waived"], 1000)

        self.assertEqual(second["students_waived"], 0)
        self.assertEqual(second["total_waived"], 0)
        self.assertEqual(second["dues_generated"], 0)

        summary = get_student_fee_summary(student_id)

        self.assertEqual(summary["total_waived"], 1000)
        self.assertEqual(summary["outstanding"], 0)

        with self._connection() as connection:
            count = connection.execute(
                """
                SELECT COUNT(*)
                FROM tuition_fee_waivers
                """
            ).fetchone()[0]

        self.assertEqual(count, 1)

    def test_bulk_waiver_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            waive_monthly_fees("2026-13")

        with self.assertRaises(ValueError):
            waive_monthly_fees("invalid")

        with self.assertRaises(ValueError):
            waive_monthly_fees("2026-12", reason=123)

    def test_bulk_waiver_rolls_back_everything_on_failure(self):
        self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )

        self.add_student(
            "Bob", "2026-12-01", 1500, "2026-12"
        )

        with patch.object(
            payment_service,
            "_reallocate_student_payments",
            side_effect=RuntimeError("Simulated failure")
        ):
            with self.assertRaises(RuntimeError):
                waive_monthly_fees("2026-12")

        with self._connection() as connection:
            due_count = connection.execute(
                "SELECT COUNT(*) FROM tuition_fee_dues"
            ).fetchone()[0]

            waiver_count = connection.execute(
                "SELECT COUNT(*) FROM tuition_fee_waivers"
            ).fetchone()[0]

        self.assertEqual(due_count, 0)
        self.assertEqual(waiver_count, 0)


    def test_preview_includes_active_students_and_missing_dues(self):
        self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )
        self.add_student(
            "Bob", "2026-12-01", 1500, "2026-12"
        )

        result = preview_monthly_fee_waiver("2026-12")

        self.assertEqual(result["students_to_waive"], 2)
        self.assertEqual(result["total_amount"], 2500)
        self.assertEqual(result["dues_to_generate"], 2)

    def test_preview_excludes_inactive_students(self):
        self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )
        inactive_id = self.add_student(
            "Bob", "2026-12-01", 1500, "2026-12",
            is_active=0
        )

        self.create_due(inactive_id, "2026-12", 1500)

        result = preview_monthly_fee_waiver("2026-12")

        self.assertEqual(result["students_to_waive"], 1)
        self.assertEqual(result["total_amount"], 1000)
        self.assertEqual(result["dues_to_generate"], 1)

    def test_preview_deducts_existing_waivers(self):
        student_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )

        due_id = self.create_due(
            student_id, "2026-12", 1000
        )

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO tuition_fee_waivers (
                    due_id, amount_waived, reason
                )
                VALUES (?, ?, ?)
                """,
                (due_id, 300, "Partial waiver")
            )

        result = preview_monthly_fee_waiver("2026-12")

        self.assertEqual(result["students_to_waive"], 1)
        self.assertEqual(result["total_amount"], 700)
        self.assertEqual(result["dues_to_generate"], 0)

    def test_preview_excludes_students_who_join_later(self):
        self.add_student(
            "Alice", "2027-01-15", 1000, "2027-01"
        )

        result = preview_monthly_fee_waiver("2026-12")

        self.assertEqual(result["students_to_waive"], 0)
        self.assertEqual(result["total_amount"], 0)
        self.assertEqual(result["dues_to_generate"], 0)

    def test_preview_does_not_modify_database(self):
        student_id = self.add_student(
            "Alice", "2026-12-01", 1000, "2026-12"
        )

        self.create_due(student_id, "2026-12", 1000)

        with self._connection() as connection:
            dues_before = connection.execute(
                "SELECT COUNT(*) FROM tuition_fee_dues"
            ).fetchone()[0]

            waivers_before = connection.execute(
                "SELECT COUNT(*) FROM tuition_fee_waivers"
            ).fetchone()[0]

        preview_monthly_fee_waiver("2026-12")

        with self._connection() as connection:
            dues_after = connection.execute(
                "SELECT COUNT(*) FROM tuition_fee_dues"
            ).fetchone()[0]

            waivers_after = connection.execute(
                "SELECT COUNT(*) FROM tuition_fee_waivers"
            ).fetchone()[0]

        self.assertEqual(dues_before, dues_after)
        self.assertEqual(waivers_before, waivers_after)

    def test_payment_history_returns_newest_first(self):
        student_id = self.add_student(
            "Alice", "2026-01-01", 1000, "2026-01"
        )

        record_payment(
            student_id, 500,
            payment_date="2026-12-01",
            notes="December payment"
        )

        record_payment(
            student_id, 300,
            payment_date="2026-11-01",
            notes="November payment"
        )

        history = list_student_payment_history(student_id)

        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["payment_date"], "2026-12-01")
        self.assertEqual(history[1]["payment_date"], "2026-11-01")

    def test_payment_history_only_returns_selected_student(self):
        alice_id = self.add_student(
            "Alice", "2026-01-01", 1000, "2026-01"
        )

        bob_id = self.add_student(
            "Bob", "2026-01-01", 1000, "2026-01"
        )

        record_payment(alice_id, 500)
        record_payment(bob_id, 700)

        history = list_student_payment_history(alice_id)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["amount"], 500)

    def test_payment_history_rejects_invalid_student_id(self):
        with self.assertRaises(ValueError):
            list_student_payment_history(99999)

    def test_payment_dashboard_generates_current_month_dues(self):
        self.add_student(
            "Rahul", "2026-11-01", 800, "2026-11"
        )

        summaries = get_payment_dashboard_data("2026-12")

        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["name"], "Rahul")
        self.assertEqual(summaries[0]["total_dues"], 800)
        self.assertEqual(summaries[0]["outstanding"], 800)
        self.assertEqual(summaries[0]["status"], "Unpaid")

    def test_payment_before_due_generation_marks_student_paid(self):
        student_id = self.add_student(
            "Rahul", "2026-12-01", 500, "2026-12"
        )

        record_payment(
            student_id, 500,
            payment_date="2026-12-01"
        )

        generated = generate_monthly_dues("2026-12")
        self.assertEqual(generated, 1)

        summary = get_student_fee_summary(student_id)

        self.assertEqual(summary["total_dues"], 500)
        self.assertEqual(summary["total_received"], 500)
        self.assertEqual(summary["total_allocated"], 500)
        self.assertEqual(summary["outstanding"], 0)
        self.assertEqual(summary["advance_balance"], 0)
        self.assertEqual(summary["status"], "Paid")

    def test_partial_payment_before_due_generation_applies_to_generated_due(self):
        student_id = self.add_student(
            "Priya", "2026-12-01", 500, "2026-12"
        )

        record_payment(
            student_id, 300,
            payment_date="2026-12-01"
        )

        summaries = get_payment_dashboard_data("2026-12")

        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["total_dues"], 500)
        self.assertEqual(summaries[0]["total_received"], 300)
        self.assertEqual(summaries[0]["total_allocated"], 300)
        self.assertEqual(summaries[0]["outstanding"], 200)
        self.assertEqual(summaries[0]["advance_balance"], 0)
        self.assertEqual(summaries[0]["status"], "Partial")

    def test_repair_payment_allocations_fixes_existing_unallocated_payments(self):
        active_id = self.add_student(
            "Rahul", "2026-12-01", 500, "2026-12"
        )
        inactive_id = self.add_student(
            "Priya", "2026-12-01", 800, "2026-12",
            is_active=0
        )

        # Record payments before dues exist, then insert dues directly
        # to simulate pre-fix database records with missing allocations.
        record_payment(active_id, 500, payment_date="2026-12-01")
        record_payment(inactive_id, 300, payment_date="2026-12-01")

        self.create_due(active_id, "2026-12", 500)
        self.create_due(inactive_id, "2026-12", 800)

        before_active = get_student_fee_summary(active_id)
        before_inactive = get_student_fee_summary(inactive_id)

        self.assertEqual(before_active["outstanding"], 500)
        self.assertEqual(before_active["advance_balance"], 500)
        self.assertEqual(before_active["status"], "Unpaid")
        self.assertEqual(before_inactive["outstanding"], 800)
        self.assertEqual(before_inactive["advance_balance"], 300)
        self.assertEqual(before_inactive["status"], "Unpaid")

        repaired_count = repair_payment_allocations()
        self.assertEqual(repaired_count, 2)

        after_active = get_student_fee_summary(active_id)
        after_inactive = get_student_fee_summary(inactive_id)

        self.assertEqual(after_active["outstanding"], 0)
        self.assertEqual(after_active["advance_balance"], 0)
        self.assertEqual(after_active["total_allocated"], 500)
        self.assertEqual(after_active["status"], "Paid")

        self.assertEqual(after_inactive["outstanding"], 500)
        self.assertEqual(after_inactive["advance_balance"], 0)
        self.assertEqual(after_inactive["total_allocated"], 300)
        self.assertEqual(after_inactive["status"], "Partial")

    def test_past_dues_for_student_joined_three_months_ago(self):
        student_id = self.add_student(
            "Rahul", "2026-10-15", 500, "2026-10"
        )

        preview = preview_missing_past_dues("2027-01")
        self.assertEqual(preview["dues_count"], 3)
        self.assertEqual(preview["total_amount"], 1500)

        created = generate_past_monthly_dues("2027-01")
        self.assertEqual(created, 3)

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT fee_month, amount_due
                FROM tuition_fee_dues
                WHERE student_id = ?
                ORDER BY fee_month
                """,
                (student_id,)
            ).fetchall()

        self.assertEqual(
            [(row["fee_month"], row["amount_due"]) for row in rows],
            [
                ("2026-10", 500),
                ("2026-11", 500),
                ("2026-12", 500),
            ]
        )

    def test_past_dues_skip_and_preserve_month_that_already_has_due(self):
        student_id = self.add_student(
            "Priya", "2026-10-01", 500, "2026-10"
        )
        self.create_due(student_id, "2026-11", 400)

        preview = preview_missing_past_dues("2027-01")
        self.assertEqual(preview["dues_count"], 2)
        self.assertEqual(preview["total_amount"], 1000)

        created = generate_past_monthly_dues("2027-01")
        self.assertEqual(created, 2)

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT fee_month, amount_due
                FROM tuition_fee_dues
                WHERE student_id = ?
                ORDER BY fee_month
                """,
                (student_id,)
            ).fetchall()

        self.assertEqual(
            [(row["fee_month"], row["amount_due"]) for row in rows],
            [
                ("2026-10", 500),
                ("2026-11", 400),
                ("2026-12", 500),
            ]
        )

    def test_past_dues_skip_inactive_student(self):
        self.add_student(
            "Bob", "2026-10-01", 800, "2026-10",
            is_active=0
        )

        preview = preview_missing_past_dues("2027-01")
        self.assertEqual(preview["dues_count"], 0)
        self.assertEqual(preview["total_amount"], 0)

        created = generate_past_monthly_dues("2027-01")
        self.assertEqual(created, 0)

        with self._connection() as connection:
            due_count = connection.execute(
                "SELECT COUNT(*) FROM tuition_fee_dues"
            ).fetchone()[0]

        self.assertEqual(due_count, 0)


class StartupRepairTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        self.db_path = self.temp_path / "test_my_desk.db"

        self.data_dir_patch = patch.object(
            db, "DATA_DIR", self.temp_path
        )
        self.db_path_patch = patch.object(
            db, "DATABASE_PATH", self.db_path
        )
        self.data_dir_patch.start()
        self.db_path_patch.start()

        db.initialize_database()

    def tearDown(self):
        self.db_path_patch.stop()
        self.data_dir_patch.stop()
        self.temp_dir.cleanup()

    def test_run_startup_repairs_fixes_existing_records_once(self):
        with db.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO students (
                    name, joining_date, monthly_fee, is_active
                )
                VALUES (?, ?, ?, ?)
                """,
                ("Rahul", "2026-12-01", 500, 1)
            )
            student_id = cursor.lastrowid

            connection.execute(
                """
                INSERT INTO student_fee_history (
                    student_id, monthly_fee, effective_from
                )
                VALUES (?, ?, ?)
                """,
                (student_id, 500, "2026-12")
            )

        record_payment(student_id, 500, payment_date="2026-12-01")

        with db.get_connection() as connection:
            connection.execute(
                """
                INSERT INTO tuition_fee_dues (
                    student_id, fee_month, amount_due
                )
                VALUES (?, ?, ?)
                """,
                (student_id, "2026-12", 500)
            )

        before = get_student_fee_summary(student_id)
        self.assertEqual(before["outstanding"], 500)
        self.assertEqual(before["advance_balance"], 500)
        self.assertEqual(before["status"], "Unpaid")

        with patch.object(
            app_main,
            "repair_payment_allocations",
            wraps=app_main.repair_payment_allocations
        ) as repair_spy:
            app_main.run_startup_repairs()
            self.assertEqual(repair_spy.call_count, 1)

            after = get_student_fee_summary(student_id)
            self.assertEqual(after["outstanding"], 0)
            self.assertEqual(after["advance_balance"], 0)
            self.assertEqual(after["status"], "Paid")

            app_main.run_startup_repairs()
            self.assertEqual(repair_spy.call_count, 1)


class StartupMonthlyDuesTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        self.db_path = self.temp_path / "test_my_desk.db"

        self.data_dir_patch = patch.object(
            db, "DATA_DIR", self.temp_path
        )
        self.db_path_patch = patch.object(
            db, "DATABASE_PATH", self.db_path
        )
        self.data_dir_patch.start()
        self.db_path_patch.start()

        db.initialize_database()

    def tearDown(self):
        self.db_path_patch.stop()
        self.data_dir_patch.stop()
        self.temp_dir.cleanup()

    def add_student(
        self, name, joining_date, monthly_fee, effective_from, is_active=1
    ):
        with db.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO students (
                    name, joining_date, monthly_fee, is_active
                )
                VALUES (?, ?, ?, ?)
                """,
                (name, joining_date, monthly_fee, is_active)
            )
            student_id = cursor.lastrowid

            connection.execute(
                """
                INSERT INTO student_fee_history (
                    student_id, monthly_fee, effective_from
                )
                VALUES (?, ?, ?)
                """,
                (student_id, monthly_fee, effective_from)
            )

        return student_id

    def test_startup_creates_missing_past_and_current_dues_when_confirmed(self):
        active_id = self.add_student(
            "Rahul", "2026-10-15", 500, "2026-10"
        )
        inactive_id = self.add_student(
            "Bob", "2026-10-01", 800, "2026-10",
            is_active=0
        )

        with db.get_connection() as connection:
            connection.execute(
                """
                INSERT INTO tuition_fee_dues (
                    student_id, fee_month, amount_due
                )
                VALUES (?, ?, ?)
                """,
                (active_id, "2026-11", 400)
            )

        with patch.object(
            app_main.QMessageBox,
            "question",
            return_value=app_main.QMessageBox.StandardButton.Yes
        ) as mock_question:
            app_main.generate_startup_monthly_dues(current_month="2027-01")

        mock_question.assert_called_once()
        dialog_message = mock_question.call_args[0][2]
        self.assertIn("2", dialog_message)
        self.assertIn("1,000", dialog_message)

        with db.get_connection() as connection:
            active_dues = connection.execute(
                """
                SELECT fee_month, amount_due
                FROM tuition_fee_dues
                WHERE student_id = ?
                ORDER BY fee_month
                """,
                (active_id,)
            ).fetchall()

            inactive_dues = connection.execute(
                """
                SELECT COUNT(*)
                FROM tuition_fee_dues
                WHERE student_id = ?
                """,
                (inactive_id,)
            ).fetchone()[0]

        self.assertEqual(
            [(row["fee_month"], row["amount_due"]) for row in active_dues],
            [
                ("2026-10", 500),
                ("2026-11", 400),
                ("2026-12", 500),
                ("2027-01", 500),
            ]
        )
        self.assertEqual(inactive_dues, 0)

    def test_startup_skips_past_dues_when_user_clicks_no(self):
        student_id = self.add_student(
            "Rahul", "2026-10-15", 500, "2026-10"
        )

        with patch.object(
            app_main.QMessageBox,
            "question",
            return_value=app_main.QMessageBox.StandardButton.No
        ) as mock_question:
            app_main.generate_startup_monthly_dues(current_month="2027-01")

        mock_question.assert_called_once()
        dialog_message = mock_question.call_args[0][2]
        self.assertIn("3", dialog_message)
        self.assertIn("1,500", dialog_message)

        with db.get_connection() as connection:
            rows = connection.execute(
                """
                SELECT fee_month, amount_due
                FROM tuition_fee_dues
                WHERE student_id = ?
                ORDER BY fee_month
                """,
                (student_id,)
            ).fetchall()

        self.assertEqual(
            [(row["fee_month"], row["amount_due"]) for row in rows],
            [("2027-01", 500)]
        )

    def test_startup_does_not_prompt_when_no_past_dues_are_missing(self):
        student_id = self.add_student(
            "Alice", "2027-01-01", 600, "2027-01"
        )

        with patch.object(
            app_main.QMessageBox,
            "question"
        ) as mock_question:
            app_main.generate_startup_monthly_dues(current_month="2027-01")

        mock_question.assert_not_called()

        with db.get_connection() as connection:
            rows = connection.execute(
                """
                SELECT fee_month, amount_due
                FROM tuition_fee_dues
                WHERE student_id = ?
                """,
                (student_id,)
            ).fetchall()

        self.assertEqual(
            [(row["fee_month"], row["amount_due"]) for row in rows],
            [("2027-01", 600)]
        )
