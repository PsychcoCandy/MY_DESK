
from datetime import date
import calendar

from app.database.db import get_connection



def _generate_monthly_dues(connection, fee_month):
    """Generate missing dues using an existing database connection."""

    last_day = calendar.monthrange(
        int(fee_month[:4]),
        int(fee_month[5:7])
    )[1]

    month_end = f"{fee_month}-{last_day:02d}"

    students = connection.execute(
        """
        SELECT
            students.id,
            (
                SELECT student_fee_history.monthly_fee
                FROM student_fee_history
                WHERE student_fee_history.student_id = students.id
                  AND student_fee_history.effective_from <= ?
                ORDER BY student_fee_history.effective_from DESC
                LIMIT 1
            ) AS applicable_fee
        FROM students
        WHERE students.is_active = 1
          AND students.joining_date <= ?
        """,
        (fee_month, month_end)
    ).fetchall()

    generated_count = 0

    for student in students:
        if student["applicable_fee"] is None:
            continue

        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO tuition_fee_dues (
                student_id,
                fee_month,
                amount_due
            )
            VALUES (?, ?, ?)
            """,
            (
                student["id"],
                fee_month,
                student["applicable_fee"]
            )
        )

        if cursor.rowcount == 1:
            _reallocate_student_payments(
                connection,
                student["id"]
            )
            generated_count += 1

    return generated_count


def generate_monthly_dues(fee_month=None):
    """Generate monthly tuition dues for eligible active students."""

    if fee_month is None:
        fee_month = date.today().strftime("%Y-%m")

    try:
        parsed_month = date.fromisoformat(f"{fee_month}-01")
    except (ValueError, TypeError):
        raise ValueError("Fee month must use YYYY-MM format.")

    if parsed_month.strftime("%Y-%m") != fee_month:
        raise ValueError("Fee month must use YYYY-MM format.")

    with get_connection() as connection:
        return _generate_monthly_dues(connection, fee_month)


def _normalize_fee_month(fee_month=None):
    """Validate and return a YYYY-MM string, defaulting to the current month."""

    if fee_month is None:
        fee_month = date.today().strftime("%Y-%m")

    try:
        parsed_month = date.fromisoformat(f"{fee_month}-01")
    except (ValueError, TypeError):
        raise ValueError("Fee month must use YYYY-MM format.")

    if parsed_month.strftime("%Y-%m") != fee_month:
        raise ValueError("Fee month must use YYYY-MM format.")

    return fee_month


def _previous_month(fee_month):
    """Return the YYYY-MM string immediately before fee_month."""

    year, month = map(int, fee_month.split("-"))
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def _iter_months(start_month, end_month):
    """Yield YYYY-MM strings from start_month through end_month inclusive."""

    year, month = map(int, start_month.split("-"))
    end_year, end_month_num = map(int, end_month.split("-"))

    while (year, month) <= (end_year, end_month_num):
        yield f"{year:04d}-{month:02d}"
        month += 1
        if month > 12:
            month = 1
            year += 1


def _get_past_months_to_check(connection, current_month):
    """Return past YYYY-MM months from the earliest active joining month."""

    last_past_month = _previous_month(current_month)

    earliest_row = connection.execute(
        """
        SELECT MIN(joining_date) AS earliest_joining_date
        FROM students
        WHERE is_active = 1
        """
    ).fetchone()

    if (
        earliest_row is None
        or earliest_row["earliest_joining_date"] is None
    ):
        return []

    earliest_month = earliest_row["earliest_joining_date"][:7]
    return list(_iter_months(earliest_month, last_past_month))


def preview_missing_past_dues(current_month=None):
    """
    Count missing monthly dues and total fee amount for active students
    from their joining month up to the month before current_month.
    """

    current_month = _normalize_fee_month(current_month)
    dues_count = 0
    total_amount = 0

    with get_connection() as connection:
        for fee_month in _get_past_months_to_check(
            connection, current_month
        ):
            last_day = calendar.monthrange(
                int(fee_month[:4]),
                int(fee_month[5:7])
            )[1]
            month_end = f"{fee_month}-{last_day:02d}"

            rows = connection.execute(
                """
                SELECT
                    (
                        SELECT student_fee_history.monthly_fee
                        FROM student_fee_history
                        WHERE student_fee_history.student_id = students.id
                          AND student_fee_history.effective_from <= ?
                        ORDER BY student_fee_history.effective_from DESC
                        LIMIT 1
                    ) AS applicable_fee
                FROM students
                LEFT JOIN tuition_fee_dues
                    ON tuition_fee_dues.student_id = students.id
                   AND tuition_fee_dues.fee_month = ?
                WHERE students.is_active = 1
                  AND students.joining_date <= ?
                  AND tuition_fee_dues.id IS NULL
                """,
                (fee_month, fee_month, month_end)
            ).fetchall()

            for row in rows:
                if row["applicable_fee"] is None:
                    continue
                dues_count += 1
                total_amount += row["applicable_fee"]

    return {
        "dues_count": dues_count,
        "total_amount": total_amount,
    }


def generate_past_monthly_dues(current_month=None):
    """
    Generate missing monthly dues for active students from their
    joining month up to the month before current_month.
    """

    current_month = _normalize_fee_month(current_month)
    generated_count = 0

    with get_connection() as connection:
        for fee_month in _get_past_months_to_check(
            connection, current_month
        ):
            generated_count += _generate_monthly_dues(
                connection,
                fee_month
            )

    return generated_count

def record_payment(
    student_id,
    amount,
    payment_date=None,
    notes=None
):
    """
    Record money received from a student.

    Payments are automatically allocated to the oldest outstanding
    fee months. Any remaining amount becomes advance credit.
    """

    # Validate student ID.
    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    # Validate payment amount.
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ValueError("Payment must be a whole number of rupees.")

    if amount <= 0:
        raise ValueError("Payment must be greater than zero.")

    # Validate payment date.
    if payment_date is None:
        payment_date = date.today().isoformat()

    try:
        parsed_date = date.fromisoformat(payment_date)
    except (ValueError, TypeError):
        raise ValueError("Payment date must use YYYY-MM-DD format.")

    if parsed_date.isoformat() != payment_date:
        raise ValueError("Payment date must use YYYY-MM-DD format.")

    if notes is not None and not isinstance(notes, str):
        raise ValueError("Payment notes must be text.")

    cleaned_notes = notes.strip() if notes else None

    with get_connection() as connection:

        # Confirm that the student exists.
        student = connection.execute(
            """
            SELECT id
            FROM students
            WHERE id = ?
            """,
            (student_id,)
        ).fetchone()

        if student is None:
            raise ValueError("Student not found.")

        # Preserve the legacy fee_month column.
        # New accounting uses payment allocations instead.
        legacy_fee_month = parsed_date.strftime("%Y-%m")

        cursor = connection.execute(
            """
            INSERT INTO tuition_payments (
                student_id,
                fee_month,
                amount,
                payment_date,
                notes
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                student_id,
                legacy_fee_month,
                amount,
                parsed_date.isoformat(),
                cleaned_notes
            )
        )

        payment_id = cursor.lastrowid

        # Automatically allocate all payments oldest-month-first.
        _reallocate_student_payments(connection, student_id)

        return payment_id

