from datetime import date, datetime

from app.database.db import get_connection
from datetime import timedelta

VALID_ATTENDANCE_STATUSES = {"present", "absent", "leave"}


def validate_attendance_date(attendance_date):
    """Validate and normalize an attendance date."""

    if isinstance(attendance_date, datetime):
        raise ValueError("Invalid attendance date.")

    if isinstance(attendance_date, date):
        return attendance_date.isoformat()

    if not isinstance(attendance_date, str):
        raise ValueError("Attendance date must be a valid date.")

    try:
        return date.fromisoformat(attendance_date).isoformat()
    except ValueError:
        raise ValueError("Invalid attendance date. Use YYYY-MM-DD.")


def validate_date_range(start_date, end_date):
    """Validate and normalize an attendance reporting date range."""

    start_date = validate_attendance_date(start_date)
    end_date = validate_attendance_date(end_date)

    if end_date < start_date:
        raise ValueError(
            "End date cannot be before start date."
        )

    return start_date, end_date


def _get_student_batch_history(connection, student_id):
    """Return all batch assignments for a student in chronological order."""

    records = connection.execute(
        """
        SELECT
            id,
            batch_id,
            start_date,
            end_date
        FROM student_batch_history
        WHERE student_id = ?
        ORDER BY start_date, id
        """,
        (student_id,),
    ).fetchall()

    return [dict(record) for record in records]


def _get_student_batch_for_date(connection, student_id, target_date):
    """Find the student's batch assignment on a particular date."""

    record = connection.execute(
        """
        SELECT id, batch_id, start_date, end_date
        FROM student_batch_history
        WHERE student_id = ?
          AND start_date <= ?
          AND (end_date IS NULL OR end_date > ?)
        ORDER BY start_date DESC, id DESC
        LIMIT 1
        """,
        (student_id, target_date, target_date),
    ).fetchone()

    return dict(record) if record else None


def _get_batch_schedule_history(connection, batch_id):
    """Return all schedule periods for a batch in chronological order."""

    records = connection.execute(
        """
        SELECT
            id,
            batch_id,
            start_date,
            end_date
        FROM batch_schedule_periods
        WHERE batch_id = ?
        ORDER BY start_date, id
        """,
        (batch_id,),
    ).fetchall()

    return [dict(record) for record in records]


def _get_schedule_working_days(connection, schedule_period_id):
    """Return the weekdays configured for a schedule period."""

    records = connection.execute(
        """
        SELECT weekday
        FROM batch_schedule_days
        WHERE period_id = ?
        ORDER BY weekday
        """,
        (schedule_period_id,),
    ).fetchall()

    return {record["weekday"] for record in records}


def _get_schedule_for_date(connection, batch_id, target_date):
    """Find the batch schedule that applies on a particular date."""

    record = connection.execute(
        """
        SELECT id, start_date, end_date
        FROM batch_schedule_periods
        WHERE batch_id = ?
          AND start_date <= ?
          AND (end_date IS NULL OR end_date > ?)
        ORDER BY start_date DESC, id DESC
        LIMIT 1
        """,
        (batch_id, target_date, target_date),
    ).fetchone()

    return dict(record) if record else None


def _get_class_cancellations(connection, start_date, end_date, batch_id):
    """Return cancellations affecting a batch within a date range."""

    records = connection.execute(
        """
        SELECT
            id,
            cancellation_type,
            start_date,
            end_date,
            batch_id
        FROM class_cancellations
        WHERE start_date <= ?
          AND end_date >= ?
          AND (
              batch_id IS NULL
              OR batch_id = ?
          )
        ORDER BY start_date, id
        """,
        (end_date, start_date, batch_id),
    ).fetchall()

    return [dict(record) for record in records]


def _is_class_cancelled(target_date, batch_id, cancellations):
    """Check whether a date is cancelled for a particular batch."""

    for cancellation in cancellations:
        if not (
            cancellation["start_date"]
            <= target_date
            <= cancellation["end_date"]
        ):
            continue

        if cancellation["batch_id"] is None:
            return True

        if cancellation["batch_id"] == batch_id:
            return True

    return False

