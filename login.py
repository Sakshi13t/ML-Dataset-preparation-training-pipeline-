import sys, os, hashlib
from PyQt5 import QtWidgets, QtGui, QtCore
import pymysql
from dotenv import load_dotenv

load_dotenv()


class LoginDialog(QtWidgets.QDialog):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("MRP Setup Application - Login")
        self.authenticated = False

        # === Fullscreen Window ===
        self.showFullScreen()
        self.setObjectName("LoginWindow")

        # === Full Background Image (proper scaling) ===
        bg_pixmap = QtGui.QPixmap("icons/login_background.jpg")
        if not bg_pixmap.isNull():
            palette = self.palette()
            scaled_bg = bg_pixmap.scaled(
                self.size(), QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation
            )
            palette.setBrush(QtGui.QPalette.Window, QtGui.QBrush(scaled_bg))
            self.setPalette(palette)
        self.setAutoFillBackground(True)

        # === Centered Main Layout ===
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setAlignment(QtCore.Qt.AlignCenter)
        main_layout.setContentsMargins(100, 100, 100, 100)

        # === Login Card (slightly wider now) ===
        self.form_container = QtWidgets.QFrame()
        self.form_container.setMaximumWidth(580)
        self.form_container.setStyleSheet("""
            QFrame {
                background-color: rgba(255, 255, 255, 0.9);
                border-radius: 15px;
            }
        """)

        # Shadow for depth
        shadow = QtWidgets.QGraphicsDropShadowEffect()
        shadow.setBlurRadius(30)
        shadow.setColor(QtGui.QColor(0, 0, 0, 140))
        shadow.setXOffset(0)
        shadow.setYOffset(5)
        self.form_container.setGraphicsEffect(shadow)

        # === Card Inner Layout ===
        form_layout = QtWidgets.QVBoxLayout(self.form_container)
        form_layout.setContentsMargins(50, 40, 50, 50)
        form_layout.setSpacing(22)
        form_layout.setAlignment(QtCore.Qt.AlignTop)

        # === Company Logo ===
        logo_label = QtWidgets.QLabel()
        logo_pixmap = QtGui.QPixmap("icons/amazin_logo.png")
        if not logo_pixmap.isNull():
            logo_pixmap = logo_pixmap.scaled(160, 160, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
            logo_label.setPixmap(logo_pixmap)
        logo_label.setAlignment(QtCore.Qt.AlignCenter)
        form_layout.addWidget(logo_label)

        # === Title ===
        title_label = QtWidgets.QLabel("MRP Setup Application")
        title_label.setAlignment(QtCore.Qt.AlignCenter)
        title_label.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: 700;
                color: #2c3e50;
            }
        """)
        form_layout.addWidget(title_label)

        # === Username Field ===
        self.username_input = QtWidgets.QLineEdit()
        self.username_input.setPlaceholderText("Username")
        self.username_input.setFixedHeight(48)
        self.username_input.setStyleSheet("""
            QLineEdit {
                border: 2px solid #bdc3c7;
                border-radius: 8px;
                padding-left: 40px;
                font-size: 16px;
                background: #ffffff;
            }
            QLineEdit:focus {
                border: 2px solid #2980b9;
            }
        """)
        user_action = QtWidgets.QAction(self.username_input)
        user_action.setIcon(QtGui.QIcon("icons/user.png"))
        self.username_input.addAction(user_action, QtWidgets.QLineEdit.LeadingPosition)
        form_layout.addWidget(self.username_input)

        # === Password Field ===
        self.password_input = QtWidgets.QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QtWidgets.QLineEdit.Password)
        self.password_input.setFixedHeight(48)
        self.password_input.setStyleSheet("""
            QLineEdit {
                border: 2px solid #bdc3c7;
                border-radius: 8px;
                padding-left: 40px;
                padding-right: 35px;
                font-size: 16px;
                background: #ffffff;
            }
            QLineEdit:focus {
                border: 2px solid #2980b9;
            }
        """)
        pass_action = QtWidgets.QAction(self.password_input)
        pass_action.setIcon(QtGui.QIcon("icons/lock.png"))
        self.password_input.addAction(pass_action, QtWidgets.QLineEdit.LeadingPosition)

        # Eye toggle
        self.toggle_password_btn = QtWidgets.QToolButton(self.password_input)
        self.toggle_password_btn.setIcon(QtGui.QIcon("icons/eye_closed.png"))
        self.toggle_password_btn.setCheckable(True)
        self.toggle_password_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.toggle_password_btn.setStyleSheet("border: none; padding: 0px;")
        self.toggle_password_btn.setFixedSize(22, 22)
        self.toggle_password_btn.clicked.connect(self.toggle_password_visibility)
        self.password_input.resizeEvent = self.update_toggle_position
        form_layout.addWidget(self.password_input)

        # === Status Label ===
        self.status_label = QtWidgets.QLabel("")
        self.status_label.setAlignment(QtCore.Qt.AlignCenter)
        self.status_label.setStyleSheet("color: red; font-size: 13px;")
        self.status_label.setVisible(False)
        form_layout.addWidget(self.status_label)

        # === Login Button ===
        self.login_button = QtWidgets.QPushButton("Login")
        self.login_button.setFixedHeight(50)
        self.login_button.setStyleSheet("""
            QPushButton {
                background-color: #2980b9;
                color: white;
                border-radius: 8px;
                font-size: 18px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #3498db; }
            QPushButton:pressed { background-color: #1f618d; }
        """)
        self.login_button.clicked.connect(self.authenticate_user)
        form_layout.addWidget(self.login_button)

        # Add card to main layout
        main_layout.addWidget(self.form_container, 0, QtCore.Qt.AlignCenter)

    # === Eye toggle position ===
    def update_toggle_position(self, event):
        self.toggle_password_btn.move(
            self.password_input.width() - 28,
            (self.password_input.height() - 22) // 2
        )

    # === Password visibility toggle ===
    def toggle_password_visibility(self):
        if self.toggle_password_btn.isChecked():
            self.password_input.setEchoMode(QtWidgets.QLineEdit.Normal)
            self.toggle_password_btn.setIcon(QtGui.QIcon("icons/eye_open.png"))
        else:
            self.password_input.setEchoMode(QtWidgets.QLineEdit.Password)
            self.toggle_password_btn.setIcon(QtGui.QIcon("icons/eye_closed.png"))

    def authenticate_user(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()

        if not username or not password:
            QtWidgets.QMessageBox.warning(self, "Login Error", "Please enter both username and password.")
            return

        # Hardcoded credentials (offline fallback)
        fallback_user = "admin"
        fallback_password = "mrp@start"

        # Direct hardcoded check — no MySQL needed
        if username == fallback_user and password == fallback_password:
            self.authenticated = True
            self.accept()
            return

        # If you still want to try DB when available
        try:
            conn = pymysql.connect(
                host=os.getenv("DB_HOST"),
                user=os.getenv("DB_USER"),
                password=os.getenv("DB_PASSWORD"),
                database="mastereplms"
            )
            cursor = conn.cursor()
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            cursor.execute(
                "SELECT id FROM app_users WHERE username=%s AND password_hash=%s",
                (username, password_hash)
            )
            result = cursor.fetchone()
            cursor.close()
            conn.close()

            if result:
                self.authenticated = True
                self.accept()
            else:
                QtWidgets.QMessageBox.warning(self, "Login Error", "Invalid username or password.")
        except Exception as e:
            print(f"DB unavailable: {e}")
            # Fallback mode
            if username == fallback_user and password == fallback_password:
                self.authenticated = True
                self.accept()
            else:
                QtWidgets.QMessageBox.warning(self, "Login Error", "Invalid username or password (offline mode).")

    # === Authentication ===
    # def authenticate_user(self):
    #     username = self.username_input.text().strip()
    #     password = self.password_input.text().strip()
    #
    #     if not username or not password:
    #         QtWidgets.QMessageBox.warning(self, "Login Error", "Please enter both username and password.")
    #         return
    #
    #     password_hash = hashlib.sha256(password.encode()).hexdigest()
    #     fallback_user = "admin"
    #     fallback_pass_hash = hashlib.sha256("mrp@start".encode()).hexdigest()
    #
    #     try:
    #         conn = pymysql.connect(
    #             host=os.getenv("DB_HOST"),
    #             user=os.getenv("DB_USER"),
    #             password=os.getenv("DB_PASSWORD"),
    #             database="mastereplms"
    #         )
    #         cursor = conn.cursor()
    #         cursor.execute(
    #             "SELECT id FROM app_users WHERE username=%s AND password_hash=%s",
    #             (username, password_hash)
    #         )
    #         result = cursor.fetchone()
    #         cursor.close()
    #         conn.close()
    #
    #         if result:
    #             self.authenticated = True
    #             self.accept()
    #         else:
    #             QtWidgets.QMessageBox.warning(self, "Login Error", "Invalid username or password.")
    #     except Exception as e:
    #         print(f"DB unavailable: {e}")
    #         if username == fallback_user and password_hash == fallback_pass_hash:
    #             self.authenticated = True
    #             self.accept()
    #         else:
    #             QtWidgets.QMessageBox.warning(self, "Login Error", "Invalid username or password (offline mode).")


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    dlg = LoginDialog()
    if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.authenticated:
        print("Login successful!")
    sys.exit(app.exec_())




# import sys, os, hashlib
# from PyQt5 import QtWidgets, QtGui, QtCore
# import pymysql
# from dotenv import load_dotenv
#
# load_dotenv()  # Load DB credentials from .env
#
# class LoginDialog(QtWidgets.QDialog):
#     def __init__(self):
#         super().__init__()
#
#         self.setWindowTitle("MRP Monitoring Dashboard - Login")
#         self.setWindowFlags(QtCore.Qt.Window | QtCore.Qt.WindowTitleHint | QtCore.Qt.WindowSystemMenuHint)
#         self.authenticated = False
#
#         # === Maximized window (still allows title bar buttons) ===
#         self.showMaximized()
#
#         # === Background Image ===
#         self.setStyleSheet("""
#             QDialog {
#                 border-image: url("icons/login_background.jpg") 0 0 0 0 stretch stretch;
#             }
#         """)
#
#         # === Main Layout ===
#         main_layout = QtWidgets.QVBoxLayout(self)
#         main_layout.setContentsMargins(0, 0, 0, 0)
#         main_layout.setAlignment(QtCore.Qt.AlignCenter)
#
#         # === Login Form Container ===
#         form_container = QtWidgets.QFrame()
#         form_container.setFixedSize(400, 350)
#         form_container.setStyleSheet("""
#             QFrame {
#                 background-color: rgba(255, 255, 255, 0.9);  /* slightly transparent */
#                 border-radius: 15px;
#                 border: 1px solid rgba(255, 255, 255, 0.3);
#             }
#         """)
#
#         # Shadow effect
#         shadow = QtWidgets.QGraphicsDropShadowEffect()
#         shadow.setBlurRadius(25)
#         shadow.setXOffset(0)
#         shadow.setYOffset(0)
#         shadow.setColor(QtGui.QColor(0, 0, 0, 120))
#         form_container.setGraphicsEffect(shadow)
#
#         form_layout = QtWidgets.QVBoxLayout(form_container)
#         form_layout.setContentsMargins(40, 40, 40, 40)
#         form_layout.setSpacing(20)
#
#         # App Title
#         title_label = QtWidgets.QLabel("MRP Monitoring Dashboard")
#         title_label.setAlignment(QtCore.Qt.AlignCenter)
#         title_label.setWordWrap(True)
#         title_label.setStyleSheet("""
#             QLabel {
#                 font-size: 22px;
#                 font-weight: bold;
#                 color: #2c3e50;
#                 background-color: rgba(255, 255, 255, 0);  /* transparent */
#                 padding: 5px 0;
#             }
#         """)
#         form_layout.addWidget(title_label)
#
#         # Username Input with icon
#         self.username_input = QtWidgets.QLineEdit()
#         self.username_input.setPlaceholderText("Username")
#         self.username_input.setFixedHeight(40)
#         self.username_input.setStyleSheet("""
#             QLineEdit {
#                 border: 2px solid #bdc3c7;
#                 border-radius: 8px;
#                 padding-left: 35px;
#                 font-size: 14px;
#             }
#             QLineEdit:focus {
#                 border: 2px solid #2980b9;
#             }
#         """)
#
#         user_action = QtWidgets.QAction(self.username_input)
#         user_action.setIcon(QtGui.QIcon("icons/user.png"))
#         self.username_input.addAction(user_action, QtWidgets.QLineEdit.LeadingPosition)
#         form_layout.addWidget(self.username_input)
#
#         # Password Input with icon
#         self.password_input = QtWidgets.QLineEdit()
#         self.password_input.setPlaceholderText("Password")
#         self.password_input.setEchoMode(QtWidgets.QLineEdit.Password)
#         self.password_input.setFixedHeight(40)
#         self.password_input.setStyleSheet("""
#             QLineEdit {
#                 border: 2px solid #bdc3c7;
#                 border-radius: 8px;
#                 padding-left: 35px;
#                 font-size: 14px;
#             }
#             QLineEdit:focus {
#                 border: 2px solid #2980b9;
#             }
#         """)
#         pass_action = QtWidgets.QAction(self.password_input)
#         pass_action.setIcon(QtGui.QIcon("icons/lock.png"))
#         self.password_input.addAction(pass_action, QtWidgets.QLineEdit.LeadingPosition)
#         form_layout.addWidget(self.password_input)
#
#         # Status Label
#         self.status_label = QtWidgets.QLabel("")
#         self.status_label.setAlignment(QtCore.Qt.AlignCenter)
#         self.status_label.setStyleSheet("color: red; font-size: 12px;")
#         self.status_label.setVisible(False)  # hidden initially
#         form_layout.addWidget(self.status_label)
#
#         # Login Button
#         self.login_button = QtWidgets.QPushButton("Login")
#         self.login_button.setFixedHeight(45)
#         self.login_button.setStyleSheet("""
#             QPushButton {
#                 background-color: #2980b9;
#                 color: white;
#                 border-radius: 8px;
#                 font-size: 16px;
#             }
#             QPushButton:hover {
#                 background-color: #3498db;
#             }
#             QPushButton:pressed {
#                 background-color: #1f618d;
#             }
#         """)
#         self.login_button.clicked.connect(self.authenticate_user)
#         form_layout.addWidget(self.login_button)
#
#         main_layout.addWidget(form_container)
#
#     def authenticate_user(self):
#         username = self.username_input.text().strip()
#         password = self.password_input.text().strip()
#
#         if not username or not password:
#             QtWidgets.QMessageBox.warning(self, "Login Error", "Please enter both username and password.")
#             return
#
#         try:
#             conn = pymysql.connect(
#                 host=os.getenv("DB_HOST"),
#                 user=os.getenv("DB_USER"),
#                 password=os.getenv("DB_PASSWORD"),
#                 database="mastereplms"
#             )
#             cursor = conn.cursor()
#
#             password_hash = hashlib.sha256(password.encode()).hexdigest()
#             cursor.execute(
#                 "SELECT id FROM app_users WHERE username=%s AND password_hash=%s",
#                 (username, password_hash)
#             )
#             result = cursor.fetchone()
#
#             if result:
#                 self.authenticated = True
#                 self.accept()
#             else:
#                 QtWidgets.QMessageBox.warning(self, "Login Error", "Invalid username or password.")
#
#             cursor.close()
#             conn.close()
#         except Exception as e:
#             print("Database Error", f"Could not connect to the database: {e}")
#
# if __name__ == "__main__":
#     app = QtWidgets.QApplication(sys.argv)
#     dlg = LoginDialog()
#     if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.authenticated:
#         print("Login successful!")
#     sys.exit(app.exec_())