def _build_fee_summary(student):
    """Build a complete fee summary from a student database row."""

    total_dues = student["total_dues"]
    total_waived = student["total_waived"]
    total_received = student["total_received"]
    total_allocated = student["total_allocated"]

    net_dues = total_dues - total_waived
    outstanding = net_dues - total_allocated
    advance_balance = total_received - total_allocated

    if net_dues == 0:
        status = "Advance" if advance_balance > 0 else "No dues"
    elif outstanding == 0:
        status = "Paid"
    elif total_allocated == 0:
        status = "Unpaid"
    else:
        status = "Partial"

    summary = {
        "student_id": student["id"],
        "name": student["name"],
        "monthly_fee": student["monthly_fee"],
        "total_dues": total_dues,
        "total_waived": total_waived,
        "net_dues": net_dues,
        "total_received": total_received,
        "total_paid": total_received,
        "total_allocated": total_allocated,
        "outstanding": outstanding,
        "advance_balance": advance_balance,
        "status": status,
    }

    if "is_active" in student.keys():
        summary["is_active"] = bool(student["is_active"])

    return summary


def get_student_fee_summary(student_id):
    """Return the overall tuition fee summary for one student."""

    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    with get_connection() as connection:
        student = connection.execute(
            """
            SELECT
                s.id,
                s.name,
                s.monthly_fee,

                COALESCE((
                    SELECT SUM(d.amount_due)
                    FROM tuition_fee_dues d
                    WHERE d.student_id = s.id
                ), 0) AS total_dues,

                COALESCE((
                    SELECT SUM(w.amount_waived)
                    FROM tuition_fee_waivers w
                    JOIN tuition_fee_dues d ON d.id = w.due_id
                    WHERE d.student_id = s.id
                ), 0) AS total_waived,

                COALESCE((
                    SELECT SUM(p.amount)
                    FROM tuition_payments p
                    WHERE p.student_id = s.id
                ), 0) AS total_received,

                COALESCE((
                    SELECT SUM(a.amount_allocated)
                    FROM tuition_payment_allocations a
                    JOIN tuition_fee_dues d ON d.id = a.due_id
                    WHERE d.student_id = s.id
                ), 0) AS total_allocated

            FROM students s
            WHERE s.id = ?
            """,
            (student_id,)
        ).fetchone()

    if student is None:
        return None

    return _build_fee_summary(student)


