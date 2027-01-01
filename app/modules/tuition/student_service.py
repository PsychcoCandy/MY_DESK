
from datetime import date
import warnings

from app.database.db import get_connection


def _find_duplicate_students(connection, name, phone):
    """Find existing students with the same name and phone."""

    cleaned_name = name.strip() if isinstance(name, str) else ""
    cleaned_phone = phone.strip() if isinstance(phone, str) else ""

    if not cleaned_name or not cleaned_phone:
        return []

    rows = connection.execute(
        """
        SELECT id, name, phone
        FROM students
        WHERE LOWER(TRIM(name)) = LOWER(?)
          AND TRIM(COALESCE(phone, '')) = ?
        """,
        (cleaned_name, cleaned_phone),
    ).fetchall()

    return [dict(row) for row in rows]


def find_duplicate_students(name, phone):
    """Return existing students matching the given name and phone."""

    with get_connection() as connection:
        return _find_duplicate_students(connection, name, phone)


def register_student(
    name,
    class_name,
    school,
    subjects,
    phone,
    monthly_fee,
    joining_date,
):
    """Register a student and their subjects and initial fee history."""

    # Validate the student's name
    name = name.strip() if isinstance(name, str) else ""
    if not name:
        raise ValueError("Student name is required.")

    # Validate the monthly fee
    if isinstance(monthly_fee, bool) or not isinstance(monthly_fee, int):
        raise ValueError("Monthly fee must be a whole number of rupees.")

    if monthly_fee < 0:
        raise ValueError("Monthly fee cannot be negative.")

    # Validate the joining date
    try:
        parsed_date = date.fromisoformat(joining_date)
    except (ValueError, TypeError):
        raise ValueError("Joining date must use YYYY-MM-DD format.")

    effective_from = parsed_date.strftime("%Y-%m")

    # Clean and deduplicate subjects
    cleaned_subjects = []
    seen_subjects = set()

    for subject in subjects:
        if not isinstance(subject, str):
            continue

        subject = subject.strip()

        if subject and subject.casefold() not in seen_subjects:
            cleaned_subjects.append(subject)
            seen_subjects.add(subject.casefold())

    if not cleaned_subjects:
        raise ValueError("At least one subject is required.")

    # Save everything together in one transaction
    with get_connection() as connection:

        if _find_duplicate_students(connection, name, phone):
            warnings.warn(
                "A student with the same name and phone already exists.",
                UserWarning,
                stacklevel=2,
            )

        cursor = connection.execute(
            """
            INSERT INTO students (
                name,
                class_name,
                school,
                phone,
                monthly_fee,
                joining_date
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                class_name,
                school,
                phone,
                monthly_fee,
                parsed_date.isoformat(),
            ),
        )

        student_id = cursor.lastrowid

        # Save the initial fee history
        connection.execute(
            """
            INSERT INTO student_fee_history (
                student_id,
                monthly_fee,
                effective_from
            )
            VALUES (?, ?, ?)
            """,
            (student_id, monthly_fee, effective_from),
        )

        # Link the student to each subject
        for subject in cleaned_subjects:

            connection.execute(
                """
                INSERT OR IGNORE INTO subjects (name)
                VALUES (?)
                """,
                (subject,),
            )

            subject_row = connection.execute(
                """
                SELECT id FROM subjects
                WHERE name = ? COLLATE NOCASE
                """,
                (subject,),
            ).fetchone()

            connection.execute(
                """
                INSERT INTO student_subjects (
                    student_id,
                    subject_id
                )
                VALUES (?, ?)
                """,
                (student_id, subject_row["id"]),
            )
    return student_id

def list_students():
    """Return all students with their registered subjects."""

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                students.id,
                students.name,
                students.class_name,
                students.school,
                students.phone,
                students.monthly_fee,
                students.joining_date,
                students.is_active,
                GROUP_CONCAT(subjects.name, ', ') AS subjects

            FROM students

            LEFT JOIN student_subjects
                ON students.id = student_subjects.student_id

            LEFT JOIN subjects
                ON student_subjects.subject_id = subjects.id

            GROUP BY students.id

            ORDER BY students.name COLLATE NOCASE
        """).fetchall()

    return [dict(row) for row in rows]


