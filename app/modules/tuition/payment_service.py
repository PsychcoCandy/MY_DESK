
from datetime import date
import calendar

from app.database.db import get_connection


def generate_monthly_dues(fee_month=None):
    """
    Generate monthly tuition dues for all eligible active students.

    Uses the fee applicable to the requested month.
    Existing dues are never duplicated.

    Returns the number of newly generated dues.
    """

    if fee_month is None:
        fee_month = date.today().strftime("%Y-%m")

    # Validate the requested month.
    try:
        parsed_month = date.fromisoformat(f"{fee_month}-01")
    except (ValueError, TypeError):
        raise ValueError("Fee month must use YYYY-MM format.")

    if parsed_month.strftime("%Y-%m") != fee_month:
        raise ValueError("Fee month must use YYYY-MM format.")

    # Last day of the requested month.
    last_day = calendar.monthrange(
        parsed_month.year,
        parsed_month.month
    )[1]

    month_end = f"{fee_month}-{last_day:02d}"

    generated_count = 0

    with get_connection() as connection:

        # Find active students and their applicable monthly fees.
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

        for student in students:

            # Skip students without applicable fee history.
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
                generated_count += 1

    return generated_count


def record_payment(
    student_id,
    fee_month,
    amount,
    payment_date=None,
    notes=None
):
    """Record a payment against an existing monthly fee due."""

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

    # Validate fee month.
    try:
        parsed_month = date.fromisoformat(f"{fee_month}-01")
    except (ValueError, TypeError):
        raise ValueError("Fee month must use YYYY-MM format.")

    if parsed_month.strftime("%Y-%m") != fee_month:
        raise ValueError("Fee month must use YYYY-MM format.")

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

    with get_connection() as connection:

        # Find the student's monthly fee due.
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
            raise ValueError("Monthly fee due not found.")

        # Calculate previous payments.
        result = connection.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS total_paid
            FROM tuition_payments
            WHERE student_id = ?
              AND fee_month = ?
            """,
            (student_id, fee_month)
        ).fetchone()

        total_paid = result["total_paid"]
        outstanding = due["amount_due"] - total_paid

        if amount > outstanding:
            raise ValueError(
                f"Payment exceeds outstanding balance of ₹{outstanding}."
            )

        # Save the payment.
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
                fee_month,
                amount,
                parsed_date.isoformat(),
                notes.strip() if notes else None
            )
        )

        return cursor.lastrowid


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
                COALESCE(
                    (
                        SELECT SUM(d.amount_due)
                        FROM tuition_fee_dues d
                        WHERE d.student_id = s.id
                    ), 0
                ) AS total_dues,
                COALESCE(
                    (
                        SELECT SUM(p.amount)
                        FROM tuition_payments p
                        WHERE p.student_id = s.id
                    ), 0
                ) AS total_paid
            FROM students s
            WHERE s.id = ?
            """,
            (student_id,)
        ).fetchone()

    if student is None:
        return None

    total_dues = student["total_dues"]
    total_paid = student["total_paid"]
    outstanding = total_dues - total_paid

    if total_dues == 0:
        status = "No dues"
    elif outstanding == 0:
        status = "Paid"
    elif total_paid == 0:
        status = "Unpaid"
    else:
        status = "Partial"

    return {
        "student_id": student["id"],
        "name": student["name"],
        "monthly_fee": student["monthly_fee"],
        "total_dues": total_dues,
        "total_paid": total_paid,
        "outstanding": outstanding,
        "status": status,
    }
