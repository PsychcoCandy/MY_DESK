from app.database.db import get_connection
from datetime import date, datetime

VALID_WEEKDAYS = set(range(7))


def create_batch(name, working_days, description=None, start_date=None):
    """Create a batch with its initial weekly schedule."""

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Batch name is required.")

    name = name.strip()

    if not isinstance(working_days, (list, tuple, set)):
        raise ValueError("Working days must be a list.")

    if not working_days:
        raise ValueError("Select at least one working day.")

    if any(
        isinstance(day, bool)
        or not isinstance(day, int)
        or day not in VALID_WEEKDAYS
        for day in working_days
    ):
        raise ValueError("Invalid working day.")

    working_days = sorted(set(working_days))

    if description is not None:
        if not isinstance(description, str):
            raise ValueError("Description must be text.")

        description = description.strip() or None

    if start_date is None:
        start_date = date.today().isoformat()
    else:
        start_date = _validate_date(start_date)

    with get_connection() as connection:

        existing = connection.execute(
            "SELECT id FROM batches WHERE LOWER(name) = LOWER(?)",
            (name,),
        ).fetchone()

        if existing:
            raise ValueError("A batch with this name already exists.")

        cursor = connection.execute(
            """
            INSERT INTO batches (name, description)
            VALUES (?, ?)
            """,
            (name, description),
        )

        batch_id = cursor.lastrowid

        cursor = connection.execute(
            """
            INSERT INTO batch_schedule_periods (
                batch_id,
                start_date
            )
            VALUES (?, ?)
            """,
            (batch_id, start_date),
        )

        period_id = cursor.lastrowid

        connection.executemany(
            """
            INSERT INTO batch_schedule_days (
                period_id,
                weekday
            )
            VALUES (?, ?)
            """,
            [(period_id, day) for day in working_days],
        )

        # Maintain the existing schedule table temporarily.
        connection.executemany(
            """
            INSERT INTO batch_working_days (batch_id, weekday)
            VALUES (?, ?)
            """,
            [(batch_id, day) for day in working_days],
        )

    return batch_id

def list_batches(active_only=True):
    """Return batches with their current weekly working days."""

    with get_connection() as connection:

        query = """
            SELECT
                b.id,
                b.name,
                b.description,
                b.is_active,
                p.start_date AS schedule_start_date
            FROM batches b
            LEFT JOIN batch_schedule_periods p
                ON b.id = p.batch_id
                AND p.end_date IS NULL
        """

        if active_only:
            query += " WHERE b.is_active = 1"

        query += " ORDER BY b.name COLLATE NOCASE"

        records = connection.execute(query).fetchall()

        batches = []

        for record in records:
            batch = dict(record)

            if batch["schedule_start_date"] is not None:
                days = connection.execute(
                    """
                    SELECT weekday
                    FROM batch_schedule_days
                    WHERE period_id = (
                        SELECT id
                        FROM batch_schedule_periods
                        WHERE batch_id = ?
                          AND end_date IS NULL
                    )
                    ORDER BY weekday
                    """,
                    (batch["id"],),
                ).fetchall()

                batch["working_days"] = [
                    day["weekday"] for day in days
                ]
            else:
                batch["working_days"] = []

            batches.append(batch)

    return batches

def get_batch(batch_id):
    """Return batch details and its current working days."""

    if (
        isinstance(batch_id, bool)
        or not isinstance(batch_id, int)
        or batch_id <= 0
    ):
        raise ValueError("Invalid batch ID.")

    with get_connection() as connection:

        batch = connection.execute(
            """
            SELECT
                id,
                name,
                description,
                is_active
            FROM batches
            WHERE id = ?
            """,
            (batch_id,),
        ).fetchone()

        if batch is None:
            raise ValueError("Batch not found.")

        schedule = connection.execute(
            """
            SELECT id, start_date, end_date
            FROM batch_schedule_periods
            WHERE batch_id = ?
              AND end_date IS NULL
            """,
            (batch_id,),
        ).fetchone()

        working_days = []

        if schedule:
            records = connection.execute(
                """
                SELECT weekday
                FROM batch_schedule_days
                WHERE period_id = ?
                ORDER BY weekday
                """,
                (schedule["id"],),
            ).fetchall()

            working_days = [
                record["weekday"]
                for record in records
            ]

    result = dict(batch)
    result["working_days"] = working_days
    result["schedule_start_date"] = (
        schedule["start_date"] if schedule else None
    )

    return result