def get_student(student_id):
    """Return one student's complete profile, including subjects."""

    with get_connection() as connection:
        row = connection.execute("""
            SELECT
                students.id,
                students.name,
                students.class_name,
                students.school,
                students.phone,
                students.monthly_fee,
                students.joining_date,
                students.is_active,
                students.created_at,
                GROUP_CONCAT(subjects.name, ', ') AS subjects

            FROM students

            LEFT JOIN student_subjects
                ON students.id = student_subjects.student_id

            LEFT JOIN subjects
                ON student_subjects.subject_id = subjects.id

            WHERE students.id = ?

            GROUP BY students.id
        """, (student_id,)).fetchone()

    return dict(row) if row else None



def update_student(
    student_id,
    name,
    class_name,
    school,
    subjects,
    phone,
    monthly_fee,
):
    """Update a student's details while preserving fee history."""

    name = name.strip() if isinstance(name, str) else ""

    if not name:
        raise ValueError("Student name is required.")

    if isinstance(monthly_fee, bool) or not isinstance(monthly_fee, int):
        raise ValueError("Monthly fee must be a whole number of rupees.")

    if monthly_fee < 0:
        raise ValueError("Monthly fee cannot be negative.")

    cleaned_subjects = []
    seen_subjects = set()

    for subject in subjects:
        if not isinstance(subject, str):
            continue

        subject = subject.strip()

        if subject and subject.casefold() not in seen_subjects:
            cleaned_subjects.append(subject)
            seen_subjects.add(subject.casefold())

    if not cleaned_subjects:
        raise ValueError("At least one subject is required.")

    with get_connection() as connection:

        student = connection.execute(
            """
            SELECT monthly_fee
            FROM students
            WHERE id = ?
            """,
            (student_id,),
        ).fetchone()

        if student is None:
            raise ValueError("Student not found.")

        connection.execute(
            """
            UPDATE students
            SET name = ?,
                class_name = ?,
                school = ?,
                phone = ?
            WHERE id = ?
            """,
            (name, class_name, school, phone, student_id),
        )

        # Update fee history only when the fee changes.
        if student["monthly_fee"] != monthly_fee:

            effective_from = date.today().strftime("%Y-%m")

            existing = connection.execute(
                """
                SELECT monthly_fee
                FROM student_fee_history
                WHERE student_id = ?
                  AND effective_from = ?
                """,
                (student_id, effective_from),
            ).fetchone()

            if existing:
                connection.execute(
                    """
                    UPDATE student_fee_history
                    SET monthly_fee = ?
                    WHERE student_id = ?
                      AND effective_from = ?
                    """,
                    (monthly_fee, student_id, effective_from),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO student_fee_history (
                        student_id,
                        monthly_fee,
                        effective_from
                    )
                    VALUES (?, ?, ?)
                    """,
                    (student_id, monthly_fee, effective_from),
                )

            connection.execute(
                """
                UPDATE students
                SET monthly_fee = ?
                WHERE id = ?
                """,
                (monthly_fee, student_id),
            )

        # Replace subject relationships.
        connection.execute(
            """
            DELETE FROM student_subjects
            WHERE student_id = ?
            """,
            (student_id,),
        )

        for subject in cleaned_subjects:

            connection.execute(
                """
                INSERT OR IGNORE INTO subjects (name)
                VALUES (?)
                """,
                (subject,),
            )

            subject_row = connection.execute(
                """
                SELECT id FROM subjects
                WHERE name = ? COLLATE NOCASE
                """,
                (subject,),
            ).fetchone()

            connection.execute(
                """
                INSERT INTO student_subjects (
                    student_id,
                    subject_id
                )
                VALUES (?, ?)
                """,
                (student_id, subject_row["id"]),
            )

    return True


def set_student_active_status(student_id, is_active):
    """Activate or deactivate a student without deleting their records."""

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    if not isinstance(is_active, bool):
        raise ValueError("Student status must be True or False.")

    with get_connection() as connection:

        student = connection.execute(
            """
            SELECT id
            FROM students
            WHERE id = ?
            """,
            (student_id,),
        ).fetchone()

        if student is None:
            raise ValueError("Student not found.")

        connection.execute(
            """
            UPDATE students
            SET is_active = ?
            WHERE id = ?
            """,
            (int(is_active), student_id),
        )

    return True