def list_student_fee_summaries():
    """Return fee summaries for all students, including inactive students."""

    with get_connection() as connection:
        students = connection.execute(
            """
            SELECT
                s.id,
                s.name,
                s.monthly_fee,
                s.is_active,

                COALESCE((
                    SELECT SUM(d.amount_due)
                    FROM tuition_fee_dues d
                    WHERE d.student_id = s.id
                ), 0) AS total_dues,

                COALESCE((
                    SELECT SUM(w.amount_waived)
                    FROM tuition_fee_waivers w
                    JOIN tuition_fee_dues d ON d.id = w.due_id
                    WHERE d.student_id = s.id
                ), 0) AS total_waived,

                COALESCE((
                    SELECT SUM(p.amount)
                    FROM tuition_payments p
                    WHERE p.student_id = s.id
                ), 0) AS total_received,

                COALESCE((
                    SELECT SUM(a.amount_allocated)
                    FROM tuition_payment_allocations a
                    JOIN tuition_fee_dues d ON d.id = a.due_id
                    WHERE d.student_id = s.id
                ), 0) AS total_allocated

            FROM students s
            ORDER BY s.name COLLATE NOCASE
            """
        ).fetchall()

    return [_build_fee_summary(student) for student in students]

def get_payment_dashboard_data(fee_month=None):
    """Generate current monthly dues and return all student fee summaries."""

    generate_monthly_dues(fee_month)

    return list_student_fee_summaries()

def _reallocate_student_payments(connection, student_id):
    """
    Reallocate all payments for a student to the oldest
    outstanding, non-waived fee months first.

    Any unallocated amount remains as advance credit.
    """

    # Remove existing allocations so they can be rebuilt.
    connection.execute(
        """
        DELETE FROM tuition_payment_allocations
        WHERE payment_id IN (
            SELECT id
            FROM tuition_payments
            WHERE student_id = ?
        )
        """,
        (student_id,)
    )

    # Fetch all payments in chronological order.
    payments = connection.execute(
        """
        SELECT id, amount
        FROM tuition_payments
        WHERE student_id = ?
        ORDER BY payment_date, id
        """,
        (student_id,)
    ).fetchall()

    # Fetch all dues, oldest month first, excluding waived amounts.
    dues = connection.execute(
        """
        SELECT
            d.id,
            d.amount_due,
            d.amount_due - COALESCE(
                (
                    SELECT SUM(w.amount_waived)
                    FROM tuition_fee_waivers w
                    WHERE w.due_id = d.id
                ), 0
            ) AS net_due
        FROM tuition_fee_dues d
        WHERE d.student_id = ?
        ORDER BY d.fee_month ASC, d.id ASC
        """,
        (student_id,)
    ).fetchall()

    # Calculate how much of each due is still payable.
    remaining_dues = []

    for due in dues:
        if due["net_due"] < 0:
            raise ValueError(
                "Waivers exceed the original fee due."
            )

        remaining_dues.append({
            "due_id": due["id"],
            "remaining": due["net_due"]
        })

    due_index = 0

    for payment in payments:
        remaining_payment = payment["amount"]

        while remaining_payment > 0 and due_index < len(remaining_dues):

            current_due = remaining_dues[due_index]

            # Skip fully paid or zero-value dues.
            if current_due["remaining"] == 0:
                due_index += 1
                continue

            allocated_amount = min(
                remaining_payment,
                current_due["remaining"]
            )

            connection.execute(
                """
                INSERT INTO tuition_payment_allocations (
                    payment_id,
                    due_id,
                    amount_allocated
                )
                VALUES (?, ?, ?)
                """,
                (
                    payment["id"],
                    current_due["due_id"],
                    allocated_amount
                )
            )

            current_due["remaining"] -= allocated_amount
            remaining_payment -= allocated_amount

            if current_due["remaining"] == 0:
                due_index += 1


