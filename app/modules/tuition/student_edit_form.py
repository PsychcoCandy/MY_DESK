"""Edit Student page (StudentEditForm) inside the MY DESK page router."""

from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QDateEdit,
    QFrame,
    QFormLayout,
    QLabel,
    QMessageBox,
    QWidget,
)

from app.modules.tuition.batch_service import (
    assign_student_to_batch,
    get_student_current_batch,
    list_batches,
)
from app.modules.tuition.student_form_base import BaseStudentFormPage
from app.modules.tuition.student_service import get_student, update_student
from app.ui.components import parse_amount_text


class StudentEditForm(BaseStudentFormPage):
    """Fixed Warm Sand page for editing an existing student."""

    def __init__(
        self,
        student_id: int | None = None,
        parent: QWidget | None = None,
    ):
        self.student_id: int | None = None
        self._current_batch_id: int | None = None
        self._loaded_student: dict | None = None

        super().__init__(
            title="Edit Student",
            subtitle="Update student details, monthly fee, and batch assignment.",
            save_button_text="Save Changes",
            parent=parent,
        )
        self.load_student(student_id)

    def _build_joining_date_row(
        self,
        card: QFrame,
        form: QFormLayout,
    ) -> None:
        self.joining_date_label = QLabel("—", card)
        self.joining_date_label.setObjectName("muted")
        self._muted_labels.append(self.joining_date_label)
        self._add_form_row(form, "Joining date", self.joining_date_label)

    def _build_batch_extra_rows(
        self,
        card: QFrame,
        form: QFormLayout,
    ) -> None:
        self.effective_date_input = QDateEdit(card)
        self.effective_date_input.setCalendarPopup(True)
        self.effective_date_input.setDisplayFormat("dd MMM yyyy")
        self.effective_date_input.setDate(QDate.currentDate())
        self.effective_date_input.setMinimumHeight(34)
        self._register_calendar_edit(self.effective_date_input)
        self._effective_date_label = self._add_form_row(
            form,
            "Transfer date",
            self.effective_date_input,
        )
        self._effective_date_label.setVisible(False)
        self.effective_date_input.setVisible(False)

    def _on_batch_selection_changed(self) -> None:
        super()._on_batch_selection_changed()
        selected_batch_id = self.batch_combo.currentData()
        show_transfer_date = (
            selected_batch_id is not None
            and selected_batch_id != self._current_batch_id
        )
        self._effective_date_label.setVisible(show_transfer_date)
        self.effective_date_input.setVisible(show_transfer_date)

    def load_student(self, student_id: int | None) -> bool:
        """Load the given student's current details and batch into the form."""
        self.student_id = student_id
        self._current_batch_id = None
        self._loaded_student = None

        if student_id is None:
            self.page_header.set_subtitle(
                "Select a student to edit their details."
            )
            self.name_input.clear()
            self.class_input.clear()
            self.school_input.clear()
            self.subjects_input.clear()
            self.phone_input.clear()
            self.fee_input.clear()
            self.joining_date_label.setText("—")
            self.batch_combo.clear()
            self.batch_combo.addItem("No batch assigned", None)
            self._batches_by_id = {}
            self._on_batch_selection_changed()
            self.save_button.setEnabled(False)
            return False

        student = get_student(student_id)
        if not student:
            self.save_button.setEnabled(False)
            QMessageBox.warning(
                self,
                "Student Not Found",
                "This student could not be found.",
            )
            return False

        self._loaded_student = student
        self.save_button.setEnabled(True)
        self.page_header.set_subtitle(f"Update details for {student['name']}.")

        self.name_input.setText(student["name"])
        self.class_input.setText(student["class_name"] or "")
        self.school_input.setText(student["school"] or "")
        self.subjects_input.setText(student["subjects"] or "")
        self.phone_input.setText(student["phone"] or "")
        self.fee_input.setText(str(student["monthly_fee"]))
        self.joining_date_label.setText(student["joining_date"] or "—")

        current_batch = get_student_current_batch(student_id)
        self._current_batch_id = (
            current_batch["batch_id"] if current_batch else None
        )

        active_batches = list_batches(active_only=True)
        self._batches_by_id = {batch["id"]: batch for batch in active_batches}

        self.batch_combo.clear()
        if current_batch is not None:
            self.batch_combo.addItem(
                f"Current: {current_batch['batch_name']}",
                current_batch["batch_id"],
            )
            for batch in active_batches:
                if batch["id"] != current_batch["batch_id"]:
                    self.batch_combo.addItem(batch["name"], batch["id"])
        else:
            self.batch_combo.addItem("No batch assigned", None)
            for batch in active_batches:
                self.batch_combo.addItem(batch["name"], batch["id"])

        self.batch_combo.setCurrentIndex(0)
        self.effective_date_input.setDate(QDate.currentDate())
        self._on_batch_selection_changed()
        return True

    def _on_save_clicked(self) -> None:
        self.save_changes()

    def save_changes(self) -> bool:
        """Validate inputs, save student updates, and emit saved(student_id)."""
        if self.student_id is None:
            return False

        try:
            monthly_fee = parse_amount_text(
                self.fee_input.text(),
                field_name="Monthly fee",
                allow_zero=True,
            )

            update_student(
                self.student_id,
                self.name_input.text(),
                self.class_input.text(),
                self.school_input.text(),
                self._parse_subjects(),
                self.phone_input.text(),
                monthly_fee,
            )
        except ValueError as error:
            QMessageBox.warning(
                self,
                "Invalid Details",
                str(error),
            )
            return False
        except Exception as error:
            QMessageBox.critical(
                self,
                "Save Failed",
                f"Could not update student details:\n{error}",
            )
            return False

        selected_batch_id = self.batch_combo.currentData()
        if (
            selected_batch_id is not None
            and selected_batch_id != self._current_batch_id
        ):
            effective_date = self.effective_date_input.date().toString(
                "yyyy-MM-dd"
            )
            try:
                assign_student_to_batch(
                    self.student_id,
                    selected_batch_id,
                    effective_date,
                )
            except ValueError as error:
                QMessageBox.warning(
                    self,
                    "Batch Transfer Warning",
                    (
                        "Student details were saved, "
                        f"but batch transfer could not be applied:\n{error}"
                    ),
                )
                return False

        QMessageBox.information(
            self,
            "Success",
            "Student details updated successfully!",
        )
        self.saved.emit(self.student_id)
        return True
