import sys
from PySide6.QtWidgets import QApplication
from app.modules.tuition.student_form import StudentForm

app = QApplication(sys.argv)

window = StudentForm()
window.show()

sys.exit(app.exec())