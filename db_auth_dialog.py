# from PyQt5 import QtWidgets, QtCore, QtGui
#
#
# class DBAuthDialog(QtWidgets.QDialog):
#     def __init__(self, parent=None):
#         super().__init__(parent)
#         self.setWindowTitle("Database Authentication")
#         self.setModal(True)
#         self.setFixedSize(450, 260)
#         self.setStyleSheet("""
#             QDialog {
#                 background-color: #fdfdfd;
#                 border-radius: 12px;
#             }
#             QLabel {
#                 color: #333;
#             }
#         """)
#
#         layout = QtWidgets.QVBoxLayout(self)
#         layout.setContentsMargins(30, 30, 30, 30)
#         layout.setSpacing(18)
#
#         # --- Title with icon ---
#         titleLayout = QtWidgets.QHBoxLayout()
#         lockIcon = QtWidgets.QLabel()
#         lockIcon.setPixmap(QtGui.QPixmap("icons/lock.png").scaled(
#             28, 28, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
#         title = QtWidgets.QLabel("Authentication Required")
#         title.setStyleSheet("font-size: 18px; font-weight: bold;")
#         titleLayout.addStretch()
#         titleLayout.addWidget(lockIcon)
#         titleLayout.addWidget(title)
#         titleLayout.addStretch()
#
#         # --- Subtitle ---
#         subtitle = QtWidgets.QLabel(
#             "Please enter the security password to unlock DB configuration."
#         )
#         subtitle.setAlignment(QtCore.Qt.AlignCenter)
#         subtitle.setStyleSheet("font-size: 13px; color: #666;")
#
#         # --- Password input with eye icon inside ---
#         self.passwordInput = QtWidgets.QLineEdit()
#         self.passwordInput.setEchoMode(QtWidgets.QLineEdit.Password)
#         self.passwordInput.setPlaceholderText("Enter Password")
#         self.passwordInput.setMinimumHeight(40)
#         self.passwordInput.setStyleSheet("""
#             QLineEdit {
#                 border: 1px solid #ccc;
#                 border-radius: 8px;
#                 padding: 6px 36px 6px 12px; /* space for eye button */
#                 font-size: 14px;
#                 background-color: #fff;
#             }
#             QLineEdit:focus {
#                 border: 1.8px solid #1565c0;
#             }
#         """)
#
#         # Eye toggle button inside QLineEdit
#         self.toggleBtn = QtWidgets.QToolButton(self.passwordInput)
#         self.toggleBtn.setIcon(QtGui.QIcon("icons/eye_closed.png"))
#         self.toggleBtn.setCursor(QtCore.Qt.PointingHandCursor)
#         self.toggleBtn.setCheckable(True)
#         self.toggleBtn.setStyleSheet("QToolButton { border: none; padding: 0px; }")
#         self.toggleBtn.setFixedSize(20, 20)
#         self.toggleBtn.clicked.connect(self.toggle_password)
#
#         # Position eye button inside the QLineEdit
#         def reposition_eye(event=None):
#             self.toggleBtn.move(
#                 self.passwordInput.width() - self.toggleBtn.width() - 8,
#                 (self.passwordInput.height() - self.toggleBtn.height()) // 2
#             )
#         self.passwordInput.resizeEvent = reposition_eye
#
#         # --- Error label ---
#         self.errorLabel = QtWidgets.QLabel("")
#         self.errorLabel.setStyleSheet("color: red; font-size: 12px;")
#         self.errorLabel.setAlignment(QtCore.Qt.AlignCenter)
#
#         # --- Buttons ---
#         btnLayout = QtWidgets.QHBoxLayout()
#         self.okBtn = QtWidgets.QPushButton("Unlock")
#         self.cancelBtn = QtWidgets.QPushButton("Cancel")
#         for btn in (self.okBtn, self.cancelBtn):
#             btn.setMinimumHeight(36)
#             btn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
#             btn.setStyleSheet("QPushButton { border-radius: 6px; font-size: 14px; }")
#
#         self.okBtn.setStyleSheet("""
#             QPushButton {
#                 background-color: #1565c0;
#                 color: white;
#                 font-weight: bold;
#                 padding: 8px 16px;
#             }
#             QPushButton:hover {
#                 background-color: #0d47a1;
#             }
#         """)
#         self.cancelBtn.setStyleSheet("""
#             QPushButton {
#                 background-color: #e0e0e0;
#                 color: #333;
#                 padding: 8px 16px;
#             }
#             QPushButton:hover {
#                 background-color: #bdbdbd;
#             }
#         """)
#
#         btnLayout.addStretch()
#         btnLayout.addWidget(self.okBtn)
#         btnLayout.addWidget(self.cancelBtn)
#
#         # --- Add widgets ---
#         layout.addLayout(titleLayout)
#         layout.addWidget(subtitle)
#         layout.addWidget(self.passwordInput)
#         layout.addWidget(self.errorLabel)
#         layout.addStretch()
#         layout.addLayout(btnLayout)
#
#         # Connections
#         self.okBtn.clicked.connect(self.check_password)
#         self.cancelBtn.clicked.connect(self.reject)
#
#         # Password for authentication (TODO: load from .env instead of hardcoding)
#         self.correct_password = "admin123"
#
#     def toggle_password(self):
#         if self.toggleBtn.isChecked():
#             self.passwordInput.setEchoMode(QtWidgets.QLineEdit.Normal)
#             self.toggleBtn.setIcon(QtGui.QIcon("icons/eye_open.png"))
#         else:
#             self.passwordInput.setEchoMode(QtWidgets.QLineEdit.Password)
#             self.toggleBtn.setIcon(QtGui.QIcon("icons/eye_closed.png"))
#
#     def check_password(self):
#         if self.passwordInput.text() == self.correct_password:
#             self.accept()
#         else:
#             self.errorLabel.setText("❌ Incorrect password, please try again.")
#             self.passwordInput.clear()
