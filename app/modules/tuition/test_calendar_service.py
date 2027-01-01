
import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

from app.modules.tuition import calendar_service


class CalendarServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    is_active INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE class_cancellations (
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
                );

                CREATE INDEX idx_class_cancellations_dates
                ON class_cancellations(start_date, end_date);

                CREATE INDEX idx_class_cancellations_batch_dates
                ON class_cancellations(
                    batch_id,
                    start_date,
                    end_date
                );
            """)

            connection.execute(
                "INSERT INTO batches (name) VALUES (?)",
                ("Morning Batch",)
            )

        self.connection_patch = patch(
            "app.modules.tuition.calendar_service.get_connection",
            self._connection
        )

        self.connection_patch.start()

    def test_create_holiday_successfully(self):
        cancellation_id = calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-25",
            end_date="2026-12-25",
            reason="Christmas"
        )

        self.assertIsInstance(cancellation_id, int)

        cancellations = calendar_service.list_class_cancellations()

        self.assertEqual(len(cancellations), 1)
        self.assertEqual(
            cancellations[0]["cancellation_type"],
            "holiday"
        )
        self.assertEqual(
            cancellations[0]["start_date"],
            "2026-12-25"
        )
        self.assertEqual(
            cancellations[0]["end_date"],
            "2026-12-25"
        )
        self.assertEqual(
            cancellations[0]["reason"],
            "Christmas"
        )

    def test_create_teacher_leave_successfully(self):
        cancellation_id = calendar_service.create_class_cancellation(
            cancellation_type="teacher_leave",
            start_date="2026-12-28",
            end_date="2026-12-30",
            reason="Teacher on leave"
        )

        self.assertIsInstance(cancellation_id, int)

        cancellations = calendar_service.list_class_cancellations()

        self.assertEqual(len(cancellations), 1)
        self.assertEqual(
            cancellations[0]["cancellation_type"],
            "teacher_leave"
        )
        self.assertEqual(
            cancellations[0]["start_date"],
            "2026-12-28"
        )
        self.assertEqual(
            cancellations[0]["end_date"],
            "2026-12-30"
        )

    def test_create_batch_cancellation_successfully(self):
        cancellation_id = calendar_service.create_class_cancellation(
            cancellation_type="batch_cancelled",
            start_date="2026-12-29",
            end_date="2026-12-29",
            batch_id=1,
            reason="Special event"
        )

        self.assertIsInstance(cancellation_id, int)

        cancellations = calendar_service.list_class_cancellations(
            batch_id=1
        )

        self.assertEqual(len(cancellations), 1)
        self.assertEqual(
            cancellations[0]["cancellation_type"],
            "batch_cancelled"
        )
        self.assertEqual(cancellations[0]["batch_id"], 1)
        self.assertEqual(
            cancellations[0]["batch_name"],
            "Morning Batch"
        )

    def test_reject_end_date_before_start_date(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="holiday",
                start_date="2026-12-30",
                end_date="2026-12-25",
                reason="Invalid date range"
            )

    def test_reject_invalid_cancellation_type(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="exam_day",
                start_date="2026-12-25",
                end_date="2026-12-25",
                reason="Exam"
            )

    def test_reject_batch_cancellation_without_batch_id(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="batch_cancelled",
                start_date="2026-12-25",
                end_date="2026-12-25",
                reason="Batch cancelled"
            )

    def test_reject_global_cancellation_with_batch_id(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="holiday",
                start_date="2026-12-25",
                end_date="2026-12-25",
                batch_id=1,
                reason="Christmas"
            )

    def test_reject_cancellation_for_nonexistent_batch(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="batch_cancelled",
                start_date="2026-12-25",
                end_date="2026-12-25",
                batch_id=999,
                reason="Batch cancelled"
            )

    def test_list_cancellations_by_overlapping_date_range(self):
        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-20",
            end_date="2026-12-26",
            reason="Winter break"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="teacher_leave",
            start_date="2027-01-05",
            end_date="2027-01-06",
            reason="Teacher leave"
        )

        cancellations = calendar_service.list_class_cancellations(
            start_date="2026-12-24",
            end_date="2026-12-25"
        )

        self.assertEqual(len(cancellations), 1)
        self.assertEqual(
            cancellations[0]["reason"],
            "Winter break"
        )

    def test_batch_filter_includes_global_and_own_cancellations(self):
        with calendar_service.get_connection() as connection:
            connection.execute(
                "INSERT INTO batches (name) VALUES (?)",
                ("Evening Batch",)
            )

        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-25",
            end_date="2026-12-25",
            reason="Christmas"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="batch_cancelled",
            start_date="2026-12-26",
            end_date="2026-12-26",
            batch_id=1,
            reason="Morning event"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="batch_cancelled",
            start_date="2026-12-27",
            end_date="2026-12-27",
            batch_id=2,
            reason="Evening event"
        )

        cancellations = calendar_service.list_class_cancellations(
            batch_id=1
        )

        self.assertEqual(len(cancellations), 2)

        reasons = {
            cancellation["reason"]
            for cancellation in cancellations
        }

        self.assertEqual(
            reasons,
            {"Christmas", "Morning event"}
        )

    def test_reject_invalid_date_format(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="holiday",
                start_date="25-12-2026",
                end_date="2026-12-25",
                reason="Christmas"
            )

    def test_reject_invalid_batch_id(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="batch_cancelled",
                start_date="2026-12-25",
                end_date="2026-12-25",
                batch_id=0,
                reason="Batch cancelled"
            )

    def test_reject_boolean_batch_id(self):
        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="batch_cancelled",
                start_date="2026-12-25",
                end_date="2026-12-25",
                batch_id=True,
                reason="Batch cancelled"
            )

    def test_list_all_cancellations_without_filters(self):
        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-25",
            end_date="2026-12-25",
            reason="Christmas"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="teacher_leave",
            start_date="2026-12-28",
            end_date="2026-12-29",
            reason="Teacher leave"
        )

        cancellations = calendar_service.list_class_cancellations()

        self.assertEqual(len(cancellations), 2)

    def test_list_cancellations_by_batch_and_date(self):
        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-25",
            end_date="2026-12-25",
            reason="Christmas"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="batch_cancelled",
            start_date="2026-12-26",
            end_date="2026-12-26",
            batch_id=1,
            reason="Morning event"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="batch_cancelled",
            start_date="2027-01-05",
            end_date="2027-01-05",
            batch_id=1,
            reason="January event"
        )

        cancellations = calendar_service.list_class_cancellations(
            start_date="2026-12-24",
            end_date="2026-12-27",
            batch_id=1
        )

        self.assertEqual(len(cancellations), 2)

        reasons = {
            cancellation["reason"]
            for cancellation in cancellations
        }

        self.assertEqual(
            reasons,
            {"Christmas", "Morning event"}
        )

    def test_list_cancellations_with_only_start_date(self):
        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-20",
            end_date="2026-12-22",
            reason="Past holiday"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-25",
            end_date="2026-12-26",
            reason="Upcoming holiday"
        )

        cancellations = calendar_service.list_class_cancellations(
            start_date="2026-12-24"
        )

        self.assertEqual(len(cancellations), 1)
        self.assertEqual(
            cancellations[0]["reason"],
            "Upcoming holiday"
        )

    def test_list_cancellations_with_only_end_date(self):
        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-20",
            end_date="2026-12-22",
            reason="Earlier holiday"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2027-01-05",
            end_date="2027-01-06",
            reason="Future holiday"
        )

        cancellations = calendar_service.list_class_cancellations(
            end_date="2026-12-25"
        )

        self.assertEqual(len(cancellations), 1)
        self.assertEqual(
            cancellations[0]["reason"],
            "Earlier holiday"
        )

    def test_cancellations_are_ordered_newest_first(self):
        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-20",
            end_date="2026-12-20",
            reason="First"
        )

        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-30",
            end_date="2026-12-30",
            reason="Second"
        )

        cancellations = calendar_service.list_class_cancellations()

        self.assertEqual(
            cancellations[0]["reason"],
            "Second"
        )
        self.assertEqual(
            cancellations[1]["reason"],
            "First"
        )

    def test_reject_invalid_date_range_when_listing(self):
        with self.assertRaises(ValueError):
            calendar_service.list_class_cancellations(
                start_date="2026-12-30",
                end_date="2026-12-25"
            )

    def test_reject_invalid_batch_id_when_listing(self):
        with self.assertRaises(ValueError):
            calendar_service.list_class_cancellations(
                batch_id=0
            )

    def test_reject_identical_holiday_and_batch_cancellation(self):
        calendar_service.create_class_cancellation(
            cancellation_type="holiday",
            start_date="2026-12-25",
            end_date="2026-12-25",
            reason="Christmas"
        )

        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="holiday",
                start_date="2026-12-25",
                end_date="2026-12-25",
                reason="Duplicate Christmas"
            )

        # Same dates with a different cancellation type are allowed.
        calendar_service.create_class_cancellation(
            cancellation_type="teacher_leave",
            start_date="2026-12-25",
            end_date="2026-12-25",
            reason="Leave"
        )

        with self._connection() as connection:
            connection.execute(
                "INSERT INTO batches (id, name) VALUES (2, 'Evening Batch')"
            )

        calendar_service.create_class_cancellation(
            cancellation_type="batch_cancelled",
            start_date="2026-12-26",
            end_date="2026-12-26",
            batch_id=1,
            reason="Batch 1 off"
        )

        with self.assertRaises(ValueError):
            calendar_service.create_class_cancellation(
                cancellation_type="batch_cancelled",
                start_date="2026-12-26",
                end_date="2026-12-26",
                batch_id=1,
                reason="Batch 1 off again"
            )

        # Same dates for a different batch are allowed.
        calendar_service.create_class_cancellation(
            cancellation_type="batch_cancelled",
            start_date="2026-12-26",
            end_date="2026-12-26",
            batch_id=2,
            reason="Batch 2 off"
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
