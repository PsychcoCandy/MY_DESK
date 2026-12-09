import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

from app.modules.tuition.attendance_service import (
    get_batch_attendance_report,
    get_batch_attendance_rankings,
    get_attendance_dashboard,
)

class BatchAttendanceReportTests(unittest.TestCase):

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

    def _create_batch(self, batch_id=1, name="Batch A"):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO batches (id, name)
                VALUES (?, ?)
                """,
                (batch_id, name),
            )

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

    def _mark_attendance(
        self,
        attendance_date,
        status,
        student_id=1,
    ):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_attendance
                    (student_id, attendance_date, status)
                VALUES (?, ?, ?)
                """,
                (student_id, attendance_date, status),
            )

    def _create_student(
        self,
        student_id,
        name,
        class_name="Class 5",
    ):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO students (id, name, class_name)
                VALUES (?, ?, ?)
                """,
                (student_id, name, class_name),
            )

    def test_batch_report_returns_empty_student_list(self):
        self._create_batch()

        report = get_batch_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["batch_id"], 1)
        self.assertEqual(report["batch_name"], "Batch A")
        self.assertEqual(report["total_students"], 0)
        self.assertEqual(report["students"], [])

    def test_batch_report_rejects_invalid_batch_id(self):
        invalid_ids = [0, -1, True, "1", None]

        for batch_id in invalid_ids:
            with self.subTest(batch_id=batch_id):
                with self.assertRaises(ValueError):
                    get_batch_attendance_report(
                        batch_id,
                        "2026-01-01",
                        "2026-01-31",
                    )

    def test_batch_report_rejects_invalid_date_ranges(self):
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
                    get_batch_attendance_report(
                        1,
                        start_date,
                        end_date,
                    )

    def test_batch_report_rejects_nonexistent_batch(self):
        with self.assertRaises(ValueError):
            get_batch_attendance_report(
                999,
                "2026-01-01",
                "2026-01-31",
            )

    def test_batch_report_includes_students_assigned_during_period(self):
        self._create_batch()

        self._create_student(2, "Second Student")

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_batch_history
                    (student_id, batch_id, start_date)
                VALUES (1, 1, '2026-01-01')
                """
            )

            connection.execute(
                """
                INSERT INTO student_batch_history
                    (student_id, batch_id, start_date)
                VALUES (2, 1, '2026-01-12')
                """
            )

            connection.execute(
                """
                INSERT INTO batch_schedule_periods
                    (id, batch_id, start_date)
                VALUES (1, 1, '2026-01-01')
                """
            )

            connection.execute(
                """
                INSERT INTO batch_schedule_days
                    (schedule_period_id, weekday)
                VALUES (1, 0)
                """
            )

        report = get_batch_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["total_students"], 2)

        student_ids = {
            student["student_id"]
            for student in report["students"]
        }

        self.assertEqual(student_ids, {1, 2})

        student_reports = {
            student["student_id"]: student
            for student in report["students"]
        }

        self.assertEqual(
            student_reports[1]["scheduled_days"],
            4,
        )

        self.assertEqual(
            student_reports[2]["scheduled_days"],
            3,
        )

    def test_batch_report_calculates_each_students_attendance(self):
        self._create_batch_schedule([0])
        self._create_student(2, "Second Student")

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_batch_history
                    (student_id, batch_id, start_date)
                VALUES (2, 1, '2026-01-01')
                """
            )

        self._mark_attendance("2026-01-05", "present", student_id=1)
        self._mark_attendance("2026-01-12", "absent", student_id=1)

        self._mark_attendance("2026-01-05", "absent", student_id=2)
        self._mark_attendance("2026-01-12", "present", student_id=2)

        report = get_batch_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        student_reports = {
            student["student_id"]: student
            for student in report["students"]
        }

        self.assertEqual(
            student_reports[1]["attendance_percentage"],
            50,
        )

        self.assertEqual(
            student_reports[2]["attendance_percentage"],
            50,
        )

        self.assertEqual(report["total_students"], 2)
        self.assertEqual(report["scheduled_days"], 8)
        self.assertEqual(report["present_days"], 2)
        self.assertEqual(report["absent_days"], 2)
        self.assertEqual(report["unmarked_days"], 4)
        self.assertEqual(report["counted_days"], 4)
        self.assertEqual(report["attendance_percentage"], 50)


    def test_batch_report_excludes_dates_after_student_transfer(self):
        self._create_batch_schedule([0])

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO batches (id, name)
                VALUES (2, 'Batch B')
                """
            )

            connection.execute(
                """
                UPDATE student_batch_history
                SET end_date = '2026-01-12'
                WHERE student_id = 1
                """
            )

            connection.execute(
                """
                INSERT INTO student_batch_history (
                    student_id,
                    batch_id,
                    start_date,
                    end_date
                )
                VALUES (1, 2, '2026-01-12', NULL)
                """
            )

            connection.execute(
                """
                INSERT INTO batch_schedule_periods (
                    id, batch_id, start_date, end_date
                )
                VALUES (2, 2, '2026-01-12', NULL)
                """
            )

            connection.execute(
                """
                INSERT INTO batch_schedule_days (
                    schedule_period_id, weekday
                )
                VALUES (2, 0)
                """
            )

        report = get_batch_attendance_report(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(report["total_students"], 1)
        self.assertEqual(report["scheduled_days"], 1)
        self.assertEqual(
            report["students"][0]["daily_details"][0]["date"],
            "2026-01-05",
        )


    def test_batch_rankings_returns_students_in_correct_order(self):
        self._create_batch_schedule([0])

        self._create_student(2, "Student B")
        self._create_student(3, "Student C")

        with self._connection() as connection:
            for student_id in (2, 3):
                connection.execute(
                    """
                    INSERT INTO student_batch_history (
                        student_id,
                        batch_id,
                        start_date,
                        end_date
                    )
                    VALUES (?, 1, '2026-01-01', NULL)
                    """,
                    (student_id,),
                )

        # Student 1: 2 present, 0 absent (100%)
        self._mark_attendance("2026-01-05", "present", student_id=1)
        self._mark_attendance("2026-01-12", "present", student_id=1)

        # Student 2: 1 present, 1 absent (50%)
        self._mark_attendance("2026-01-05", "present", student_id=2)
        self._mark_attendance("2026-01-12", "absent", student_id=2)

        # Student 3: 0 present, 2 absent (0%)
        self._mark_attendance("2026-01-05", "absent", student_id=3)
        self._mark_attendance("2026-01-12", "absent", student_id=3)

        rankings = get_batch_attendance_rankings(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(
            [
                item["student_id"]
                for item in rankings["best_attendance"]
            ],
            [1, 2, 3],
        )

        self.assertEqual(
            [
                item["student_id"]
                for item in rankings["most_absences"]
            ],
            [3, 2, 1],
        )

    def test_rankings_handle_unmarked_and_leave_only_students(self):
        self._create_batch_schedule([0])

        self._create_student(2, "Student B")
        self._create_student(3, "Student C")
        self._create_student(4, "Student D")

        with self._connection() as connection:
            for student_id in (2, 3, 4):
                connection.execute(
                    """
                    INSERT INTO student_batch_history (
                        student_id,
                        batch_id,
                        start_date,
                        end_date
                    )
                    VALUES (?, 1, '2026-01-01', NULL)
                    """,
                    (student_id,),
                )

        self._mark_attendance("2026-01-05", "present", student_id=1)

        self._mark_attendance("2026-01-05", "leave", student_id=2)
        self._mark_attendance("2026-01-12", "leave", student_id=2)

        self._mark_attendance("2026-01-05", "absent", student_id=3)

        rankings = get_batch_attendance_rankings(
            1,
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(
            [item["student_id"] for item in rankings["best_attendance"]],
            [1, 3],
        )

        self.assertEqual(
            [item["student_id"] for item in rankings["most_absences"]],
            [3, 2, 4, 1],
        )

        self.assertEqual(
            [item["student_id"] for item in rankings["most_leaves"]],
            [2, 3, 4, 1],
        )


    def test_batch_rankings_reject_invalid_batch_id(self):
        for batch_id in (0, -1, True, "1", None):
            with self.subTest(batch_id=batch_id):
                with self.assertRaises(ValueError):
                    get_batch_attendance_rankings(
                        batch_id,
                        "2026-01-01",
                        "2026-01-31",
                    )


    def test_attendance_dashboard_returns_zero_statistics(self):
        dashboard = get_attendance_dashboard(
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(dashboard["total_batches"], 0)
        self.assertEqual(dashboard["total_students"], 0)
        self.assertEqual(dashboard["present_days"], 0)
        self.assertEqual(dashboard["absent_days"], 0)
        self.assertEqual(dashboard["leave_days"], 0)
        self.assertEqual(dashboard["unmarked_days"], 0)
        self.assertEqual(dashboard["cancelled_days"], 0)
        self.assertEqual(dashboard["counted_days"], 0)
        self.assertEqual(dashboard["attendance_percentage"], 0)
        self.assertEqual(dashboard["batches"], [])


    def test_dashboard_aggregates_multiple_batches_and_unique_students(self):
        self._create_batch_schedule([0])
        self._create_student(2, "Student B")

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO batches (id, name)
                VALUES (2, 'Batch B')
                """
            )

            # Student 1 transfers from Batch A to Batch B.
            connection.execute(
                """
                UPDATE student_batch_history
                SET end_date = '2026-01-12'
                WHERE student_id = 1
                """
            )

            connection.execute(
                """
                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date, end_date
                )
                VALUES
                    (1, 2, '2026-01-12', NULL),
                    (2, 2, '2026-01-01', NULL)
                """
            )

            connection.execute(
                """
                INSERT INTO batch_schedule_periods (
                    id, batch_id, start_date, end_date
                )
                VALUES (2, 2, '2026-01-01', NULL)
                """
            )

            connection.execute(
                """
                INSERT INTO batch_schedule_days (
                    schedule_period_id, weekday
                )
                VALUES (2, 0)
                """
            )

        self._mark_attendance("2026-01-05", "present", student_id=1)
        self._mark_attendance("2026-01-12", "absent", student_id=1)
        self._mark_attendance("2026-01-05", "present", student_id=2)

        dashboard = get_attendance_dashboard(
            "2026-01-01",
            "2026-01-31",
        )

        self.assertEqual(dashboard["total_batches"], 2)
        self.assertEqual(dashboard["total_students"], 2)
        self.assertEqual(dashboard["scheduled_days"], 8)
        self.assertEqual(dashboard["present_days"], 2)
        self.assertEqual(dashboard["absent_days"], 1)
        self.assertEqual(dashboard["unmarked_days"], 5)
        self.assertEqual(dashboard["counted_days"], 3)
        self.assertEqual(dashboard["attendance_percentage"], 66.67)
        self.assertEqual(len(dashboard["batches"]), 2)
