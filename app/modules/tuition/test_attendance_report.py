
import sqlite3
from datetime import date
import tempfile
import unittest

from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

from app.modules.tuition.attendance_service import (
    get_student_attendance_report,
)


class AttendanceReportTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    class_name TEXT,
                    is_active INTEGER DEFAULT 1
                );

                CREATE TABLE student_attendance (
                    id INTEGER PRIMARY KEY,
                    student_id INTEGER NOT NULL,
                    attendance_date TEXT NOT NULL,
                    status TEXT NOT NULL
                        CHECK(status IN ('present', 'absent', 'leave')),
                    notes TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(student_id, attendance_date),
                    FOREIGN KEY(student_id) REFERENCES students(id)
                );

                CREATE TABLE batches (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL
                );

                CREATE TABLE student_batch_history (
                    id INTEGER PRIMARY KEY,
                    student_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_periods (
                    id INTEGER PRIMARY KEY,
                    batch_id INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT
                );

                CREATE TABLE batch_schedule_days (
                    id INTEGER PRIMARY KEY,
                    schedule_period_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                );

                CREATE TABLE class_cancellations (
                    id INTEGER PRIMARY KEY,
                    cancellation_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    batch_id INTEGER,
                    reason TEXT
                );
            """)

            connection.execute(
                """
                INSERT INTO students (id, name, class_name)
                VALUES (1, 'Test Student', 'Class 5')
                """
            )

            self.connection_patcher = patch(
                "app.modules.tuition.attendance_service.get_connection",
                self._connection,
            )
            self.connection_patcher.start()

    def tearDown(self):
        self.connection_patcher.stop()
        self.temp_dir.cleanup()

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row

        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _get_connection(self):
        return self._connection()

    def _create_batch_schedule(self, working_days):
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO batches (id, name) VALUES (1, 'Batch A')"
            )

            connection.execute(
                """
                INSERT INTO student_batch_history
                    (student_id, batch_id, start_date)
                VALUES (1, 1, '2026-01-01')
                """
            )

            connection.execute(
                """
                INSERT INTO batch_schedule_periods
                    (id, batch_id, start_date)
                VALUES (1, 1, '2026-01-01')
                """
            )

            for weekday in working_days:
                connection.execute(
                    """
                    INSERT INTO batch_schedule_days
                        (schedule_period_id, weekday)
                    VALUES (1, ?)
                    """,
                    (weekday,),
                )

    def _mark_attendance(self, attendance_date, status):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_attendance
                    (student_id, attendance_date, status)
                VALUES (1, ?, ?)
                """,
                (attendance_date, status),
            )

    def test_report_returns_empty_schedule_without_batch(self):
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


    def test_report_counts_unmarked_scheduled_days(self):
        # January 2026: Mondays are working days.
        self._create_batch_schedule([0])

        report = get_student_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["scheduled_days"], 4)
        self.assertEqual(report["unmarked_days"], 4)
        self.assertEqual(report["present_days"], 0)
        self.assertEqual(report["absent_days"], 0)
        self.assertEqual(report["attendance_percentage"], 0)


    def test_report_calculates_attendance_percentage_correctly(self):
        self._create_batch_schedule([0])

        self._mark_attendance("2026-01-05", "present")
        self._mark_attendance("2026-01-12", "absent")
        self._mark_attendance("2026-01-19", "leave")

        report = get_student_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["scheduled_days"], 4)
        self.assertEqual(report["present_days"], 1)
        self.assertEqual(report["absent_days"], 1)
        self.assertEqual(report["leave_days"], 1)
        self.assertEqual(report["unmarked_days"], 1)
        self.assertEqual(report["counted_days"], 2)
        self.assertEqual(report["attendance_percentage"], 50.0)


    def test_report_excludes_cancelled_classes_from_attendance(self):
        self._create_batch_schedule([0])

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO class_cancellations (
                    cancellation_type,
                    start_date,
                    end_date,
                    batch_id,
                    reason
                )
                VALUES (
                    'batch_cancelled',
                    '2026-01-12',
                    '2026-01-12',
                    1,
                    'Teacher unavailable'
                )
                """
            )

        self._mark_attendance("2026-01-05", "present")

        report = get_student_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["scheduled_days"], 3)
        self.assertEqual(report["cancelled_days"], 1)
        self.assertEqual(report["present_days"], 1)
        self.assertEqual(report["absent_days"], 0)
        self.assertEqual(report["unmarked_days"], 2)
        self.assertEqual(report["attendance_percentage"], 100.0)


    def test_report_excludes_future_dates(self):
        self._create_batch_schedule([0])

        class FixedDate(date):
            @classmethod
            def today(cls):
                return cls(2026, 1, 15)

        with patch(
            "app.modules.tuition.attendance_service.date",
            FixedDate,
        ):
            report = get_student_attendance_report(
                1,
                "2026-01-01",
                "2026-01-31",
            )

        self.assertEqual(report["end_date"], "2026-01-15")
        self.assertEqual(report["scheduled_days"], 2)
        self.assertEqual(report["unmarked_days"], 2)

    def test_report_rejects_invalid_student_id(self):
        invalid_ids = [0, -1, True, "1", None]

        for student_id in invalid_ids:
            with self.subTest(student_id=student_id):
                with self.assertRaises(ValueError):
                    get_student_attendance_report(
                        student_id,
                        "2026-01-01",
                        "2026-01-31",
                    )

    def test_report_rejects_invalid_date_ranges(self):
        invalid_ranges = [
            ("2026-01-31", "2026-01-01"),
            ("invalid-date", "2026-01-31"),
            ("2026-01-01", "invalid-date"),
            (None, "2026-01-31"),
            ("2026-01-01", None),
        ]

        for start_date, end_date in invalid_ranges:
            with self.subTest(
                start_date=start_date,
                end_date=end_date,
            ):
                with self.assertRaises(ValueError):
                    get_student_attendance_report(
                        1,
                        start_date,
                        end_date,
                    )

    def test_report_ignores_attendance_on_nonscheduled_dates(self):
        # Mondays only
        self._create_batch_schedule([0])

        # January 5 is Monday; January 6 is Tuesday
        self._mark_attendance("2026-01-05", "present")
        self._mark_attendance("2026-01-06", "absent")

        report = get_student_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["scheduled_days"], 4)
        self.assertEqual(report["present_days"], 1)
        self.assertEqual(report["absent_days"], 0)
        self.assertEqual(report["unmarked_days"], 3)
        self.assertEqual(report["counted_days"], 1)
        self.assertEqual(report["attendance_percentage"], 100)

    def test_report_ignores_attendance_on_cancelled_dates(self):
        self._create_batch_schedule([0])

        # January 5 is Monday
        self._mark_attendance("2026-01-05", "present")

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO class_cancellations (
                    cancellation_type,
                    start_date,
                    end_date,
                    batch_id,
                    reason
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "batch_cancelled",
                    "2026-01-05",
                    "2026-01-05",
                    1,
                    "Teacher unavailable",
                ),
            )

        report = get_student_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["scheduled_days"], 3)
        self.assertEqual(report["cancelled_days"], 1)
        self.assertEqual(report["present_days"], 0)
        self.assertEqual(report["unmarked_days"], 3)
        self.assertEqual(report["counted_days"], 0)
        self.assertEqual(report["attendance_percentage"], 0)

    def test_report_includes_start_and_end_dates(self):
        self._create_batch_schedule([0])

        # January 5 and January 12 are Mondays
        self._mark_attendance("2026-01-05", "present")
        self._mark_attendance("2026-01-12", "absent")

        report = get_student_attendance_report(
            1,
            "2026-01-05",
            "2026-01-12",
        )

        self.assertEqual(report["scheduled_days"], 2)
        self.assertEqual(report["present_days"], 1)
        self.assertEqual(report["absent_days"], 1)
        self.assertEqual(report["counted_days"], 2)
        self.assertEqual(report["attendance_percentage"], 50)