def _get_student_schedule_calendar(
    connection,
    student_id,
    start_date,
    end_date,
    filter_batch_id=None,
):

    """Return scheduled and cancelled class dates for a student."""

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    assignments = _get_student_batch_history(
        connection, student_id
    )

    cancellations = connection.execute(
        """
        SELECT
            id,
            cancellation_type,
            start_date,
            end_date,
            batch_id
        FROM class_cancellations
        WHERE start_date <= ?
          AND end_date >= ?
        """,
        (end_date, start_date),
    ).fetchall()

    cancellations = [dict(record) for record in cancellations]

    scheduled_dates = []
    cancelled_dates = []

    current_date = start

    while current_date <= end:
        target_date = current_date.isoformat()

        assignment = next(
            (
                item
                for item in assignments
                if item["start_date"] <= target_date
                and (
                    item["end_date"] is None
                    or item["end_date"] > target_date
                )
                and (
                    filter_batch_id is None
                    or item["batch_id"] == filter_batch_id
                )
            ),
            None,
        )

        if assignment is not None:
            batch_id = assignment["batch_id"]

            schedule = _get_schedule_for_date(
                connection, batch_id, target_date
            )

            if schedule is not None:
                working_days = _get_schedule_working_days(
                    connection, schedule["id"]
                )

                if current_date.weekday() in working_days:
                    if _is_class_cancelled(
                        target_date, batch_id, cancellations
                    ):
                        cancelled_dates.append(target_date)
                    else:
                        scheduled_dates.append(target_date)

        current_date += timedelta(days=1)

    return {
        "scheduled_dates": scheduled_dates,
        "cancelled_dates": cancelled_dates,
    }

def get_student_scheduled_dates(student_id, start_date, end_date):
    """Return scheduled, non-cancelled class dates for a student."""

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    start_date, end_date = validate_date_range(
        start_date, end_date
    )

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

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

        assignments = _get_student_batch_history(
            connection, student_id
        )

        cancellations = connection.execute(
            """
            SELECT
                id,
                cancellation_type,
                start_date,
                end_date,
                batch_id
            FROM class_cancellations
            WHERE start_date <= ?
              AND end_date >= ?
            """,
            (end_date, start_date),
        ).fetchall()

        cancellations = [dict(record) for record in cancellations]

        scheduled_dates = []

        current_date = start

        while current_date <= end:
            target_date = current_date.isoformat()

            assignment = next(
                (
                    item for item in assignments
                    if item["start_date"] <= target_date
                    and (
                        item["end_date"] is None
                        or item["end_date"] > target_date
                    )
                ),
                None,
            )

            if assignment is not None:
                batch_id = assignment["batch_id"]

                schedule = _get_schedule_for_date(
                    connection, batch_id, target_date
                )

                if schedule is not None:
                    working_days = _get_schedule_working_days(
                        connection, schedule["id"]
                    )

                    if current_date.weekday() in working_days:
                        if not _is_class_cancelled(
                            target_date, batch_id, cancellations
                        ):
                            scheduled_dates.append(target_date)

            current_date += timedelta(days=1)

    return scheduled_dates


def mark_attendance(student_id, attendance_date, status, notes=None):
    """
    Record or update attendance for one student on a particular date.
    """

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    attendance_date = validate_attendance_date(attendance_date)

    if attendance_date > date.today().isoformat():
        raise ValueError("Attendance date cannot be in the future.")

    if not isinstance(status, str) or status not in VALID_ATTENDANCE_STATUSES:
        raise ValueError(
            "Status must be present, absent, or leave."
        )

    if notes is not None:
        if not isinstance(notes, str):
            raise ValueError("Notes must be text.")

        notes = notes.strip() or None

    with get_connection() as connection:

        student_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(students)"
            ).fetchall()
        }

        if "joining_date" in student_columns:
            student = connection.execute(
                """
                SELECT id, joining_date
                FROM students
                WHERE id = ?
                """,
                (student_id,),
            ).fetchone()
        else:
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

        if (
            "joining_date" in student.keys()
            and student["joining_date"]
            and attendance_date < student["joining_date"]
        ):
            raise ValueError(
                "Attendance date cannot be before the student's joining date."
            )

        connection.execute(
            """
            INSERT INTO student_attendance (
                student_id,
                attendance_date,
                status,
                notes
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT(student_id, attendance_date)
            DO UPDATE SET
                status = excluded.status,
                notes = excluded.notes
            """,
            (student_id, attendance_date, status, notes),
        )

    return True

def get_attendance_for_date(attendance_date):
    """
    Return attendance records for all students on a selected date.
    """

    attendance_date = validate_attendance_date(attendance_date)

    with get_connection() as connection:
        records = connection.execute(
            """
            SELECT
                s.id AS student_id,
                s.name,
                s.class_name,
                s.is_active,
                a.status,
                a.notes
            FROM students s
            LEFT JOIN student_attendance a
                ON s.id = a.student_id
                AND a.attendance_date = ?
            ORDER BY s.name COLLATE NOCASE
            """,
            (attendance_date,),
        ).fetchall()

    return [dict(record) for record in records]

