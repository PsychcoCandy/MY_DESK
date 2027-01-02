"""Add Student page (StudentForm) inside the MY DESK page router."""

from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QDateEdit, QFrame, QFormLayout, QMessageBox, QWidget

from app.modules.tuition.batch_service import (
    assign_student_to_batch,
    list_batches,
)
from app.modules.tuition.student_form_base import BaseStudentFormPage
from app.modules.tuition.student_service import (
    find_duplicate_students,
    register_student,
)
from app.ui.components import parse_amount_text


class StudentForm(BaseStudentFormPage):
    """Fixed Warm Sand page for registering a new student."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(
            title="Add Student",
            subtitle=(
                "Register a new student, set their monthly fee, "
                "and optionally assign a batch."
            ),
            save_button_text="Save Student",
            parent=parent,
        )
        self.reset_form()

    def _build_joining_date_row(
        self,
        card: QFrame,
        form: QFormLayout,
    ) -> None:
        self.joining_date_input = QDateEdit(card)
        self.joining_date_input.setCalendarPopup(True)
        self.joining_date_input.setDisplayFormat("dd MMM yyyy")
        self.joining_date_input.setDate(QDate.currentDate())
        self.joining_date_input.setMinimumHeight(34)
        self._register_calendar_edit(self.joining_date_input)
        self._add_form_row(form, "Joining date", self.joining_date_input)

    def reload_batches(self) -> None:
        """Reload active batches into the batch selector."""
        batches = list_batches(active_only=True)
        self._batches_by_id = {batch["id"]: batch for batch in batches}

        current_selection = self.batch_combo.currentData()
        self.batch_combo.clear()
        self.batch_combo.addItem("No batch assigned", None)
        for batch in batches:
            self.batch_combo.addItem(batch["name"], batch["id"])

        idx = self.batch_combo.findData(current_selection)
        self.batch_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._on_batch_selection_changed()

    def reset_form(self) -> None:
        """Clear all inputs to defaults for a new student entry."""
        self.name_input.clear()
        self.class_input.clear()
        self.school_input.clear()
        self.subjects_input.clear()
        self.phone_input.clear()
        self.fee_input.clear()
        self.joining_date_input.setDate(QDate.currentDate())
        self.reload_batches()
        self.batch_combo.setCurrentIndex(0)

    def _on_save_clicked(self) -> None:
        self.save_student()

    def save_student(self) -> int | None:
        """Validate inputs, save the new student, and emit saved(student_id)."""
        subjects = self._parse_subjects()
        joining_date = self.joining_date_input.date().toString("yyyy-MM-dd")

        if subjects and find_duplicate_students(
            self.name_input.text(),
            self.phone_input.text().strip(),
        ):
            confirmation = QMessageBox.question(
                self,
                "Possible Duplicate Student",
                (
                    "A student with the same name and phone number "
                    "already exists.\n\n"
                    "Do you still want to register this student?"
                ),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if confirmation != QMessageBox.StandardButton.Yes:
                return None

        try:
            monthly_fee = parse_amount_text(
                self.fee_input.text(),
                field_name="Monthly fee",
                allow_zero=True,
            )

            student_id = register_student(
                name=self.name_input.text(),
                class_name=self.class_input.text().strip(),
                school=self.school_input.text().strip(),
                subjects=subjects,
                phone=self.phone_input.text().strip(),
                monthly_fee=monthly_fee,
                joining_date=joining_date,
            )
        except ValueError as error:
            QMessageBox.warning(
                self,
                "Invalid Information",
                str(error),
            )
            return None
        except Exception as error:
            QMessageBox.critical(
                self,
                "Registration Failed",
                f"Could not save the student.\n\n{error}",
            )
            return None

        selected_batch_id = self.batch_combo.currentData()
        if selected_batch_id is not None:
            try:
                assign_student_to_batch(
                    student_id,
                    selected_batch_id,
                    joining_date,
                )
            except Exception as error:
                QMessageBox.warning(
                    self,
                    "Batch Assignment Warning",
                    (
                        f"Student saved (ID: {student_id}), "
                        f"but batch assignment failed:\n{error}"
                    ),
                )

        QMessageBox.information(
            self,
            "Student Registered",
            f"Student registered successfully!\nStudent ID: {student_id}",
        )
        self.reset_form()
        self.saved.emit(student_id)
        return student_id
