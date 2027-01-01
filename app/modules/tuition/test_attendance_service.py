
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

from app.modules.tuition import attendance_service
from app.modules.tuition.attendance_service import (
    get_student_attendance_report,
)
class AttendanceServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    class_name TEXT,
                    joining_date TEXT NOT NULL DEFAULT '2026-01-01',
                    is_active INTEGER DEFAULT 1
                );

                CREATE TABLE student_attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    attendance_date TEXT NOT NULL,
                    status TEXT NOT NULL
                        CHECK(status IN ('present', 'absent', 'leave')),
                    notes TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(student_id)
                        REFERENCES students(id)
                        ON DELETE RESTRICT,
                    UNIQUE(student_id, attendance_date)
                );

                INSERT INTO students (id, name, class_name)
                VALUES (1, 'Test Student', 'Class 5');
            """)

        self.connection_patch = patch(
            "app.modules.tuition.attendance_service.get_connection",
            self._connection
        )
        self.connection_patch.start()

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


    def test_validate_date_string(self):
        result = attendance_service.validate_attendance_date(
            "2026-12-07"
        )

        self.assertEqual(result, "2026-12-07")

    def test_validate_date_object(self):
        from datetime import date

        result = attendance_service.validate_attendance_date(
            date(2026, 12, 7)
        )

        self.assertEqual(result, "2026-12-07")

    def test_reject_invalid_date_format(self):
        with self.assertRaises(ValueError):
            attendance_service.validate_attendance_date(
                "07-12-2026"
            )

    def test_reject_invalid_date_value(self):
        with self.assertRaises(ValueError):
            attendance_service.validate_attendance_date(
                "2026-02-30"
            )

    def test_reject_datetime_object(self):
        from datetime import datetime

        with self.assertRaises(ValueError):
            attendance_service.validate_attendance_date(
                datetime(2026, 12, 7, 10, 30)
            )


    def test_reject_zero_student_id(self):
        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                0, "2026-12-07", "present"
            )

    def test_reject_negative_student_id(self):
        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                -1, "2026-12-07", "present"
            )

    def test_reject_boolean_student_id(self):
        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                True, "2026-12-07", "present"
            )

    def test_reject_invalid_summary_student_id(self):
        with self.assertRaises(ValueError):
            attendance_service.get_student_attendance_summary(0)

    def test_reject_nonexistent_summary_student(self):
        with self.assertRaises(ValueError):
            attendance_service.get_student_attendance_summary(999)


    def test_get_attendance_for_date(self):
        attendance_service.mark_attendance(
            1, "2026-12-07", "present"
        )

        records = attendance_service.get_attendance_for_date(
            "2026-12-07"
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["student_id"], 1)
        self.assertEqual(records[0]["status"], "present")

    def test_get_attendance_includes_unmarked_students(self):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO students (id, name, class_name)
                VALUES (2, 'Another Student', 'Class 8')
                """
            )

        records = attendance_service.get_attendance_for_date(
            "2026-12-07"
        )

        self.assertEqual(len(records), 2)

        unmarked = next(
            record for record in records
            if record["student_id"] == 2
        )

        self.assertIsNone(unmarked["status"])

    def test_get_attendance_returns_notes(self):
        attendance_service.mark_attendance(
            1, "2026-12-07", "leave", "Medical appointment"
        )

        records = attendance_service.get_attendance_for_date(
            "2026-12-07"
        )

        self.assertEqual(
            records[0]["notes"],
            "Medical appointment"
        )

    def test_get_attendance_rejects_invalid_date(self):
        with self.assertRaises(ValueError):
            attendance_service.get_attendance_for_date(
                "invalid-date"
            )


    def test_attendance_summary_counts_statuses(self):
        attendance_service.mark_attendance(
            1, "2026-12-01", "present"
        )
        attendance_service.mark_attendance(
            1, "2026-12-02", "present"
        )
        attendance_service.mark_attendance(
            1, "2026-12-03", "absent"
        )
        attendance_service.mark_attendance(
            1, "2026-12-04", "leave"
        )

        summary = attendance_service.get_student_attendance_summary(1)

        self.assertEqual(summary["total_recorded"], 4)
        self.assertEqual(summary["present_days"], 2)
        self.assertEqual(summary["absent_days"], 1)
        self.assertEqual(summary["leave_days"], 1)

    def test_attendance_summary_includes_student_name(self):
        summary = attendance_service.get_student_attendance_summary(1)

        self.assertEqual(summary["student_id"], 1)
        self.assertEqual(summary["name"], "Test Student")

    def test_attendance_summary_with_no_records(self):
        summary = attendance_service.get_student_attendance_summary(1)

        self.assertEqual(summary["total_recorded"], 0)
        self.assertEqual(summary["present_days"], 0)
        self.assertEqual(summary["absent_days"], 0)
        self.assertEqual(summary["leave_days"], 0)
        self.assertEqual(summary["attendance_percentage"], 0)

    def test_attendance_summary_percentage_current_behavior(self):
        attendance_service.mark_attendance(
            1, "2026-12-01", "present"
        )
        attendance_service.mark_attendance(
            1, "2026-12-02", "absent"
        )

        summary = attendance_service.get_student_attendance_summary(1)

        self.assertEqual(summary["attendance_percentage"], 50.0)


    def test_notes_are_trimmed(self):
        attendance_service.mark_attendance(
            1, "2026-12-07", "present", "  Good work  "
        )

        with self._connection() as connection:
            record = connection.execute(
                "SELECT notes FROM student_attendance"
            ).fetchone()

        self.assertEqual(record["notes"], "Good work")

    def test_empty_notes_become_none(self):
        attendance_service.mark_attendance(
            1, "2026-12-07", "present", "   "
        )

        with self._connection() as connection:
            record = connection.execute(
                "SELECT notes FROM student_attendance"
            ).fetchone()

        self.assertIsNone(record["notes"])

    def test_reject_non_text_notes(self):
        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                1, "2026-12-07", "present", 123
            )

    def test_update_attendance_clears_old_notes(self):
        attendance_service.mark_attendance(
            1, "2026-12-07", "leave", "Family function"
        )

        attendance_service.mark_attendance(
            1, "2026-12-07", "present", None
        )

        with self._connection() as connection:
            record = connection.execute(
                "SELECT * FROM student_attendance"
            ).fetchone()

        self.assertEqual(record["status"], "present")
        self.assertIsNone(record["notes"])


    def test_attendance_percentage_excludes_leave(self):
        attendance_service.mark_attendance(
            1, "2026-12-01", "present"
        )
        attendance_service.mark_attendance(
            1, "2026-12-02", "present"
        )
        attendance_service.mark_attendance(
            1, "2026-12-03", "absent"
        )
        attendance_service.mark_attendance(
            1, "2026-12-04", "leave"
        )

        summary = attendance_service.get_student_attendance_summary(1)

        self.assertEqual(
            summary["attendance_percentage"],
            66.67
        )


    def test_attendance_percentage_with_only_leave(self):
        attendance_service.mark_attendance(
            1, "2026-12-01", "leave"
        )
        attendance_service.mark_attendance(
            1, "2026-12-02", "leave"
        )

        summary = attendance_service.get_student_attendance_summary(1)

        self.assertEqual(summary["attendance_percentage"], 0)
        self.assertEqual(summary["counted_days"], 0)
        self.assertEqual(summary["leave_days"], 2)


    def test_validate_date_range(self):
        result = attendance_service.validate_date_range(
            "2026-12-01",
            "2026-12-07"
        )

        self.assertEqual(
            result,
            ("2026-12-01", "2026-12-07")
        )


    def test_get_student_batch_history(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE batches (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL
                );

                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                INSERT INTO batches (id, name)
                VALUES
                    (1, 'Morning Batch'),
                    (2, 'Evening Batch');

                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date, end_date
                )
                VALUES
                    (1, 1, '2026-12-01', '2026-12-10'),
                    (1, 2, '2026-12-10', NULL);
            """)

        with self._connection() as connection:
            history = attendance_service._get_student_batch_history(
                connection, 1
            )

        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["batch_id"], 1)
        self.assertEqual(history[1]["batch_id"], 2)
        self.assertEqual(history[0]["end_date"], "2026-12-10")
        self.assertIsNone(history[1]["end_date"])


    def test_get_batch_schedule_history(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE batch_schedule_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                INSERT INTO batch_schedule_periods (
                    batch_id, start_date, end_date
                )
                VALUES
                    (1, '2026-12-01', '2026-12-15'),
                    (1, '2026-12-15', NULL);
            """)

        with self._connection() as connection:
            history = attendance_service._get_batch_schedule_history(
                connection, 1
            )

        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["start_date"], "2026-12-01")
        self.assertEqual(history[0]["end_date"], "2026-12-15")
        self.assertEqual(history[1]["start_date"], "2026-12-15")
        self.assertIsNone(history[1]["end_date"])


    def test_get_schedule_working_days(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE batch_schedule_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                );

                INSERT INTO batch_schedule_days (
                    period_id, weekday
                )
                VALUES
                    (1, 0),
                    (1, 2),
                    (1, 4);
            """)

        with self._connection() as connection:
            working_days = attendance_service._get_schedule_working_days(
                connection, 1
            )

        self.assertEqual(working_days, {0, 2, 4})
        self.assertIsInstance(working_days, set)


    def test_get_class_cancellations(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER
                );

                INSERT INTO class_cancellations (
                    cancellation_type, start_date, end_date, batch_id
                )
                VALUES
                    ('holiday', '2026-12-05', '2026-12-06', NULL),
                    ('teacher_leave', '2026-12-08', '2026-12-08', NULL),
                    ('batch_cancelled', '2026-12-10', '2026-12-10', 1),
                    ('batch_cancelled', '2026-12-10', '2026-12-10', 2);
            """)

        with self._connection() as connection:
            cancellations = attendance_service._get_class_cancellations(
                connection,
                "2026-12-05",
                "2026-12-10",
                1,
            )

        self.assertEqual(len(cancellations), 3)

        types = {
            record["cancellation_type"]
            for record in cancellations
        }

        self.assertEqual(
            types,
            {"holiday", "teacher_leave", "batch_cancelled"},
        )

        self.assertNotIn(
            2,
            [record["batch_id"] for record in cancellations],
        )


    def test_get_schedule_for_date(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE batch_schedule_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                INSERT INTO batch_schedule_periods (
                    batch_id, start_date, end_date
                )
                VALUES
                    (1, '2026-12-01', '2026-12-15'),
                    (1, '2026-12-15', NULL);
            """)

        with self._connection() as connection:
            previous = attendance_service._get_schedule_for_date(
                connection, 1, "2026-12-14"
            )

            current = attendance_service._get_schedule_for_date(
                connection, 1, "2026-12-15"
            )

            missing = attendance_service._get_schedule_for_date(
                connection, 2, "2026-12-15"
            )

        self.assertEqual(previous["id"], 1)
        self.assertEqual(current["id"], 2)
        self.assertIsNone(missing)


    def test_get_student_batch_for_date(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date, end_date
                )
                VALUES
                    (1, 1, '2026-12-01', '2026-12-10'),
                    (1, 2, '2026-12-10', NULL);
            """)

        with self._connection() as connection:
            previous = attendance_service._get_student_batch_for_date(
                connection, 1, "2026-12-09"
            )

            current = attendance_service._get_student_batch_for_date(
                connection, 1, "2026-12-10"
            )

            missing = attendance_service._get_student_batch_for_date(
                connection, 2, "2026-12-10"
            )

        self.assertEqual(previous["batch_id"], 1)
        self.assertEqual(current["batch_id"], 2)
        self.assertIsNone(missing)


    def test_is_class_cancelled(self):
        cancellations = [
            {
                "cancellation_type": "holiday",
                "start_date": "2026-12-05",
                "end_date": "2026-12-06",
                "batch_id": None,
            },
            {
                "cancellation_type": "batch_cancelled",
                "start_date": "2026-12-10",
                "end_date": "2026-12-10",
                "batch_id": 1,
            },
        ]

        self.assertTrue(
            attendance_service._is_class_cancelled(
                "2026-12-05", 1, cancellations
            )
        )

        self.assertTrue(
            attendance_service._is_class_cancelled(
                "2026-12-10", 1, cancellations
            )
        )

        self.assertFalse(
            attendance_service._is_class_cancelled(
                "2026-12-10", 2, cancellations
            )
        )

        self.assertFalse(
            attendance_service._is_class_cancelled(
                "2026-12-07", 1, cancellations
            )
        )


    def test_get_student_scheduled_dates(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                );

                CREATE TABLE class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER
                );

                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date, end_date
                )
                VALUES
                    (1, 1, '2026-12-01', '2026-12-05'),
                    (1, 2, '2026-12-05', NULL);

                INSERT INTO batch_schedule_periods (
                    batch_id, start_date, end_date
                )
                VALUES
                    (1, '2026-12-01', '2026-12-05'),
                    (2, '2026-12-05', NULL);

                INSERT INTO batch_schedule_days (
                    period_id, weekday
                )
                VALUES
                    (1, 0),
                    (1, 2),
                    (1, 4),
                    (2, 1),
                    (2, 3),
                    (2, 5);

                INSERT INTO class_cancellations (
                    cancellation_type, start_date, end_date, batch_id
                )
                VALUES
                    ('holiday', '2026-12-02', '2026-12-02', NULL),
                    ('batch_cancelled', '2026-12-08', '2026-12-08', 2);
            """)

        scheduled_dates = attendance_service.get_student_scheduled_dates(
            1,
            "2026-12-01",
            "2026-12-10",
        )

        self.assertEqual(
            scheduled_dates,
            [
                "2026-12-04",
                "2026-12-05",
                "2026-12-10",
            ],
        )


    def test_get_student_scheduled_dates_with_overlapping_cancellations(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                );

                CREATE TABLE class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER
                );

                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date, end_date
                )
                VALUES (1, 1, '2026-12-01', NULL);

                INSERT INTO batch_schedule_periods (
                    batch_id, start_date, end_date
                )
                VALUES (1, '2026-12-01', NULL);

                INSERT INTO batch_schedule_days (
                    period_id, weekday
                )
                VALUES (1, 0), (1, 2), (1, 4);

                INSERT INTO class_cancellations (
                    cancellation_type, start_date, end_date, batch_id
                )
                VALUES
                    ('holiday', '2026-12-02', '2026-12-02', NULL),
                    ('teacher_leave', '2026-12-02', '2026-12-02', NULL);
            """)

        scheduled_dates = attendance_service.get_student_scheduled_dates(
            1,
            "2026-12-01",
            "2026-12-04",
        )

        self.assertEqual(
            scheduled_dates,
            ["2026-12-04"],
        )


    def test_get_student_scheduled_dates_without_batch(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER
                );
            """)

        scheduled_dates = attendance_service.get_student_scheduled_dates(
            1,
            "2026-12-01",
            "2026-12-31",
        )

        self.assertEqual(scheduled_dates, [])


    def test_inactive_student_keeps_historical_scheduled_dates(self):
        with self._connection() as connection:
            connection.execute(
                "UPDATE students SET is_active = 0 WHERE id = 1"
            )

            connection.executescript("""
                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                );

                CREATE TABLE class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER
                );

                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date, end_date
                )
                VALUES (1, 1, '2026-12-01', NULL);

                INSERT INTO batch_schedule_periods (
                    batch_id, start_date, end_date
                )
                VALUES (1, '2026-12-01', NULL);

                INSERT INTO batch_schedule_days (
                    period_id, weekday
                )
                VALUES (1, 0), (1, 2), (1, 4);
            """)

        scheduled_dates = attendance_service.get_student_scheduled_dates(
            1,
            "2026-12-01",
            "2026-12-06",
        )

        self.assertEqual(
            scheduled_dates,
            [
                "2026-12-02",
                "2026-12-04",
            ],
        )


    def test_get_student_scheduled_dates_rejects_invalid_range(self):
        with self.assertRaises(ValueError):
            attendance_service.get_student_scheduled_dates(
                1,
                "2026-12-10",
                "2026-12-01",
            )


    def test_get_student_scheduled_dates_rejects_invalid_student_id(self):
        invalid_ids = [0, -1, True, "1", None]

        for student_id in invalid_ids:
            with self.subTest(student_id=student_id):
                with self.assertRaises(ValueError):
                    attendance_service.get_student_scheduled_dates(
                        student_id,
                        "2026-12-01",
                        "2026-12-31",
                    )


    def test_get_student_scheduled_dates_rejects_nonexistent_student(self):
        with self.assertRaisesRegex(ValueError, "Student not found"):
            attendance_service.get_student_scheduled_dates(
                999,
                "2026-12-01",
                "2026-12-31",
            )

    def test_get_student_scheduled_dates_returns_empty_without_batch(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER,
                    reason TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
            """)

        result = attendance_service.get_student_scheduled_dates(
            1,
            "2026-12-01",
            "2026-12-31",
        )

        self.assertEqual(result, [])

    def tearDown(self):
        self.connection_patch.stop()
        self.temp_dir.cleanup()

    def test_mark_present_attendance(self):
        result = attendance_service.mark_attendance(
            1, "2026-12-07", "present"
        )

        self.assertTrue(result)

        with self._connection() as connection:
            record = connection.execute(
                "SELECT * FROM student_attendance"
            ).fetchone()

        self.assertEqual(record["status"], "present")

    def test_mark_attendance_with_notes(self):
        attendance_service.mark_attendance(
            1, "2026-12-07", "leave", "Family function"
        )

        with self._connection() as connection:
            record = connection.execute(
                "SELECT * FROM student_attendance"
            ).fetchone()

        self.assertEqual(record["notes"], "Family function")

    def test_update_existing_attendance(self):
        attendance_service.mark_attendance(
            1, "2026-12-07", "absent"
        )

        attendance_service.mark_attendance(
            1, "2026-12-07", "present"
        )

        with self._connection() as connection:
            records = connection.execute(
                "SELECT * FROM student_attendance"
            ).fetchall()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["status"], "present")

    def test_reject_invalid_status(self):
        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                1, "2026-12-07", "holiday"
            )

    def test_reject_nonexistent_student(self):
        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                999, "2026-12-07", "present"
            )

    def test_report_returns_empty_schedule_without_batch(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS student_batch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE IF NOT EXISTS class_cancellations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER,
                    reason TEXT,
                    created_at TEXT
                );
            """)

        report = get_student_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["student_id"], 1)
        self.assertEqual(report["student_name"], "Test Student")
        self.assertEqual(report["scheduled_days"], 0)
        self.assertEqual(report["present_days"], 0)
        self.assertEqual(report["absent_days"], 0)
        self.assertEqual(report["leave_days"], 0)
        self.assertEqual(report["unmarked_days"], 0)
        self.assertEqual(report["cancelled_days"], 0)
        self.assertEqual(report["attendance_percentage"], 0)
        self.assertEqual(report["daily_details"], [])

    def test_mark_attendance_rejects_future_date(self):
        from datetime import date, timedelta

        future_date = (date.today() + timedelta(days=1)).isoformat()

        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                1, future_date, "present"
            )

    def test_mark_attendance_rejects_date_before_joining_date(self):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO students (id, name, class_name, joining_date)
                VALUES (2, 'New Student', 'Class 6', '2026-12-10')
                """
            )

        with self.assertRaises(ValueError):
            attendance_service.mark_attendance(
                2, "2026-12-09", "present"
            )

        self.assertTrue(
            attendance_service.mark_attendance(
                2, "2026-12-10", "present"
            )
        )

