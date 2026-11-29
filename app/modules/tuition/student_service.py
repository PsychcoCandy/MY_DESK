
from datetime import date

from app.database.db import get_connection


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

