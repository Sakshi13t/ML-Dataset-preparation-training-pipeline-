from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHBoxLayout, QMessageBox, QHeaderView, QLineEdit
)
from PyQt5.QtCore import pyqtSignal
import cv2


class ConfigPage(QWidget):
    backToDashboard = pyqtSignal()
    cameraSelected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Camera Name", "RTSP URL"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setStyleSheet("QHeaderView::section {background-color: #2e2e2e; color: white;}")

        self.addBtn = QPushButton("➕ Add Camera")
        self.testBtn = QPushButton("🧪 Test Camera")
        self.saveBtn = QPushButton("💾 Save & Use Camera")
        self.backBtn = QPushButton("⬅️ Back to Dashboard")

        btn_layout = QHBoxLayout()
        for btn in (self.addBtn, self.testBtn, self.saveBtn, self.backBtn):
            btn.setFixedHeight(40)
            btn.setStyleSheet("font-size: 15px; background: #2e2e2e; color: white; border-radius: 8px;")
            btn_layout.addWidget(btn)

        self.layout.addWidget(self.table)
        self.layout.addLayout(btn_layout)

        self.addBtn.clicked.connect(self.add_camera)
        self.testBtn.clicked.connect(self.test_camera)
        self.saveBtn.clicked.connect(self.save_camera)
        self.backBtn.clicked.connect(self.backToDashboard.emit)

    def add_camera(self):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(""))
        self.table.setItem(row, 1, QTableWidgetItem(""))

    def test_camera(self):
        row = self.table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "Select Camera", "Please select a camera to test.")
            return
        url = self.table.item(row, 1).text().strip()
        if not url:
            QMessageBox.warning(self, "Missing URL", "Please enter an RTSP URL.")
            return
        cap = cv2.VideoCapture(url)
        if cap.isOpened():
            QMessageBox.information(self, "Success", "Camera connection successful!")
            cap.release()
        else:
            QMessageBox.critical(self, "Failed", "Unable to connect to camera.")

    def save_camera(self):
        row = self.table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "Select Camera", "Please select a camera to use.")
            return
        url = self.table.item(row, 1).text().strip()
        if not url:
            QMessageBox.warning(self, "Missing URL", "Please enter RTSP URL before saving.")
            return
        self.cameraSelected.emit(url)
        QMessageBox.information(self, "Saved", "Camera selected for dashboard.")