def update_batch(
    batch_id,
    name,
    working_days,
    description=None,
    effective_date=None,
):
    """Update batch details and preserve schedule history."""

    if (
        isinstance(batch_id, bool)
        or not isinstance(batch_id, int)
        or batch_id <= 0
    ):
        raise ValueError("Invalid batch ID.")

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Batch name is required.")

    name = name.strip()

    if not isinstance(working_days, (list, tuple, set)):
        raise ValueError("Working days must be a list.")

    if not working_days:
        raise ValueError("Select at least one working day.")

    if any(
        isinstance(day, bool)
        or not isinstance(day, int)
        or day not in VALID_WEEKDAYS
        for day in working_days
    ):
        raise ValueError("Invalid working day.")

    working_days = sorted(set(working_days))

    if description is not None:
        if not isinstance(description, str):
            raise ValueError("Description must be text.")

        description = description.strip() or None

    if effective_date is None:
        effective_date = date.today().isoformat()
    else:
        effective_date = _validate_date(effective_date)

    with get_connection() as connection:

        batch = connection.execute(
            """
            SELECT id
            FROM batches
            WHERE id = ?
            """,
            (batch_id,),
        ).fetchone()

        if batch is None:
            raise ValueError("Batch not found.")

        duplicate = connection.execute(
            """
            SELECT id
            FROM batches
            WHERE LOWER(name) = LOWER(?) AND id != ?
            """,
            (name, batch_id),
        ).fetchone()

        if duplicate:
            raise ValueError(
                "A batch with this name already exists."
            )

        current_schedule = connection.execute(
            """
            SELECT id, start_date
            FROM batch_schedule_periods
            WHERE batch_id = ?
              AND end_date IS NULL
            """,
            (batch_id,),
        ).fetchone()

        current_days = []

        if current_schedule:
            records = connection.execute(
                """
                SELECT weekday
                FROM batch_schedule_days
                WHERE period_id = ?
                ORDER BY weekday
                """,
                (current_schedule["id"],),
            ).fetchall()

            current_days = [
                record["weekday"] for record in records
            ]

        connection.execute(
            """
            UPDATE batches
            SET name = ?, description = ?
            WHERE id = ?
            """,
            (name, description, batch_id),
        )

        # Create a new schedule period only if the days changed.
        if working_days != current_days:

            if current_schedule:
                if effective_date <= current_schedule["start_date"]:
                    raise ValueError(
                        "New schedule date must be after "
                        "the current schedule start date."
                    )

                connection.execute(
                    """
                    UPDATE batch_schedule_periods
                    SET end_date = ?
                    WHERE id = ?
                    """,
                    (effective_date, current_schedule["id"]),
                )

            cursor = connection.execute(
                """
                INSERT INTO batch_schedule_periods (
                    batch_id,
                    start_date
                )
                VALUES (?, ?)
                """,
                (batch_id, effective_date),
            )

            period_id = cursor.lastrowid

            connection.executemany(
                """
                INSERT INTO batch_schedule_days (
                    period_id,
                    weekday
                )
                VALUES (?, ?)
                """,
                [
                    (period_id, day)
                    for day in working_days
                ],
            )

            # Keep the legacy table synchronized temporarily.
            connection.execute(
                """
                DELETE FROM batch_working_days
                WHERE batch_id = ?
                """,
                (batch_id,),
            )

            connection.executemany(
                """
                INSERT INTO batch_working_days (
                    batch_id,
                    weekday
                )
                VALUES (?, ?)
                """,
                [
                    (batch_id, day)
                    for day in working_days
                ],
            )

    return True

def get_batch_schedule_history(batch_id):
    """Return all historical schedules for a batch."""

    if (
        isinstance(batch_id, bool)
        or not isinstance(batch_id, int)
        or batch_id <= 0
    ):
        raise ValueError("Invalid batch ID.")

    with get_connection() as connection:

        batch = connection.execute(
            """
            SELECT id
            FROM batches
            WHERE id = ?
            """,
            (batch_id,),
        ).fetchone()

        if batch is None:
            raise ValueError("Batch not found.")

        periods = connection.execute(
            """
            SELECT
                id,
                start_date,
                end_date
            FROM batch_schedule_periods
            WHERE batch_id = ?
            ORDER BY start_date DESC
            """,
            (batch_id,),
        ).fetchall()

        history = []

        for period in periods:

            days = connection.execute(
                """
                SELECT weekday
                FROM batch_schedule_days
                WHERE period_id = ?
                ORDER BY weekday
                """,
                (period["id"],),
            ).fetchall()

            history.append({
                "start_date": period["start_date"],
                "end_date": period["end_date"],
                "working_days": [
                    day["weekday"] for day in days
                ],
            })

    return history

