import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

from app.modules.tuition import batch_service
from app.database.db import get_connection

class BatchServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE batch_working_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL,
                    FOREIGN KEY (batch_id)
                        REFERENCES batches(id) ON DELETE CASCADE,
                    UNIQUE (batch_id, weekday)
                );

                CREATE TABLE student_batch_history (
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
                );

                CREATE TABLE batch_schedule_periods (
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
                );

                CREATE TABLE batch_schedule_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                        CHECK (weekday BETWEEN 0 AND 6),

                    FOREIGN KEY (period_id)
                        REFERENCES batch_schedule_periods(id)
                        ON DELETE CASCADE,

                    UNIQUE (period_id, weekday)
                );

                CREATE UNIQUE INDEX idx_batch_one_current_schedule
                ON batch_schedule_periods(batch_id)
                WHERE end_date IS NULL;

                CREATE UNIQUE INDEX
                idx_student_one_current_batch
                ON student_batch_history(student_id)
                WHERE end_date IS NULL;
            """)

            connection.execute(
                "INSERT INTO students (name) VALUES (?)",
                ("Test Student",)
            )

        self.connection_patch = patch(
            "app.modules.tuition.batch_service.get_connection",
            self._connection
        )

        self.connection_patch.start()

    def test_create_batch_successfully(self):
        batch_id = batch_service.create_batch(
            name="Morning Batch",
            working_days=[0, 2, 4],
            description="English tuition",
            start_date="2026-12-01",
        )

        batch = batch_service.get_batch(batch_id)

        self.assertEqual(batch["name"], "Morning Batch")
        self.assertEqual(
            batch["description"],
            "English tuition"
        )
        self.assertEqual(
            batch["working_days"],
            [0, 2, 4]
        )
        self.assertEqual(
            batch["schedule_start_date"],
            "2026-12-01"
        )

    def test_create_batch_rejects_empty_name(self):
        with self.assertRaises(ValueError):
            batch_service.create_batch(
                "",
                [0, 2, 4]
            )

    def test_create_batch_rejects_empty_working_days(self):
        with self.assertRaises(ValueError):
            batch_service.create_batch(
                "Morning Batch",
                []
            )

    def test_create_batch_rejects_invalid_weekday(self):
        with self.assertRaises(ValueError):
            batch_service.create_batch(
                "Morning Batch",
                [0, 2, 7]
            )

    def test_create_batch_rejects_duplicate_name(self):
        batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        with self.assertRaises(ValueError):
            batch_service.create_batch(
                "Morning Batch",
                [1, 3, 5]
            )

    def test_list_batches(self):
        batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        batch_service.create_batch(
            "Evening Batch",
            [1, 3, 5]
        )

        batches = batch_service.list_batches()

        self.assertEqual(len(batches), 2)
        self.assertEqual(
            batches[0]["name"],
            "Evening Batch"
        )
        self.assertEqual(
            batches[1]["name"],
            "Morning Batch"
        )

    def test_get_batch_schedule_history(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
            start_date="2026-12-01"
        )

        history = batch_service.get_batch_schedule_history(
            batch_id
        )

        self.assertEqual(len(history), 1)
        self.assertEqual(
            history[0]["working_days"],
            [0, 2, 4]
        )
        self.assertEqual(
            history[0]["start_date"],
            "2026-12-01"
        )
        self.assertIsNone(history[0]["end_date"])

    def test_get_nonexistent_batch(self):
        with self.assertRaises(ValueError):
            batch_service.get_batch(999)


    def test_update_batch_preserves_schedule_history(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
            start_date="2026-12-01"
        )

        batch_service.update_batch(
            batch_id,
            name="Morning Batch",
            working_days=[1, 3, 5],
            description="Updated schedule",
            effective_date="2026-12-15"
        )

        history = batch_service.get_batch_schedule_history(batch_id)

        self.assertEqual(len(history), 2)

        # Newest schedule
        self.assertEqual(history[0]["working_days"], [1, 3, 5])
        self.assertEqual(history[0]["start_date"], "2026-12-15")
        self.assertIsNone(history[0]["end_date"])

        # Previous schedule
        self.assertEqual(history[1]["working_days"], [0, 2, 4])
        self.assertEqual(history[1]["start_date"], "2026-12-01")
        self.assertEqual(history[1]["end_date"], "2026-12-15")

    def test_update_batch_without_schedule_change(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
            start_date="2026-12-01"
        )

        batch_service.update_batch(
            batch_id,
            name="Morning English Batch",
            working_days=[0, 2, 4],
            description="Updated description"
        )

        history = batch_service.get_batch_schedule_history(batch_id)
        batch = batch_service.get_batch(batch_id)

        self.assertEqual(len(history), 1)
        self.assertEqual(batch["name"], "Morning English Batch")
        self.assertEqual(batch["description"], "Updated description")


    def test_update_batch_rejects_invalid_effective_date(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
            start_date="2026-12-01"
        )

        with self.assertRaises(ValueError):
            batch_service.update_batch(
                batch_id,
                name="Morning Batch",
                working_days=[1, 3, 5],
                effective_date="2026-11-30"
            )

        history = batch_service.get_batch_schedule_history(batch_id)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["working_days"], [0, 2, 4])


    def test_deactivate_batch(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        batch_service.set_batch_active_status(batch_id, False)

        active_batches = batch_service.list_batches()
        all_batches = batch_service.list_batches(active_only=False)

        self.assertEqual(len(active_batches), 0)
        self.assertEqual(len(all_batches), 1)
        self.assertEqual(all_batches[0]["is_active"], 0)

    def test_reactivate_batch(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        batch_service.set_batch_active_status(batch_id, False)
        batch_service.set_batch_active_status(batch_id, True)

        active_batches = batch_service.list_batches()

        self.assertEqual(len(active_batches), 1)
        self.assertEqual(active_batches[0]["is_active"], 1)


    def test_assign_student_to_batch(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        batch_service.assign_student_to_batch(
            student_id=1,
            batch_id=batch_id,
            start_date="2026-12-01"
        )

        current_batch = batch_service.get_student_current_batch(1)

        self.assertEqual(current_batch["batch_id"], batch_id)
        self.assertEqual(current_batch["batch_name"], "Morning Batch")
        self.assertEqual(current_batch["start_date"], "2026-12-01")

    def test_get_student_batch_history(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        batch_service.assign_student_to_batch(
            student_id=1,
            batch_id=batch_id,
            start_date="2026-12-01"
        )

        history = batch_service.get_student_batch_history(1)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["batch_id"], batch_id)
        self.assertEqual(history[0]["start_date"], "2026-12-01")
        self.assertIsNone(history[0]["end_date"])


    def test_transfer_student_between_batches(self):
        morning_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
            start_date="2026-12-01"
        )

        evening_id = batch_service.create_batch(
            "Evening Batch",
            [1, 3, 5],
            start_date="2026-12-01"
        )

        batch_service.assign_student_to_batch(
            student_id=1,
            batch_id=morning_id,
            start_date="2026-12-01"
        )

        batch_service.assign_student_to_batch(
            student_id=1,
            batch_id=evening_id,
            start_date="2026-12-15"
        )

        current_batch = batch_service.get_student_current_batch(1)
        history = batch_service.get_student_batch_history(1)

        self.assertEqual(current_batch["batch_id"], evening_id)
        self.assertEqual(current_batch["batch_name"], "Evening Batch")

        self.assertEqual(len(history), 2)

        self.assertEqual(history[0]["batch_id"], evening_id)
        self.assertEqual(history[0]["start_date"], "2026-12-15")
        self.assertIsNone(history[0]["end_date"])

        self.assertEqual(history[1]["batch_id"], morning_id)
        self.assertEqual(history[1]["start_date"], "2026-12-01")
        self.assertEqual(history[1]["end_date"], "2026-12-15")


    def test_reject_assigning_student_to_same_batch_twice(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        batch_service.assign_student_to_batch(
            student_id=1,
            batch_id=batch_id,
            start_date="2026-12-01"
        )

        with self.assertRaises(ValueError):
            batch_service.assign_student_to_batch(
                student_id=1,
                batch_id=batch_id,
                start_date="2026-12-15"
            )

        current_batch = batch_service.get_student_current_batch(1)
        history = batch_service.get_student_batch_history(1)

        self.assertEqual(current_batch["batch_id"], batch_id)
        self.assertEqual(len(history), 1)


    def test_assign_nonexistent_student(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )

        with self.assertRaises(ValueError):
            batch_service.assign_student_to_batch(
                student_id=999,
                batch_id=batch_id,
                start_date="2026-12-01"
            )

    def test_assign_to_nonexistent_batch(self):
        with self.assertRaises(ValueError):
            batch_service.assign_student_to_batch(
                student_id=1,
                batch_id=999,
                start_date="2026-12-01"
            )


    def test_reject_transfer_on_same_start_date(self):
        morning_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )
        evening_id = batch_service.create_batch(
            "Evening Batch",
            [1, 3, 5]
        )

        batch_service.assign_student_to_batch(
            student_id=1,
            batch_id=morning_id,
            start_date="2026-12-01"
        )

        with self.assertRaises(ValueError):
            batch_service.assign_student_to_batch(
                student_id=1,
                batch_id=evening_id,
                start_date="2026-12-01"
            )

        current_batch = batch_service.get_student_current_batch(1)
        self.assertEqual(current_batch["batch_id"], morning_id)

    def test_reject_transfer_before_current_start_date(self):
        morning_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4]
        )
        evening_id = batch_service.create_batch(
            "Evening Batch",
            [1, 3, 5]
        )

        batch_service.assign_student_to_batch(
            student_id=1,
            batch_id=morning_id,
            start_date="2026-12-15"
        )

        with self.assertRaises(ValueError):
            batch_service.assign_student_to_batch(
                student_id=1,
                batch_id=evening_id,
                start_date="2026-12-10"
            )

        current_batch = batch_service.get_student_current_batch(1)
        self.assertEqual(current_batch["batch_id"], morning_id)

    def test_reject_assignment_before_previous_batch_end_date(self):
        first_batch = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
            start_date="2026-12-01"
        )

        second_batch = batch_service.create_batch(
            "Evening Batch",
            [1, 3, 5],
            start_date="2026-12-01"
        )

        batch_service.assign_student_to_batch(
            1, first_batch, "2026-12-01"
        )

        with batch_service.get_connection() as connection:
            connection.execute(
                """
                UPDATE student_batch_history
                SET end_date = ?
                WHERE student_id = ?
                """,
                ("2026-12-15", 1),
            )

        with self.assertRaises(ValueError):
            batch_service.assign_student_to_batch(
                1, second_batch, "2026-12-15"
            )

        batch_service.assign_student_to_batch(
            1, second_batch, "2026-12-16"
        )

    def test_reject_assignment_to_inactive_batch(self):
        batch_id = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
        )

        batch_service.set_batch_active_status(batch_id, False)

        with self.assertRaises(ValueError):
            batch_service.assign_student_to_batch(
                1, batch_id, "2026-12-07"
            )

    def test_list_batches_active_only_filter(self):
        active_batch = batch_service.create_batch(
            "Morning Batch",
            [0, 2, 4],
        )

        inactive_batch = batch_service.create_batch(
            "Evening Batch",
            [1, 3, 5],
        )

        batch_service.set_batch_active_status(
            inactive_batch, False
        )

        active_batches = batch_service.list_batches(
            active_only=True
        )

        all_batches = batch_service.list_batches(
            active_only=False
        )

        active_ids = [batch["id"] for batch in active_batches]
        all_ids = [batch["id"] for batch in all_batches]

        self.assertIn(active_batch, active_ids)
        self.assertNotIn(inactive_batch, active_ids)
        self.assertIn(inactive_batch, all_ids)

    def test_create_batch_rejects_duplicate_name_case_insensitive(self):
        batch_service.create_batch(
            "Morning",
            [0, 2, 4]
        )

        with self.assertRaises(ValueError):
            batch_service.create_batch(
                "morning",
                [1, 3, 5]
            )

    def test_update_batch_rejects_duplicate_name_case_insensitive(self):
        morning_id = batch_service.create_batch(
            "Morning",
            [0, 2, 4]
        )
        evening_id = batch_service.create_batch(
            "Evening",
            [1, 3, 5]
        )

        with self.assertRaises(ValueError):
            batch_service.update_batch(
                evening_id,
                name="morning",
                working_days=[1, 3, 5]
            )

        self.assertTrue(
            batch_service.update_batch(
                morning_id,
                name="morning",
                working_days=[0, 2, 4]
            )
        )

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
