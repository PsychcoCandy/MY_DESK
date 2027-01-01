
from datetime import date, datetime

from app.database.db import get_connection


VALID_CANCELLATION_TYPES = {
    "holiday",
    "teacher_leave",
    "batch_cancelled",
}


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


def create_class_cancellation(
    cancellation_type,
    start_date,
    end_date,
    batch_id=None,
    reason=None,
):
    """Create a holiday, teacher leave, or batch cancellation."""

    if cancellation_type not in VALID_CANCELLATION_TYPES:
        raise ValueError("Invalid cancellation type.")

    start_date = _validate_date(start_date)
    end_date = _validate_date(end_date)

    if end_date < start_date:
        raise ValueError("End date cannot be before start date.")

    if cancellation_type == "batch_cancelled":

        if (
            isinstance(batch_id, bool)
            or not isinstance(batch_id, int)
            or batch_id <= 0
        ):
            raise ValueError("A valid batch ID is required.")

    elif batch_id is not None:
        raise ValueError(
            "Batch ID must only be provided for batch cancellations."
        )

    if reason is not None:
        if not isinstance(reason, str):
            raise ValueError("Reason must be text.")

        reason = reason.strip()

        if not reason:
            reason = None

    with get_connection() as connection:

        if cancellation_type == "batch_cancelled":

            batch = connection.execute(
                """
                SELECT id
                FROM batches
                WHERE id = ?
                """,
                (batch_id,),
            ).fetchone()

            if batch is None:
                raise ValueError("Batch does not exist.")

        existing = connection.execute(
            """
            SELECT id
            FROM class_cancellations
            WHERE cancellation_type = ?
              AND start_date = ?
              AND end_date = ?
              AND (
                  (batch_id IS NULL AND ? IS NULL)
                  OR batch_id = ?
              )
            """,
            (
                cancellation_type,
                start_date,
                end_date,
                batch_id,
                batch_id,
            ),
        ).fetchone()

        if existing:
            raise ValueError(
                "An identical holiday or cancellation already exists."
            )

        cursor = connection.execute(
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
                cancellation_type,
                start_date,
                end_date,
                batch_id,
                reason,
            ),
        )

        return cursor.lastrowid


def list_class_cancellations(
    start_date=None,
    end_date=None,
    batch_id=None,
):
    """
    List cancellation records.

    If a date range is provided, return cancellations
    that overlap that range.

    If batch_id is provided, include:
    - General holidays
    - Teacher leave
    - Cancellations for that batch
    """

    if start_date is not None:
        start_date = _validate_date(start_date)

    if end_date is not None:
        end_date = _validate_date(end_date)

    if (
        start_date is not None
        and end_date is not None
        and end_date < start_date
    ):
        raise ValueError("End date cannot be before start date.")

    if batch_id is not None:
        if (
            isinstance(batch_id, bool)
            or not isinstance(batch_id, int)
            or batch_id <= 0
        ):
            raise ValueError("Invalid batch ID.")

    query = """
        SELECT
            c.id,
            c.cancellation_type,
            c.start_date,
            c.end_date,
            c.batch_id,
            b.name AS batch_name,
            c.reason,
            c.created_at
        FROM class_cancellations c
        LEFT JOIN batches b
            ON b.id = c.batch_id
        WHERE 1 = 1
    """

    params = []

    if start_date is not None:
        query += " AND c.end_date >= ?"
        params.append(start_date)

    if end_date is not None:
        query += " AND c.start_date <= ?"
        params.append(end_date)

    if batch_id is not None:
        query += """
            AND (
                c.batch_id IS NULL
                OR c.batch_id = ?
            )
        """
        params.append(batch_id)

    query += """
        ORDER BY c.start_date DESC, c.id DESC
    """

    with get_connection() as connection:

        rows = connection.execute(
            query,
            params,
        ).fetchall()

    return [dict(row) for row in rows]