def set_batch_active_status(batch_id, is_active):
    """Activate or deactivate a batch."""

    if (
        isinstance(batch_id, bool)
        or not isinstance(batch_id, int)
        or batch_id <= 0
    ):
        raise ValueError("Invalid batch ID.")

    if not isinstance(is_active, bool):
        raise ValueError("Batch status must be True or False.")

    with get_connection() as connection:

        batch = connection.execute(
            """
            SELECT id
            FROM batches
            WHERE id = ?
            """,
            (batch_id,),
        ).fetchone()

        if batch is None:
            raise ValueError("Batch not found.")

        connection.execute(
            """
            UPDATE batches
            SET is_active = ?
            WHERE id = ?
            """,
            (int(is_active), batch_id),
        )

    return True

def _validate_date(value):
    """Validate and normalize a date."""

    if isinstance(value, datetime):
        raise ValueError("Invalid date.")

    if isinstance(value, date):
        return value.isoformat()

    if not isinstance(value, str):
        raise ValueError("Date must be in YYYY-MM-DD format.")

    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError("Invalid date. Use YYYY-MM-DD.")


def assign_student_to_batch(student_id, batch_id, start_date):
    """
    Assign a student to a batch or transfer them from their
    existing batch.

    Previous assignment history is preserved.
    """

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    if (
        isinstance(batch_id, bool)
        or not isinstance(batch_id, int)
        or batch_id <= 0
    ):
        raise ValueError("Invalid batch ID.")

    start_date = _validate_date(start_date)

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

        batch = connection.execute(
            """
            SELECT id
            FROM batches
            WHERE id = ? AND is_active = 1
            """,
            (batch_id,),
        ).fetchone()

        if batch is None:
            raise ValueError("Active batch not found.")

        current_assignment = connection.execute(
            """
            SELECT id, batch_id, start_date
            FROM student_batch_history
            WHERE student_id = ?
              AND end_date IS NULL
            """,
            (student_id,),
        ).fetchone()


        if current_assignment is None:

            last_assignment = connection.execute(
                """
                SELECT end_date
                FROM student_batch_history
                WHERE student_id = ?
                ORDER BY start_date DESC
                LIMIT 1
                """,
                (student_id,),
            ).fetchone()

            if last_assignment and start_date <= last_assignment["end_date"]:
                raise ValueError(
                    "New assignment date must be after the "
                    "previous assignment end date."
                )


        if current_assignment:

            if current_assignment["batch_id"] == batch_id:
                raise ValueError(
                    "Student is already assigned to this batch."
                )

            if start_date <= current_assignment["start_date"]:
                raise ValueError(
                    "Transfer date must be after the current "
                    "assignment start date."
                )

            connection.execute(
                """
                UPDATE student_batch_history
                SET end_date = ?
                WHERE id = ?
                """,
                (start_date, current_assignment["id"]),
            )

        connection.execute(
            """
            INSERT INTO student_batch_history (
                student_id,
                batch_id,
                start_date
            )
            VALUES (?, ?, ?)
            """,
            (student_id, batch_id, start_date),
        )

    return True

def get_student_current_batch(student_id):
    """Return the student's currently assigned batch."""

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    with get_connection() as connection:

        assignment = connection.execute(
            """
            SELECT
                b.id AS batch_id,
                b.name AS batch_name,
                h.start_date
            FROM student_batch_history h
            JOIN batches b ON b.id = h.batch_id
            WHERE h.student_id = ?
              AND h.end_date IS NULL
            """,
            (student_id,),
        ).fetchone()

    return dict(assignment) if assignment else None

def get_student_batch_history(student_id):
    """Return all batch assignments for a student."""

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    with get_connection() as connection:

        records = connection.execute(
            """
            SELECT
                b.id AS batch_id,
                b.name AS batch_name,
                h.start_date,
                h.end_date
            FROM student_batch_history h
            JOIN batches b ON b.id = h.batch_id
            WHERE h.student_id = ?
            ORDER BY h.start_date DESC
            """,
            (student_id,),
        ).fetchall()

    return [dict(record) for record in records]