def get_student_attendance_summary(student_id):
    """
    Return attendance statistics for one student.
    """

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    with get_connection() as connection:
        student = connection.execute(
            """
            SELECT id, name
            FROM students
            WHERE id = ?
            """,
            (student_id,),
        ).fetchone()

        if student is None:
            raise ValueError("Student not found.")

        summary = connection.execute(
            """
            SELECT
                COUNT(*) AS total_recorded,
                SUM(CASE WHEN status = 'present' THEN 1 ELSE 0 END)
                    AS present_days,
                SUM(CASE WHEN status = 'absent' THEN 1 ELSE 0 END)
                    AS absent_days,
                SUM(CASE WHEN status = 'leave' THEN 1 ELSE 0 END)
                    AS leave_days
            FROM student_attendance
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchone()

    present = summary["present_days"] or 0
    absent = summary["absent_days"] or 0
    leave = summary["leave_days"] or 0
    total = summary["total_recorded"] or 0

    counted_days = present + absent

    attendance_percentage = (
        round((present / counted_days) * 100, 2)
        if counted_days > 0
        else 0
    )

    return {
        "student_id": student["id"],
        "name": student["name"],
        "total_recorded": total,
        "present_days": present,
        "absent_days": absent,
        "leave_days": leave,
        "attendance_percentage": attendance_percentage,
        "counted_days": counted_days,
    }


def get_student_attendance_report(
    student_id, start_date, end_date
):
    """Return a date-wise attendance report for a student."""

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    start_date, end_date = validate_date_range(
        start_date, end_date
    )

    today = date.today().isoformat()

    # Future dates must not appear in attendance reports.
    report_end_date = min(end_date, today)

    with get_connection() as connection:
        student = connection.execute(
            """
            SELECT id, name
            FROM students
            WHERE id = ?
            """,
            (student_id,),
        ).fetchone()

        if student is None:
            raise ValueError("Student not found.")

        scheduled_dates = []
        cancelled_dates = []

        if start_date <= report_end_date:
            calendar = _get_student_schedule_calendar(
                connection,
                student_id,
                start_date,
                report_end_date,
            )

            scheduled_dates = calendar["scheduled_dates"]
            cancelled_dates = calendar["cancelled_dates"]

        attendance_records = connection.execute(
            """
            SELECT attendance_date, status, notes
            FROM student_attendance
            WHERE student_id = ?
              AND attendance_date >= ?
              AND attendance_date <= ?
            """,
            (student_id, start_date, report_end_date),
        ).fetchall() if start_date <= report_end_date else []

    attendance_by_date = {
        record["attendance_date"]: dict(record)
        for record in attendance_records
    }

    present_days = 0
    absent_days = 0
    leave_days = 0
    unmarked_days = 0

    daily_details = []

    for attendance_date in scheduled_dates:
        record = attendance_by_date.get(attendance_date)

        if record is None:
            status = "unmarked"
            notes = None
            unmarked_days += 1
        else:
            status = record["status"]
            notes = record["notes"]

            if status == "present":
                present_days += 1
            elif status == "absent":
                absent_days += 1
            elif status == "leave":
                leave_days += 1

        daily_details.append({
            "date": attendance_date,
            "status": status,
            "notes": notes,
        })

    for attendance_date in cancelled_dates:
        daily_details.append({
            "date": attendance_date,
            "status": "cancelled",
            "notes": None,
        })

    daily_details.sort(key=lambda item: item["date"])

    counted_days = present_days + absent_days

    attendance_percentage = (
        round((present_days / counted_days) * 100, 2)
        if counted_days > 0
        else 0
    )

    return {
        "student_id": student_id,
        "student_name": student["name"],
        "start_date": start_date,
        "end_date": report_end_date,
        "scheduled_days": len(scheduled_dates),
        "present_days": present_days,
        "absent_days": absent_days,
        "leave_days": leave_days,
        "unmarked_days": unmarked_days,
        "cancelled_days": len(cancelled_dates),
        "counted_days": counted_days,
        "attendance_percentage": attendance_percentage,
        "daily_details": daily_details,
    }


def get_batch_attendance_report(batch_id, start_date, end_date):
    """Return an aggregate attendance report for a batch."""

    if (
        isinstance(batch_id, bool)
        or not isinstance(batch_id, int)
        or batch_id <= 0
    ):
        raise ValueError("Invalid batch ID.")

    start_date, end_date = validate_date_range(
        start_date, end_date
    )

    today = date.today().isoformat()
    report_end_date = min(end_date, today)

    with get_connection() as connection:

        batch = connection.execute(
            """
            SELECT id, name
            FROM batches
            WHERE id = ?
            """,
            (batch_id,),
        ).fetchone()

        if batch is None:
            raise ValueError("Batch not found.")

        students = []

        if start_date <= report_end_date:
            students = connection.execute(
                """
                SELECT DISTINCT
                    s.id AS student_id,
                    s.name AS student_name,
                    s.class_name
                FROM students s
                JOIN student_batch_history h
                    ON h.student_id = s.id
                WHERE h.batch_id = ?
                  AND h.start_date <= ?
                  AND (
                      h.end_date IS NULL
                      OR h.end_date > ?
                  )
                ORDER BY s.name, s.id
                """,
                (
                    batch_id,
                    report_end_date,
                    start_date,
                ),
            ).fetchall()

        student_reports = []

        totals = {
            "scheduled_days": 0,
            "present_days": 0,
            "absent_days": 0,
            "leave_days": 0,
            "unmarked_days": 0,
            "cancelled_days": 0,
            "counted_days": 0,
        }

        for student in students:

            student_id = student["student_id"]

            calendar = _get_student_schedule_calendar(
                connection,
                student_id,
                start_date,
                report_end_date,
                filter_batch_id=batch_id,
            )

            attendance_records = connection.execute(
                """
                SELECT attendance_date, status, notes
                FROM student_attendance
                WHERE student_id = ?
                  AND attendance_date BETWEEN ? AND ?
                """,
                (
                    student_id,
                    start_date,
                    report_end_date,
                ),
            ).fetchall()

            attendance_by_date = {
                record["attendance_date"]: dict(record)
                for record in attendance_records
            }

            counts = {
                "scheduled_days": len(calendar["scheduled_dates"]),
                "present_days": 0,
                "absent_days": 0,
                "leave_days": 0,
                "unmarked_days": 0,
                "cancelled_days": len(calendar["cancelled_dates"]),
            }

            daily_details = []

            for attendance_date in calendar["scheduled_dates"]:

                record = attendance_by_date.get(attendance_date)

                if record is None:
                    status = "unmarked"
                    counts["unmarked_days"] += 1
                    notes = None
                else:
                    status = record["status"]
                    counts[f"{status}_days"] += 1
                    notes = record["notes"]

                daily_details.append({
                    "date": attendance_date,
                    "status": status,
                    "notes": notes,
                })

            for attendance_date in calendar["cancelled_dates"]:
                daily_details.append({
                    "date": attendance_date,
                    "status": "cancelled",
                    "notes": None,
                })

            daily_details.sort(key=lambda item: item["date"])

            counts["counted_days"] = (
                counts["present_days"] + counts["absent_days"]
            )

            attendance_percentage = (
                counts["present_days"]
                / counts["counted_days"]
                * 100
                if counts["counted_days"]
                else 0
            )

            student_report = {
                "student_id": student_id,
                "student_name": student["student_name"],
                "class_name": student["class_name"],
                **counts,
                "attendance_percentage": round(
                    attendance_percentage, 2
                ),
                "daily_details": daily_details,
            }

            student_reports.append(student_report)

            for key in totals:
                totals[key] += counts[key]

        batch_counted_days = (
            totals["present_days"] + totals["absent_days"]
        )

        batch_attendance_percentage = (
            totals["present_days"]
            / batch_counted_days
            * 100
            if batch_counted_days
            else 0
        )

        return {
            "batch_id": batch["id"],
            "batch_name": batch["name"],
            "start_date": start_date,
            "end_date": report_end_date,
            "total_students": len(student_reports),
            **totals,
            "attendance_percentage": round(
                batch_attendance_percentage, 2
            ),
            "students": student_reports,
        }


def get_batch_attendance_rankings(batch_id, start_date, end_date):
    """Return attendance rankings for students in a batch."""

    report = get_batch_attendance_report(
        batch_id,
        start_date,
        end_date,
    )

    students = report["students"]

    # Best attendance: highest percentage first.
    # Students with zero counted days are excluded.
    best_attendance = sorted(
        (
            student
            for student in students
            if student["counted_days"] > 0
        ),
        key=lambda student: (
            -student["attendance_percentage"],
            student["student_name"].casefold(),
            student["student_id"],
        ),
    )

    # Most absences: highest absent-day count first.
    # All students are included.
    most_absences = sorted(
        students,
        key=lambda student: (
            -student["absent_days"],
            student["student_name"].casefold(),
            student["student_id"],
        ),
    )

    # Most leaves: highest leave-day count first.
    # All students are included.
    most_leaves = sorted(
        students,
        key=lambda student: (
            -student["leave_days"],
            student["student_name"].casefold(),
            student["student_id"],
        ),
    )

    return {
        "batch_id": report["batch_id"],
        "batch_name": report["batch_name"],
        "start_date": report["start_date"],
        "end_date": report["end_date"],
        "best_attendance": best_attendance,
        "most_absences": most_absences,
        "most_leaves": most_leaves,
    }


def get_attendance_dashboard(start_date, end_date):
    """Return attendance statistics across all batches."""

    start_date, end_date = validate_date_range(
        start_date, end_date
    )

    today = date.today().isoformat()
    report_end_date = min(end_date, today)

    with get_connection() as connection:
        batches = connection.execute(
            """
            SELECT id, name
            FROM batches
            ORDER BY name, id
            """
        ).fetchall()

    batch_reports = []

    totals = {
        "scheduled_days": 0,
        "present_days": 0,
        "absent_days": 0,
        "leave_days": 0,
        "unmarked_days": 0,
        "cancelled_days": 0,
        "counted_days": 0,
    }

    unique_students = set()

    for batch in batches:
        report = get_batch_attendance_report(
            batch["id"],
            start_date,
            end_date,
        )

        for key in totals:
            totals[key] += report[key]

        for student in report["students"]:
            unique_students.add(student["student_id"])

        batch_reports.append({
            "batch_id": report["batch_id"],
            "batch_name": report["batch_name"],
            "total_students": report["total_students"],
            "scheduled_days": report["scheduled_days"],
            "present_days": report["present_days"],
            "absent_days": report["absent_days"],
            "leave_days": report["leave_days"],
            "unmarked_days": report["unmarked_days"],
            "cancelled_days": report["cancelled_days"],
            "counted_days": report["counted_days"],
            "attendance_percentage": report[
                "attendance_percentage"
            ],
        })

    counted_days = (
        totals["present_days"] + totals["absent_days"]
    )

    attendance_percentage = (
        totals["present_days"] / counted_days * 100
        if counted_days
        else 0
    )

    return {
        "start_date": start_date,
        "end_date": report_end_date,
        "total_batches": len(batch_reports),
        "total_students": len(unique_students),
        **totals,
        "attendance_percentage": round(
            attendance_percentage, 2
        ),
        "batches": batch_reports,
    }

def get_batch_attendance_roster(batch_id, attendance_date):
    """Return active students scheduled in a batch on a given date."""

    if (
        isinstance(batch_id, bool)
        or not isinstance(batch_id, int)
        or batch_id <= 0
    ):
        raise ValueError("Invalid batch ID.")

    attendance_date = validate_attendance_date(attendance_date)

    with get_connection() as connection:

        batch = connection.execute(
            """
            SELECT id
            FROM batches
            WHERE id = ?
              AND is_active = 1
            """,
            (batch_id,),
        ).fetchone()

        if batch is None:
            raise ValueError("Active batch not found.")

        students = connection.execute(
            """
            SELECT
                s.id AS student_id,
                s.name,
                s.class_name,
                s.joining_date,
                a.status,
                a.notes
            FROM students s

            INNER JOIN student_batch_history h
                ON s.id = h.student_id

            LEFT JOIN student_attendance a
                ON s.id = a.student_id
                AND a.attendance_date = ?

            WHERE s.is_active = 1
              AND h.batch_id = ?
              AND h.start_date <= ?
              AND (
                  h.end_date IS NULL
                  OR h.end_date > ?
              )

            ORDER BY s.name COLLATE NOCASE
            """,
            (
                attendance_date,
                batch_id,
                attendance_date,
                attendance_date,
            ),
        ).fetchall()

        roster = []

        for student in students:

            student = dict(student)

            if student["joining_date"] > attendance_date:
                continue

            calendar = _get_student_schedule_calendar(
                connection,
                student["student_id"],
                attendance_date,
                attendance_date,
                filter_batch_id=batch_id,
            )

            if attendance_date not in calendar["scheduled_dates"]:
                continue

            roster.append(student)

    return roster