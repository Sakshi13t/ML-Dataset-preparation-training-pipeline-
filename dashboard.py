import os
import subprocess
import threading
import traceback
from PyQt5 import QtGui
from PyQt5.QtWidgets import (QMainWindow, QMessageBox, QTableWidgetItem, QPushButton, QSpinBox,
                             QDoubleSpinBox, QLineEdit, QFormLayout, QScrollArea)

import sys, os, subprocess, tempfile, textwrap
from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QImage, QPixmap
from dash import Ui_MainWindow
import configparser
import time
from custom_data_pipeline import FrameExtractorThread
import cv2
from model_training_thread import ModelTrainingThread
from PyQt5.QtWidgets import QWidget, QVBoxLayout,QHBoxLayout, QLabel, QSizePolicy
from camera_thread import CameraStreamThread
import sys
from PyQt5 import QtCore

def resource_path(relative_path):
    """Get the absolute path to a bundled resource in PyInstaller."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    else:
        return os.path.join(os.path.dirname(__file__), relative_path)
    
def exception_hook(exc_type, exc_value, tb):
    print("Uncaught exception:", exc_type, exc_value)
    traceback.print_tb(tb)

sys.excepthook = exception_hook

class CollapsibleSection(QWidget):
    previewClicked = QtCore.pyqtSignal()  # <-- you can connect to this

    def __init__(self, title, parent=None):
        super().__init__(parent)

        # --- Header container (not a pushbutton) ---
        header = QtWidgets.QWidget(self)
        header_layout = QtWidgets.QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        # --- Left: toggle button (this controls expand/collapse only) ---
        self.toggle_btn = QtWidgets.QPushButton()
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setChecked(True)
        self.toggle_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.toggle_btn.clicked.connect(self.on_toggle)
        self.toggle_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                border-radius: 10px;
                padding: 8px 12px;
                text-align: left;
            }
            QPushButton:hover { background-color: #f1f7ff; border-color: #0078d4; }
            QPushButton:checked { background-color: #eaf3ff; border-color: #0078d4; }
        """)

        # Inner layout inside the toggle button for arrow + title
        tb_layout = QtWidgets.QHBoxLayout(self.toggle_btn)
        tb_layout.setContentsMargins(10, 6, 10, 6)
        tb_layout.setSpacing(8)

        self.arrow_label = QtWidgets.QLabel()
        self.arrow_label.setPixmap(QtGui.QPixmap("icons/arrow_down.png").scaled(
            16, 16, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
        tb_layout.addWidget(self.arrow_label)

        self.title_label = QtWidgets.QLabel(title)
        self.title_label.setStyleSheet("font-size: 15px; font-weight: 600; color: #2e2e2e;")
        tb_layout.addWidget(self.title_label, 1)

        header_layout.addWidget(self.toggle_btn, 1)

        # --- Right: real preview button (own widget, not inside toggle_btn) ---
        self.preview_btn = QtWidgets.QToolButton()
        self.preview_btn.setIcon(QtGui.QIcon("icons/camera.png"))
        self.preview_btn.setIconSize(QtCore.QSize(18, 18))
        self.preview_btn.setAutoRaise(True)  # flat look
        self.preview_btn.setToolTip("Start live preview")
        self.preview_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.preview_btn.clicked.connect(self.previewClicked.emit)
        header_layout.addWidget(self.preview_btn, 0, QtCore.Qt.AlignRight)

        # --- Content area ---
        self.content_area = QtWidgets.QWidget()
        self.content_area.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.content_area.setStyleSheet("""
            QWidget { background-color: #ffffff; border: 1px solid #e6e6e6; border-radius: 8px; padding: 12px; }
        """)
        self.content_area.setMaximumHeight(16777215)
        self.content_area.setMinimumHeight(0)

        # --- Animation ---
        self.toggle_animation = QtCore.QPropertyAnimation(self.content_area, b"maximumHeight")
        self.toggle_animation.setDuration(250)
        self.toggle_animation.setEasingCurve(QtCore.QEasingCurve.InOutCubic)

        # --- Main layout ---
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(6)
        main_layout.addWidget(header)
        main_layout.addWidget(self.content_area)

    def setContentLayout(self, layout):
        self.content_area.setLayout(layout)
        self._expanded_height = layout.sizeHint().height()
        self.content_area.setMaximumHeight(self._expanded_height)

    def on_toggle(self, checked):
        icon = "icons/arrow_down.png" if checked else "icons/arrow_right.png"
        self.arrow_label.setPixmap(QtGui.QPixmap(icon).scaled(
            16, 16, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))

        start_height = self.content_area.height()
        end_height = self._expanded_height if checked else 0

        self.toggle_animation.stop()
        self.toggle_animation.setStartValue(start_height)
        self.toggle_animation.setEndValue(end_height)
        self.toggle_animation.start()

class _RTSPProbeThread(QtCore.QThread):
    ok = QtCore.pyqtSignal(int)
    fail = QtCore.pyqtSignal(int, str)

    def __init__(self, row_idx: int, rtsp_url: str, timeout_ms: int = 4000, parent=None):
        super().__init__(parent)
        self.row_idx = row_idx
        self.url = rtsp_url
        self.timeout_ms = timeout_ms
        self._running = True

    def run(self):
        import os, cv2, time
        os.environ.setdefault(
            "OPENCV_FFMPEG_CAPTURE_OPTIONS",
            "rtsp_transport;tcp;stimeout;5000000;reorder_queue_size;0;buffer_size;1048576"
        )
        try:
            cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG)
        except Exception as e:
            self.fail.emit(self.row_idx, f"Open error: {e}")
            return

        if not cap or not cap.isOpened():
            self.fail.emit(self.row_idx, "Open failed")
            return

        start = time.time()
        ok_once = False
        while self._running and (time.time() - start) * 1000 < self.timeout_ms:
            ok, frame = cap.read()
            if ok and frame is not None:
                ok_once = True
                break
            self.msleep(20)

        try:
            cap.release()
        except Exception:
            pass

        if ok_once:
            self.ok.emit(self.row_idx)
        else:
            self.fail.emit(self.row_idx, "No frames")

    def stop(self):
        self._running = False



class CameraManager(QMainWindow, Ui_MainWindow):
    def __init__(self, parent=None):
        super(CameraManager, self).__init__(parent)
        # super().__init__()
        self.setupUi(self)

        # Make sure the main window is allowed to grow
        self.setMinimumSize(1100, 700)
        self.setMaximumSize(QtCore.QSize(16777215, 16777215))  # remove any accidental fixed max

        # One-shot maximize after layouts settle
        QtCore.QTimer.singleShot(0, self._force_maximize_once)

        # Optional: ensure standard window buttons exist (some styles can hide them)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowMinMaxButtonsHint)

        # === Initialize loaderForms FIRST ===
        self.loaderForms = []
        self.annotations = []

        old_index = self.stackedLayout.indexOf(getattr(self, "mrpConfigPage", None))
        if old_index != -1:
            old_widget = self.stackedLayout.widget(old_index)
            self.stackedLayout.removeWidget(old_widget)
            old_widget.deleteLater()

        self.mrpConfigPage = self.build_mrp_config_page_ui()
        if old_index != -1:
            self.stackedLayout.insertWidget(old_index, self.mrpConfigPage)
        else:
            self.stackedLayout.addWidget(self.mrpConfigPage)

        # Track page index for MRP page
        self._mrp_page_index = self.stackedLayout.indexOf(self.mrpConfigPage)

        # Stop preview when leaving the MRP page
        self.stackedLayout.currentChanged.connect(self._on_page_changed)

        # Load configs
        self.loader_configs = {}

        # === Build and add new MRP Config Page ===
        self.mrpConfigPage = self.build_mrp_config_page_ui()
        self.mrpConfigPage.installEventFilter(self)
        self.stackedLayout.insertWidget(old_index, self.mrpConfigPage)

        # === Load config and connect buttons ===
        self.load_all_loader_configs()
        self.addBtn.clicked.connect(self.add_loader_form)
        self.saveAllBtn.clicked.connect(self.save_all_configs)

        # self.cleanupBtn.clicked.connect(self.show_cleanup_dialog)

        self.connect_signals()

        # In your __init__ or setup
        # --- Initialize attributes in __init__ ---
        self.cap = None
        self.setup_rtsp_backend()
        self.init_preview_timer()

        self.camera_threads = {}  # key: camera_id, value: thread
        self.refresh_loader_selector()

        self.liveFeedLabels = {}

        self.mrp_detection_process = None  # To keep track of the running process

        # self.timer = QTimer()
        # self.timer.timeout.connect(self.update_frame)
        self.cap = None

        self.camera_configurations = {}

        self.cameraTable.setFixedHeight(400)
        self.cameraTable.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.cameraTable.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.cameraTable.setSizeAdjustPolicy(QtWidgets.QAbstractScrollArea.AdjustToContents)
        self.cameraTable.setColumnCount(7)
        self.cameraTable.setHorizontalHeaderLabels([
            "S.No.", "Camera name", "Camera IP", "Username", "Password", "Connection Status","Action"
        ])
        self.setup_table_columns()
        self.grid_camera_threads = {}  # {ip: thread}

        self.capture = None
        self.bagDetectorPath = "BAG-DETECTOR/bag_detector.pt"
        self.timer = QTimer()
        self.recording = False
        self.frames = []
        self.last_saved_video_path = ""

        self.mrp_thread = None
        self.stop_event = threading.Event()
        self.mrp_threads = {}
        self.mrp_view_labels = {}
        self.detection_threads = {}

        self.training_image_dir = None
        self.training_label_dir = None
        self.last_trained_model_path = None

        self.global_frames_dir = os.path.join("Filtered_Frames", "All_Frames")
        os.makedirs(self.global_frames_dir, exist_ok=True)

    def connect_signals(self):
        self.dashboardButton.clicked.connect(lambda: self.switch_main_page(0))
        self.mrpConfigButton.clicked.connect(lambda: self.switch_main_page(1))
        self.dataPrepButton.clicked.connect(lambda: self.switch_main_page(2))
        self.allCamsButton.clicked.connect(lambda: self.switch_main_page(3))

        # Dashboard page buttons
        self.allCamsButton.clicked.connect(self.view_all_cameras)
        self.testConnectionButton.clicked.connect(self.test_connection)
        self.addUpdateButton.clicked.connect(self.add_update_camera)
        if hasattr(self, 'togglePasswordAction') and getattr(self, 'togglePasswordAction') is not None:
            try:
                self.togglePasswordAction.triggered.connect(self.toggle_password_visibility)
            except Exception:
                pass

        self.stopExtractionBtn.clicked.connect(self.stop_frame_extraction)

        # MRP Config
        self.mrpConfigButton.clicked.connect(self.show_mrp_config_page)
        if hasattr(self, 'saveButton'):
            self.saveButton.clicked.connect(self.save_mrp_config)
        if hasattr(self, "clearAllButton"):
            self.clearAllButton.clicked.connect(self.clear_mrp_config_file)
        if hasattr(self, "removeLoaderBtn"):
            self.removeLoaderBtn.clicked.connect(self.remove_loader_section)

        # Dataset Prep
        self.dataPrepButton.clicked.connect(self.show_data_prep_page)
        self.startRecordingBtn.clicked.connect(self.start_recording)
        self.stopRecordingBtn.clicked.connect(self.stop_recording)
        self.saveVideoBtn.clicked.connect(self.save_video)
        self.extractFramesBtn.clicked.connect(self.extract_frames)
        self.viewFramesBtn.clicked.connect(self.show_extracted_frames)
        self.videoRecordingTabBtn.clicked.connect(lambda: self.switch_dataset_subpage(0))
        self.frameExtractionTabBtn.clicked.connect(lambda: self.switch_dataset_subpage(1))
        self.annotationTabBtn.clicked.connect(lambda: self.switch_dataset_subpage(2))

        # Switch to Dataset Page
        self.dataPrepButton.clicked.connect(lambda: self.show_data_prep_page())

        # Annotation page buttons connection
        self.annotationTabBtn.clicked.connect(self.show_annotation_page)
        self.imageDirBtn.clicked.connect(self.select_annotation_image_folder)
        self.labelDirBtn.clicked.connect(self.select_label_save_folder)

        self.nextImageBtn.clicked.connect(self.next_image_action)
        self.prevImageBtn.clicked.connect(self.prev_image_action)
        self.saveAnnotationBtn.clicked.connect(self.save_current_annotation)

        self.annotationClassDropdown.currentTextChanged.connect(lambda val: self.annotateLabel.set_class(val))

        # Shortcut Keys
        QtWidgets.QShortcut(QtGui.QKeySequence("W"), self).activated.connect(self.enable_draw_mode)
        QtWidgets.QShortcut(QtGui.QKeySequence("A"), self).activated.connect(self.prev_image_action)
        QtWidgets.QShortcut(QtGui.QKeySequence("D"), self).activated.connect(self.next_image_action)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+S"), self).activated.connect(self.save_current_annotation)
        QtWidgets.QShortcut(QtGui.QKeySequence("Del"), self).activated.connect(self.annotateLabel.delete_last_box)

        # model training page connections
        self.modelTrainingTabBtn.clicked.connect(lambda: self.switch_dataset_subpage(3))
        self.imageDirSelectBtn.clicked.connect(self.select_training_image_dir)
        self.labelDirSelectBtn.clicked.connect(self.select_training_label_dir)
        self.trainModelBtn.clicked.connect(self.start_model_training)
        self.stopTrainingBtn.clicked.connect(self.stop_model_training)
        self.useTrainedModelBtn.clicked.connect(self.assign_trained_model_for_detection)
        self.customModelPathBtn.clicked.connect(self.load_custom_model)

    def _force_maximize_once(self):
        self.showMaximized()
        self.raise_()
        self.activateWindow()

    def setup_table_columns(self):
        self.cameraTable.setColumnWidth(0, 50)
        self.cameraTable.setColumnWidth(1, 150)
        self.cameraTable.setColumnWidth(2, 120)
        self.cameraTable.setColumnWidth(3, 120)
        self.cameraTable.setColumnWidth(4, 120)
        self.cameraTable.horizontalHeader().setStretchLastSection(True)
        self.cameraTable.verticalHeader().setVisible(False)

    def create_password_cell(self, password_text):
        container = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        password_field = QtWidgets.QLineEdit()
        password_field.setText(password_text)
        password_field.setEchoMode(QtWidgets.QLineEdit.Password)
        password_field.setReadOnly(True)
        password_field.setStyleSheet("border: none;")

        toggle_btn = QtWidgets.QToolButton()
        toggle_btn.setIcon(QtGui.QIcon("icons/eye_closed.png"))
        toggle_btn.setCheckable(True)
        toggle_btn.setStyleSheet("border: none; padding: 0px;")
        toggle_btn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        toggle_btn.setFixedSize(24, 24)

        def toggle_visibility():
            if toggle_btn.isChecked():
                password_field.setEchoMode(QtWidgets.QLineEdit.Normal)
                toggle_btn.setIcon(QtGui.QIcon("icons/eye_open.png"))
            else:
                password_field.setEchoMode(QtWidgets.QLineEdit.Password)
                toggle_btn.setIcon(QtGui.QIcon("icons/eye_closed.png"))

        toggle_btn.clicked.connect(toggle_visibility)

        layout.addWidget(password_field)
        layout.addWidget(toggle_btn)
        return container

    def ping_ip(self, ip):
        try:
            output = subprocess.check_output(["ping", "-n", "1", ip], universal_newlines=True)
            return "TTL=" in output
        except subprocess.CalledProcessError:
            return False

    def _password_from_cell(self, row_idx: int) -> str:
        cell = self.cameraTable.cellWidget(row_idx, 4)
        if not cell:
            return ""
        lay = cell.layout() if hasattr(cell, "layout") else None
        if not lay or lay.count() == 0:
            return ""
        w = lay.itemAt(0).widget()
        try:
            return w.text().strip() if w and hasattr(w, "text") else ""
        except Exception:
            return ""

    def _build_rtsp_from_row(self, row_idx: int) -> str:
        from urllib.parse import quote
        ip_item = self.cameraTable.item(row_idx, 2)
        user_item = self.cameraTable.item(row_idx, 3)

        ip = ip_item.text().strip() if ip_item else ""
        user = user_item.text().strip() if user_item else ""
        pwd = self._password_from_cell(row_idx)

        if not ip:
            return ""

        su = quote(user or "", safe="")
        sp = quote(pwd or "", safe="")
        return f"rtsp://{su}:{sp}@{ip}:554/cam/realmonitor?channel=1&subtype=0"

    def _set_status(self, row_idx: int, text: str, color: str):
        it = self.cameraTable.item(row_idx, 5)
        if not it:
            self.cameraTable.setItem(row_idx, 5, self.create_table_item(text, editable=False))
            it = self.cameraTable.item(row_idx, 5)
        it.setText(text)
        from PyQt5 import QtGui
        it.setForeground(QtGui.QBrush(QtGui.QColor(color)))

    def verify_row_connection(self, row_idx: int):
        if row_idx < 0 or row_idx >= self.cameraTable.rowCount():
            return

        rtsp = self._build_rtsp_from_row(row_idx)
        if not rtsp:
            self._set_status(row_idx, "Not Configured", "orange")
            return

        self._set_status(row_idx, "Testing…", "blue")

        if not hasattr(self, "_rtsp_probe_threads"):
            self._rtsp_probe_threads = {}

        # stop any previous probe for this row
        old = self._rtsp_probe_threads.get(row_idx)
        if old and old.isRunning():
            try:
                old.stop();
                old.wait()
            except Exception:
                pass

        t = _RTSPProbeThread(row_idx, rtsp, timeout_ms=4000, parent=self)
        t.ok.connect(lambda r=row_idx: self._on_probe_ok(r), QtCore.Qt.QueuedConnection)
        t.fail.connect(lambda r=row_idx, reason="": self._on_probe_fail(r, reason), QtCore.Qt.QueuedConnection)
        self._rtsp_probe_threads[row_idx] = t
        t.start()

    def load_cameras_from_config(self):
        """
        Read cameras from config.properties into self.camera_configurations
        using keys: name(loader), ip(relay_ip), username/password (if present).
        """
        import os, configparser
        cfg = configparser.ConfigParser()
        self.camera_configurations = getattr(self, "camera_configurations", {})

        if not os.path.exists("config.properties"):
            return

        try:
            cfg.read("config.properties")
        except Exception as e:
            print(f"[load_cameras_from_config] read error: {e}")
            return

        # Merge/overwrite camera_configurations from file
        for sec in cfg.sections():
            loader_name = cfg[sec].get("loader", sec).strip()
            ip = cfg[sec].get("relay_ip", "").strip()
            user = cfg[sec].get("username", "").strip()
            pwd = cfg[sec].get("password", "").strip()

            rtsp = cfg[sec].get("rtsp_url", "").strip()
            if rtsp and (not user or not pwd):
                try:
                    from urllib.parse import urlsplit
                    parts = urlsplit(rtsp)
                    if "@" in parts.netloc:
                        userinfo, _ = parts.netloc.rsplit("@", 1)
                        if ":" in userinfo:
                            u, p = userinfo.split(":", 1)
                            user = user or u
                            pwd = pwd or p
                except Exception:
                    pass

            if loader_name:
                self.camera_configurations[loader_name] = {
                    "ip": ip,
                    "username": user,
                    "password": pwd
                }

    def rebuild_camera_table_from_config(self):
        """
        Rebuild table from self.camera_configurations, install Actions,
        set status to Not Tested, then immediately queue a probe per row.
        """
        from PyQt5 import QtGui

        if not hasattr(self, "cameraTable"):
            return

        if self.cameraTable.columnCount() < 7:
            self.cameraTable.setColumnCount(7)
            try:
                self.cameraTable.setHorizontalHeaderLabels([
                    "S.No.", "Camera name", "Camera IP", "Username",
                    "Password", "Connection Status", "Action"
                ])
            except Exception:
                pass

        self.cameraTable.setRowCount(0)

        for row_idx, (name, cfg) in enumerate(self.camera_configurations.items()):
            ip = cfg.get("ip", "")
            user = cfg.get("username", "")
            pwd = cfg.get("password", "")

            self.cameraTable.insertRow(row_idx)
            self.cameraTable.setItem(row_idx, 0, self.create_table_item(str(row_idx + 1)))
            self.cameraTable.setItem(row_idx, 1, self.create_table_item(name))
            self.cameraTable.setItem(row_idx, 2, self.create_table_item(ip))
            self.cameraTable.setItem(row_idx, 3, self.create_table_item(user))
            self.cameraTable.setCellWidget(row_idx, 4, self.create_password_cell(pwd))

            # Initial status
            self.cameraTable.setItem(row_idx, 5, self.create_table_item("Not Tested", editable=False))
            item_status = self.cameraTable.item(row_idx, 5)
            if item_status:
                item_status.setForeground(QtGui.QBrush(QtGui.QColor("blue")))

            # Actions
            self._install_actions_for_row(row_idx)

            # ✅ Queue the probe right after the row is built
            QtCore.QTimer.singleShot(0, lambda r=row_idx: self.verify_row_connection(r))

        self._ensure_actions_widgets()
        self.cameraTable.resizeRowsToContents()

        # Re-number S.No.
        for r in range(self.cameraTable.rowCount()):
            self.cameraTable.setItem(r, 0, self.create_table_item(str(r + 1)))

    @QtCore.pyqtSlot(int)
    def _on_probe_ok(self, row_idx: int):
        self._set_status(row_idx, "Connected", "green")

    @QtCore.pyqtSlot(int, str)
    def _on_probe_fail(self, row_idx: int, reason: str):
        rtsp0 = self._build_rtsp_from_row(row_idx)
        if not rtsp0:
            self._set_status(row_idx, "Failed", "red")
            return

        if "subtype=1" not in rtsp0:
            rtsp1 = rtsp0.replace("subtype=0", "subtype=1") if "subtype=" in rtsp0 else (rtsp0 + "&subtype=1")
            t = _RTSPProbeThread(row_idx, rtsp1, timeout_ms=3000, parent=self)
            t.ok.connect(lambda r=row_idx: self._set_status(r, "Connected", "green"))
            t.fail.connect(lambda r=row_idx, _reason="": self._set_status(r, "Failed", "red"))
            if not hasattr(self, "_rtsp_probe_threads"):
                self._rtsp_probe_threads = {}
            self._rtsp_probe_threads[row_idx] = t
            t.start()
            return

        self._set_status(row_idx, "Failed", "red")

    def verify_all_loaded_rows(self):
        """
        Run probes for all rows that are 'Not Tested' or 'Loaded' or 'Testing…'.
        Call this after rebuilding table or after config load.
        """
        for r in range(self.cameraTable.rowCount()):
            status_item = self.cameraTable.item(r, 5)
            st = status_item.text().strip().lower() if status_item else ""
            if st in ("not tested", "loaded", "testing…", "testing...", ""):
                self.verify_row_connection(r)

    def test_connection(self):
        ip = self.ipLineEdit.text().strip()
        username = self.userLineEdit.text().strip()
        password = self.passwordLineEdit.text().strip()
        cam_name = self.camNameLineEdit.text().strip()

        if not ip or not cam_name:
            QtWidgets.QMessageBox.warning(self, "Input Error", "Camera Name and IP are required.")
            return

        if not self.ping_ip(ip):
            QtWidgets.QMessageBox.warning(self, "Ping Failed", f"Camera {ip} not reachable via ping.")
            return

        # Build RTSP and percent-encode creds (avoids '@' issues)
        from urllib.parse import quote
        su = quote(username or "", safe="")
        sp = quote(password or "", safe="")
        rtsp_url = f"rtsp://{su}:{sp}@{ip}:554/cam/realmonitor?channel=1&subtype=0"

        # stop previous test thread
        if hasattr(self, "test_camera_thread") and self.test_camera_thread:
            try:
                if self.test_camera_thread.isRunning():
                    self.test_camera_thread.stop()
                    self.test_camera_thread.wait()
            except Exception as e:
                print(f"Error stopping test_camera_thread: {e}")
            finally:
                self.test_camera_thread = None

        # clear any previous "success" markers
        self._test_success = False
        self._test_timeout_timer = getattr(self, "_test_timeout_timer", None)
        if self._test_timeout_timer:
            try:
                self._test_timeout_timer.stop()
            except Exception:
                pass
        self._test_timeout_timer = QtCore.QTimer(self)
        self._test_timeout_timer.setSingleShot(True)
        self._test_timeout_timer.timeout.connect(self._on_test_timeout)

        # Update preview label
        if hasattr(self, "testPreviewIPLabel"):
            self.testPreviewIPLabel.setText(f"Camera IP: {ip}")
        if hasattr(self, "cameraPreview") and self.cameraPreview:
            self.cameraPreview.clear()
            self.cameraPreview.setText("Connecting…")
            self.cameraPreview.setAlignment(Qt.AlignCenter)

        # Start new stream thread (test-only)
        self.test_camera_thread = CameraStreamThread(rtsp_url, camera_id="test")
        # First frame = success (one-shot)
        self.test_camera_thread.frame_received.connect(
            self._on_test_frame, QtCore.Qt.QueuedConnection
        )
        # Disconnected before success -> failure UI
        self.test_camera_thread.stream_disconnected.connect(
            self._on_test_disconnected, QtCore.Qt.QueuedConnection
        )
        self.test_camera_thread.start()

        # start a short timeout (e.g., 6s). If no frame by then, mark fail
        self._test_timeout_timer.start(6000)

    def _on_test_frame(self, qimage, *_):
        """
        First frame => mark test success, show frame, store details for Add.
        """
        if self._test_success:
            # Already marked (ignore subsequent frames)
            pass
        else:
            self._test_success = True
            try:
                # stop timeout timer
                if getattr(self, "_test_timeout_timer", None):
                    self._test_timeout_timer.stop()
            except Exception:
                pass

            # show the frame in the small preview
            if isinstance(qimage, QImage) and getattr(self, "cameraPreview", None):
                pm = QtGui.QPixmap.fromImage(qimage)
                self.cameraPreview.setPixmap(pm.scaled(
                    self.cameraPreview.width(),
                    self.cameraPreview.height(),
                    Qt.KeepAspectRatio
                ))

            # store as "last tested camera" so add_update_camera can trust it
            ip = self.ipLineEdit.text().strip()
            username = self.userLineEdit.text().strip()
            password = self.passwordLineEdit.text().strip()
            cam_name = self.camNameLineEdit.text().strip()
            self.last_tested_camera = {
                "name": cam_name,
                "ip": ip,
                "username": username,
                "password": password,
                "status": "Connected"
            }

            QtWidgets.QMessageBox.information(self, "Connection",
                                              "Camera connection successful. You can now add the camera.")

    def _on_test_timeout(self):
        """
        No frame received in time -> mark failure and stop thread.
        """
        if self._test_success:
            return  # already succeeded
        try:
            if hasattr(self, "test_camera_thread") and self.test_camera_thread and self.test_camera_thread.isRunning():
                self.test_camera_thread.stop()
                self.test_camera_thread.wait()
        except Exception:
            pass
        if hasattr(self, "cameraPreview") and self.cameraPreview:
            self.cameraPreview.setText("Test timed out")
            self.cameraPreview.setAlignment(Qt.AlignCenter)
        self.last_tested_camera = None
        QtWidgets.QMessageBox.warning(self, "Connection Failed",
                                      "Could not retrieve frames from the camera within the timeout.")

    def _on_test_disconnected(self, *_):
        """
        Stream disconnected before success. If we haven't succeeded yet, show failure.
        """
        if self._test_success:
            return
        try:
            if hasattr(self, "test_camera_thread") and self.test_camera_thread and self.test_camera_thread.isRunning():
                self.test_camera_thread.stop()
                self.test_camera_thread.wait()
        except Exception:
            pass
        if hasattr(self, "cameraPreview") and self.cameraPreview:
            self.cameraPreview.setText("Stream disconnected")
            self.cameraPreview.setAlignment(Qt.AlignCenter)
        self.last_tested_camera = None
        QtWidgets.QMessageBox.warning(self, "Connection Failed", "Camera disconnected before any frames were received.")

    def display_test_frame(self, qimage, camera_id, row_index):
        try:
            if isinstance(qimage, QImage) and self.cameraPreview:
                pixmap = QtGui.QPixmap.fromImage(qimage)
                self.cameraPreview.setPixmap(pixmap.scaled(
                    self.cameraPreview.width(),
                    self.cameraPreview.height(),
                    Qt.KeepAspectRatio
                ))

            # Update table only if row_index is valid
            if row_index >= 0 and 0 <= row_index < self.cameraTable.rowCount():
                self.cameraTable.setItem(row_index, 5, self.create_table_item("Connected", editable=False))
                item = self.cameraTable.item(row_index, 5)
                if item:
                    item.setForeground(QtGui.QBrush(QtGui.QColor("green")))

        except Exception as e:
            print(f"[display_test_frame] Error: {e}")

    def update_frame(self):
        try:
            if self.cap and self.cap.isOpened():
                ret, frame = self.cap.read()
                if ret:
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    image = QImage(frame.data, frame.shape[1], frame.shape[0], QImage.Format_RGB888)

                    if isinstance(image, QImage) and self.cameraPreview:
                        pixmap = QPixmap.fromImage(image)
                        self.cameraPreview.setPixmap(pixmap.scaled(
                            self.cameraPreview.width(),
                            self.cameraPreview.height(),
                            Qt.KeepAspectRatio))
        except Exception as e:
            print(f"[update_frame] Error: {e}")

    def view_all_cameras(self):

        # Stop any old camera threads
        for thread in self.grid_camera_threads.values():
            thread.stop()
        self.grid_camera_threads.clear()

        # Clear UI
        for i in reversed(range(self.allCamsGrid.count())):
            widget = self.allCamsGrid.itemAt(i).widget()
            if widget:
                widget.setParent(None)

        cols = 4
        for i in range(12):
            label = QLabel()
            label.setFixedSize(320, 260)
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet("border: 1px dashed gray; background-color: #f9f9f9;")
            self.allCamsGrid.addWidget(label, i // cols, i % cols)

            if i < self.cameraTable.rowCount():
                status_item = self.cameraTable.item(i, 5)  # Status column
                if not status_item or status_item.text().lower() != "connected":
                    label.setText("Not Connected")
                    continue

                ip_item = self.cameraTable.item(i, 2)  # IP column
                username_item = self.cameraTable.item(i, 3)  # Username column
                pw_widget = self.cameraTable.cellWidget(i, 4)  # Password widget column

                if not ip_item or not username_item or not pw_widget:
                    label.setText("Invalid Data")
                    continue

                ip = ip_item.text()
                username = username_item.text()
                password = pw_widget.layout().itemAt(0).widget().text()
                rtsp_url = f"rtsp://{username}:{password}@{ip}:554/cam/realmonitor?channel=1&subtype=0"

                thread = CameraStreamThread(rtsp_url, camera_id=ip)
                thread.frame_received.connect(lambda qimg, _, cam_ip=ip: self.update_grid_frame(cam_ip, qimg))
                thread.stream_disconnected.connect(lambda cam_ip=ip: self.handle_stream_lost(cam_ip))

                self.grid_camera_threads[ip] = thread
                thread.start()

                label.setText("Connecting...")
                label.setObjectName(ip)

            else:
                label.setText("No Camera")

        self.stackedLayout.setCurrentWidget(self.allCamsPage)

    def update_grid_frame(self, ip, qimage):
        try:
            for i in range(self.allCamsGrid.count()):
                widget = self.allCamsGrid.itemAt(i).widget()
                if widget and widget.objectName() == ip:
                    if isinstance(qimage, QImage):
                        pixmap = QtGui.QPixmap.fromImage(qimage)
                        widget.setPixmap(pixmap.scaled(widget.width(), widget.height(), Qt.KeepAspectRatio))
                    break
        except Exception as e:
            print(f"[update_grid_frame] Error: {e}")

    def handle_stream_lost(self, ip):
        print(f"Stream lost for {ip}")
        for i in range(self.allCamsGrid.count()):
            widget = self.allCamsGrid.itemAt(i).widget()
            if widget and widget.objectName() == ip:
                widget.setText("Stream Lost")
                break

    def refresh_loader_selector(self):
        """Refresh dropdown with camera names from dashboard"""
        if hasattr(self, 'cameraSelectDropdown') and hasattr(self, 'camera_configurations'):
            self.cameraSelectDropdown.clear()
            self.cameraSelectDropdown.addItems(self.camera_configurations.keys())

    def autofill_rtsp_field(self, camera_name):
        """
        Auto-fill RTSP URL for the loader that matches camera_name.
        If a blank form exists, reuse it instead of creating a new one.
        """
        if not camera_name or not hasattr(self, 'loaderForms'):
            return

        details = self.camera_configurations.get(camera_name, {})
        ip = details.get("ip", "")
        user = details.get("username", "")
        pwd = details.get("password", "")

        import urllib.parse
        safe_user = urllib.parse.quote(user or "", safe="")
        safe_pwd = urllib.parse.quote(pwd or "", safe="")
        rtsp_url = f"rtsp://{safe_user}:{safe_pwd}@{ip}:554/cam/realmonitor?channel=1&subtype=0"

        # 1) Look for an existing form with the same loader name
        matched = None
        for fields, form_box in getattr(self, "loaderForms", []):
            lw = fields.get('loader')
            if lw and lw.text().strip() == camera_name:
                matched = (fields, form_box)
                break

        # 2) If none, reuse a blank form if present
        if not matched:
            blank = self._find_blank_loader_form()
            if blank:
                matched = blank
                fields, form_box = matched
                if 'loader' in fields:
                    fields['loader'].setText(camera_name)

        # 3) If still none, create a new one
        if not matched and hasattr(self, 'add_loader_form'):
            self.add_loader_form()
            matched = self.loaderForms[-1]
            fields, form_box = matched
            if 'loader' in fields:
                fields['loader'].setText(camera_name)
        elif matched:
            fields, form_box = matched
        else:
            return

        # Fill RTSP and relay_ip
        if 'rtsp_url' in fields:
            fields['rtsp_url'].setText(rtsp_url)
        if 'relay_ip' in fields and ip:
            fields['relay_ip'].setText(ip)

        # Brief highlight
        if form_box:
            form_box.setStyleSheet("background-color: #e8f4ff; border: 1px solid #cbe6ff;")
            QtCore.QTimer.singleShot(2000, lambda fb=form_box: fb.setStyleSheet(""))

        # Keep any dataset dropdown in sync
        if hasattr(self, 'datasetCameraDropdown'):
            items = [self.datasetCameraDropdown.itemText(i) for i in range(self.datasetCameraDropdown.count())]
            if camera_name not in items:
                self.datasetCameraDropdown.addItem(camera_name, rtsp_url)

    def _prefill_and_test(self, ip, username, password):
        """Helper to prefill IP/credentials in dashboard test inputs, then start test_connection()."""
        try:
            # Prefill the test inputs (if those line edits are used in your test flow)
            if hasattr(self, 'ipLineEdit'):
                self.ipLineEdit.setText(ip)
            if hasattr(self, 'userLineEdit'):
                self.userLineEdit.setText(username)
            if hasattr(self, 'passwordLineEdit'):
                self.passwordLineEdit.setText(password)
            # call existing test_connection()
            QtCore.QTimer.singleShot(100, self.test_connection)
        except Exception as e:
            print(f"[_prefill_and_test] Error: {e}")

    def open_config_for_camera(self, camera_name):
        """Open config form for editing a specific camera."""
        try:
            # Retrieve camera info from stored configuration
            camera_info = self.camera_configurations.get(camera_name, {})
            ip = camera_info.get("ip", "")
            username = camera_info.get("username", "")
            password = camera_info.get("password", "")

            # Fill the dashboard input fields (edit form)
            if hasattr(self, 'camNameLineEdit'):
                self.camNameLineEdit.setText(camera_name)
            if hasattr(self, 'ipLineEdit'):
                self.ipLineEdit.setText(ip)
            if hasattr(self, 'userLineEdit'):
                self.userLineEdit.setText(username)
            if hasattr(self, 'passwordLineEdit'):
                self.passwordLineEdit.setText(password)

            # Store current camera being edited
            self.current_edit_camera = camera_name

            # Go to Config page
            try:
                self.show_mrp_config_page()
            except Exception:
                self.switch_main_page(1)

            # Auto-fill RTSP URL in MRP config form (if available)
            QtCore.QTimer.singleShot(250, lambda: self.autofill_rtsp_field(camera_name))

        except Exception as e:
            print(f"[open_config_for_camera] Error: {e}")


    def clear_test_preview(self):
        if self.cameraPreview:
            self.cameraPreview.clear()
            self.cameraPreview.setText("Stream stopped")
            self.cameraPreview.setAlignment(Qt.AlignCenter)

    def _install_actions_for_row(self, row_idx: int):
        """
        Ensure the Actions column (col=6) has the proper button widget.
        Reads current row cells and builds the same widget as add_update_camera().
        """
        if not hasattr(self, "cameraTable"):
            return
        if self.cameraTable.columnCount() < 7:
            self.cameraTable.setColumnCount(7)  # S.No, Name, IP, Username, Password, Status, Action

        name_item = self.cameraTable.item(row_idx, 1)
        ip_item = self.cameraTable.item(row_idx, 2)
        user_item = self.cameraTable.item(row_idx, 3)
        pwd_cell = self.cameraTable.cellWidget(row_idx, 4)

        name = name_item.text() if name_item else ""
        ip = ip_item.text() if ip_item else ""
        user = user_item.text() if user_item else ""
        pwd = ""
        if pwd_cell and hasattr(pwd_cell, "layout") and callable(pwd_cell.layout):
            try:
                # your create_password_cell likely put a QLineEdit at index 0
                w = pwd_cell.layout().itemAt(0).widget()
                if w:
                    pwd = w.text()
            except Exception:
                pass

        # Build the action widget exactly like manual add flow
        if hasattr(self, "create_action_buttons"):
            action_widget = self.create_action_buttons(name, ip, user, pwd, row_idx)
            self.cameraTable.setCellWidget(row_idx, 6, action_widget)

    def _ensure_actions_widgets(self):
        """
        Walk all rows and ensure Actions widget exists (and rebind delete callbacks).
        Useful after bulk rebuilds from config.
        """
        if not hasattr(self, "cameraTable"):
            return

        # Make sure the Actions column is visible and wide enough
        try:
            self.cameraTable.setColumnHidden(6, False)
            # width to fit three 28px buttons + spacing
            if self.cameraTable.columnWidth(6) < 100:
                self.cameraTable.setColumnWidth(6, 110)
        except Exception:
            pass

        for r in range(self.cameraTable.rowCount()):
            cw = self.cameraTable.cellWidget(r, 6)
            if cw is None:
                self._install_actions_for_row(r)
            else:
                # Rebind the delete button to the correct 'row' if needed
                try:
                    from PyQt5.QtWidgets import QPushButton
                    for btn in cw.findChildren(QPushButton):
                        if btn.toolTip() == "Delete this record":
                            try:
                                btn.clicked.disconnect()
                            except Exception:
                                pass
                            btn.clicked.connect(lambda _, rr=r: self.delete_camera(rr))
                except Exception:
                    pass

    def add_update_camera(self):
        from PyQt5 import QtWidgets, QtGui
        from PyQt5.QtCore import Qt

        # Pull current form fields
        name = self.camNameLineEdit.text().strip()
        ip = self.ipLineEdit.text().strip()
        username = self.userLineEdit.text().strip()
        password = self.passwordLineEdit.text().strip()

        if not name or not ip:
            QtWidgets.QMessageBox.warning(self, "Input Error", "Camera Name and IP are required.")
            return

        # === Enforce "no add unless tested & matched" for NEW cameras ===
        is_editing = hasattr(self, 'current_edit_camera') and self.current_edit_camera in self.camera_configurations

        if not is_editing:
            # Must have a successful test with exactly the same details
            tested = getattr(self, "last_tested_camera", None)
            if not tested or tested.get("status") != "Connected":
                QtWidgets.QMessageBox.warning(self, "Not Tested",
                                              "Please test the connection and ensure it succeeds before adding.")
                return
            # Details must match what was tested
            if not (tested.get("name") == name and tested.get("ip") == ip and
                    tested.get("username") == username and tested.get("password") == password):
                QtWidgets.QMessageBox.warning(self, "Changed Since Test",
                                              "Camera details have changed since the last successful test. Please test again.")
                return
            status_text = "Connected"
        else:
            # Editing existing camera: you can require re-test too if you want.
            # For now, allow edit without mandatory re-test, but mark as Not Tested.
            status_text = "Not Tested"

        # --- Editing existing camera ---
        if is_editing:
            old_name = self.current_edit_camera
            self.camera_configurations.pop(old_name, None)
            self.camera_configurations[name] = {"ip": ip, "username": username, "password": password}

            # Update table row
            for row in range(self.cameraTable.rowCount()):
                item = self.cameraTable.item(row, 1)
                if item and item.text() == old_name:
                    self.cameraTable.setItem(row, 1, self.create_table_item(name))
                    self.cameraTable.setItem(row, 2, self.create_table_item(ip))
                    self.cameraTable.setItem(row, 3, self.create_table_item(username))
                    self.cameraTable.setCellWidget(row, 4, self.create_password_cell(password))
                    self.cameraTable.setItem(row, 5, self.create_table_item(status_text, editable=False))
                    item_status = self.cameraTable.item(row, 5)
                    if item_status:
                        color = "green" if status_text.lower() == "connected" else "orange"
                        item_status.setForeground(QtGui.QBrush(QtGui.QColor(color)))
                    # rebuild actions for this row to keep bindings correct
                    self._install_actions_for_row(row)
                    break

            QtWidgets.QMessageBox.information(self, "Camera Updated", f"Camera '{name}' updated successfully.")

            # Reset edit state
            self.addUpdateButton.setText("Add Camera")
            self.addUpdateButton.setStyleSheet("""
                QPushButton {
                    background-color: #4caf50;
                    color: white;
                    padding: 8px 16px;
                    font-weight: bold;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #45a049;
                }
            """)
            self.current_edit_camera = None

        else:
            # --- New Add (guaranteed tested & matched) ---
            row_position = self.cameraTable.rowCount()
            self.cameraTable.insertRow(row_position)
            self.cameraTable.setItem(row_position, 0, self.create_table_item(str(row_position + 1)))
            self.cameraTable.setItem(row_position, 1, self.create_table_item(name))
            self.cameraTable.setItem(row_position, 2, self.create_table_item(ip))
            self.cameraTable.setItem(row_position, 3, self.create_table_item(username))
            self.cameraTable.setCellWidget(row_position, 4, self.create_password_cell(password))
            self.cameraTable.setItem(row_position, 5, self.create_table_item(status_text, editable=False))
            item_status = self.cameraTable.item(row_position, 5)
            if item_status:
                color = "green" if status_text.lower() == "connected" else "orange"
                item_status.setForeground(QtGui.QBrush(QtGui.QColor(color)))

            # Actions (same as before)
            action_widget = self.create_action_buttons(name, ip, username, password, row_position)
            self.cameraTable.setCellWidget(row_position, 6, action_widget)

            # Save config
            self.camera_configurations[name] = {"ip": ip, "username": username, "password": password}
            QtWidgets.QMessageBox.information(self, "Camera Added", f"Camera '{name}' added successfully.")

        # Clear form fields after add/update
        self.camNameLineEdit.clear()
        self.ipLineEdit.clear()
        self.userLineEdit.clear()
        self.passwordLineEdit.clear()
        self.camNameLineEdit.setFocus()

        # Clear last tested camera info (force re-test for next addition)
        self.last_tested_camera = None

    def remove_camera_everywhere(self, camera_name: str):
        """
        Remove a camera/loader from:
          - self.camera_configurations
          - Camera Connection table (row)
          - MRP Config forms (section)
          - datasetCameraDropdown (if present)
        Renumbers the table S.No. afterwards.
        """
        # 1) Remove from config dict
        try:
            if hasattr(self, "camera_configurations") and camera_name in self.camera_configurations:
                self.camera_configurations.pop(camera_name, None)
        except Exception as e:
            print(f"[remove_camera_everywhere] config dict remove error: {e}")

        # 2) Remove from Camera Connection table
        try:
            if hasattr(self, "cameraTable"):
                target_row = -1
                for r in range(self.cameraTable.rowCount()):
                    it = self.cameraTable.item(r, 1)
                    if it and it.text().strip() == camera_name:
                        target_row = r
                        break
                if target_row != -1:
                    self.cameraTable.removeRow(target_row)
                    # Re-number S.No
                    for i in range(self.cameraTable.rowCount()):
                        self.cameraTable.setItem(i, 0, self.create_table_item(str(i + 1)))
        except Exception as e:
            print(f"[remove_camera_everywhere] table remove error: {e}")

        # 3) Remove matching MRP form, if still present
        try:
            if hasattr(self, "loaderForms"):
                for fields, section in list(self.loaderForms):
                    lw = fields.get("loader")
                    if lw and lw.text().strip() == camera_name:
                        self.loaderFormLayout.removeWidget(section)
                        section.deleteLater()
                        self.loaderForms.remove((fields, section))
                        break
        except Exception as e:
            print(f"[remove_camera_everywhere] mrp form remove error: {e}")

        # 4) Remove from dataset dropdown if used
        try:
            if hasattr(self, "datasetCameraDropdown"):
                idx = self.datasetCameraDropdown.findText(camera_name)
                if idx != -1:
                    self.datasetCameraDropdown.removeItem(idx)
        except Exception as e:
            print(f"[remove_camera_everywhere] dataset dropdown remove error: {e}")

        # 5) Refresh any selectors fed by camera_configurations
        try:
            if hasattr(self, "refresh_loader_selector"):
                self.refresh_loader_selector()
        except Exception:
            pass

    def create_action_buttons(self, name, ip, username, password, row_position):
        from PyQt5 import QtWidgets, QtGui, QtCore
        action_widget = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(action_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Edit
        edit_btn = QtWidgets.QPushButton()
        edit_btn.setIcon(QtGui.QIcon("icons/gear.png"))
        edit_btn.setToolTip("Edit Config")
        edit_btn.setFixedSize(28, 28)
        edit_btn.setStyleSheet("border:none;")
        edit_btn.clicked.connect(lambda _, cam_name=name: self.open_config_for_camera(cam_name))
        layout.addWidget(edit_btn)

        # # Test
        # test_btn = QtWidgets.QPushButton()
        # test_btn.setIcon(QtGui.QIcon("icons/camera.png"))
        # test_btn.setToolTip("Test Connection")
        # test_btn.setFixedSize(28, 28)
        # test_btn.setStyleSheet("border:none;")
        # test_btn.clicked.connect(lambda _, ip=ip, user=username, pwd=password: self._prefill_and_test(ip, user, pwd))
        # layout.addWidget(test_btn)

        # Delete
        delete_btn = QtWidgets.QPushButton()
        delete_btn.setIcon(QtGui.QIcon("icons/trash.png"))
        delete_btn.setToolTip("Delete this record")
        delete_btn.setFixedSize(28, 28)
        delete_btn.setStyleSheet("border:none;")
        delete_btn.clicked.connect(lambda _, row=row_position: self.delete_camera(row))
        layout.addWidget(delete_btn)

        layout.addStretch()
        return action_widget

    def delete_camera(self, row):
        # Remove from dropdown if exists
        name_item = self.cameraTable.item(row, 1)
        if name_item:
            name = name_item.text()
            # remove from dataset dropdown if present
            if hasattr(self, 'datasetCameraDropdown'):
                index = self.datasetCameraDropdown.findText(name)
                if index != -1:
                    self.datasetCameraDropdown.removeItem(index)

            self.remove_camera_everywhere(name)

        # Remove row from table
        self.cameraTable.removeRow(row)

        # Reassign serial numbers (S.No.)
        for i in range(self.cameraTable.rowCount()):
            item = self.cameraTable.item(i, 0)
            if item:
                item.setText(str(i + 1))

            # Rebind delete button at column index 6 (Action cell has widget)
            action_widget = self.cameraTable.cellWidget(i, 6)
            if isinstance(action_widget, QtWidgets.QWidget):
                # find the delete button inside the action_widget
                for child in action_widget.findChildren(QPushButton):
                    if child.toolTip() == "Delete this record":
                        # disconnect existing and reconnect with correct row
                        try:
                            child.clicked.disconnect()
                        except Exception:
                            pass
                        child.clicked.connect(lambda _, r=i: self.delete_camera(r))

    def toggle_password_visibility(self):
        if self.passwordLineEdit.echoMode() == QtWidgets.QLineEdit.Password:
            self.passwordLineEdit.setEchoMode(QtWidgets.QLineEdit.Normal)
            self.togglePasswordAction.setIcon(QtGui.QIcon("icons/eye_open.png"))
        else:
            self.passwordLineEdit.setEchoMode(QtWidgets.QLineEdit.Password)
            self.togglePasswordAction.setIcon(QtGui.QIcon("icons/eye_closed.png"))

    def create_table_item(self, text, editable=True):
        item = QTableWidgetItem(text)
        if not editable:
            item.setFlags(item.flags() ^ Qt.ItemIsEditable)
        return item

    def add_more_cameras(self):
        self.ipLineEdit.clear()
        self.userLineEdit.clear()
        self.passwordLineEdit.clear()

    def remove_loader_form(self, fields, formBox):
        self.loaderFormLayout.removeWidget(formBox)
        formBox.deleteLater()
        self.loaderForms = [f for f in self.loaderForms if f[1] != formBox]

    def save_all_loader_configs(self):
        config_lines = []
        for idx, (fields, _) in enumerate(self.loaderForms):
            loader_name = fields['loader'].text().strip()
            if not loader_name:
                loader_name = f"TL-{idx + 1}"

            config_lines.append(f"[{loader_name}]")
            for key, widget in fields.items():
                val = widget.value() if isinstance(widget,
                                                   (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox)) else widget.text()
                config_lines.append(f"{key} = {val}")
            config_lines.append("")

        with open("config.properties", "w") as f:
            f.write("\n".join(config_lines))

        QtWidgets.QMessageBox.information(self, "Saved", "Configuration saved successfully!")

    def handle_camera_change(self):
        rtsp_url = self.datasetCameraDropdown.currentData()

        # Stop old stream if running
        if hasattr(self, 'dataset_thread') and self.dataset_thread:
            self.dataset_thread.stop()
            self.dataset_thread = None

        if not rtsp_url or not rtsp_url.startswith("rtsp://"):
            self.recordPreview.setText("Invalid or no camera selected.")
            return

        # Delay connection slightly to avoid UI freeze
        QtCore.QTimer.singleShot(100, lambda: self.start_dataset_preview(rtsp_url))

    #Camera Dropdown population and preview initialization
    def show_data_prep_page(self):
        self.populate_dataset_camera_dropdown()

        try:
            self.datasetCameraDropdown.currentIndexChanged.disconnect()
        except Exception:
            pass

        self.datasetCameraDropdown.currentIndexChanged.connect(self.start_dataset_preview)
        self.start_dataset_preview()  # Ensure preview is live for first camera

        self.datasetStack.setCurrentWidget(self.videoRecordingPage)
        self.stackedLayout.setCurrentWidget(self.dataPrepPage)
        self.datasetSidebar.setVisible(True)

    def populate_dataset_camera_dropdown(self):
        self.datasetCameraDropdown.blockSignals(True)
        self.datasetCameraDropdown.clear()

        for row in range(self.cameraTable.rowCount()):
            status_item = self.cameraTable.item(row, 5)  # Status column
            ip_item = self.cameraTable.item(row, 2)  # IP column
            user_item = self.cameraTable.item(row, 3)  # Username column
            pw_widget = self.cameraTable.cellWidget(row, 4)  # Password widget column

            if status_item and status_item.text().lower() == "connected" and ip_item and user_item and pw_widget:
                ip = ip_item.text()
                user = user_item.text()
                pw = pw_widget.layout().itemAt(0).widget().text()
                rtsp_url = f"rtsp://{user}:{pw}@{ip}:554/cam/realmonitor?channel=1&subtype=0"
                self.datasetCameraDropdown.addItem(ip, rtsp_url)

        self.datasetCameraDropdown.blockSignals(False)

    # video recording logic

    # === 1. Start Recording ===
    def start_recording(self):
        if not hasattr(self, 'dataset_thread') or not self.dataset_thread:
            QtWidgets.QMessageBox.warning(self, "Camera Error", "No active preview stream.")
            return

        self.frames = []
        self.recording = True
        self.is_saving = False
        self.record_start_time = time.time()

        try:
            self.dataset_thread.frame_received.disconnect(self.collect_recorded_frame)
        except Exception:
            pass

        self.dataset_thread.frame_received.connect(self.collect_recorded_frame)

        # Disable / Enable buttons
        self.startRecordingBtn.setEnabled(False)
        self.stopRecordingBtn.setEnabled(True)
        self.extractFramesBtn.setEnabled(False)
        self.viewFramesBtn.setEnabled(False)

        self.recordingStatusLabel.setText("🔴 Recording")
        self.recordingStatusLabel.setStyleSheet("color: red; font-weight: bold;")

        # --- Auto-stop timer for 3 minutes ---
        self.max_record_timer = QtCore.QTimer(self)
        self.max_record_timer.setSingleShot(True)
        self.max_record_timer.timeout.connect(self.stop_recording)
        self.max_record_timer.start(3 * 60 * 1000)  # 3 minutes in ms

    # === 2. Collect Frames ===
    def collect_recorded_frame(self, image, cam_id):
        import numpy as np
        try:
            if self.recording and not getattr(self, 'is_saving', False) and isinstance(image, QImage):
                # Force deep copy
                image_copy = image.copy()
                ptr = image_copy.bits()
                ptr.setsize(image_copy.byteCount())

                frame = np.array(ptr).reshape((image_copy.height(), image_copy.width(), 3))
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

                self.frames.append(frame_bgr)

        except Exception as e:
            print(f"[collect_recorded_frame] Error: {e}")

    # === 3. Stop Recording ===
    def stop_recording(self):
        if not getattr(self, 'recording', False):
            return  # Already stopped

        self.recording = False
        self.startRecordingBtn.setEnabled(True)
        self.stopRecordingBtn.setEnabled(False)
        self.saveVideoBtn.setEnabled(True)

        try:
            if self.dataset_thread:
                self.dataset_thread.frame_received.disconnect(self.collect_recorded_frame)
        except TypeError:
            pass

        # Stop the max timer if still running
        if hasattr(self, 'max_record_timer') and self.max_record_timer.isActive():
            self.max_record_timer.stop()

        self.recordingStatusLabel.setText("● Not Recording")
        self.recordingStatusLabel.setStyleSheet("color: gray; font-weight: bold;")

    # === 4. Save Recorded Video (Safe, Delayed) ===
    def save_video(self):
        if not self.frames:
            QtWidgets.QMessageBox.warning(self, "Error", "No frames to save.")
            return

        self.is_saving = True
        self.safely_stop_dataset_stream()

        # Delay writing to disk to ensure thread stops safely
        QtCore.QTimer.singleShot(150, self._save_video_logic)

    # === 4B. Actual Saving Logic ===
    def _save_video_logic(self):
        import datetime, os

        try:
            folder = os.path.join(os.getcwd(), "recorded_videos")
            os.makedirs(folder, exist_ok=True)

            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
            filename = f"video_default_{timestamp}.avi"
            path = os.path.join(folder, filename)

            height, width = self.frames[0].shape[:2]
            duration = time.time() - self.record_start_time
            fps = len(self.frames) / duration if duration > 0 else 20

            writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*'XVID'), fps, (width, height))
            for frame in self.frames:
                writer.write(frame)
            writer.release()

            self.last_saved_video_path = path
            self.extractFramesBtn.setEnabled(True)

            QtWidgets.QMessageBox.information(self, "Saved", f"Recording saved: {filename}")
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Error", f"Failed to save video:\n{e}")
        finally:
            self.is_saving = False

    # === 5. Stop Dataset Preview + Disconnect ===
    def safely_stop_dataset_stream(self):
        if hasattr(self, 'dataset_thread') and self.dataset_thread:
            try:
                self.dataset_thread.frame_received.disconnect(self.update_dataset_preview)
            except Exception:
                pass
            try:
                self.dataset_thread.frame_received.disconnect(self.collect_recorded_frame)
            except Exception:
                pass
            try:
                self.dataset_thread.stream_disconnected.disconnect()
            except Exception:
                pass

            self.dataset_thread.stop()
            self.dataset_thread = None
            time.sleep(0.1)  # brief pause to release resources

        self.recordPreview.clear()

    # === 6. Update Live Preview Frame ===
    def update_dataset_preview(self, image, cam_id):
        try:
            if isinstance(image, QImage) and self.recordPreview:
                pixmap = QPixmap.fromImage(image)
                self.recordPreview.setPixmap(pixmap.scaled(
                    self.recordPreview.width(),
                    self.recordPreview.height(),
                    Qt.KeepAspectRatio))
        except Exception as e:
            print(f"[update_dataset_preview] Error: {e}")

    # === 7. Start Dataset Preview ===
    def start_dataset_preview(self):
        rtsp_url = self.datasetCameraDropdown.currentData()
        if not rtsp_url:
            self.recordPreview.setText("No camera selected.")
            return

        self.safely_stop_dataset_stream()

        self.dataset_thread = CameraStreamThread(rtsp_url, camera_id="record_preview")
        self.dataset_thread.frame_received.connect(self.update_dataset_preview)
        self.dataset_thread.stream_disconnected.connect(lambda _: self.recordPreview.setText("Stream failed."))
        self.dataset_thread.start()

    # === 8. Stop Preview Manually (if needed) ===
    def stop_dataset_preview(self):
        self.safely_stop_dataset_stream()

    #frame extraction logic
    def browse_custom_video(self):
        from PyQt5.QtWidgets import QFileDialog

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video File",
            "",
            "Video Files (*.mp4 *.avi *.mov *.mkv)"
        )

        if file_path:
            self.last_saved_video_path = file_path  # Overwrites default recorded path
            self.customVideoLabel.setText(f"Selected: {os.path.basename(file_path)}")
            self.extractFramesBtn.setEnabled(True)  # Enable extraction after selection

    def extract_frames(self):
        if not getattr(self, "last_saved_video_path", None):
            QMessageBox.warning(self, "Error", "No saved video found.")
            return

        # Disable buttons while extraction is running
        self.extractFramesBtn.setEnabled(False)
        self.viewFramesBtn.setEnabled(False)
        self.customVideoBtn.setEnabled(False)  # Disable upload
        self.confidenceSpin.setEnabled(False)
        self.centerSpin.setEnabled(False)
        self.areaSpin.setEnabled(False)
        self.stopExtractionBtn.setEnabled(True)  # Enable stop extraction

        self.loadingLabel.setText("Extracting frames... Please wait.")
        self.extractThread = FrameExtractorThread(
            video_path=self.last_saved_video_path,
            model_path=self.bagDetectorPath,
            confidence=self.confidenceSpin.value() / 100.0,
            center_tolerance=self.centerSpin.value() / 100.0,
            min_area_ratio=self.areaSpin.value() / 100.0
        )
        self.extractThread.progress.connect(self.update_extraction_status)
        self.extractThread.completed.connect(self.on_extraction_complete)
        self.extractThread.start()

    def on_extraction_complete(self, saved_count, output_path):
        self.loadingLabel.setText(f"Done! {saved_count} frames saved at:\n{output_path}")
        self.viewFramesBtn.setEnabled(True)
        self.extractFramesBtn.setEnabled(True)
        self.customVideoBtn.setEnabled(True)
        self.confidenceSpin.setEnabled(True)
        self.centerSpin.setEnabled(True)
        self.areaSpin.setEnabled(True)
        self.stopExtractionBtn.setEnabled(False)
        self.filtered_frame_dir = output_path

        # === Create a unified directory for all frames ===
        all_frames_dir = os.path.join("Filtered_Frames", "All_Frames")
        os.makedirs(all_frames_dir, exist_ok=True)

        # === Initialize or update a global frame counter ===
        if not hasattr(self, "global_frame_counter"):
            self.global_frame_counter = 0  # Initialize once

        import shutil
        try:
            for file_name in sorted(os.listdir(output_path)):
                if file_name.lower().endswith(('.jpg', '.png')):
                    src_path = os.path.join(output_path, file_name)

                    # Sequential naming like frame_0.jpg, frame_1.jpg, etc.
                    dst_filename = f"frame_{self.global_frame_counter}.jpg"
                    dst_path = os.path.join(all_frames_dir, dst_filename)

                    shutil.copy2(src_path, dst_path)
                    self.global_frame_counter += 1  # Increment counter globally

            print(f"[INFO] Copied {saved_count} frames to {all_frames_dir} (sequential numbering).")
        except Exception as e:
            print(f"[WARN] Failed copying to All_Frames: {e}")

    def stop_frame_extraction(self):
        if hasattr(self, 'extractThread') and self.extractThread.isRunning():
            # Set a stop flag inside your thread
            self.extractThread.stop_requested = True
            self.loadingLabel.setText("Stopping extraction... Please wait.")
            self.stopExtractionBtn.setEnabled(False)  # disable to avoid multiple clicks

    def update_extraction_status(self, message):
        self.loadingLabel.setText(message)

    # show extracted frames
    def show_extracted_frames(self):
        self.frameListWidget.clear()

        if not hasattr(self, "filtered_frame_dir") or not os.path.exists(self.filtered_frame_dir):
            QtWidgets.QMessageBox.warning(self, "Error", "No extracted frames to preview.")
            return

        image_files = sorted([
            os.path.join(self.filtered_frame_dir, f)
            for f in os.listdir(self.filtered_frame_dir)
            if f.lower().endswith(('.jpg', '.png'))
        ])

        for path in image_files:
            item = QtWidgets.QListWidgetItem()
            item.setIcon(QtGui.QIcon(QtGui.QPixmap(path).scaled(160, 90, Qt.KeepAspectRatio)))
            item.setData(QtCore.Qt.UserRole, path)
            item.setText(os.path.basename(path))
            self.frameListWidget.addItem(item)

        # MAKE SURE IT GETS FOCUS
        self.frameListWidget.setFocus()

    def show_mrp_config_page(self):
        index = self.stackedLayout.indexOf(self.mrpConfigPage)
        if index != -1:
            self.stackedLayout.setCurrentIndex(index)
        # === STEP 3: Populate loader forms from dashboard cameras ===
        connected_cameras = self.get_connected_cameras()  # from dashboard
        self.populate_loader_forms_from_dashboard(connected_cameras)

    def stop_all_dataset_threads(self):
        if hasattr(self, 'test_camera_thread') and self.test_camera_thread:
            self.test_camera_thread.stop()
            self.test_camera_thread = None

        if hasattr(self, 'dataset_thread') and self.dataset_thread:
            try:
                self.dataset_thread.frame_received.disconnect()
            except Exception:
                pass
            self.dataset_thread.stop()
            self.dataset_thread = None

        if hasattr(self, 'frame_extractor_thread') and self.frame_extractor_thread:
            self.frame_extractor_thread.quit()
            self.frame_extractor_thread.wait()
            self.frame_extractor_thread = None

    def switch_dataset_subpage(self, index):
        # Stop frame extractor if it's running before leaving frame extraction page
        self.stop_all_dataset_threads()

        if hasattr(self, 'frame_extractor_thread') and self.frame_extractor_thread:
            self.frame_extractor_thread.stop()
            self.frame_extractor_thread = None

        # Stop dataset preview
        if hasattr(self, 'dataset_thread') and self.dataset_thread:
            self.dataset_thread.stop()
            self.dataset_thread = None

        self.datasetStack.setCurrentIndex(index)

        # All subpage buttons in correct order
        all_buttons = [
            self.videoRecordingTabBtn,
            self.frameExtractionTabBtn,
            self.annotationTabBtn,
            self.modelTrainingTabBtn
        ]

        # Uncheck all
        for btn in all_buttons:
            btn.setChecked(False)

        # Highlight the active one
        if 0 <= index < len(all_buttons):
            all_buttons[index].setChecked(True)

    def switch_main_page(self, index):
        # === STOP TEST CAMERA THREAD ===
        if hasattr(self, 'test_camera_thread') and self.test_camera_thread:
            self.test_camera_thread.stop()
            self.test_camera_thread.wait()  # Wait for clean exit
            self.test_camera_thread = None

        # === STOP DATASET THREAD ===
        if hasattr(self, 'dataset_thread') and self.dataset_thread:
            self.dataset_thread.stop()
            self.dataset_thread.wait()  # Ensure proper cleanup
            self.dataset_thread = None

        # === STOP GRID CAMERA THREADS ===
        if hasattr(self, 'grid_camera_threads'):
            for thread in self.grid_camera_threads.values():
                if thread.isRunning():
                    thread.stop()
                    thread.wait()
            self.grid_camera_threads.clear()

        # === Switch Page ===
        self.stackedLayout.setCurrentIndex(index)
        for btn in self.mainNavButtons:
            btn.setChecked(False)
        self.mainNavButtons[index].setChecked(True)

    #Annotation page backend logic
    def prepare_annotation_dataset(self):
        import os, shutil

        # Step 1: Define paths
        base_dataset_dir = os.path.join(os.getcwd(), "dataset")
        images_dir = os.path.join(base_dataset_dir, "images")
        labels_dir = os.path.join(base_dataset_dir, "labels")
        all_frames_dir = os.path.join("Filtered_Frames", "All_Frames")

        # Step 2: Create dataset folders if not exist
        os.makedirs(images_dir, exist_ok=True)
        os.makedirs(labels_dir, exist_ok=True)

        # Step 3: Move (not copy) images from All_Frames → dataset/images
        try:
            for file_name in sorted(os.listdir(all_frames_dir)):
                if file_name.lower().endswith(('.jpg', '.png')):
                    src_path = os.path.join(all_frames_dir, file_name)
                    dst_path = os.path.join(images_dir, file_name)

                    # Move only if not already present
                    if not os.path.exists(dst_path):
                        shutil.move(src_path, dst_path)

            print(f"[INFO] All frames moved to {images_dir}")
        except Exception as e:
            print(f"[WARN] Failed moving images: {e}")

        # Step 4: Create classes.txt (only once)
        classes_file = os.path.join(labels_dir, "classes.txt")
        if not os.path.exists(classes_file):
            with open(classes_file, "w") as f:
                f.write("ok\nnotok")

        # Step 5: Update internal state for annotation
        self.annotation_image_folder = images_dir
        self.annotation_label_folder = labels_dir

    def show_annotation_page(self):
        self.stackedLayout.setCurrentWidget(self.dataPrepPage)
        self.datasetStack.setCurrentWidget(self.annotationPage)
        self.annotationStatusLabel.setText("Loading dataset...")
        self.annotationSaveStatus.setText("")
        self.annotateLabel.clear()


        # >>> Add this once <<<
        if not hasattr(self, "_anno_view_init"):
            # Pick any viewport size that fits your UI; annotations stay in image space.
            self.annotateLabel.set_viewport_size(960, 540)
            self._anno_view_init = True

        # === Automatically prepare and load dataset ===
        self.prepare_annotation_dataset()
        self.try_load_annotation_session()

    def _debug_dump_min_sizes(self, root=None, indent=0):
        from PyQt5 import QtWidgets
        if root is None:
            root = self.annotationPage if hasattr(self, "annotationPage") else self

        if isinstance(root, QtWidgets.QWidget):
            ms = root.minimumSize()
            msh = root.minimumSizeHint()
            sh = root.sizeHint()
            print("  " * indent + f"{root.metaObject().className()}  obj='{root.objectName()}'"
                                  f"  min={ms.width()}x{ms.height()}  minHint={msh.width()}x{msh.height()}  hint={sh.width()}x{sh.height()}")

            for child in root.findChildren(QtWidgets.QWidget, options=QtCore.Qt.FindDirectChildrenOnly):
                self._debug_dump_min_sizes(child, indent + 1)

    def select_annotation_image_folder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Folder with Images")
        if folder:
            self.annotation_image_folder = folder
            self.try_load_annotation_session()

            # 🔁 Re-enable auto-annotation
            self.autoAnnotateBtn.setEnabled(True)
            self.autoAnnotateBtn.setStyleSheet("""
                QPushButton {
                    background-color: #ff9800;
                    color: white;
                    font-weight: bold;
                    padding: 8px;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #f57c00;
                }
            """)

    def select_label_save_folder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Folder to Save Labels")
        if folder:
            self.annotation_label_folder = folder
            self.try_load_annotation_session()

            # 🔁 Re-enable auto-annotation
            self.autoAnnotateBtn.setEnabled(True)
            self.autoAnnotateBtn.setStyleSheet("""
                QPushButton {
                    background-color: #ff9800;
                    color: white;
                    font-weight: bold;
                    padding: 8px;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #f57c00;
                }
            """)


    def try_load_annotation_session(self):
        import os
        if not hasattr(self, 'annotation_image_folder') or not hasattr(self, 'annotation_label_folder'):
            return
        if not os.path.exists(self.annotation_image_folder) or not os.path.exists(self.annotation_label_folder):
            return

        self.annotation_images = sorted([
            os.path.join(self.annotation_image_folder, f)
            for f in os.listdir(self.annotation_image_folder)
            if f.lower().endswith((".jpg", ".png"))
        ])
        self.current_annotation_index = 0

        self.update_class_counts()
        self.show_annotation_image()

    def delete_current_image(self):
        if not hasattr(self, "annotation_images") or not self.annotation_images:
            return

        current_image_path = self.annotation_images[self.current_annotation_index]

        # Confirm deletion
        reply = QtWidgets.QMessageBox.question(
            self, "Delete Image",
            f"Are you sure you want to delete:\n{os.path.basename(current_image_path)}?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return

        # Delete the image
        try:
            os.remove(current_image_path)
            print(f"Deleted: {current_image_path}")
        except Exception as e:
            print(f"Error deleting image: {e}")

        # Delete corresponding label file if exists
        label_name = os.path.splitext(os.path.basename(current_image_path))[0] + ".txt"
        label_path = os.path.join(self.annotation_label_folder, label_name)
        if os.path.exists(label_path):
            try:
                os.remove(label_path)
            except Exception as e:
                print(f"Error deleting label: {e}")

        # Remove from list
        del self.annotation_images[self.current_annotation_index]

        # If no images left
        if not self.annotation_images:
            QtWidgets.QMessageBox.information(self, "No Images", "All images deleted.")
            self.annotateLabel.clear()
            self.annotationStatusLabel.setText("No images found.")
            self.okCountLabel.setText("OK: 0")
            self.notokCountLabel.setText("NOT OK: 0")
            return

        # Adjust index if last image was deleted
        if self.current_annotation_index >= len(self.annotation_images):
            self.current_annotation_index = len(self.annotation_images) - 1

        # Show next available image
        self.show_annotation_image()
        self.update_class_counts()

    def _stabilize_annotation_page_layout(self):
        """
        Prevent the annotation page from inflating the main window minimum size.
        - Pins viewport
        - Fixes status labels to one line
        - Sanitizes size policies on the page
        """
        from PyQt5 import QtWidgets, QtCore

        # A) Fix the canvas viewport once (if not already)
        if hasattr(self, "annotateLabel"):
            try:
                # keep your chosen viewport size
                self.annotateLabel.set_viewport_size(960, 540)
                # ensure the label never expands min size on its own
                self.annotateLabel.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
            except Exception:
                pass

        # B) Status labels must not grow vertically (long texts)
        for name in ("annotationStatusLabel", "annotationSaveStatus", "annotationWarningLabel"):
            if hasattr(self, name):
                lbl = getattr(self, name)
                try:
                    lbl.setWordWrap(False)
                    lbl.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
                    lbl.setFixedHeight(22)  # one line
                    # Optional: truncate + tooltip to avoid long-line expansion
                    txt = lbl.text()
                    if len(txt) > 100:
                        lbl.setText(txt[:100] + "…")
                        lbl.setToolTip(txt)
                except Exception:
                    pass

        # C) Make sure the page itself doesn’t push a min size
        if hasattr(self, "annotationPage"):
            try:
                self.annotationPage.setMinimumSize(0, 0)
                self.annotationPage.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
            except Exception:
                pass

        # D) If the annotation page has a top-level layout, stop it from enforcing a min-size
        try:
            lay = self.annotationPage.layout() if hasattr(self, "annotationPage") else None
            if isinstance(lay, QtWidgets.QLayout):
                # Default is fine; just avoid SetMinimumSize/SetFixedSize constraints
                lay.setSizeConstraint(QtWidgets.QLayout.SetDefaultConstraint)
        except Exception:
            pass

    def start_auto_annotation(self):
        import os
        from ultralytics import YOLO
        from PyQt5.QtCore import Qt
        import shutil

        if not hasattr(self, "annotation_image_folder") or not hasattr(self, "annotation_label_folder"):
            QtWidgets.QMessageBox.warning(self, "Error", "Select Image and Label folders first.")
            return

        # Disable buttons
        for btn in [self.autoAnnotateBtn, self.prevImageBtn, self.nextImageBtn,
                    self.saveAnnotationBtn, self.deleteBtn, self.imageDirBtn, self.labelDirBtn]:
            btn.setEnabled(False)

        self.annotationStatusLabel.setText("Loading model and starting auto-annotation...")
        QtWidgets.QApplication.processEvents()

        # Load YOLO model
        model = YOLO(r"best.pt")

        # Image paths
        image_paths = sorted([
            os.path.join(self.annotation_image_folder, f)
            for f in os.listdir(self.annotation_image_folder)
            if f.lower().endswith((".jpg", ".png"))
        ])

        # Ensure label folder exists
        os.makedirs(self.annotation_label_folder, exist_ok=True)

        for idx, img_path in enumerate(image_paths, 1):
            self.annotationStatusLabel.setText(f"Annotating {os.path.basename(img_path)} ({idx}/{len(image_paths)})")
            QtWidgets.QApplication.processEvents()

            # Clear previous boxes
            self.annotateLabel.boxes.clear()
            self.annotateLabel.load_image(img_path)
            QtWidgets.QApplication.processEvents()

            # Run YOLO inference
            results = model.predict(source=img_path, save=False, save_txt=False, conf=0.4, iou=0.4, imgsz=640)

            # Add boxes to AnnotateLabel
            for r in results:
                boxes = r.boxes.xyxy.cpu().numpy()
                class_ids = r.boxes.cls.cpu().numpy()
                for (x1, y1, x2, y2), cls_id in zip(boxes, class_ids):
                    rect = QtCore.QRect(int(x1), int(y1), int(x2 - x1), int(y2 - y1))
                    class_name = self.annotateLabel.class_list[int(cls_id)]
                    self.annotateLabel.boxes.append((rect, class_name))

            # Refresh canvas
            self.annotateLabel.update()
            QtWidgets.QApplication.processEvents()

            # # Save YOLO txt labels
            # yolo_annotations = self.annotateLabel.get_yolo_annotations(
            #     self.annotateLabel.pixmap.width(), self.annotateLabel.pixmap.height()
            # )
            img_q = QtGui.QImage(img_path)
            W, H = img_q.width(), img_q.height()
            yolo_annotations = self.annotateLabel.get_yolo_annotations(W, H)
            label_file = os.path.join(
                self.annotation_label_folder, os.path.splitext(os.path.basename(img_path))[0] + ".txt"
            )
            with open(label_file, "w") as f:
                f.write("\n".join(yolo_annotations))

            # Copy image to dataset folder
            dest_image = os.path.join(self.annotation_image_folder, os.path.basename(img_path))
            if not os.path.exists(dest_image):
                shutil.copy(img_path, dest_image)

        # After all images annotated, show first image for review
        self.current_annotation_index = 0
        self.show_annotation_image()
        self.update_class_counts()

        # ✅ Show a popup dialog instead of long label text
        QtWidgets.QMessageBox.information(
            self,
            "Auto-Annotation Complete",
            "✅ Auto-annotation completed.\n\n"
            "You can now review and adjust the annotations if needed."
        )

        # Optionally clear the side status label
        self.annotationStatusLabel.setText("Ready for review.")

        # Re-enable buttons
        for btn in [self.autoAnnotateBtn, self.prevImageBtn, self.nextImageBtn,
                    self.saveAnnotationBtn, self.deleteBtn, self.imageDirBtn, self.labelDirBtn]:
            btn.setEnabled(True)

        # Keep auto-annotation disabled after completion
        self.autoAnnotateBtn.setEnabled(False)
        self.autoAnnotateBtn.setStyleSheet("""
            QPushButton {
                background-color: #b0b0b0;
                color: #666;
                font-weight: bold;
                padding: 8px;
                border-radius: 6px;
            }
        """)

    def show_annotation_image(self):
        if not self.annotation_images:
            return

        # Set current image path
        self.current_image_path = self.annotation_images[self.current_annotation_index]

        # Load image into AnnotateLabel
        self.annotateLabel.load_image(self.current_image_path)

        # Load existing annotations if present
        label_file = os.path.join(
            self.annotation_label_folder,
            os.path.splitext(os.path.basename(self.current_image_path))[0] + ".txt"
        )

        if os.path.exists(label_file):
            self.annotateLabel.load_annotations(label_file)
        else:
            self.annotateLabel.boxes.clear()
            self.annotateLabel.update()

        # Update status
        self.annotationStatusLabel.setText(
            f"Image {self.current_annotation_index + 1} / {len(self.annotation_images)}"
        )

    def save_current_annotation(self):
        import os
        if not hasattr(self, 'annotation_label_folder') or not hasattr(self, 'current_image_path'):
            return
        if not self.current_image_path:
            return

        # Get image dimensions
        img = QtGui.QImage(self.current_image_path)
        w, h = img.width(), img.height()

        # Get YOLO format annotations
        yolo_labels = self.annotateLabel.get_yolo_annotations(w, h)

        # Save to label file
        label_file = os.path.join(
            self.annotation_label_folder,
            os.path.basename(self.current_image_path).replace(".jpg", ".txt").replace(".png", ".txt")
        )

        with open(label_file, "w") as f:
            f.write("\n".join(yolo_labels))

        # Update status and counts
        self.annotationSaveStatus.setText("Annotation saved.")
        self.update_class_counts()

    def update_class_counts(self):
        import os
        ok = 0
        notok = 0

        for file in os.listdir(self.annotation_label_folder):
            if file.endswith(".txt"):
                with open(os.path.join(self.annotation_label_folder, file), "r") as f:
                    for line in f:
                        parts = line.strip().split()
                        if len(parts) >= 1:
                            try:
                                class_id = int(parts[0])
                                if class_id == 0:
                                    ok += 1
                                elif class_id == 1:
                                    notok += 1
                            except ValueError:
                                continue

        self.okCountLabel.setText(f"OK: {ok}")
        self.notokCountLabel.setText(f"NOT OK: {notok}")
        if abs(ok - notok) > 5:
            self.annotationWarningLabel.setText("Class imbalance detected!")
        else:
            self.annotationWarningLabel.setText("")

    def next_image_action(self):
        self.save_current_annotation()
        if self.current_annotation_index + 1 < len(self.annotation_images):
            self.current_annotation_index += 1
            self.show_annotation_image()
        else:
            QtWidgets.QMessageBox.information(self, "Done", "No more images to annotate.")

    def prev_image_action(self):
        self.save_current_annotation()
        if self.current_annotation_index > 0:
            self.current_annotation_index -= 1
            self.show_annotation_image()

    def enable_draw_mode(self):
        # Handled by mouse interaction
        pass

    # Model Training backend logic
    def select_training_image_dir(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Image Directory")
        if folder:
            self.training_image_dir = folder
            self.selectedImageDirLabel.setText(f"Images: {folder}")

    def select_training_label_dir(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Label Directory")
        if folder:
            self.training_label_dir = folder
            self.selectedLabelDirLabel.setText(f"Labels: {folder}")

    def start_model_training(self):
        # --- Check dataset paths first ---
        if not hasattr(self, 'training_image_dir') or not self.training_image_dir:
            QtWidgets.QMessageBox.warning(self, "Missing Dataset", "Please select an image directory before training.")
            return
        if not hasattr(self, 'training_label_dir') or not self.training_label_dir:
            QtWidgets.QMessageBox.warning(self, "Missing Dataset", "Please select a label directory before training.")
            return

        image_dir = self.training_image_dir
        label_dir = self.training_label_dir

        # --- Fixed split (80/20) ---
        split = 0.8

        # --- Gather hyperparameters ---
        epochs = self.epochsInput.value()
        batch = int(self.batchSizeInput.currentText())
        img_size = int(self.imgSizeInput.currentText())
        augment = self.augmentCheckbox.isChecked()

        # --- Choose model ---
        mode = self.trainingModeSelect.currentText()
        if mode == "Fine-tune Pretrained Model":
            model_path = getattr(self, 'selectedCustomModelPath', "models/best.pt")
        else:
            model_path = self.modelSelect.currentText()

        # --- Disable Start, Enable Stop ---
        self.trainModelBtn.setEnabled(False)
        self.stopTrainingBtn.setEnabled(True)
        self.trainingOutput.clear()
        self.trainingOutput.append("🚀 Preparing training...")

        # --- Freeze layers ---
        freeze = getattr(self, 'freezeLayerInput', 0)
        if isinstance(freeze, QtWidgets.QSpinBox):
            freeze = freeze.value()

        # --- Device selection ---
        device = self.deviceDropdown.currentText()

        # --- Start training thread ---
        self.training_thread = ModelTrainingThread(
            image_dir, label_dir, model_path, split,
            epochs, batch, img_size, augment, device=device, freeze=freeze
        )

        # --- Connect signals after thread creation ---
        self.training_thread.log.connect(self.trainingOutput.append)
        self.training_thread.training_finished.connect(self.on_training_finished)
        self.training_thread.training_stopped.connect(self.on_training_stopped)

        # Optional: emit per-epoch status from ModelTrainingThread using a custom signal
        # (ModelTrainingThread should emit `progress = pyqtSignal(str)` after each epoch)
        if hasattr(self.training_thread, "progress"):
            self.training_thread.progress.connect(self.trainingOutput.append)

        self.training_thread.start()

    def stop_model_training(self):
        if hasattr(self, 'training_thread') and self.training_thread.isRunning():
            reply = QtWidgets.QMessageBox.question(
                self, "Stop Training",
                "Are you sure you want to stop the training?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
            )
            if reply == QtWidgets.QMessageBox.Yes:
                self.training_thread.terminate()
                self.trainingOutput.append("⚠️ Training stopped by user.")
                self.trainModelBtn.setEnabled(True)
                self.stopTrainingBtn.setEnabled(False)

    def on_training_finished(self, best_model_path):
        self.trainingOutput.append(f"✅ Training completed. Best model saved at:\n{best_model_path}")
        self.trainModelBtn.setEnabled(True)
        self.stopTrainingBtn.setEnabled(False)
        self.useTrainedModelBtn.setEnabled(True)
        self.currentModelLabel.setText(f"Current model: {os.path.basename(best_model_path)}")

    def on_training_stopped(self):
        self.trainingOutput.append("⚠️ Training thread was stopped.")
        self.trainModelBtn.setEnabled(True)
        self.stopTrainingBtn.setEnabled(False)

    def update_training_progress(self, current, total):
        self.trainingOutput.append(f"Progress: {current}/{total} epochs completed.")

    def assign_trained_model_for_detection(self):
        import os
        import configparser

        if hasattr(self, 'last_trained_model_path') and os.path.exists(self.last_trained_model_path):
            self.selected_trained_model_path = self.last_trained_model_path
            self.currentModelLabel.setText(f"Current model: {os.path.basename(self.selected_trained_model_path)}")

            # === Save path to model_config.properties ===
            model_config = configparser.ConfigParser()
            model_config["MODEL"] = {
                "model_path": self.selected_trained_model_path
            }

            try:
                with open("model_config.properties", "w") as f:
                    model_config.write(f)
                print("[ModelConfig] Trained model path saved.")
            except Exception as e:
                print(f"[ModelConfig] Failed to save: {e}")

            QtWidgets.QMessageBox.information(
                self,
                "Model Assigned",
                f"Latest trained model has been saved for detection:\n{self.selected_trained_model_path}"
            )
        else:
            QtWidgets.QMessageBox.warning(
                self,
                "Model Not Found",
                "No trained model available. Please train a model first or select one manually."
            )

    def reset_to_default_model(self):
        import configparser
        import os

        self.selected_trained_model_path = "models/best.pt"
        self.currentModelLabel.setText("Current model: default")

        # === Write model path to model_config.properties ===
        model_config = configparser.ConfigParser()
        model_config["MODEL"] = {
            "model_path": self.selected_trained_model_path
        }

        try:
            with open("model_config.properties", "w") as f:
                model_config.write(f)
            print("[ModelConfig] Default model path saved.")
        except Exception as e:
            print(f"[ModelConfig] Failed to save: {e}")

        QtWidgets.QMessageBox.information(
            self,
            "Model Reset",
            "Default pretrained model has been saved for detection."
        )

    def on_training_finished(self, best_model_path):
        import os
        self.last_trained_model_path = best_model_path
        self.useTrainedModelBtn.setEnabled(True)
        self.stopTrainingBtn.setEnabled(False)
        self.trainingOutput.append(f"Model saved at: {best_model_path}")
        self.currentModelLabel.setText(f"Current model: {os.path.basename(best_model_path)}")

    def load_custom_model(self):
        import os
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Select YOLO Model (.pt)", "", "PyTorch Model (*.pt)")
        if path:
            self.custom_model_path = path
            self.customModelPathLabel.setText(f"Model: {os.path.basename(path)}")

    # --------------------------*
    # MRP CONFIG PAGE
    # --------------------------
    # Start preview for a given RTSP URL

    def setup_rtsp_backend(self):
        """
        One-time backend setup for RTSP reliability (FFmpeg + TCP).
        Call once in __init__ BEFORE any RTSP capture starts.
        """
        import os
        os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
        # Safe imports here in case file top didn't import them yet
        import cv2  # noqa: F401

    def init_preview_timer(self):
        """
        Create a single QTimer for RTSP frame updates and bind to update_rtsp_frame.
        Call once in __init__. Do NOT reassign self.timer anywhere else.
        """
        from PyQt5 import QtCore
        self.timer = QtCore.QTimer(self)
        self.timer.setTimerType(QtCore.Qt.PreciseTimer)

    def _on_page_changed(self, new_index: int):
        """Stop MRP live preview when user navigates away from the MRP page."""
        try:
            if getattr(self, "_mrp_page_index", -1) != -1 and new_index != self._mrp_page_index:
                self.stop_mrp_preview_thread()
        except Exception as e:
            print(f"[_on_page_changed] {e}")

    def eventFilter(self, obj, event):
        try:
            if obj is getattr(self, "mrpConfigPage", None):
                et = event.type()
                if et in (QtCore.QEvent.Hide, QtCore.QEvent.WindowDeactivate):
                    self.stop_mrp_preview_thread()
        except Exception as e:
            print(f"[eventFilter] {e}")
        return super().eventFilter(obj, event)

    def _sanitize_rtsp(self, url: str) -> str:
        """
        Percent-encode user:pass if they contain special chars (@, :, etc.).
        Safe to call on already-sanitized URLs.
        """
        from urllib.parse import urlsplit, urlunsplit, quote
        try:
            parts = urlsplit(url)
            if "@" in parts.netloc:
                userinfo, hostport = parts.netloc.rsplit("@", 1)
                if ":" in userinfo:
                    user, pwd = userinfo.split(":", 1)
                    user = quote(user, safe="")
                    pwd = quote(pwd, safe="")
                    netloc = f"{user}:{pwd}@{hostport}"
                    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
        except Exception:
            pass
        return url

    def get_rtsp_from_config(self, loader_name: str) -> str:
        """
        Read RTSP URL for a loader directly from config.properties.
        Supports either [TL-1] or any section where loader=TL-1.
        """
        import os, configparser
        cfg = configparser.ConfigParser()
        if not os.path.exists("config.properties"):
            return ""
        try:
            cfg.read("config.properties")
        except Exception:
            return ""
        if loader_name in cfg:
            return cfg[loader_name].get("rtsp_url", "").strip()
        for sec in cfg.sections():
            if cfg[sec].get("loader", "").strip() == loader_name:
                return cfg[sec].get("rtsp_url", "").strip()
        return ""

    def start_mrp_preview_with_thread(self, rtsp_url: str, loader_name: str = ""):
        """
        Reuse the same CameraStreamThread you already use on the dashboard.
        Starts exactly one thread that emits QImage frames into self.configPreview.
        """
        # 1) Stop previous preview thread if running
        self.stop_mrp_preview_thread()

        # 2) Sanitize URL (handles @ in password)
        safe_url = self._sanitize_rtsp(rtsp_url.strip())
        if not safe_url:
            self.configPreview.setText(f"⚠️ Invalid RTSP URL for {loader_name or 'camera'}.")
            self.rtspDisplay.clear()
            return

        # 3) Update UI fields
        self.rtspDisplay.setText(safe_url)
        self.configPreview.setText(f"🔄 Starting preview for {loader_name or 'camera'}…")

        # 4) Create and start the thread (same class you already use)
        #    Make sure CameraStreamThread is imported/available here.
        self._mrp_camera_thread = CameraStreamThread(safe_url, camera_id=loader_name or "mrp_preview")
        self._mrp_camera_thread.frame_received.connect(
            lambda qimg, _, cam_id=loader_name: self.display_mrp_frame(qimg, cam_id)
        )
        self._mrp_camera_thread.stream_disconnected.connect(self.handle_mrp_stream_lost)
        self._mrp_camera_thread.start()

    def stop_mrp_preview_thread(self):
        t = getattr(self, "_mrp_camera_thread", None)
        if t is not None:
            try:
                if t.isRunning():
                    t.stop()
                    t.wait()
            except Exception:
                pass
            self._mrp_camera_thread = None

        if hasattr(self, "configPreview") and self.configPreview:
            self.configPreview.clear()
            self.configPreview.setText("🛑 Preview stopped.")
            self.configPreview.setAlignment(Qt.AlignCenter)

    def display_mrp_frame(self, qimage, camera_id: str):
        """
        Slot to receive QImage from CameraStreamThread and paint into the right preview label.
        Mirrors your working display_test_frame logic.
        """
        try:
            if isinstance(qimage, QImage) and self.configPreview:
                pm = QtGui.QPixmap.fromImage(qimage)
                self.configPreview.setPixmap(pm.scaled(
                    self.configPreview.width(),
                    self.configPreview.height(),
                    Qt.KeepAspectRatio
                ))
        except Exception as e:
            print(f"[display_mrp_frame] Error: {e}")

    def handle_mrp_stream_lost(self, *_):
        """
        Slot called when the thread emits stream_disconnected. Update the UI accordingly.
        """
        if hasattr(self, "configPreview") and self.configPreview:
            self.configPreview.setText("⚠️ Stream disconnected.")
            self.configPreview.setAlignment(Qt.AlignCenter)

    def add_loader_cards(self, loader_list):
        """Create loader cards (e.g. TL-1, TL-2) with Preview button."""
        # Clear existing cards
        for i in reversed(range(self.loaderFormLayout.count())):
            widget = self.loaderFormLayout.itemAt(i).widget()
            if widget:
                widget.setParent(None)

        # Create new cards
        for loader in loader_list:
            name = loader["name"]
            rtsp = loader["rtsp"]

            card = QtWidgets.QFrame()
            card.setStyleSheet("""
                QFrame {
                    background-color: white;
                    border: 1px solid #ccc;
                    border-radius: 8px;
                }
                QFrame:hover {
                    border: 1px solid #0078d4;
                    background-color: #f8faff;
                }
            """)
            card.setFixedHeight(70)

            layout = QtWidgets.QHBoxLayout(card)
            layout.setContentsMargins(15, 10, 15, 10)

            # Loader name label
            name_label = QtWidgets.QLabel(name)
            name_label.setStyleSheet("font-weight:bold; font-size:16px;")
            layout.addWidget(name_label)

            layout.addStretch()

            # 🎥 Preview button
            preview_btn = QtWidgets.QPushButton()
            preview_btn.setIcon(QtGui.QIcon("icons/camera.png"))  # Use a small camera icon
            preview_btn.setToolTip(f"Start live preview for {name}")
            preview_btn.setFixedSize(36, 36)
            preview_btn.setCursor(QtCore.Qt.PointingHandCursor)
            preview_btn.setStyleSheet("""
                QPushButton {
                    border: none;
                    background-color: #f0f4ff;
                    border-radius: 6px;
                }
                QPushButton:hover { background-color: #e0ebff; }
            """)
            layout.addWidget(preview_btn)

            # Connect preview action
            preview_btn.clicked.connect(
                lambda _, r=rtsp, n=name: self.handle_preview_click(r, n)
            )

            self.loaderFormLayout.addWidget(card)

    def handle_preview_click(self, rtsp_url: str, loader_name: str):
        rtsp_url = (rtsp_url or "").strip() or self.get_rtsp_from_config(loader_name).strip()
        if not rtsp_url:
            self.configPreview.setText(f"⚠️ No RTSP URL found for {loader_name}.")
            self.rtspDisplay.clear()
            return
        self.start_mrp_preview_with_thread(rtsp_url, loader_name=loader_name)

    def start_rtsp_preview(self, rtsp_url: str):
        """
        Opens RTSP with FFmpeg backend and starts the single timer (~30 fps).
        """
        import cv2

        self.stop_camera_preview()  # be defensive

        self.cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
        if not self.cap or not self.cap.isOpened():
            # Try a quick reconnect using TCP hint (env already set; still try once more)
            self.configPreview.setText("❌ Failed to open RTSP stream.")
            try:
                if self.cap:
                    self.cap.release()
            finally:
                self.cap = None
            return

        self.configPreview.setText("✅ Stream started. Loading frames…")
        # ~30 fps -> 33 ms; reduce if you need lower CPU
        self.timer.start(33)

    def stop_camera_preview(self):
        """
        Stops timer and releases the capture safely.
        """
        if hasattr(self, "timer") and self.timer.isActive():
            self.timer.stop()
        cap = getattr(self, "cap", None)
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
            self.cap = None
        self.configPreview.clear()
        self.configPreview.setText("🛑 Preview stopped.")

    def refresh_camera_preview(self):
        """
        Refresh the currently displayed camera preview.
        """
        from PyQt5 import QtCore

        current_rtsp = self.rtspDisplay.text().strip()
        if not current_rtsp:
            self.configPreview.setText("⚠️ No RTSP URL to refresh.")
            return

        self.stop_camera_preview()
        self.configPreview.setText("🔄 Refreshing preview…")
        QtCore.QTimer.singleShot(150, lambda: self.start_rtsp_preview(current_rtsp))

    def find_loader_section(self, loader_title):
        for section in getattr(self, "loader_sections", []):
            if getattr(section, "loader_key", None) == loader_title:
                return section
        return None

    def on_preview_clicked(self, loader_title: str):
        """
        Triggered by CollapsibleSection.previewClicked for a specific loader form.
        Pull RTSP from hidden field OR config file, then start the known-good thread.
        """
        from PyQt5 import QtWidgets

        # 1) Try the hidden field first (if present in your form section)
        section = self.find_loader_section(loader_title)
        rtsp_url = ""
        if section:
            rtsp_field = section.findChild(QtWidgets.QLineEdit, f"rtsp_input_{loader_title}")
            if rtsp_field:
                rtsp_url = (rtsp_field.text() or "").strip()

        # 2) Else read from config.properties
        if not rtsp_url:
            rtsp_url = self.get_rtsp_from_config(loader_title).strip()

        if not rtsp_url:
            self.configPreview.setText(f"⚠️ No RTSP URL found for {loader_title}.")
            self.rtspDisplay.clear()
            return

        # 3) Start the preview using the SAME thread class that worked before
        self.start_mrp_preview_with_thread(rtsp_url, loader_name=loader_title)

    def build_mrp_config_page_ui(self):
        page = QtWidgets.QWidget()
        page.setStyleSheet("""
            QWidget {
                background-color: #f4f6fb;
                font-family: 'Segoe UI';
                color: #2c2c2c;
            }
            QLabel {
                font-size: 14px;
                color: #333;
            }
            QLineEdit, QComboBox {
                border: 1px solid #ccc;
                border-radius: 6px;
                padding: 6px;
                background-color: #ffffff;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #0078d4;
                box-shadow: 0 0 5px rgba(0,120,212,0.3);
            }
        """)

        mrpLayout = QtWidgets.QVBoxLayout(page)
        mrpLayout.setContentsMargins(30, 25, 30, 25)
        mrpLayout.setSpacing(20)

        # === Header ===
        headerLayout = QtWidgets.QHBoxLayout()
        headerLayout.setAlignment(QtCore.Qt.AlignLeft)

        gifLabel = QtWidgets.QLabel()
        gifLabel.setFixedSize(40, 40)
        movie = QtGui.QMovie("icons/settings.gif")
        movie.setScaledSize(QtCore.QSize(40, 40))
        gifLabel.setMovie(movie)
        movie.start()

        titleLabel = QtWidgets.QLabel("MRP Detection Configuration")
        titleLabel.setStyleSheet("""
            font-size: 26px; 
            font-weight: 700;
            color: #1a1a1a;
            margin-left: 12px;
        """)
        headerLayout.addWidget(gifLabel)
        headerLayout.addWidget(titleLabel)
        mrpLayout.addLayout(headerLayout)

        # === Split Layout ===
        splitLayout = QtWidgets.QHBoxLayout()

        # --- LEFT: Loader Forms ---
        self.loaderFormScrollArea = QtWidgets.QScrollArea()
        self.loaderFormScrollArea.setWidgetResizable(True)
        self.loaderFormContainer = QtWidgets.QWidget()
        self.loaderFormLayout = QtWidgets.QVBoxLayout(self.loaderFormContainer)
        self.loaderFormLayout.setContentsMargins(8, 8, 8, 8)
        self.loaderFormLayout.setSpacing(15)
        self.loaderFormLayout.setAlignment(QtCore.Qt.AlignTop)
        self.loaderFormScrollArea.setWidget(self.loaderFormContainer)

        self.loaderFormScrollArea.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QWidget#qt_scrollarea_viewport {
                background-color: transparent;
            }
        """)

        splitLayout.addWidget(self.loaderFormScrollArea, stretch=3)

        # --- RIGHT: Preview Panel ---
        previewCard = QtWidgets.QFrame()
        previewCard.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #ddd;
                box-shadow: 2px 2px 8px rgba(0,0,0,0.1);
            }
        """)
        previewLayout = QtWidgets.QVBoxLayout(previewCard)
        previewLayout.setContentsMargins(20, 20, 20, 20)
        previewLayout.setSpacing(15)

        # Section title
        previewHeader = QtWidgets.QLabel("📷 Live Preview & Configuration")
        previewHeader.setStyleSheet("font-size:18px; font-weight:600; color:#333;")
        previewLayout.addWidget(previewHeader)

        # Preview Label
        self.configPreview = QtWidgets.QLabel("No Loader Selected")
        self.configPreview.setMinimumSize(400, 300)
        self.configPreview.setAlignment(QtCore.Qt.AlignCenter)
        self.configPreview.setStyleSheet("""
            background-color: #f0f2f5;
            border: 2px dashed #bbb;
            border-radius: 10px;
            font-style: italic;
            color: #666;
        """)
        previewLayout.addWidget(self.configPreview)

        # RTSP URL display
        rtspLayout = QtWidgets.QHBoxLayout()
        self.rtspDisplay = QtWidgets.QLineEdit()
        self.rtspDisplay.setReadOnly(True)
        self.rtspDisplay.setPlaceholderText("RTSP URL will appear here")
        self.rtspDisplay.setStyleSheet("""
            background-color:#f8f8f8; 
            border:1px solid #ccc; 
            padding:6px;
            border-radius:5px;
        """)
        copyBtn = QtWidgets.QPushButton()
        copyBtn.setIcon(QtGui.QIcon("icons/copy.png"))
        copyBtn.setToolTip("Copy RTSP URL")
        copyBtn.setFixedSize(30, 30)
        copyBtn.setStyleSheet("""
            QPushButton { border:none; background:transparent; }
            QPushButton:hover { background-color:#e6f0ff; border-radius:4px; }
        """)
        copyBtn.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(self.rtspDisplay.text()))
        rtspLayout.addWidget(self.rtspDisplay)
        rtspLayout.addWidget(copyBtn)
        previewLayout.addLayout(rtspLayout)

        # Action buttons
        btnLayout = QtWidgets.QHBoxLayout()
        self.refreshBtn = QtWidgets.QPushButton("Refresh Preview")
        # self.applyBtn = QtWidgets.QPushButton("Apply Changes")
        for btn in [self.refreshBtn]:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #0078d4;
                    color: white;
                    padding: 8px 18px;
                    border-radius: 8px;
                    font-weight: 600;
                    border: none;
                }
                QPushButton:hover { background-color: #005a9e; }
                QPushButton:pressed { background-color: #004578; }
            """)

        btnLayout.addStretch()
        btnLayout.addWidget(self.refreshBtn)
        # btnLayout.addWidget(self.applyBtn)
        previewLayout.addLayout(btnLayout)
        previewLayout.addStretch()

        splitLayout.addWidget(previewCard, stretch=2)
        mrpLayout.addLayout(splitLayout)

        # Bottom Buttons
        bottomLayout = QtWidgets.QHBoxLayout()
        self.addBtn = QtWidgets.QPushButton("Add Loader")
        self.saveAllBtn = QtWidgets.QPushButton("Save All")
        for b in [self.addBtn, self.saveAllBtn]:
            b.setStyleSheet("""
                QPushButton {
                    padding:8px 16px; 
                    font-weight:600; 
                    border-radius:6px;
                    background-color:#0078d4;
                    color:white;
                }
                QPushButton:hover { background-color:#005a9e; }
            """)
        bottomLayout.addStretch()
        bottomLayout.addWidget(self.addBtn)
        bottomLayout.addWidget(self.saveAllBtn)
        mrpLayout.addLayout(bottomLayout)

        # --- Signal Connections ---
        # self.loaderDropdown.currentIndexChanged.connect(self.update_camera_preview_panel)
        # self.applyBtn.clicked.connect(self.apply_mrp_config)
        self.refreshBtn.clicked.connect(self.refresh_camera_preview)
        self.addBtn.clicked.connect(self.add_loader_form)
        self.saveAllBtn.clicked.connect(self.save_all_loader_configs)

        return page

    def apply_mrp_config(self):
        selected = self.loaderDropdown.currentText()
        if selected == "Select Loader":
            QtWidgets.QMessageBox.warning(self, "Warning", "Please select a loader first.")
            return
        QtWidgets.QMessageBox.information(self, "Apply Config", f"Configuration applied for {selected}")

    def save_all_configs(self):
        """Save all loader forms with validation (skips invalid or blank ones)."""
        cfg = configparser.ConfigParser()

        if not hasattr(self, "loaderForms"):
            QMessageBox.warning(self, "Error", "No loader forms found to save.")
            return

        valid_sections = 0  # Counter for valid loaders

        for fields, section in self.loaderForms:
            loader_name = fields['loader'].text().strip()
            rtsp_url = fields['rtsp_url'].text().strip()
            relay_ip = fields['relay_ip'].text().strip()

            # --- Skip blank or incomplete forms ---
            if not loader_name and not rtsp_url and not relay_ip:
                continue  # Completely blank form

            # --- Validation checks ---
            if not loader_name:
                QMessageBox.warning(self, "Missing Field", "One of the loader forms is missing a Loader Name.")
                continue
            if not relay_ip:
                QMessageBox.warning(self, "Missing Field", f"Loader '{loader_name}' is missing Relay IP.")
                continue
            if not rtsp_url:
                QMessageBox.warning(
                    self,
                    "Missing Camera Connection",
                    (
                        f"No RTSP URL found for '{loader_name}'.\n\n"
                        "👉 Please connect/configure the camera from the Dashboard before saving."
                    )
                )
                continue

            # --- Build section data ---
            section_name = loader_name or f"Loader{self.loaderForms.index((fields, section)) + 1}"
            cfg[section_name] = {
                k: str(w.value() if hasattr(w, "value") else w.text().strip())
                for k, w in fields.items()
            }

            # --- Visual feedback for saved sections ---
            section.setStyleSheet("background-color: #e8f5e9; border: 1px solid #a5d6a7; border-radius:6px;")
            QtCore.QTimer.singleShot(2000, lambda s=section: s.setStyleSheet(""))

            valid_sections += 1

        # --- If no valid loaders were found ---
        if valid_sections == 0:
            QMessageBox.warning(self, "Warning", "No valid loader configurations to save.")
            return

        # --- Save to file ---
        try:
            with open("config.properties", "w") as f:
                cfg.write(f)
        except Exception as e:
            print("Failed saving config:", e)
            QMessageBox.critical(self, "Error", f"Failed to save configurations:\n{e}")
            return

        QMessageBox.information(self, "Saved", f"{valid_sections} loader configuration(s) saved successfully.")

    def _safe_icon(self, path):
        try:
            if os.path.exists(path):
                return QtGui.QIcon(path)
        except Exception:
            pass
        return QtGui.QIcon()

    def add_loader_form(self, load_data=None):
        """Create a clean loader form with numeric fields having embedded up/down arrows, tooltips, and default values."""

        # Close previous section if open
        if getattr(self, "loaderForms", None):
            try:
                last_section = self.loaderForms[-1][1]
                if hasattr(last_section, "toggle_btn"):
                    last_section.toggle_btn.setChecked(False)
                    last_section.on_toggle(False)
            except Exception:
                pass

        # Section index and title
        idx = len(getattr(self, "loaderForms", [])) + 1
        loader_title = (load_data.get('loader') if load_data and load_data.get('loader') else f"{idx}")
        section = CollapsibleSection(f"Loader Configuration {loader_title}")
        section.loader_key = str(loader_title)
        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        # Common input style
        input_style = """
            QLineEdit, QDoubleSpinBox, QSpinBox {
                border: 1px solid #B0BEC5;
                border-radius: 6px;
                padding: 6px 8px;
                min-height: 32px;
                min-width: 260px;
                font-size: 13px;
                background-color: #ffffff;
            }
            QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus {
                border: 1px solid #0078d4;
                box-shadow: 0 0 5px rgba(0,120,212,0.3);
            }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
            QSpinBox::up-button, QSpinBox::down-button {
                width: 0;
                height: 0;
                border: none;
            }
        """

        # Fields and tooltips
        fields = {}
        tooltips = {
            "loader": "Enter a unique name/ID for this loader.",
            "rtsp_url": "The RTSP URL of the camera (hidden).",
            "relay_ip": "IP address of the relay controlling the loader.",
            "ok_confidence": "Confidence threshold for detecting OK objects (0.0 to 1.0). Default: 0.1",
            "notok_confidence": "Confidence threshold for detecting Not-OK objects (0.0 to 1.0). Default: 0.2",
            "relay_command": "Command sent to the relay (hidden).",
            "not_ok_counter": "Number of consecutive Not-OK detections before triggering action. Default: 1",
            "centering_threshold": "Threshold for loader centering (0.24 to 0.27).",
            "cooldown_seconds": "Cooldown time in seconds between consecutive actions. Default: 1-50"
        }

        field_defs = [
            ('loader', QLineEdit()),
            ('rtsp_url', QLineEdit()),  # hidden but saved
            ('relay_ip', QLineEdit()),
            ('ok_confidence', QDoubleSpinBox()),
            ('notok_confidence', QDoubleSpinBox()),
            ('relay_command', QLineEdit()),  # hidden/fixed
            ('not_ok_counter', QSpinBox()),
            ('centering_threshold', QDoubleSpinBox()),
            ('cooldown_seconds', QSpinBox())
        ]

        for key, widget in field_defs:
            fields[key] = widget
            widget.setStyleSheet(input_style)
            if key in tooltips:
                widget.setToolTip(tooltips[key])

            # Configure numeric ranges and default values
            if isinstance(widget, QDoubleSpinBox):
                if key == "centering_threshold":
                    widget.setRange(0.24, 0.27)
                    widget.setDecimals(2)
                    widget.setSingleStep(0.01)
                    widget.setValue(0.24)
                elif key == "ok_confidence":
                    widget.setRange(0.0, 1.0)
                    widget.setDecimals(2)
                    widget.setSingleStep(0.01)
                    widget.setValue(0.1)
                elif key == "notok_confidence":
                    widget.setRange(0.0, 1.0)
                    widget.setDecimals(2)
                    widget.setSingleStep(0.01)
                    widget.setValue(0.2)
            elif isinstance(widget, QSpinBox):
                if key == "not_ok_counter":
                    widget.setRange(1, 10)
                    widget.setValue(5)
                elif key == "cooldown_seconds":
                    widget.setRange(1, 50)
                    widget.setValue(40)
                else:
                    widget.setRange(1, 100)
                    widget.setValue(1)

            # Hide RTSP URL
            if key == "rtsp_url":
                widget.setObjectName(f"rtsp_input_{loader_title}")
                widget.hide()
                continue

            # Hide relay_command and set default
            if key == "relay_command":
                widget.hide()
                widget.setText("R1#1#10#$#")
                continue

            # Add up/down buttons for numeric fields
            if isinstance(widget, (QDoubleSpinBox, QSpinBox)):
                container = QWidget()
                row_layout = QHBoxLayout(container)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(4)
                widget.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
                widget.setMinimumHeight(32)
                row_layout.addWidget(widget)

                up_btn = QPushButton()
                up_btn.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_ArrowUp))
                up_btn.setFixedSize(22, 22)
                up_btn.setCursor(QtCore.Qt.PointingHandCursor)
                up_btn.setStyleSheet("""
                    QPushButton { border: 1px solid #ccc; border-radius:4px; background-color:#f4f6fb; }
                    QPushButton:hover { background-color:#eaf1ff; border-color:#0078d4; }
                """)
                up_btn.clicked.connect(lambda _, w=widget: w.setValue(min(w.maximum(), w.value() + w.singleStep())))

                down_btn = QPushButton()
                down_btn.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_ArrowDown))
                down_btn.setFixedSize(22, 22)
                down_btn.setCursor(QtCore.Qt.PointingHandCursor)
                down_btn.setStyleSheet("""
                    QPushButton { border: 1px solid #ccc; border-radius:4px; background-color:#f4f6fb; }
                    QPushButton:hover { background-color:#eaf1ff; border-color:#0078d4; }
                """)
                down_btn.clicked.connect(lambda _, w=widget: w.setValue(max(w.minimum(), w.value() - w.singleStep())))

                btn_layout = QVBoxLayout()
                btn_layout.setSpacing(2)
                btn_layout.setContentsMargins(0, 0, 0, 0)
                btn_layout.addWidget(up_btn)
                btn_layout.addWidget(down_btn)
                row_layout.addLayout(btn_layout)

                container.setStyleSheet("background-color: #fff; border: 1px solid #B0BEC5; border-radius:6px;")
                container.setMinimumHeight(32)
                form_layout.addRow(f"{key.replace('_', ' ').capitalize()}:", container)
            else:
                form_layout.addRow(f"{key.replace('_', ' ').capitalize()}:", widget)

        # Load previous data
        if load_data:
            for k, w in fields.items():
                try:
                    v = load_data.get(k, None)
                    if isinstance(w, QDoubleSpinBox):
                        w.setValue(float(v) if v not in (None, "") else w.value())
                    elif isinstance(w, QSpinBox):
                        w.setValue(int(float(v)) if v not in (None, "") else w.value())
                    elif isinstance(w, QLineEdit):
                        if v not in (None, ""):
                            w.setText(v)
                except Exception:
                    pass

        # Ensure relay_command always has default if not loaded
        fields['relay_command'].setText("R1#1#10#$#")

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        buttons = {
            "Save": ("icons/save_w.png", self.save_loader_section),
            "Reset": ("icons/reset_w.png", self.reset_loader_form),
            "Delete": ("icons/delete_w.png", self.remove_loader_form_by_box_safe),
            "Add More": ("icons/add_w.png", lambda: self.add_loader_form())
        }

        for name, (icon, func) in buttons.items():
            btn = QPushButton(name)
            btn.setIcon(self._safe_icon(icon))
            btn.setStyleSheet("""
                QPushButton { padding:6px 14px; font-weight:600; border-radius:6px; background-color:#0078d4; color:white; min-width:90px; }
                QPushButton:hover { background-color:#005a9e; }
            """)
            if name == "Save":
                btn.clicked.connect(lambda _, sec=section: self.save_loader_section(sec))
            elif name == "Reset":
                btn.clicked.connect(lambda _, f=fields, d=load_data: self.reset_loader_form(f, d))
            elif name == "Delete":
                btn.clicked.connect(lambda _, sec=section: self.remove_loader_form_by_box_safe(sec))

            else:
                btn.clicked.connect(func)
            btn_row.addWidget(btn)

        form_layout.addRow(btn_row)
        section.setContentLayout(form_layout)
        self.loaderFormLayout.addWidget(section)

        section.previewClicked.connect(lambda ln=loader_title: self.on_preview_clicked(ln))

        # --- REGISTER SECTION for preview clicks ---
        if not hasattr(self, "loader_sections"):
            self.loader_sections = []
        self.loader_sections.append(section)

        if not hasattr(self, "loaderForms") or self.loaderForms is None:
            self.loaderForms = []
        self.loaderForms.append((fields, section))

        try:
            self.update_loader_dropdown()
        except Exception:
            pass

    def _find_blank_loader_form(self):
        """
        Return (fields, section) for the first loader form where 'loader' is blank.
        If none exist, return None.
        """
        for fields, section in getattr(self, "loaderForms", []):
            name_widget = fields.get("loader")
            if name_widget and not name_widget.text().strip():
                return (fields, section)
        return None

    def get_connected_cameras(self):
        """
        Returns a list of connected cameras in a format suitable for Config page loader forms.
        Each dict contains keys: loader, rtsp_url, relay_ip
        """
        cameras = []
        for name, cfg in self.camera_configurations.items():
            ip = cfg.get("ip", "")
            username = cfg.get("username", "")
            password = cfg.get("password", "")
            rtsp_url = f"rtsp://{username}:{password}@{ip}:554/cam/realmonitor?channel=1&subtype=0"

            cameras.append({
                "loader": name,
                "rtsp_url": rtsp_url,
                "relay_ip": ip
            })
        return cameras

    def populate_loader_forms_from_dashboard(self, camera_list):
        """
        Create/fill loader forms from dashboard list.
        Reuse blank form first; avoid duplicates.
        """
        if not camera_list:
            return

        existing_loaders = [fields['loader'].text().strip()
                            for fields, _ in getattr(self, "loaderForms", [])]

        for cam in camera_list:
            loader_name = (cam.get("loader") or "").strip()
            if not loader_name:
                continue

            if loader_name in existing_loaders:
                # Already present → just ensure RTSP/relay_ip are set
                self.autofill_rtsp_field(loader_name)
                continue

            # Prefer reusing a blank form:
            blank = self._find_blank_loader_form()
            if blank:
                fields, section = blank
                if 'loader' in fields:
                    fields['loader'].setText(loader_name)
                if 'rtsp_url' in fields and cam.get('rtsp_url'):
                    fields['rtsp_url'].setText(cam['rtsp_url'])
                if 'relay_ip' in fields and cam.get('relay_ip'):
                    fields['relay_ip'].setText(cam['relay_ip'])
                # decorate briefly
                section.setStyleSheet("background-color:#e8f4ff; border:1px solid #cbe6ff;")
                QtCore.QTimer.singleShot(2000, lambda s=section: s.setStyleSheet(""))
            else:
                # No blank → add a new form
                self.add_loader_form(load_data=cam)

    def reset_loader_form(self, fields, data):
        if not data:
            QMessageBox.information(self, "Reset", "No saved data to restore.")
            return
        for key, widget in fields.items():
            val = data.get(key, "")
            try:
                if isinstance(widget, QDoubleSpinBox):
                    widget.setValue(float(val))
                elif isinstance(widget, QSpinBox):
                    widget.setValue(int(float(val)))
                elif isinstance(widget, QLineEdit):
                    widget.setText(val)
            except Exception as e:
                print(f"[Reset] Could not reset '{key}': {e}")

    def remove_loader_form_by_box_safe(self, section):
        """
        Remove a loader form section and keep UI/data in sync everywhere.
        - Finds the loader name from the section's fields.
        - Stops preview if the removed loader is currently previewing.
        - Removes from camera_configurations and the Camera Connection table.
        - Updates dropdowns and renumbers table rows.
        """
        if not hasattr(self, "loaderForms") or not self.loaderForms:
            QtWidgets.QMessageBox.warning(self, "Error", "No loader forms to remove.")
            return

        # If you want to always allow deletion (even last one), set this to False.
        enforce_at_least_one = True
        if enforce_at_least_one and len(self.loaderForms) <= 1:
            QtWidgets.QMessageBox.warning(self, "Error", "At least one loader configuration is required.")
            return

        # Find the fields for this section
        target = None
        for fields, sec in list(self.loaderForms):
            if sec == section:
                target = (fields, sec)
                break

        if not target:
            QtWidgets.QMessageBox.warning(self, "Error", "Could not find the loader form to remove.")
            return

        fields, sec = target
        loader_name = ""
        try:
            loader_widget = fields.get("loader")
            if loader_widget:
                loader_name = (loader_widget.text() or "").strip()
        except Exception:
            pass

        # If the currently previewed loader matches, stop preview
        try:
            current_rtsp = self.rtspDisplay.text().strip() if hasattr(self, "rtspDisplay") else ""
            # Heuristic: if preview label mentions the loader name, stop it
            if loader_name and hasattr(self, "configPreview"):
                if self.configPreview.text().find(loader_name) != -1:
                    if hasattr(self, "stop_mrp_preview_thread"):
                        self.stop_mrp_preview_thread()
                    elif hasattr(self, "stop_camera_preview"):
                        self.stop_camera_preview()
        except Exception as e:
            print(f"[remove_loader_form_by_box_safe] preview stop error: {e}")

        # Remove from everywhere (config dict, table, dataset dropdown, etc.)
        if loader_name:
            try:
                self.remove_camera_everywhere(loader_name)
            except Exception as e:
                print(f"[remove_loader_form_by_box_safe] remove_camera_everywhere error: {e}")

        # Remove the section widget from the layout and our list
        try:
            self.loaderFormLayout.removeWidget(sec)
            sec.deleteLater()
        except Exception:
            pass

        try:
            self.loaderForms = [(f, s) for (f, s) in self.loaderForms if s != sec]
        except Exception:
            pass

        # Refresh any dependent UI
        try:
            self.update_loader_dropdown()
        except Exception:
            pass

    def save_loader_section(self, section):
        """Save configuration for a specific loader form section with strong validation."""
        try:
            # --- Locate the form fields for the given section ---
            fields = None
            for f, s in self.loaderForms:
                if s == section:
                    fields = f
                    break

            if not fields:
                QMessageBox.warning(self, "Error", "No loader fields found for this section.")
                return

            # --- Extract key values ---
            loader_name = fields['loader'].text().strip()
            rtsp_url = fields['rtsp_url'].text().strip()
            relay_ip = fields['relay_ip'].text().strip()

            # --- Validation checks ---
            if not loader_name:
                QMessageBox.warning(self, "Missing Field", "Please enter a loader name.")
                return

            if not relay_ip:
                QMessageBox.warning(self, "Missing Field", "Please enter relay IP.")
                return

            # Critical: RTSP URL validation (Dashboard camera must be connected first)
            if not rtsp_url:
                QMessageBox.warning(
                    self,
                    "Missing Camera Connection",
                    (
                        "No RTSP URL found for this loader.\n\n"
                        "👉 Please connect or configure the camera from the Dashboard first "
                        "before saving the configuration."
                    )
                )
                return

            # --- Prepare data for saving ---
            cfg = configparser.ConfigParser()

            # Load existing file if available
            if os.path.exists("config.properties"):
                cfg.read("config.properties")

            # Build data dictionary from current form
            section_name = loader_name or f"Loader{self.loaderForms.index((fields, section)) + 1}"
            cfg[section_name] = {
                k: str(w.value() if hasattr(w, "value") else w.text().strip())
                for k, w in fields.items()
            }

            # --- Save all loader data ---
            with open("config.properties", "w") as f:
                cfg.write(f)

            # --- UI feedback ---
            QMessageBox.information(self, "Saved", f"Configuration for '{section_name}' saved successfully!")
            section.setStyleSheet("background-color: #e8f5e9; border: 1px solid #a5d6a7; border-radius:6px;")
            QtCore.QTimer.singleShot(2000, lambda: section.setStyleSheet(""))

        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to save configuration:\n{str(e)}")

    def load_all_loader_configs(self):
        """
        (Re)build the MRP loader forms from config.properties,
        then sync camera_configurations + camera table + any dropdowns.
        """
        import os, configparser

        cfg = configparser.ConfigParser()

        # 1) Clear existing forms
        for fields, sec in list(getattr(self, "loaderForms", [])):
            try:
                self.loaderFormLayout.removeWidget(sec)
                sec.deleteLater()
            except Exception:
                pass
        self.loaderForms = []

        # 2) Build forms from file, or ensure one blank form
        if os.path.exists("config.properties"):
            try:
                cfg.read("config.properties")
            except Exception as e:
                print("[load_all_loader_configs] read failed:", e)
                self.add_loader_form()  # fall back to a single blank form
            else:
                if cfg.sections():
                    for section_name in cfg.sections():
                        self.add_loader_form(load_data=dict(cfg[section_name]))
                else:
                    self.add_loader_form()
        else:
            self.add_loader_form()

        # 3) ⬇️ Two-way sync: config -> camera_configurations -> camera setup table
        try:
            # make sure the dict exists
            if not hasattr(self, "camera_configurations") or self.camera_configurations is None:
                self.camera_configurations = {}

            self.load_cameras_from_config()  # fills self.camera_configurations from config.properties
            self.verify_all_loaded_rows()
            self.rebuild_camera_table_from_config()  # rebuilds the Camera Setup table from self.camera_configurations
            self.refresh_loader_selector()  # refresh any dropdowns fed by camera_configurations
        except Exception as e:
            print("[load_all_loader_configs] sync error:", e)

    def closeEvent(self, event):
        # --- Ask for confirmation first ---
        reply = QtWidgets.QMessageBox.question(
            self,
            "Exit Application",
            "Are you sure you want to quit?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No
        )
        if reply == QtWidgets.QMessageBox.No:
            event.ignore()
            return

        # --- Stop the single MRP preview thread (right-side preview) ---
        try:
            self.stop_mrp_preview_thread()  # safe even if not running
        except Exception as e:
            print(f"Error stopping MRP preview thread: {e}")

        # --- Stop test camera thread (dashboard test preview) ---
        try:
            if hasattr(self, "test_camera_thread") and self.test_camera_thread:
                if self.test_camera_thread.isRunning():
                    self.test_camera_thread.stop()
                    self.test_camera_thread.wait()
                self.test_camera_thread = None
        except Exception as e:
            print(f"Error stopping test_camera_thread: {e}")

        # --- Stop grid view threads (view_all_cameras) ---
        try:
            for thread in getattr(self, "grid_camera_threads", {}).values():
                try:
                    if thread.isRunning():
                        thread.stop()
                        thread.wait()
                except Exception as e:
                    print(f"Error stopping grid camera thread: {e}")
            self.grid_camera_threads = {}
        except Exception as e:
            print(f"Error clearing grid threads: {e}")

        # --- Stop any MRP detection threads/processes you run separately ---
        try:
            for thread in getattr(self, "mrp_threads", []):
                try:
                    if thread.isRunning():
                        thread.stop()
                        thread.wait()
                except Exception as e:
                    print(f"Error stopping MRP detection thread: {e}")
            self.mrp_threads = []
        except Exception as e:
            print(f"Error clearing mrp_threads: {e}")

        try:
            # if you spawn a process for detection, terminate it here
            if getattr(self, "mrp_detection_process", None):
                proc = self.mrp_detection_process
                try:
                    proc.terminate()
                except Exception:
                    pass
                self.mrp_detection_process = None
        except Exception as e:
            print(f"Error terminating mrp_detection_process: {e}")

        event.accept()

    # def show_cleanup_dialog(self):
    #     reply = QtWidgets.QMessageBox.question(
    #         self,
    #         "Confirm Cleanup",
    #         "This will remove the application executable (.exe) ONLY.\n"
    #         "Models, datasets, and configs are left untouched.\n\n"
    #         "Do you want to proceed?",
    #         QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
    #     )
    #     if reply == QtWidgets.QMessageBox.Yes:
    #         self.perform_cleanup()
    #
    # def perform_cleanup(self):
    #     # Detect packaged executable safely
    #     is_frozen = getattr(sys, "frozen", False)
    #     exe_path = sys.executable if is_frozen else ""
    #
    #     if not (is_frozen and exe_path.lower().endswith(".exe")):
    #         QtWidgets.QMessageBox.warning(
    #             self,
    #             "Not Packaged",
    #             "Cleanup only applies when running the packaged EXE version."
    #         )
    #         return
    #
    #     if not os.path.isfile(exe_path):
    #         QtWidgets.QMessageBox.critical(self, "Cleanup error", f"Executable not found:\n{exe_path}")
    #         return
    #
    #     # Write a robust, self-deleting batch that keeps retrying until the file is gone.
    #     bat_path = os.path.join(tempfile.gettempdir(), f"cleanup_{os.getpid()}.bat")
    #     bat_contents = textwrap.dedent(f"""\
    #         @echo off
    #         setlocal ENABLEDELAYEDEXPANSION
    #         set TARGET={exe_path}
    #
    #         REM Give the app a moment to fully exit; then loop-delete until success.
    #         REM Clear read-only just in case.
    #         :waitloop
    #         ping 127.0.0.1 -n 2 >NUL
    #
    #         attrib -R "%TARGET%" >NUL 2>&1
    #         del /f /q "%TARGET%" >NUL 2>&1
    #
    #         if exist "%TARGET%" (
    #             REM Still locked — try again.
    #             goto waitloop
    #         )
    #
    #         REM Finally, delete this script.
    #         del /f /q "%~f0" >NUL 2>&1
    #     """)
    #
    #     try:
    #         with open(bat_path, "w", encoding="utf-8") as f:
    #             f.write(bat_contents)
    #     except Exception as e:
    #         QtWidgets.QMessageBox.critical(self, "Cleanup error", f"Could not create cleanup script:\n{e}")
    #         return
    #
    #     # Launch detached, no window
    #     creationflags = 0
    #     try:
    #         creationflags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
    #     except AttributeError:
    #         # Some Python builds may not expose these; it's okay to proceed without.
    #         pass
    #
    #     try:
    #         subprocess.Popen(
    #             ["cmd", "/c", bat_path],
    #             close_fds=True,
    #             creationflags=creationflags
    #         )
    #     except Exception as e:
    #         QtWidgets.QMessageBox.critical(self, "Cleanup error", f"Could not start cleanup:\n{e}")
    #         return
    #
    #     QtWidgets.QMessageBox.information(
    #         self,
    #         "Cleanup scheduled",
    #         "The app will close now. The .exe will be deleted automatically.\n"
    #         "Your models and data remain untouched."
    #     )
    #     QtCore.QTimer.singleShot(150, QtWidgets.QApplication.instance().quit)

if __name__ == "__main__":
    import multiprocessing
    import sys
    from PyQt5 import QtWidgets
    from login import LoginDialog  # import the login dialog

    multiprocessing.freeze_support()

    app = QtWidgets.QApplication(sys.argv)

    # === Show Login Dialog First ===
    login = LoginDialog()
    if login.exec_() == QtWidgets.QDialog.Accepted and login.authenticated:
        # Login successful → launch main dashboard
        window = CameraManager()
        window.showMaximized()
        sys.exit(app.exec_())
    else:
        # Login failed or canceled → exit application
        sys.exit(0)