def repair_payment_allocations():
    """Reallocate existing payments across dues for every student."""

    with get_connection() as connection:
        students = connection.execute(
            """
            SELECT id
            FROM students
            ORDER BY id
            """
        ).fetchall()

        for student in students:
            _reallocate_student_payments(
                connection,
                student["id"]
            )

    return len(students)


def waive_student_fee(student_id, fee_month, reason=None):
    """
    Waive a student's full tuition fee for one month.

    Any payment previously allocated to that fee is released
    and automatically reallocated to older outstanding dues
    or retained as advance credit.
    """

    # Validate student ID.
    if (
        isinstance(student_id, bool)
        or not isinstance(student_id, int)
        or student_id <= 0
    ):
        raise ValueError("Invalid student ID.")

    # Validate fee month.
    try:
        parsed_month = date.fromisoformat(f"{fee_month}-01")
    except (ValueError, TypeError):
        raise ValueError("Fee month must use YYYY-MM format.")

    if parsed_month.strftime("%Y-%m") != fee_month:
        raise ValueError("Fee month must use YYYY-MM format.")

    # Validate reason.
    if reason is not None and not isinstance(reason, str):
        raise ValueError("Waiver reason must be text.")

    cleaned_reason = reason.strip() if reason else None

    with get_connection() as connection:

        # Find the student's fee due for the selected month.
        due = connection.execute(
            """
            SELECT id, amount_due
            FROM tuition_fee_dues
            WHERE student_id = ?
              AND fee_month = ?
            """,
            (student_id, fee_month)
        ).fetchone()

        if due is None:
            raise ValueError(
                "No fee due exists for this student and month."
            )

        # Find how much has already been waived.
        existing_waiver = connection.execute(
            """
            SELECT COALESCE(SUM(amount_waived), 0) AS total_waived
            FROM tuition_fee_waivers
            WHERE due_id = ?
            """,
            (due["id"],)
        ).fetchone()

        remaining_amount = (
            due["amount_due"] - existing_waiver["total_waived"]
        )

        if remaining_amount <= 0:
            raise ValueError("This fee has already been fully waived.")

        # Record the remaining waiver amount.
        cursor = connection.execute(
            """
            INSERT INTO tuition_fee_waivers (
                due_id,
                amount_waived,
                reason
            )
            VALUES (?, ?, ?)
            """,
            (
                due["id"],
                remaining_amount,
                cleaned_reason
            )
        )

        waiver_id = cursor.lastrowid

        # Reallocate payments after removing the waived obligation.
        _reallocate_student_payments(connection, student_id)

        return waiver_id

