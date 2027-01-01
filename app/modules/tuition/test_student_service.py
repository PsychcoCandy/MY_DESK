
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
from app.database.db import get_connection
from app.modules.tuition import student_service

from app.modules.tuition.student_service import (
    register_student,
    list_students,
    get_student,
    update_student,
    set_student_active_status
)


class StudentRegistrationTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    class_name TEXT,
                    school TEXT,
                    subjects TEXT,
                    phone TEXT,
                    monthly_fee INTEGER NOT NULL DEFAULT 0,
                    joining_date TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE student_fee_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    monthly_fee INTEGER NOT NULL,
                    effective_from TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (student_id) REFERENCES students(id),
                    UNIQUE (student_id, effective_from)
                );

                CREATE TABLE subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE
                );

                CREATE TABLE student_subjects (
                    student_id INTEGER NOT NULL,
                    subject_id INTEGER NOT NULL,
                    PRIMARY KEY (student_id, subject_id),
                    FOREIGN KEY (student_id) REFERENCES students(id),
                    FOREIGN KEY (subject_id) REFERENCES subjects(id)
                );
            """)

        self.connection_patch = patch(
            "app.modules.tuition.student_service.get_connection",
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

    def test_student_registration(self):
        student_id = register_student(
            "Rahul", "Class 8", "Test School",
            ["English", "Mathematics", "Science"],
            "9876543210", 500, "2026-11-01"
        )

        with self._connection() as connection:
            student = connection.execute(
                "SELECT name, monthly_fee FROM students WHERE id = ?",
                (student_id,)
            ).fetchone()

            fee = connection.execute(
                "SELECT monthly_fee, effective_from FROM student_fee_history"
            ).fetchone()

            subjects = connection.execute("""
                SELECT subjects.name
                FROM subjects
                JOIN student_subjects
                ON subjects.id = student_subjects.subject_id
                WHERE student_subjects.student_id = ?
                ORDER BY subjects.name
            """, (student_id,)).fetchall()

        self.assertEqual(tuple(student), ("Rahul", 500))
        self.assertEqual(tuple(fee), (500, "2026-11"))
        self.assertEqual(
            [row["name"] for row in subjects],
            ["English", "Mathematics", "Science"]
        )

    def test_empty_name_rejected(self):
        with self.assertRaises(ValueError):
            register_student(
                "", "Class 8", "School",
                ["English"], "", 500, "2026-11-01"
            )

    def test_negative_fee_rejected(self):
        with self.assertRaises(ValueError):
            register_student(
                "Rahul", "Class 8", "School",
                ["English"], "", -100, "2026-11-01"
            )

    def test_invalid_fee_type_rejected(self):
        with self.assertRaises(ValueError):
            register_student(
                "Rahul", "Class 8", "School",
                ["English"], "", 500.50, "2026-11-01"
            )

    def test_missing_subject_rejected(self):
        with self.assertRaises(ValueError):
            register_student(
                "Rahul", "Class 8", "School",
                [], "", 500, "2026-11-01"
            )

    def test_invalid_date_rejected(self):
        with self.assertRaises(ValueError):
            register_student(
                "Rahul", "Class 8", "School",
                ["English"], "", 500, "not-a-date"
            )

    def test_duplicate_subjects_removed(self):
        student_id = register_student(
            "Priya", "Class 7", "School",
            ["English", "english", "Mathematics"],
            "", 600, "2026-11-01"
        )

        with self._connection() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM student_subjects WHERE student_id = ?",
                (student_id,)
            ).fetchone()[0]

        self.assertEqual(count, 2)

    def test_zero_fee_allowed(self):
        student_id = register_student(
            "Maya", "Class 5", "School",
            ["English"], "", 0, "2026-11-01"
        )

        self.assertGreater(student_id, 0)

    def test_shared_subject_not_duplicated(self):
        register_student(
            "Rahul", "Class 8", "School",
            ["English"], "", 500, "2026-11-01"
        )
        register_student(
            "Priya", "Class 7", "School",
            ["English"], "", 600, "2026-11-01"
        )

        with self._connection() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM subjects WHERE name = 'English'"
            ).fetchone()[0]

        self.assertEqual(count, 1)

    def test_failed_registration_rolls_back_everything(self):
            with self._connection() as connection:
                connection.execute("""
                    CREATE TRIGGER force_subject_failure
                    BEFORE INSERT ON student_subjects
                    BEGIN
                        SELECT RAISE(ABORT, 'Simulated failure');
                    END;
                """)

            with self.assertRaises(sqlite3.IntegrityError):
                register_student(
                    "Test Student", "Class 8", "Test School",
                    ["English"], "", 500, "2026-11-01"
                )

            with self._connection() as connection:
                students = connection.execute(
                    "SELECT COUNT(*) FROM students"
                ).fetchone()[0]

                fees = connection.execute(
                    "SELECT COUNT(*) FROM student_fee_history"
                ).fetchone()[0]

                subjects = connection.execute(
                    "SELECT COUNT(*) FROM subjects"
                ).fetchone()[0]

            self.assertEqual(students, 0)
            self.assertEqual(fees, 0)
            self.assertEqual(subjects, 0)

    def test_list_students_returns_empty_list_when_no_students(self):
        students = list_students()

        assert students == []


    def test_list_students_returns_registered_students_and_subjects(self):
        register_student(
            name="Rahul",
            class_name="8",
            school="ABC School",
            subjects=["English", "Mathematics"],
            phone="1234567890",
            monthly_fee=500,
            joining_date="2026-11-01",
        )

        register_student(
            name="Amit",
            class_name="9",
            school="XYZ School",
            subjects=["Science"],
            phone="9876543210",
            monthly_fee=600,
            joining_date="2026-11-01",
        )

        students = list_students()

        assert len(students) == 2

        # Students should be sorted alphabetically.
        assert students[0]["name"] == "Amit"
        assert students[1]["name"] == "Rahul"

        # Registered subjects should be included.
        assert students[0]["subjects"] == "Science"
        assert set(students[1]["subjects"].split(", ")) == {
            "English",
            "Mathematics",
        }


    def test_get_student_returns_complete_profile(self):
        student_id = register_student(
            "Rahul",
            "Class 8",
            "ABC School",
            ["English", "Mathematics"],
            "9876543210",
            500,
            "2026-11-01",
        )

        student = get_student(student_id)

        self.assertEqual(student["id"], student_id)
        self.assertEqual(student["name"], "Rahul")
        self.assertEqual(student["class_name"], "Class 8")
        self.assertEqual(student["school"], "ABC School")
        self.assertEqual(student["phone"], "9876543210")
        self.assertEqual(student["monthly_fee"], 500)
        self.assertEqual(student["joining_date"], "2026-11-01")
        self.assertEqual(
            set(student["subjects"].split(", ")),
            {"English", "Mathematics"},
        )

    def test_get_student_returns_none_for_unknown_id(self):
        student = get_student(9999)

        self.assertIsNone(student)


    def test_update_student_changes_profile(self):
        student_id = register_student(
            "Rahul",
            "Class 8",
            "ABC School",
            ["English", "Mathematics"],
            "9876543210",
            500,
            "2026-11-01",
        )

        update_student(
            student_id,
            "Rahul Sharma",
            "Class 9",
            "XYZ School",
            ["English", "Science"],
            "9999999999",
            500,
        )

        student = get_student(student_id)

        self.assertEqual(student["name"], "Rahul Sharma")
        self.assertEqual(student["class_name"], "Class 9")
        self.assertEqual(student["school"], "XYZ School")
        self.assertEqual(student["phone"], "9999999999")
        self.assertEqual(
            set(student["subjects"].split(", ")),
            {"English", "Science"},
        )

    def test_update_student_preserves_fee_history(self):
        student_id = register_student(
            "Rahul",
            "Class 8",
            "ABC School",
            ["English"],
            "9876543210",
            500,
            "2026-11-01",
        )

        update_student(
            student_id,
            "Rahul",
            "Class 8",
            "ABC School",
            ["English"],
            "9876543210",
            700,
        )

        with student_service.get_connection() as connection:
            history = connection.execute(
                """
                SELECT monthly_fee
                FROM student_fee_history
                WHERE student_id = ?
                ORDER BY effective_from
                """,
                (student_id,),
            ).fetchall()

        self.assertEqual(
            [row["monthly_fee"] for row in history],
            [500, 700],
        )

    def test_update_student_rejects_negative_fee(self):
        student_id = register_student(
            "Rahul",
            "Class 8",
            "ABC School",
            ["English"],
            "9876543210",
            500,
            "2026-11-01",
        )

        with self.assertRaises(ValueError):
            update_student(
                student_id,
                "Rahul",
                "Class 8",
                "ABC School",
                ["English"],
                "9876543210",
                -100,
            )


    def test_deactivate_student(self):
        student_id = register_student(
            "Rahul", "Class 8", "School",
            ["English"], "", 500, "2026-11-01"
        )

        set_student_active_status(student_id, False)

        student = get_student(student_id)

        self.assertEqual(student["is_active"], 0)

    def test_reactivate_student(self):
        student_id = register_student(
            "Rahul", "Class 8", "School",
            ["English"], "", 500, "2026-11-01"
        )

        set_student_active_status(student_id, False)
        set_student_active_status(student_id, True)

        student = get_student(student_id)

        self.assertEqual(student["is_active"], 1)

    def test_invalid_student_id_rejected_for_status_change(self):
        with self.assertRaises(ValueError):
            set_student_active_status(0, False)

    def test_unknown_student_rejected_for_status_change(self):
        with self.assertRaises(ValueError):
            set_student_active_status(9999, False)

    def test_register_duplicate_name_and_phone_warns_but_allows(self):
        import warnings

        first_id = register_student(
            "Rahul", "Class 8", "ABC School",
            ["English"], "9876543210", 500, "2026-11-01"
        )

        with self.assertWarns(UserWarning):
            second_id = register_student(
                "rahul", "Class 8", "ABC School",
                ["English"], "9876543210", 500, "2026-11-01"
            )

        self.assertNotEqual(first_id, second_id)
        self.assertEqual(len(list_students()), 2)

        # Different phone number should not warn.
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            register_student(
                "Rahul", "Class 8", "ABC School",
                ["English"], "1111111111", 500, "2026-11-01"
            )

        self.assertEqual(caught, [])


if __name__ == "__main__":
    unittest.main()
