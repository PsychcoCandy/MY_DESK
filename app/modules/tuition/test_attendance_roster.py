import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

from app.modules.tuition.attendance_service import (
    get_batch_attendance_roster,
)

class AttendanceRosterTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    class_name TEXT,
                    joining_date TEXT NOT NULL,
                    is_active INTEGER DEFAULT 1
                );

                CREATE TABLE student_attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    attendance_date TEXT NOT NULL,
                    status TEXT NOT NULL,
                    notes TEXT,
                    UNIQUE(student_id, attendance_date)
                );

                CREATE TABLE batches (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    is_active INTEGER DEFAULT 1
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
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _create_batch(self, batch_id=1, name="Batch A"):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO batches (id, name, is_active)
                VALUES (?, ?, 1)
                """,
                (batch_id, name),
            )

    def _create_student(
        self,
        student_id=1,
        name="Test Student",
        joining_date="2026-01-01",
        is_active=1,
    ):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO students (
                    id, name, class_name, joining_date, is_active
                )
                VALUES (?, ?, 'Class 5', ?, ?)
                """,
                (student_id, name, joining_date, is_active),
            )

    def _assign_student(self, student_id=1, batch_id=1):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date
                )
                VALUES (?, ?, '2026-01-01')
                """,
                (student_id, batch_id),
            )

    def _create_schedule(self, working_days, batch_id=1):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO batch_schedule_periods (
                    id, batch_id, start_date
                )
                VALUES (?, ?, '2026-01-01')
                """,
                (batch_id, batch_id),
            )

            for weekday in working_days:
                connection.execute(
                    """
                    INSERT INTO batch_schedule_days (
                        schedule_period_id, weekday
                    )
                    VALUES (?, ?)
                    """,
                    (batch_id, weekday),
                )

    def _mark_attendance(
        self,
        attendance_date,
        status,
        notes=None,
        student_id=1,
    ):
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_attendance (
                    student_id, attendance_date, status, notes
                )
                VALUES (?, ?, ?, ?)
                """,
                (student_id, attendance_date, status, notes),
            )

    def test_roster_returns_students_scheduled_for_selected_date(self):
        self._create_batch()
        self._create_student()
        self._assign_student()

        # 2026-01-05 is Monday (weekday 0).
        self._create_schedule([0, 2, 4])

        roster = get_batch_attendance_roster(
            1,
            "2026-01-05",
        )

        self.assertEqual(len(roster), 1)
        self.assertEqual(roster[0]["student_id"], 1)
        self.assertEqual(roster[0]["name"], "Test Student")
        self.assertIsNone(roster[0]["status"])

    def test_roster_excludes_inactive_students(self):
        self._create_batch()
        self._create_student(is_active=0)
        self._assign_student()
        self._create_schedule([0, 2, 4])

        roster = get_batch_attendance_roster(
            1,
            "2026-01-05",
        )

        self.assertEqual(roster, [])

    def test_roster_excludes_non_working_days(self):
        self._create_batch()
        self._create_student()
        self._assign_student()

        # Monday, Wednesday and Friday.
        self._create_schedule([0, 2, 4])

        # Tuesday is not a working day.
        roster = get_batch_attendance_roster(
            1,
            "2026-01-06",
        )

        self.assertEqual(roster, [])

    def test_roster_excludes_cancelled_classes(self):
        self._create_batch()
        self._create_student()
        self._assign_student()
        self._create_schedule([0, 2, 4])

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
                    '2026-01-05',
                    '2026-01-05',
                    1,
                    'Teacher unavailable'
                )
                """
            )

        roster = get_batch_attendance_roster(
            1,
            "2026-01-05",
        )

        self.assertEqual(roster, [])

    def test_roster_returns_existing_attendance_and_notes(self):
        self._create_batch()
        self._create_student()
        self._assign_student()
        self._create_schedule([0, 2, 4])

        self._mark_attendance(
            "2026-01-05",
            "present",
            notes="Arrived on time",
        )

        roster = get_batch_attendance_roster(
            1,
            "2026-01-05",
        )

        self.assertEqual(len(roster), 1)
        self.assertEqual(roster[0]["status"], "present")
        self.assertEqual(roster[0]["notes"], "Arrived on time")

    def test_roster_excludes_students_before_joining_date(self):
        self._create_batch()
        self._create_student(joining_date="2026-01-10")
        self._assign_student()
        self._create_schedule([0, 2, 4])

        roster = get_batch_attendance_roster(
            1,
            "2026-01-05",
        )

        self.assertEqual(roster, [])

    def test_roster_respects_batch_transfer_date(self):
        self._create_batch(1, "Batch A")
        self._create_batch(2, "Batch B")
        self._create_student()

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date, end_date
                )
                VALUES (1, 1, '2026-01-01', '2026-01-10')
                """
            )

            connection.execute(
                """
                INSERT INTO student_batch_history (
                    student_id, batch_id, start_date
                )
                VALUES (1, 2, '2026-01-10')
                """
            )

        self._create_schedule([0, 2, 4], batch_id=1)
        self._create_schedule([0, 2, 4], batch_id=2)

        roster_a = get_batch_attendance_roster(
            1,
            "2026-01-12",
        )

        roster_b = get_batch_attendance_roster(
            2,
            "2026-01-12",
        )

        self.assertEqual(roster_a, [])
        self.assertEqual(len(roster_b), 1)
        self.assertEqual(roster_b[0]["student_id"], 1)

    def test_roster_rejects_invalid_batch_ids(self):
        invalid_ids = [0, -1, True, "1", None]

        for batch_id in invalid_ids:
            with self.subTest(batch_id=batch_id):
                with self.assertRaises(ValueError):
                    get_batch_attendance_roster(
                        batch_id,
                        "2026-01-05",
                    )

    def test_roster_rejects_invalid_dates(self):
        invalid_dates = [
            "invalid-date",
            "07-01-2026",
            "2026-02-30",
            None,
        ]

        for attendance_date in invalid_dates:
            with self.subTest(attendance_date=attendance_date):
                with self.assertRaises(ValueError):
                    get_batch_attendance_roster(
                        1,
                        attendance_date,
                    )