def waive_monthly_fees(fee_month, reason=None):
    """Waive the remaining fee obligations for all active students in a month."""

    try:
        parsed_month = date.fromisoformat(f"{fee_month}-01")
    except (ValueError, TypeError):
        raise ValueError("Fee month must use YYYY-MM format.")

    if parsed_month.strftime("%Y-%m") != fee_month:
        raise ValueError("Fee month must use YYYY-MM format.")

    if reason is not None and not isinstance(reason, str):
        raise ValueError("Reason must be text.")

    with get_connection() as connection:

        # Generate any missing dues within this same transaction.
        generated_count = _generate_monthly_dues(connection, fee_month)

        dues = connection.execute(
            """
            SELECT
                tuition_fee_dues.id,
                tuition_fee_dues.student_id,
                tuition_fee_dues.amount_due,
                COALESCE(SUM(tuition_fee_waivers.amount_waived), 0)
                    AS total_waived
            FROM tuition_fee_dues
            JOIN students
                ON students.id = tuition_fee_dues.student_id
            LEFT JOIN tuition_fee_waivers
                ON tuition_fee_waivers.due_id = tuition_fee_dues.id
            WHERE tuition_fee_dues.fee_month = ?
              AND students.is_active = 1
            GROUP BY tuition_fee_dues.id
            """,
            (fee_month,)
        ).fetchall()

        students_affected = set()
        total_waived = 0

        for due in dues:
            remaining_amount = due["amount_due"] - due["total_waived"]

            if remaining_amount <= 0:
                continue

            connection.execute(
                """
                INSERT INTO tuition_fee_waivers (
                    due_id,
                    amount_waived,
                    reason
                )
                VALUES (?, ?, ?)
                """,
                (
                    due["id"],
                    remaining_amount,
                    reason.strip() if reason else None
                )
            )

            students_affected.add(due["student_id"])
            total_waived += remaining_amount

        # Reallocate payments once per affected student.
        for student_id in students_affected:
            _reallocate_student_payments(connection, student_id)

        return {
            "fee_month": fee_month,
            "students_waived": len(students_affected),
            "total_waived": total_waived,
            "dues_generated": generated_count,
        }



def preview_monthly_fee_waiver(fee_month):
    """
    Preview a bulk monthly fee waiver without modifying the database.
    """

    try:
        parsed_month = date.fromisoformat(f"{fee_month}-01")
    except (ValueError, TypeError):
        raise ValueError("Fee month must use YYYY-MM format.")

    if parsed_month.strftime("%Y-%m") != fee_month:
        raise ValueError("Fee month must use YYYY-MM format.")

    last_day = calendar.monthrange(
        parsed_month.year,
        parsed_month.month
    )[1]

    month_end = f"{fee_month}-{last_day:02d}"

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                s.id AS student_id,
                s.name,
                s.joining_date,

                d.id AS due_id,
                d.amount_due,

                COALESCE((
                    SELECT SUM(w.amount_waived)
                    FROM tuition_fee_waivers w
                    WHERE w.due_id = d.id
                ), 0) AS already_waived,

                (
                    SELECT h.monthly_fee
                    FROM student_fee_history h
                    WHERE h.student_id = s.id
                      AND h.effective_from <= ?
                    ORDER BY h.effective_from DESC
                    LIMIT 1
                ) AS applicable_fee

            FROM students s

            LEFT JOIN tuition_fee_dues d
                ON d.student_id = s.id
                AND d.fee_month = ?

            WHERE s.is_active = 1

            ORDER BY s.name COLLATE NOCASE
            """,
            (fee_month, fee_month)
        ).fetchall()

    students_to_waive = set()
    total_amount = 0
    dues_to_generate = 0

    for row in rows:

        if row["due_id"] is not None:
            remaining = (
                row["amount_due"] - row["already_waived"]
            )

        else:
            if (
                row["applicable_fee"] is None
                or row["joining_date"] > month_end
            ):
                continue

            remaining = row["applicable_fee"]
            dues_to_generate += 1

        if remaining <= 0:
            continue

        students_to_waive.add(row["student_id"])
        total_amount += remaining

    return {
        "fee_month": fee_month,
        "students_to_waive": len(students_to_waive),
        "total_amount": total_amount,
        "dues_to_generate": dues_to_generate,
    }


def list_student_payment_history(student_id):
    """
    Return a student's payment history, newest payment first.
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
            SELECT id
            FROM students
            WHERE id = ?
            """,
            (student_id,)
        ).fetchone()

        if student is None:
            raise ValueError("Student not found.")

        rows = connection.execute(
            """
            SELECT
                id,
                amount,
                payment_date,
                notes
            FROM tuition_payments
            WHERE student_id = ?
            ORDER BY payment_date DESC, id DESC
            """,
            (student_id,)
        ).fetchall()

        return [dict(row) for row in rows]
