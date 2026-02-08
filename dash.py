import os
from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import QSizePolicy, QListWidget, QPushButton
import warnings
from annotate_label import AnnotateLabel
from PyQt5.QtCore import Qt

warnings.filterwarnings("ignore", category=DeprecationWarning)

class FrameListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(self.ExtendedSelection)
        self.setFocusPolicy(Qt.StrongFocus)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Delete:
            for item in self.selectedItems():
                path = item.data(Qt.UserRole)
                if path and os.path.exists(path):
                    try:
                        os.remove(path)
                    except Exception as e:
                        print("Deletion error:", e)
                self.takeItem(self.row(item))
        else:
            super().keyPressEvent(event)

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):

        self._main = MainWindow

        # === init part ===
        MainWindow.setObjectName("MainWindow")
        MainWindow.resize(1400, 800)
        MainWindow.setStyleSheet("background-color: #f7f9fc;")

        self.centralwidget = QtWidgets.QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")

        # === Main Horizontal Layout ===
        self.mainLayout = QtWidgets.QHBoxLayout(self.centralwidget)
        self.mainLayout.setContentsMargins(0, 0, 0, 0)
        self.mainLayout.setSpacing(0)

        # === Side Panel ===
        self.frame = QtWidgets.QFrame()
        self.frame.setFixedWidth(260)
        self.frame.setStyleSheet("""
            QFrame {
                background-color: #2e3b4e;
            }
        """)

        self.sidePanelLayout = QtWidgets.QVBoxLayout(self.frame)
        self.sidePanelLayout.setContentsMargins(10, 20, 10, 10)
        self.sidePanelLayout.setSpacing(15)

        # === Firlo Logo ===
        self.logoLabel = QtWidgets.QLabel()
        self.logoPixmap = QtGui.QPixmap("icons/firlo_logo.png")
        self.logoPixmap = self.logoPixmap.scaled(180, 80, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
        self.logoLabel.setPixmap(self.logoPixmap)
        self.logoLabel.setAlignment(QtCore.Qt.AlignCenter)

        # Add logo and title to sidebar first
        self.sidePanelLayout.addWidget(self.logoLabel)
        self.sidePanelLayout.addSpacing(20)  # spacing before buttons

        # === Function to Make Sidebar Buttons ===
        def make_sidebar_button(text, icon_path):
            btn = QtWidgets.QPushButton(text)
            btn.setIcon(QtGui.QIcon(icon_path))
            btn.setIconSize(QtCore.QSize(24, 24))
            btn.setCheckable(True)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: white;
                    padding: 10px 18px;
                    font-size: 15px;
                    font-weight: bold;
                    text-align: left;
                    border: none;
                }
                QPushButton:hover {
                    background-color: #3c4d66;
                }
                QPushButton:checked {
                    background-color: #1565c0;
                    border-left: 4px solid #E4E3E9;
                }
            """)
            return btn

        # === Buttons ===
        self.dashboardButton = make_sidebar_button("Camera Setup", "icons/home.png")
        self.mrpConfigButton = make_sidebar_button("Add Configuration", "icons/settings.png")
        self.dataPrepButton = make_sidebar_button("Dataset Preparation", "icons/ai-model.png")
        self.allCamsButton = make_sidebar_button("View All Cameras", "icons/cameras.png")
        # self.installationButton = make_sidebar_button("Installation", "icons/installer.png")

        # === Button Group (only one active at a time)
        self.mainNavButtons = [
            self.dashboardButton,
            self.mrpConfigButton,
            self.dataPrepButton,
            self.allCamsButton
            # self.installationButton
        ]

        self.navButtonGroup = QtWidgets.QButtonGroup()
        self.navButtonGroup.setExclusive(True)

        for btn in self.mainNavButtons:
            self.navButtonGroup.addButton(btn)
            self.sidePanelLayout.addWidget(btn)

        self.sidePanelLayout.addStretch()
        self.mainLayout.addWidget(self.frame)

        # === Right Content Area using QStackedLayout ===
        self.stackedLayout = QtWidgets.QStackedLayout()

        # ===== Page 0: Main Dashboard Page =====
        self.cameraDashboardPage = QtWidgets.QWidget()

        dashboardLayout = QtWidgets.QVBoxLayout(self.cameraDashboardPage)
        dashboardLayout.setContentsMargins(30, 25, 30, 25)
        dashboardLayout.setSpacing(20)

        # === Dashboard Title ===
        pageTitle = QtWidgets.QLabel("Camera Connection Dashboard")
        pageTitle.setStyleSheet("""
            font-family: 'Segoe UI';
            font-size: 22px;
            font-weight: 600;
            color: #2C3E50;
            letter-spacing: 0.3px;
            margin-bottom: 10px;
        """)
        dashboardLayout.addWidget(pageTitle)

        # === Card Style CSS ===
        card_style = """
            QFrame {
                background-color: #ffffff;
                border-radius: 10px;
                border: 1px solid #e0e0e0;
                padding: 15px;
            }
        """

        # === Shadow Effect Helper ===
        def apply_shadow(widget):
            shadow = QtWidgets.QGraphicsDropShadowEffect()
            shadow.setBlurRadius(18)
            shadow.setXOffset(0)
            shadow.setYOffset(2)
            shadow.setColor(QtGui.QColor(0, 0, 0, 50))
            widget.setGraphicsEffect(shadow)

        # === Form Card ===
        formCard = QtWidgets.QFrame()
        formCard.setStyleSheet(card_style)
        apply_shadow(formCard)

        formLayout = QtWidgets.QGridLayout()
        formLayout.setVerticalSpacing(12)
        formLayout.setHorizontalSpacing(10)

        label_style = "font-weight: 500; color: #34495E; font-size: 13px;"

        line_edit_style = """
            QLineEdit {
                padding: 6px 8px;
                font-size: 13px;
                border: 1px solid #cfd8dc;
                border-radius: 5px;
                background-color: #fafafa;
            }
            QLineEdit:focus {
                border: 1px solid #5c6bc0;
                background-color: #ffffff;
            }
        """

        self.camNameLineEdit = QtWidgets.QLineEdit()
        self.camNameLineEdit.setPlaceholderText("Camera Name")
        self.camNameLineEdit.setStyleSheet(line_edit_style)

        self.ipLineEdit = QtWidgets.QLineEdit()
        self.ipLineEdit.setPlaceholderText("Camera IP")
        self.ipLineEdit.setStyleSheet(line_edit_style)

        self.userLineEdit = QtWidgets.QLineEdit()
        self.userLineEdit.setPlaceholderText("Username")
        self.userLineEdit.setStyleSheet(line_edit_style)

        self.passwordLineEdit = QtWidgets.QLineEdit()
        self.passwordLineEdit.setPlaceholderText("Password")
        self.passwordLineEdit.setEchoMode(QtWidgets.QLineEdit.Password)
        self.passwordLineEdit.setStyleSheet(line_edit_style)

        formLayout.addWidget(QtWidgets.QLabel("Camera Name"), 0, 0)
        formLayout.addWidget(self.camNameLineEdit, 0, 1)
        formLayout.addWidget(QtWidgets.QLabel("Camera IP"), 1, 0)
        formLayout.addWidget(self.ipLineEdit, 1, 1)
        formLayout.addWidget(QtWidgets.QLabel("Username"), 2, 0)
        formLayout.addWidget(self.userLineEdit, 2, 1)
        formLayout.addWidget(QtWidgets.QLabel("Password"), 3, 0)
        formLayout.addWidget(self.passwordLineEdit, 3, 1)

        # === Buttons ===
        buttonsRow = QtWidgets.QHBoxLayout()
        self.testConnectionButton = QtWidgets.QPushButton("Test Connection")
        self.addUpdateButton = QtWidgets.QPushButton("Add camera")


        button_style = """
            QPushButton {
                background-color: #5c6bc0;
                color: white;
                padding: 8px 16px;
                font-weight: 600;
                border-radius: 5px;
                border: none;
            }
            QPushButton:hover {
                background-color: #3f51b5;
            }
        """
        for btn in [ self.testConnectionButton, self.addUpdateButton]:
            btn.setStyleSheet(button_style)

        buttonsRow.addWidget(self.testConnectionButton)
        buttonsRow.addStretch()
        buttonsRow.addWidget(self.addUpdateButton)

        formGroupLayout = QtWidgets.QVBoxLayout(formCard)
        formGroupLayout.addLayout(formLayout)
        formGroupLayout.addLayout(buttonsRow)

        # === Camera Preview Card ===
        previewCard = QtWidgets.QFrame()
        previewCard.setStyleSheet(card_style)
        apply_shadow(previewCard)

        previewLayout = QtWidgets.QVBoxLayout(previewCard)
        previewLayout.setSpacing(10)

        self.testPreviewIPLabel = QtWidgets.QLabel("Camera IP: N/A")
        self.testPreviewIPLabel.setAlignment(
            Qt.AlignCenter)
        self.testPreviewIPLabel.setStyleSheet("font-weight: bold; font-size: 12px; color: #616161; margin-bottom: 4px;")
        previewLayout.addWidget(self.testPreviewIPLabel)

        self.cameraPreview = QtWidgets.QLabel("Camera Preview Frame")
        self.cameraPreview.setMinimumSize(340, 250)
        self.cameraPreview.setAlignment(QtCore.Qt.AlignCenter)
        self.cameraPreview.setStyleSheet("""
            QLabel {
                background-color: #f8f9f9;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 10px;
                font: italic 11pt 'Segoe UI';
                color: #7f8c8d;
            }
        """)
        previewLayout.addWidget(self.cameraPreview)

        # === Top Section Layout ===
        topSection = QtWidgets.QHBoxLayout()
        topSection.addWidget(formCard, stretch=2)
        topSection.addSpacing(25)
        topSection.addWidget(previewCard, stretch=1)
        dashboardLayout.addLayout(topSection)

        # === Camera Table (Card) ===
        tableCard = QtWidgets.QFrame()
        tableCard.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border-radius: 12px;
                border: 1px solid #e1e4e8;
            }
        """)
        apply_shadow(tableCard)

        tableLayout = QtWidgets.QVBoxLayout(tableCard)
        tableLayout.setContentsMargins(12, 12, 12, 12)
        tableLayout.setSpacing(8)

        # --- Title ---
        tableTitle = QtWidgets.QLabel("Connected Camera Feeds")
        tableTitle.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: 600;
                color: #2C3E50;
                padding-bottom: 4px;
            }
        """)
        tableLayout.addWidget(tableTitle)

        # --- Table ---
        self.cameraTable = QtWidgets.QTableWidget()
        self.cameraTable.setColumnCount(6)
        self.cameraTable.setHorizontalHeaderLabels(
            ["S.No.", "Camera Name", "Username", "Status", "Preview", "Action"]
        )
        self.cameraTable.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.cameraTable.verticalHeader().setVisible(False)  # hides side row numbers
        self.cameraTable.horizontalHeader().setVisible(True)  # ensures header shows up
        self.cameraTable.setAlternatingRowColors(True)
        self.cameraTable.setShowGrid(False)
        self.cameraTable.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.cameraTable.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                alternate-background-color: #f9fbfd;
                border: none;--                font-size: 13px;
                color: #2C3E50;
                gridline-color: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #e0e0e0, stop:1 #d0d0d0
                ); /* subtle gradient line */
            }
            QHeaderView::section {
                background-color: #f3f6fa;
                color: #2C3E50;
                font-weight: 600;
                border: none;
                border-bottom: 2px solid #d0d7de;
                padding: 8px;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 6px;
                border-bottom: 1px solid qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #e6e9ed, stop:1 #dde1e6
                );
            }
            QTableWidget::item:selected {
                background-color: #dce8ff;
                color: #000;
            }
        """)

        tableLayout.addWidget(self.cameraTable)
        dashboardLayout.addWidget(tableCard)
        self.stackedLayout.addWidget(self.cameraDashboardPage)

        # ===== Page 2: MRP Config Form Page =====
        self.mrpConfigPage = QtWidgets.QWidget()
        mrpLayout = QtWidgets.QVBoxLayout(self.mrpConfigPage)
        mrpLayout.setContentsMargins(30, 20, 30, 20)
        mrpLayout.setSpacing(20)

        # --- Header ---
        headerLayout = QtWidgets.QHBoxLayout()
        headerLayout.setAlignment(QtCore.Qt.AlignLeft)
        gifLabel = QtWidgets.QLabel()
        gifLabel.setFixedSize(32, 32)
        movie = QtGui.QMovie("icons/settings.gif")
        movie.setScaledSize(QtCore.QSize(32, 32))
        gifLabel.setMovie(movie)
        movie.start()

        titleLabel = QtWidgets.QLabel("MRP Detection Configuration")
        titleLabel.setStyleSheet("""
            font-size: 24px; 
            font-weight: bold; 
            color: #222; 
            margin-left: 10px;
        """)

        headerLayout.addWidget(gifLabel)
        headerLayout.addWidget(titleLabel)
        mrpLayout.addLayout(headerLayout)

        # --- Split Layout: Loader Forms (Left) + Preview (Right) ---
        splitLayout = QtWidgets.QHBoxLayout()

        # === LEFT: Loader Forms Scroll Area ===
        self.loaderFormScrollArea = QtWidgets.QScrollArea()
        self.loaderFormScrollArea.setWidgetResizable(True)
        self.loaderFormContainer = QtWidgets.QWidget()
        self.loaderFormLayout = QtWidgets.QVBoxLayout(self.loaderFormContainer)
        self.loaderFormLayout.setSpacing(12)
        self.loaderFormLayout.setAlignment(QtCore.Qt.AlignTop)
        self.loaderFormScrollArea.setWidget(self.loaderFormContainer)
        splitLayout.addWidget(self.loaderFormScrollArea, stretch=2)

        # === RIGHT: Preview Panel ===
        previewLayout = QtWidgets.QVBoxLayout()
        previewLayout.setSpacing(12)

        # --- Section Header ---
        previewHeader = QtWidgets.QLabel("📷 Live Preview & Configuration")
        previewHeader.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #222;
        """)
        previewLayout.addWidget(previewHeader)

        # --- Loader Selection Dropdown ---
        loaderSelectLayout = QtWidgets.QHBoxLayout()
        loaderLabel = QtWidgets.QLabel("Select Loader:")
        loaderLabel.setStyleSheet("font-weight: bold;")
        self.loaderDropdown = QtWidgets.QComboBox()
        self.loaderDropdown.setStyleSheet("""
            QComboBox {
                padding: 6px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #fafafa;
            }
            QComboBox:hover {
                border-color: #0078d7;
            }
        """)
        self.loaderDropdown.addItem("Select Loader")
        loaderSelectLayout.addWidget(loaderLabel)
        loaderSelectLayout.addWidget(self.loaderDropdown)
        previewLayout.addLayout(loaderSelectLayout)

        # --- Live Preview Frame ---
        self.configPreview = QtWidgets.QLabel("No Camera Selected")
        self.configPreview.setMinimumSize(380, 280)
        self.configPreview.setAlignment(QtCore.Qt.AlignCenter)
        self.configPreview.setStyleSheet("""
            background-color: #f9f9f9;
            border: 2px dashed #bbb;
            border-radius: 10px;
            font-style: italic;
            color: #777;
        """)
        previewLayout.addWidget(self.configPreview)

        # --- RTSP URL Display ---
        rtspLayout = QtWidgets.QHBoxLayout()
        self.rtspDisplay = QtWidgets.QLineEdit()
        self.rtspDisplay.setReadOnly(True)
        self.rtspDisplay.setPlaceholderText("RTSP URL will appear here")
        self.rtspDisplay.setStyleSheet("""
            background-color: #f0f0f0;
            border: 1px solid #ccc;
            padding: 6px;
            border-radius: 4px;
        """)
        copyBtn = QtWidgets.QPushButton()
        copyBtn.setIcon(QtGui.QIcon("icons/copy.png"))
        copyBtn.setToolTip("Copy RTSP URL")
        copyBtn.setFixedSize(28, 28)
        copyBtn.setStyleSheet("border:none;")
        copyBtn.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(self.rtspDisplay.text()))
        rtspLayout.addWidget(self.rtspDisplay)
        rtspLayout.addWidget(copyBtn)
        previewLayout.addLayout(rtspLayout)

        # --- Action Buttons: Refresh + Apply ---
        btnLayout = QtWidgets.QHBoxLayout()
        self.refreshBtn = QtWidgets.QPushButton("🔄 Refresh Preview")
        self.applyBtn = QtWidgets.QPushButton("💾 Apply Changes")
        for btn in [self.refreshBtn, self.applyBtn]:
            btn.setStyleSheet("""
                QPushButton {
                    padding: 8px 16px;
                    border-radius: 6px;
                    background-color: #0078d4;
                    color: white;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #005a9e;
                }
            """)
        btnLayout.addStretch()
        btnLayout.addWidget(self.refreshBtn)
        btnLayout.addWidget(self.applyBtn)
        previewLayout.addLayout(btnLayout)
        previewLayout.addStretch()

        splitLayout.addLayout(previewLayout, stretch=1)
        mrpLayout.addLayout(splitLayout)

        # --- Bottom Buttons ---
        bottomBtnLayout = QtWidgets.QHBoxLayout()
        self.addBtn = QtWidgets.QPushButton("Add Loader")
        self.saveAllBtn = QtWidgets.QPushButton("Save All")
        for b in [self.addBtn, self.saveAllBtn]:
            b.setStyleSheet("""
                padding:8px; 
                font-weight:bold; 
                border-radius:4px;
                background-color:#0078d7;
                color:white;
            """)
        bottomBtnLayout.addStretch()
        bottomBtnLayout.addWidget(self.addBtn)
        bottomBtnLayout.addWidget(self.saveAllBtn)
        mrpLayout.addLayout(bottomBtnLayout)

        # --- Add to stacked layout ---
        self.stackedLayout.addWidget(self.mrpConfigPage)

        # ----------------------------
        # LOGIC CONNECTIONS
        # ----------------------------
        self.loaderDropdown.currentIndexChanged.connect(self.update_camera_preview_panel)
        self.applyBtn.clicked.connect(self.apply_loader_config)
        self.refreshBtn.clicked.connect(self.refresh_camera_preview)

        # # === Page: Installation Page ===
        # self.installationPage = QtWidgets.QWidget()
        # installLayout = QtWidgets.QVBoxLayout(self.installationPage)
        # installLayout.setContentsMargins(40, 40, 40, 40)
        # installLayout.setSpacing(25)
        #
        # # === Page Title ===
        # title = QtWidgets.QLabel("System Installation & Setup")
        # title.setStyleSheet("font-size: 22px; font-weight: bold; color: #2e3b4e; margin-bottom: 20px;")
        # title.setAlignment(Qt.AlignCenter)
        # installLayout.addWidget(title)
        #
        # # === Step Container Function ===
        # def create_install_step(title_text):
        #     container = QtWidgets.QWidget()
        #     vbox = QtWidgets.QVBoxLayout(container)
        #     vbox.setSpacing(5)
        #     label = QtWidgets.QLabel(title_text)
        #     label.setStyleSheet("font-size: 16px; font-weight: bold; color: #333;")
        #     progress = QtWidgets.QProgressBar()
        #     progress.setValue(0)
        #     progress.setTextVisible(True)
        #     progress.setStyleSheet("""
        #         QProgressBar {
        #             border: 1px solid #aaa;
        #             border-radius: 5px;
        #             background: #eee;
        #             height: 22px;
        #         }
        #         QProgressBar::chunk {
        #             background-color: #4caf50;
        #             border-radius: 5px;
        #         }
        #     """)
        #     status = QtWidgets.QLabel("Pending")
        #     status.setStyleSheet("color: #777; font-size: 13px; font-style: italic;")
        #     vbox.addWidget(label)
        #     vbox.addWidget(progress)
        #     vbox.addWidget(status)
        #     return container, progress, status
        #
        # # === Create Steps ===
        # self.step1_widget, self.step1_bar, self.step1_status = create_install_step(
        #     "Step 1: Verify or Install MySQL Server")
        # self.step2_widget, self.step2_bar, self.step2_status = create_install_step("Step 2: Setup Database Schema")
        # self.step3_widget, self.step3_bar, self.step3_status = create_install_step(
        #     "Step 3: Install MRP Detection Application")
        #
        # installLayout.addWidget(self.step1_widget)
        # installLayout.addWidget(self.step2_widget)
        # installLayout.addWidget(self.step3_widget)
        #
        # # === Start Installation Button ===
        # self.startInstallBtn = QtWidgets.QPushButton("Start Installation")
        # self.startInstallBtn.setStyleSheet("""
        #     QPushButton {
        #         background-color: #1565c0;
        #         color: white;
        #         font-size: 15px;
        #         font-weight: bold;
        #         padding: 10px 25px;
        #         border-radius: 6px;
        #     }
        #     QPushButton:hover {
        #         background-color: #0d47a1;
        #     }
        # """)
        # self.startInstallBtn.setCursor(Qt.PointingHandCursor)
        # self.startInstallBtn.clicked.connect(self.start_installation)
        #
        # btnContainer = QtWidgets.QHBoxLayout()
        # btnContainer.addStretch()
        # btnContainer.addWidget(self.startInstallBtn)
        # btnContainer.addStretch()
        # installLayout.addLayout(btnContainer)
        #
        # installLayout.addStretch()
        # self.stackedLayout.addWidget(self.installationPage)

        # Inside setupUi or equivalent function where pages are defined
        # === Page 3: Dataset Preparation Master Page ===
        self.dataPrepPage = QtWidgets.QWidget()
        dataPrepLayout = QtWidgets.QHBoxLayout(self.dataPrepPage)
        dataPrepLayout.setContentsMargins(0, 0, 0, 0)
        dataPrepLayout.setSpacing(0)

        # === Sub-Sidebar for Subpage Navigation ===
        self.datasetSidebar = QtWidgets.QFrame()
        self.datasetSidebar.setFixedWidth(230)
        self.datasetSidebar.setStyleSheet("""
            QFrame {
                background-color: #3a4a5c;
                border-right: 1px solid #1f2a38;
            }
            QPushButton {
                background-color: transparent;
                color: white;
                padding: 12px 15px;
                text-align: left;
                font-weight: bold;
                font-size: 15px;
                border: none;
            }
            QPushButton:hover {
                background-color: #4b5d73;
            }
            QPushButton:checked {
                background-color: #1565c0;
            }
        """)

        datasetSidebarLayout = QtWidgets.QVBoxLayout(self.datasetSidebar)
        datasetSidebarLayout.setContentsMargins(10, 30, 10, 10)
        datasetSidebarLayout.setSpacing(10)

        self.videoRecordingTabBtn = QtWidgets.QPushButton("Video Recording")
        self.frameExtractionTabBtn = QtWidgets.QPushButton("Frame Extraction")
        self.annotationTabBtn = QtWidgets.QPushButton("Data Annotation")
        self.modelTrainingTabBtn = QtWidgets.QPushButton("Model Training")

        for btn in [self.videoRecordingTabBtn, self.frameExtractionTabBtn, self.annotationTabBtn, self.modelTrainingTabBtn]:
            btn.setCheckable(True)
            datasetSidebarLayout.addWidget(btn)

        datasetSidebarLayout.addStretch()
        dataPrepLayout.addWidget(self.datasetSidebar)

        # === Right Content Area ===
        self.datasetStack = QtWidgets.QStackedWidget()
        dataPrepLayout.addWidget(self.datasetStack)

        # === Sub-Page 1: Video Recording ===
        self.videoRecordingPage = QtWidgets.QWidget()
        videoLayout = QtWidgets.QVBoxLayout(self.videoRecordingPage)
        videoLayout.setContentsMargins(30, 30, 30, 30)
        videoLayout.setSpacing(20)

        titleLabel = QtWidgets.QLabel("Video Recording")
        titleLabel.setStyleSheet("font-size: 22px; font-weight: bold; color: #2c3e50;")
        videoLayout.addWidget(titleLabel)

        # === Camera Selection Row ===
        cameraRow = QtWidgets.QHBoxLayout()
        cameraLabel = QtWidgets.QLabel("Select Camera:")
        cameraLabel.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.datasetCameraDropdown = QtWidgets.QComboBox()
        self.datasetCameraDropdown.setMinimumWidth(300)
        self.datasetCameraDropdown.setStyleSheet("padding: 6px; font-size: 14px;")
        cameraRow.addWidget(cameraLabel)
        cameraRow.addWidget(self.datasetCameraDropdown)
        cameraRow.addStretch()
        videoLayout.addLayout(cameraRow)

        # === Live Camera Preview Frame ===
        previewFrame = QtWidgets.QFrame()
        previewFrame.setStyleSheet("""
            QFrame {
                background-color: #f0f0f0;
                border: 2px dashed #999;
                border-radius: 6px;
            }
        """)
        previewFrameLayout = QtWidgets.QVBoxLayout(previewFrame)
        previewFrameLayout.setContentsMargins(10, 10, 10, 10)

        self.recordPreview = QtWidgets.QLabel("Live Preview")
        self.recordPreview.setFixedSize(1200, 600)
        self.recordPreview.setAlignment(QtCore.Qt.AlignCenter)
        self.recordPreview.setStyleSheet("""
            QLabel {
                font: italic 14px 'Segoe UI';
                color: #777;
            }
        """)
        previewFrameLayout.addWidget(self.recordPreview)
        videoLayout.addWidget(previewFrame, alignment=QtCore.Qt.AlignCenter)

        # --- Small vertical spacer ---
        videoLayout.addSpacing(10)  # 10px space between frame and status label

        # --- Recording Status Label BELOW the preview frame ---
        self.recordingStatusLabel = QtWidgets.QLabel("● Not Recording")
        self.recordingStatusLabel.setAlignment(QtCore.Qt.AlignCenter)
        self.recordingStatusLabel.setStyleSheet("color: gray; font-weight: bold; font-size: 14px;")
        videoLayout.addWidget(self.recordingStatusLabel, alignment=QtCore.Qt.AlignCenter)

        # === Button Controls ===
        recordBtnLayout = QtWidgets.QHBoxLayout()
        recordBtnLayout.setSpacing(20)

        self.startRecordingBtn = QtWidgets.QPushButton("Start")
        self.startRecordingBtn.setIcon(QtGui.QIcon("icons/play.png"))

        self.stopRecordingBtn = QtWidgets.QPushButton("Stop")
        self.stopRecordingBtn.setIcon(QtGui.QIcon("icons/stop.png"))

        for btn in [self.startRecordingBtn, self.stopRecordingBtn]:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #1565c0;
                    color: white;
                    padding: 10px 20px;
                    border-radius: 4px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #0d47a1;
                }
            """)
            btn.setMinimumWidth(120)

        recordBtnLayout.addWidget(self.startRecordingBtn)
        recordBtnLayout.addWidget(self.stopRecordingBtn)
        videoLayout.addLayout(recordBtnLayout)

        # === Save Button ===
        self.saveVideoBtn = QtWidgets.QPushButton("Save Video")
        self.saveVideoBtn.setEnabled(False)
        self.saveVideoBtn.setStyleSheet("""
            QPushButton {
                background-color: #4caf50;
                color: white;
                padding: 10px 20px;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #388e3c;
            }
        """)
        videoLayout.addWidget(self.saveVideoBtn, alignment=QtCore.Qt.AlignRight)

        self.datasetStack.addWidget(self.videoRecordingPage)

        # === Sub-Page 2: Frame Extraction ===
        self.frameExtractionPage = QtWidgets.QWidget()
        self.frameLayout = QtWidgets.QVBoxLayout(self.frameExtractionPage)
        self.frameLayout.setContentsMargins(30, 30, 30, 30)
        self.frameLayout.setSpacing(20)

        # --- Title ---
        frameTitle = QtWidgets.QLabel("Frame Extraction")
        frameTitle.setStyleSheet("font-size: 22px; font-weight: bold; color: #2c3e50;")
        self.frameLayout.addWidget(frameTitle)

        # === Parameter Settings ===
        paramBox = QtWidgets.QGroupBox("Detection Filters")
        paramLayout = QtWidgets.QHBoxLayout(paramBox)

        instructionLabel = QtWidgets.QLabel(
            "*Note - Only adjust the min area ratio and centering threshold if detection misses valid bags. "
            "Changing these unnecessarily may reduce accuracy.*"
        )
        instructionLabel.setStyleSheet("color: #a00; font-style: italic; font-size: 13px;")
        instructionLabel.setWordWrap(True)

        self.frameLayout.addWidget(paramBox)
        self.frameLayout.addWidget(instructionLabel)

        self.confidenceSpin = QtWidgets.QSpinBox()
        self.confidenceSpin.setRange(1, 100)
        self.confidenceSpin.setValue(90)
        self.confidenceSpin.setSuffix(" %")

        self.centerSpin = QtWidgets.QSpinBox()
        self.centerSpin.setRange(1, 100)
        self.centerSpin.setValue(20)
        self.centerSpin.setSuffix(" %")

        self.areaSpin = QtWidgets.QSpinBox()
        self.areaSpin.setRange(1, 100)
        self.areaSpin.setValue(10)
        self.areaSpin.setSuffix(" %")

        paramLayout.addWidget(QtWidgets.QLabel("Min Confidence:"))
        paramLayout.addWidget(self.confidenceSpin)
        paramLayout.addWidget(QtWidgets.QLabel("Centering Threshold:"))
        paramLayout.addWidget(self.centerSpin)
        paramLayout.addWidget(QtWidgets.QLabel("Min Area Ratio:"))
        paramLayout.addWidget(self.areaSpin)

        self.frameLayout.addWidget(paramBox)

        # === Upload Custom Video ===
        uploadBox = QtWidgets.QGroupBox("Custom Video Input (Optional)")
        uploadLayout = QtWidgets.QHBoxLayout(uploadBox)

        self.customVideoBtn = QtWidgets.QPushButton("Upload Video")
        self.customVideoBtn.setMinimumWidth(160)
        self.customVideoBtn.setStyleSheet("""
            QPushButton {
                background-color: #2e7d32;
                color: white;
                font-weight: bold;
                padding: 6px 14px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #1b5e20;
            }
        """)

        self.customVideoBtn.clicked.connect(self.browse_custom_video)

        self.customVideoLabel = QtWidgets.QLabel("No custom video selected.")
        self.customVideoLabel.setStyleSheet("color: #555; font-style: italic;")

        uploadLayout.addWidget(self.customVideoBtn)
        uploadLayout.addWidget(self.customVideoLabel)
        self.frameLayout.addWidget(uploadBox)

        # --- Control Buttons ---
        controlFrame = QtWidgets.QFrame()
        controlFrame.setStyleSheet("""
            QFrame {
                background-color: #f5f7fa;
                border: 1px solid #ccc;
                border-radius: 6px;
            }
        """)
        controlLayout = QtWidgets.QHBoxLayout(controlFrame)
        controlLayout.setContentsMargins(20, 15, 20, 15)
        controlLayout.setSpacing(20)

        self.extractFramesBtn = QtWidgets.QPushButton("Extract Frames")
        self.extractFramesBtn.setEnabled(False)

        self.stopExtractionBtn = QtWidgets.QPushButton("Stop Extraction")
        self.stopExtractionBtn.setEnabled(False)  # disabled by default
        self.stopExtractionBtn.setStyleSheet("""
            QPushButton {
                background-color: #d32f2f;
                color: white;
                padding: 8px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #9a0007;
            }
        """)

        self.viewFramesBtn = QtWidgets.QPushButton("Show Extracted Frames")
        self.viewFramesBtn.setEnabled(False)

        self.loadingLabel = QtWidgets.QLabel("")
        self.loadingLabel.setStyleSheet("font-style: italic; color: #777;")

        for btn in [self.extractFramesBtn, self.viewFramesBtn]:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #1565c0;
                    color: white;
                    padding: 8px 20px;
                    border-radius: 4px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #0d47a1;
                }
            """)
            btn.setMinimumWidth(180)

        controlLayout.addWidget(self.extractFramesBtn)
        controlLayout.addWidget(self.stopExtractionBtn)
        controlLayout.addWidget(self.viewFramesBtn)

        controlLayout.addStretch()
        controlLayout.addWidget(self.loadingLabel)

        self.frameLayout.addWidget(controlFrame)

        # === Extracted Frame Preview List ===
        self.frameListWidget = FrameListWidget()
        self.frameListWidget.setViewMode(QtWidgets.QListView.IconMode)
        self.frameListWidget.setIconSize(QtCore.QSize(160, 90))
        self.frameListWidget.setResizeMode(QtWidgets.QListView.Adjust)
        self.frameListWidget.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.frameListWidget.setSpacing(10)
        self.frameListWidget.installEventFilter(self)
        self.frameListWidget.setStyleSheet("""
            QListWidget {
                background-color: white;
                border: 1px solid #ccc;
                border-radius: 6px;
                padding: 10px;
            }
        """)
        self.frameLayout.addWidget(self.frameListWidget, stretch=1)

        self.datasetStack.addWidget(self.frameExtractionPage)

        # === Annotation Sub-Page ===
        self.annotationPage = QtWidgets.QWidget()
        annotationLayout = QtWidgets.QVBoxLayout(self.annotationPage)
        annotationLayout.setContentsMargins(30, 30, 30, 30)
        annotationLayout.setSpacing(20)

        # --- Title ---
        annotationTitle = QtWidgets.QLabel("Annotate Frames")
        annotationTitle.setStyleSheet("font-size: 22px; font-weight: bold; color: #2c3e50;")
        annotationLayout.addWidget(annotationTitle)

        # === Horizontal Split: Left Controls + Canvas ===
        mainRow = QtWidgets.QHBoxLayout()
        mainRow.setSpacing(20)

        # --- Left Control Panel (wrapped in scroll area) ---
        leftControls = QtWidgets.QFrame()
        leftControls.setStyleSheet("""
            QFrame {
                background-color: #eef3f8;
                border: 1px solid #ccddee;
                border-radius: 8px;
            }
            QLabel {
                font-weight: bold;
                color: #333;
            }
            QPushButton {
                background-color: #f0f0f0;
                border: 1px solid #ccc;
                border-radius: 4px;
                padding: 6px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
            }
        """)
        leftControls.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Minimum)

        leftLayout = QtWidgets.QFormLayout(leftControls)
        leftLayout.setContentsMargins(15, 15, 15, 15)
        leftLayout.setSpacing(12)

        self.annotationClassDropdown = QtWidgets.QComboBox()
        self.annotationClassDropdown.addItems(["ok", "notok"])
        self.annotationClassDropdown.setFixedWidth(180)
        self.annotationClassDropdown.setStyleSheet("padding: 6px;")

        self.imageDirBtn = QtWidgets.QPushButton("📂 Select Image Folder")
        self.imageDirBtn.setFixedWidth(180)

        self.labelDirBtn = QtWidgets.QPushButton("📂 Select Label Save Folder")
        self.labelDirBtn.setFixedWidth(180)

        leftLayout.addRow("Select Class:", self.annotationClassDropdown)
        leftLayout.addRow("Image Folder:", self.imageDirBtn)
        leftLayout.addRow("Label Folder:", self.labelDirBtn)

        # Auto-Annotation Button
        self.autoAnnotateBtn = QtWidgets.QPushButton("Start Auto-Annotation")
        self.autoAnnotateBtn.setFixedWidth(180)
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
        leftLayout.addRow(self.autoAnnotateBtn)
        self.autoAnnotateBtn.clicked.connect(self.start_auto_annotation)

        self.annotationStatusLabel = QtWidgets.QLabel("")
        self.annotationStatusLabel.setStyleSheet("font-style: italic; color: #777;")
        # keep one line so it never grows vertical space
        self.annotationStatusLabel.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        self.annotationStatusLabel.setFixedHeight(22)
        leftLayout.addRow(self.annotationStatusLabel)

        # === Annotation Guidelines Section ===
        guidelineGroup = QtWidgets.QGroupBox("Annotation Guidelines")
        guidelineGroup.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 15px;
                color: #2c3e50;
                border: 1px solid #ccc;
                border-radius: 8px;
                margin-top: 12px;
                background-color: #f9fafc;
                padding-top: 18px;
            }
        """)
        guidelineGroup.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Minimum)

        guidelineLayout = QtWidgets.QVBoxLayout(guidelineGroup)
        guidelineLayout.setAlignment(QtCore.Qt.AlignTop)
        guidelineLayout.setSpacing(15)

        import os, sys
        def _abs_asset_path_local(rel_path: str) -> str:
            """
            Return an absolute path for an asset regardless of current working dir.
            1) Try relative to the script/executable folder.
            2) Fallback to current working directory.
            Supports PyInstaller (sys._MEIPASS).
            """
            # 1) Directory where the script/executable lives (PyInstaller-friendly)
            if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
                base_dir = sys._MEIPASS
            else:
                # Use the file where this UI function lives
                try:
                    base_dir = os.path.dirname(os.path.abspath(__file__))
                except NameError:
                    # Fallback if __file__ not available
                    base_dir = os.path.dirname(os.path.abspath(sys.argv[0]))

            p1 = os.path.normpath(os.path.join(base_dir, rel_path))
            if os.path.exists(p1):
                return p1

            # 2) Fallback: relative to current working directory
            p2 = os.path.normpath(os.path.join(os.getcwd(), rel_path))
            return p2

        def add_guideline(title, color, image_path):
            label = QtWidgets.QLabel(title)
            label.setAlignment(QtCore.Qt.AlignCenter)
            label.setStyleSheet(f"font-size: 13px; color: {color};")
            label.setWordWrap(True)  # avoid long single line

            image_label = QtWidgets.QLabel()
            abs_path = _abs_asset_path_local(image_path)  # <-- use local helper
            px = QtGui.QPixmap(abs_path)

            if not px.isNull():
                scaled = px.scaledToHeight(140, QtCore.Qt.SmoothTransformation)
                image_label.setPixmap(scaled)
            else:
                image_label.setText("(Image not found)")
                image_label.setAlignment(QtCore.Qt.AlignCenter)

            image_label.setAlignment(QtCore.Qt.AlignCenter)
            image_label.setStyleSheet("border: 1px solid #ccc; border-radius: 4px; background-color: white;")
            image_label.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
            image_label.setMinimumHeight(140)
            image_label.setMaximumHeight(140)

            guidelineLayout.addWidget(label)
            guidelineLayout.addWidget(image_label)

        add_guideline("Correct Annotation (OK case) - Full MRP printed area", "#2e7d32",
                      "assets/guidelines/correct_ok.png")
        add_guideline("Incorrect Annotation (OK case)", "#c62828",
                      "assets/guidelines/incorrect_ok.png")
        add_guideline("Correct Annotation (NOT OK case)", "#2e7d32",
                      "assets/guidelines/correct_notok.png")
        add_guideline("Correct Annotation (Half Print case)", "#2e7d32",
                      "assets/guidelines/correct_halfprint.png")

        leftLayout.addRow(guidelineGroup)

        # 🔁 Wrap ONLY the left panel in a scroll area so it never forces the page height
        leftScroll = QtWidgets.QScrollArea()
        leftScroll.setWidgetResizable(True)
        leftScroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        leftScroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        leftScroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        leftScroll.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        leftScroll.setWidget(leftControls)
        leftScroll.setMaximumWidth(560)  # optional: keep the left column narrow

        mainRow.addWidget(leftScroll)

        # --- Annotate Canvas Area ---
        canvasLayout = QtWidgets.QVBoxLayout()

        self.annotateLabel = AnnotateLabel()
        self.annotateLabel.setStyleSheet("border: 2px dashed #bbb;")

        # Keep a stable viewport so images don't resize the page
        self.annotateLabel.setMinimumSize(960, 540)
        self.annotateLabel.setMaximumSize(960, 540)
        self.annotateLabel.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)

        scrollArea = QtWidgets.QScrollArea()
        scrollArea.setWidgetResizable(True)  # will add scrollbars if needed
        scrollArea.setWidget(self.annotateLabel)
        scrollArea.setStyleSheet("""
            QScrollArea {
                background-color: white;
                border: 1px solid #ccc;
                border-radius: 6px;
            }
        """)

        canvasLayout.addWidget(scrollArea)

        # --- Navigation Buttons ---
        navLayout = QtWidgets.QHBoxLayout()
        self.prevImageBtn = QtWidgets.QPushButton("◀ Prev")
        self.saveAnnotationBtn = QtWidgets.QPushButton("Save")
        self.nextImageBtn = QtWidgets.QPushButton("Next ▶")
        self.deleteBtn = QtWidgets.QPushButton("Delete Image")

        for btn, color in zip([self.prevImageBtn, self.saveAnnotationBtn, self.nextImageBtn],
                              ["#1565c0", "#1565c0", "#1565c0"]):
            btn.setFixedWidth(120)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: white;
                    font-weight: bold;
                    padding: 10px 16px;
                    border-radius: 6px;
                }}
                QPushButton:hover {{
                    background-color: #0d47a1;
                }}
            """)

        self.deleteBtn.setFixedWidth(120)
        self.deleteBtn.setStyleSheet("""
            QPushButton {
                background-color: #1565c0; 
                color: white; 
                font-weight: bold; 
                padding: 10px 16px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background-color: #0d47a1;
            }
        """)
        self.deleteBtn.clicked.connect(self.delete_current_image)

        navLayout.addStretch()
        navLayout.addWidget(self.prevImageBtn)
        navLayout.addWidget(self.saveAnnotationBtn)
        navLayout.addWidget(self.nextImageBtn)
        navLayout.addWidget(self.deleteBtn)
        navLayout.addStretch()
        canvasLayout.addLayout(navLayout)

        mainRow.addLayout(canvasLayout, stretch=1)
        annotationLayout.addLayout(mainRow)

        # --- Class Count + Warning ---
        countRow = QtWidgets.QHBoxLayout()
        self.okCountLabel = QtWidgets.QLabel("OK: 0")
        self.notokCountLabel = QtWidgets.QLabel("NOT OK: 0")
        self.annotationWarningLabel = QtWidgets.QLabel("")
        self.annotationWarningLabel.setStyleSheet("color: red; font-style: italic;")

        countRow.addWidget(self.okCountLabel)
        countRow.addWidget(self.notokCountLabel)
        countRow.addStretch()
        countRow.addWidget(self.annotationWarningLabel)
        annotationLayout.addLayout(countRow)

        # --- Save Status ---
        self.annotationSaveStatus = QtWidgets.QLabel("")
        self.annotationSaveStatus.setStyleSheet("font-style: italic; color: green;")
        # keep single line (avoid vertical growth)
        self.annotationSaveStatus.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        self.annotationSaveStatus.setFixedHeight(18)
        annotationLayout.addWidget(self.annotationSaveStatus)

        # Add to dataset stack
        self.datasetStack.addWidget(self.annotationPage)

        # === Model Training Sub-Page (REFINED UI + SCROLLABLE FORM) ===
        self.modelTrainingPage = QtWidgets.QWidget()
        modelLayout = QtWidgets.QVBoxLayout(self.modelTrainingPage)
        modelLayout.setContentsMargins(28, 28, 28, 28)
        modelLayout.setSpacing(16)

        # ---- Styling ----
        self.modelTrainingPage.setStyleSheet("""
            QWidget {
                background: #F7F9FC;
                color: #1F2937;
                font-size: 13px;
            }
            QLabel { color: #374151; }
            QLabel[hint="true"] { color: #6B7280; font-style: italic; }
            QComboBox, QSpinBox, QLineEdit {
                background: #FFFFFF;
                border: 1px solid #E5E7EB;
                border-radius: 8px;
                padding: 6px 8px;
                min-height: 28px;
            }
            QComboBox {
                padding-right: 28px; /* ensures dropdown arrow is visible */
            }
            QPushButton {
                background: #FFFFFF;
                border: 1px solid #D1D5DB;
                border-radius: 10px;
                padding: 8px 12px;
                font-weight: 600;
            }
            QPushButton:hover { background: #F3F4F6; }
            QPushButton:disabled {
                color: #9CA3AF; border-color: #E5E7EB; background: #F9FAFB;
            }
            QPushButton[variant="primary"] {
                background: #2563EB; color: #FFFFFF; border: 1px solid #1D4ED8;
            }
            QPushButton[variant="primary"]:hover { background: #1E40AF; }
            QPushButton[variant="success"] {
                background: #16A34A; color: #FFFFFF; border: 1px solid #15803D;
            }
            QPushButton[variant="success"]:hover { background: #166534; }
            QTextEdit {
                background: #FBFCFE;
                border: 1px solid #E5E7EB;
                border-radius: 12px;
                font-family: Consolas, "Fira Mono", "SF Mono", monospace;
                font-size: 12px;
            }
            QCheckBox { spacing: 8px; }
            QFrame#line {
                background: #E5E7EB;
                min-height: 1px; max-height: 1px;
            }
        """)

        def _separator():
            line = QtWidgets.QFrame()
            line.setObjectName("line")
            line.setFrameShape(QtWidgets.QFrame.NoFrame)
            line.setFrameShadow(QtWidgets.QFrame.Plain)
            return line

        # --------- SCROLLABLE PARAMETER PANE ---------
        formContainer = QtWidgets.QWidget()
        formLayout = QtWidgets.QVBoxLayout(formContainer)
        formLayout.setContentsMargins(0, 0, 0, 0)
        formLayout.setSpacing(12)

        # Title
        title = QtWidgets.QLabel("Train YOLOv8 Model")
        title.setStyleSheet("font-size: 22px; font-weight: 800; color: #111827;")
        title.setContentsMargins(2, 2, 2, 6)
        formLayout.addWidget(title)

        # === Training Mode Selection ===
        modeRow = QtWidgets.QHBoxLayout();
        modeRow.setSpacing(12)
        modeLabel = QtWidgets.QLabel("Training Mode:");
        modeLabel.setMinimumWidth(130)
        self.trainingModeSelect = QtWidgets.QComboBox()
        self.trainingModeSelect.addItems(["Fine-tune Pretrained Model", "Train from Scratch"])
        self.trainingModeSelect.setFixedWidth(240)
        modeRow.addWidget(modeLabel);
        modeRow.addWidget(self.trainingModeSelect);
        modeRow.addStretch()
        formLayout.addLayout(modeRow);
        formLayout.addWidget(_separator())

        # === Freeze Level Dropdown ===
        freezeRow = QtWidgets.QHBoxLayout();
        freezeRow.setSpacing(12)
        freezeLabel = QtWidgets.QLabel("Freeze Layers:");
        freezeLabel.setMinimumWidth(130)
        self.freezeLevelSelect = QtWidgets.QComboBox()
        self.freezeLevelSelect.addItems([
            "Freeze Backbone & Neck (Safe)",
            "Freeze Backbone Only",
            "Fine-tune All Layers"
        ])
        self.freezeLevelSelect.setFixedWidth(280)
        freezeRow.addWidget(freezeLabel);
        freezeRow.addWidget(self.freezeLevelSelect);
        freezeRow.addStretch()
        formLayout.addLayout(freezeRow);
        formLayout.addWidget(_separator())

        # === Model Selection ===
        modelSelectRow = QtWidgets.QGridLayout()
        modelSelectRow.setHorizontalSpacing(12);
        modelSelectRow.setVerticalSpacing(8)
        baseModelLabel = QtWidgets.QLabel("Base Model:");
        baseModelLabel.setMinimumWidth(130)
        self.modelSelect = QtWidgets.QComboBox()
        self.modelSelect.addItems(["yolov8n.pt", "yolov8s.pt"])
        self.customModelPathBtn = QtWidgets.QPushButton("Load Custom .pt Model")
        self.customModelPathBtn.setFixedWidth(220)
        self.customModelPathLabel = QtWidgets.QLabel("Model: yolov8n.pt")
        self.customModelPathLabel.setProperty("hint", True)
        modelSelectRow.addWidget(baseModelLabel, 0, 0)
        modelSelectRow.addWidget(self.modelSelect, 0, 1)
        modelSelectRow.addWidget(self.customModelPathBtn, 0, 2)
        formLayout.addLayout(modelSelectRow)
        formLayout.addWidget(self.customModelPathLabel)
        formLayout.addWidget(_separator())

        # === Device Row ===
        deviceRow = QtWidgets.QHBoxLayout();
        deviceRow.setSpacing(12)
        deviceLbl = QtWidgets.QLabel("Device:");
        deviceLbl.setMinimumWidth(130)
        self.deviceDropdown = QtWidgets.QComboBox()
        self.deviceDropdown.addItems(["cpu", "cuda"])
        self.deviceDropdown.setFixedWidth(120)
        deviceRow.addWidget(deviceLbl);
        deviceRow.addWidget(self.deviceDropdown);
        deviceRow.addStretch()
        formLayout.addLayout(deviceRow);
        formLayout.addWidget(_separator())

        # === Directory Selectors ===
        dirRow = QtWidgets.QHBoxLayout();
        dirRow.setSpacing(12)
        self.imageDirSelectBtn = QtWidgets.QPushButton("📂 Select Image Directory");
        self.imageDirSelectBtn.setFixedWidth(240)
        self.labelDirSelectBtn = QtWidgets.QPushButton("📂 Select Label Directory");
        self.labelDirSelectBtn.setFixedWidth(240)
        dirRow.addWidget(self.imageDirSelectBtn);
        dirRow.addWidget(self.labelDirSelectBtn);
        dirRow.addStretch()
        formLayout.addLayout(dirRow)
        self.selectedImageDirLabel = QtWidgets.QLabel("Images: Not Selected")
        self.selectedLabelDirLabel = QtWidgets.QLabel("Labels: Not Selected")
        self.selectedImageDirLabel.setProperty("hint", True)
        self.selectedLabelDirLabel.setProperty("hint", True)
        formLayout.addWidget(self.selectedImageDirLabel)
        formLayout.addWidget(self.selectedLabelDirLabel)
        formLayout.addWidget(_separator())

        # === Split and Augmentation ===
        # splitRow = QtWidgets.QHBoxLayout();
        # splitRow.setSpacing(12)
        # splitLbl = QtWidgets.QLabel("Train/Val Split:");
        # splitLbl.setMinimumWidth(130)
        # self.trainSplitInput = QtWidgets.QSpinBox()
        # self.trainSplitInput.setRange(50, 95);
        # self.trainSplitInput.setValue(80)
        # self.trainSplitInput.setSuffix(" % Train");
        # self.trainSplitInput.setFixedWidth(140)
        self.augmentCheckbox = QtWidgets.QCheckBox("Enable Data Augmentation")
        self.augmentCheckbox.setChecked(True);
        self.augmentCheckbox.setEnabled(False)
        # splitRow.addWidget(splitLbl);
        # splitRow.addWidget(self.trainSplitInput)
        # splitRow.addSpacing(12);
        # splitRow.addWidget(self.augmentCheckbox);
        # splitRow.addStretch()
        # formLayout.addLayout(splitRow);
        formLayout.addWidget(_separator())

        # === Hyperparameter Inputs ===
        hyperRow = QtWidgets.QHBoxLayout()
        hyperRow.setSpacing(12)

        def _addField(label_text, widget):
            lbl = QtWidgets.QLabel(label_text)
            lbl.setMinimumWidth(130 if label_text == "Epochs:" else 90)
            wrap = QtWidgets.QWidget()
            wrapLayout = QtWidgets.QHBoxLayout(wrap)
            wrapLayout.setContentsMargins(0, 0, 0, 0)
            wrapLayout.setSpacing(8)
            wrapLayout.addWidget(lbl)
            wrapLayout.addWidget(widget)
            return wrap

        # --- Corrected ranges ---
        self.epochsInput = QtWidgets.QSpinBox()
        self.epochsInput.setRange(10, 200)
        self.epochsInput.setValue(50)
        self.epochsInput.setFixedWidth(120)

        self.batchSizeInput = QtWidgets.QComboBox()
        self.batchSizeInput.addItems(["4", "8", "16"])
        self.batchSizeInput.setCurrentText("8")

        self.imgSizeInput = QtWidgets.QComboBox()
        self.imgSizeInput.addItems(["320", "416", "640"])
        self.imgSizeInput.setCurrentText("640")

        for lbl, widget in [("Epochs:", self.epochsInput),
                            ("Batch Size:", self.batchSizeInput),
                            ("Image Size:", self.imgSizeInput)]:
            hyperRow.addWidget(_addField(lbl, widget))
        hyperRow.addStretch()
        formLayout.addLayout(hyperRow)

        # --- Scroll Area (taller) ---
        formScroll = QtWidgets.QScrollArea()
        formScroll.setWidget(formContainer)
        formScroll.setWidgetResizable(True)
        formScroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        formScroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        modelLayout.addWidget(formScroll, 2)  # taller form area

        # --- Train / Stop Buttons ---
        btnRow = QtWidgets.QHBoxLayout()
        btnRow.setSpacing(12)
        self.trainModelBtn = QtWidgets.QPushButton("Start Training")
        self.trainModelBtn.setProperty("variant", "success")
        self.trainModelBtn.setMinimumHeight(40)
        self.trainModelBtn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.stopTrainingBtn = QtWidgets.QPushButton("Stop Training")
        self.stopTrainingBtn.setProperty("variant", "primary")
        self.stopTrainingBtn.setMinimumHeight(40)
        self.stopTrainingBtn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.stopTrainingBtn.setEnabled(False)
        btnRow.addWidget(self.trainModelBtn)
        btnRow.addWidget(self.stopTrainingBtn)
        modelLayout.addLayout(btnRow)

        # --- Training Logs (smaller area) ---
        self.trainingOutput = QtWidgets.QTextEdit()
        self.trainingOutput.setReadOnly(True)
        self.trainingOutput.setLineWrapMode(QtWidgets.QTextEdit.NoWrap)
        self.trainingOutput.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOn)
        self.trainingOutput.setMinimumHeight(180)
        self.trainingOutput.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        modelLayout.addWidget(self.trainingOutput, 1)

        # === Use Model Buttons ===
        modelSwitchRow = QtWidgets.QHBoxLayout();
        modelSwitchRow.setSpacing(12)
        self.useTrainedModelBtn = QtWidgets.QPushButton("Use Trained Model for Detection")
        self.useTrainedModelBtn.setEnabled(False)
        self.useTrainedModelBtn.setFixedWidth(280)
        self.useTrainedModelBtn.setProperty("variant", "primary")
        self.resetModelBtn = QtWidgets.QPushButton("Use Default Pretrained Model")
        self.resetModelBtn.setFixedWidth(280)
        self.resetModelBtn.setProperty("variant", "primary")
        modelSwitchRow.addWidget(self.useTrainedModelBtn)
        modelSwitchRow.addWidget(self.resetModelBtn)
        modelLayout.addLayout(modelSwitchRow)
        self.currentModelLabel = QtWidgets.QLabel("Current model: default")
        self.currentModelLabel.setStyleSheet("font-size: 13px; color: #374151; padding-top: 6px;")
        modelLayout.addWidget(self.currentModelLabel)

        # === Stack it ===
        self.datasetStack.addWidget(self.modelTrainingPage)
        self.stackedLayout.addWidget(self.dataPrepPage)

        # mode logic
        self.trainingModeSelect.setCurrentText("Fine-tune Pretrained Model")
        self.freezeLevelSelect.setEnabled(True)

        def handleTrainingModeChange(mode):
            # Enable freeze level options only when fine-tuning
            if mode == "Fine-tune Pretrained Model":
                self.freezeLevelSelect.setEnabled(True)
            else:
                self.freezeLevelSelect.setEnabled(False)

        # Connect signal
        self.trainingModeSelect.currentTextChanged.connect(handleTrainingModeChange)
        #
        # === Page 5: All Connected Cameras ===
        self.allCamsPage = QtWidgets.QWidget()
        allCamsLayout = QtWidgets.QVBoxLayout(self.allCamsPage)

        title = QtWidgets.QLabel("All Connected Cameras")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #333;")
        allCamsLayout.addWidget(title)

        self.allCamsGrid = QtWidgets.QGridLayout()
        self.allCamsGrid.setSpacing(15)
        allCamsLayout.addLayout(self.allCamsGrid)

        # Add to stacked layout
        self.stackedLayout.addWidget(self.allCamsPage)

        # # === Page 5: All Connected Cameras ===
        # self.allCamsPage = QtWidgets.QWidget()
        # allCamsLayout = QtWidgets.QVBoxLayout(self.allCamsPage)
        #
        # title = QtWidgets.QLabel("All Connected Cameras")
        # title.setStyleSheet("font-size: 20px; font-weight: bold; color: #333;")
        # allCamsLayout.addWidget(title)
        #
        # # --- Grid for cameras ---
        # self.allCamsGrid = QtWidgets.QGridLayout()
        # self.allCamsGrid.setSpacing(15)
        # allCamsLayout.addLayout(self.allCamsGrid)
        #
        # # --- Add page to stacked layout ---
        # self.stackedLayout.addWidget(self.allCamsPage)
        #
        # # --- Floating Cleanup Button ---
        # self.cleanupBtn = QtWidgets.QPushButton("Finish", self.allCamsPage)
        # self.cleanupBtn.setFixedSize(90, 32)
        # self.cleanupBtn.setStyleSheet("""
        #     QPushButton {
        #         background-color: #d9534f;
        #         color: white;
        #         font-weight: 500;
        #         border-radius: 6px;
        #         font-size: 13px;
        #     }
        #     QPushButton:hover {
        #         background-color: #c9302c;
        #     }
        # """)
        # self.cleanupBtn.setCursor(QtCore.Qt.PointingHandCursor)
        # # self.cleanupBtn.clicked.connect(self.show_cleanup_dialog)
        #
        # # --- Function to position button bottom-right above footer ---
        # def position_cleanup_btn():
        #     margin = 20  # distance from edges
        #     page_width = self.allCamsPage.width()
        #     page_height = self.allCamsPage.height()
        #     btn_width = self.cleanupBtn.width()
        #     btn_height = self.cleanupBtn.height()
        #     footer_height = 35  # match your footer height
        #     self.cleanupBtn.move(page_width - btn_width - margin, page_height - btn_height - footer_height - margin)
        #
        # # --- Initial positioning ---
        # position_cleanup_btn()
        #
        # # --- Reposition button when page resizes ---
        # self.allCamsPage.resizeEvent = lambda event: position_cleanup_btn()
        #
        # # --- Align button bottom-right ---
        # btn_layout = QtWidgets.QHBoxLayout()
        # btn_layout.addStretch(1)
        # btn_layout.addWidget(self.cleanupBtn)
        # allCamsLayout.addLayout(btn_layout)
        #
        # # --- Add page to stack ---
        # self.stackedLayout.addWidget(self.allCamsPage)

        # # === Page 6: Database Configuration Page ===
        # self.dbConfigPage = QtWidgets.QWidget()
        # dbConfigMainLayout = QtWidgets.QVBoxLayout(self.dbConfigPage)
        # dbConfigMainLayout.setContentsMargins(0, 20, 0, 0)
        # dbConfigMainLayout.setSpacing(0)
        #
        # # === Header ===
        # headerLayout = QtWidgets.QHBoxLayout()
        # headerLayout.setAlignment(QtCore.Qt.AlignCenter)
        # headerLayout.setSpacing(10)
        #
        # gifLabel = QtWidgets.QLabel()
        # gifLabel.setFixedSize(32, 32)
        # movie = QtGui.QMovie("icons/database.gif")
        # movie.setScaledSize(QtCore.QSize(32, 32))
        # gifLabel.setMovie(movie)
        # movie.start()
        #
        # titleLabel = QtWidgets.QLabel("Database Configuration")
        # titleLabel.setStyleSheet("font-size: 24px; font-weight: bold; color: #222;")
        #
        # headerLayout.addWidget(gifLabel)
        # headerLayout.addWidget(titleLabel)
        #
        # headerContainer = QtWidgets.QWidget()
        # headerContainer.setLayout(headerLayout)
        #
        # dbConfigMainLayout.addWidget(headerContainer)
        # dbConfigMainLayout.addSpacing(60)
        #
        # # === Overlay Card with Drop Shadow ===
        # overlayWidget = QtWidgets.QWidget()
        # overlayWidget.setStyleSheet("""
        #     QWidget {
        #         background-color: #ffffff;
        #         border-radius: 12px;
        #         padding: 30px;
        #         max-width: 500px;
        #     }
        # """)
        #
        # shadow = QGraphicsDropShadowEffect()
        # shadow.setBlurRadius(25)
        # shadow.setOffset(0, 6)
        # shadow.setColor(QtGui.QColor(0, 0, 0, 90))
        # overlayWidget.setGraphicsEffect(shadow)
        #
        # overlayLayout = QtWidgets.QVBoxLayout(overlayWidget)
        # overlayLayout.setSpacing(30)
        #
        # # === DB Config Form ===
        # formLayout = QtWidgets.QFormLayout()
        # formLayout.setLabelAlignment(QtCore.Qt.AlignRight)
        # formLayout.setFormAlignment(QtCore.Qt.AlignCenter)
        # formLayout.setHorizontalSpacing(20)
        # formLayout.setVerticalSpacing(20)
        #
        # input_fields = {
        #     "DB Host Name:": QtWidgets.QLineEdit(),
        #     "DB Username:": QtWidgets.QLineEdit(),
        #     "DB Password:": QtWidgets.QLineEdit(),
        #     "DB Name:": QtWidgets.QLineEdit(),
        #     "Table Name:": QtWidgets.QLineEdit()
        # }
        #
        # input_fields["DB Password:"].setEchoMode(QtWidgets.QLineEdit.Password)
        #
        # # --- Consistent Field Style ---
        # for field in input_fields.values():
        #     field.setMinimumHeight(35)
        #     field.setStyleSheet("""
        #         QLineEdit {
        #             border: 1px solid #ccc;
        #             border-radius: 6px;
        #             padding: 8px;
        #             font-size: 14px;
        #             background-color: #fafafa;
        #         }
        #         QLineEdit:focus {
        #             border: 2px solid #1565c0;
        #             background-color: #ffffff;
        #         }
        #     """)
        #
        # # --- Improved Label Style ---
        # for label_text, widget in input_fields.items():
        #     lbl = QtWidgets.QLabel(label_text)
        #     lbl.setMinimumWidth(140)
        #     lbl.setStyleSheet("""
        #         QLabel {
        #             font-size: 14px;
        #             font-weight: bold;
        #             color: #333;
        #             padding: 6px 10px;
        #             background-color: #f3f3f3;
        #             border-radius: 6px;
        #         }
        #     """)
        #     formLayout.addRow(lbl, widget)
        #
        # # Link inputs to self for saving
        # self.dbHostInput = input_fields["DB Host Name:"]
        # self.dbUsernameInput = input_fields["DB Username:"]
        # self.dbPasswordInput = input_fields["DB Password:"]
        # self.dbNameInput = input_fields["DB Name:"]
        # self.dbTableNameInput = input_fields["Table Name:"]
        #
        # overlayLayout.addLayout(formLayout)
        #
        # # === Save Button ===
        # self.saveDbConfigButton = QtWidgets.QPushButton("Save Configuration")
        # self.saveDbConfigButton.setStyleSheet("""
        #     QPushButton {
        #         background-color: #1565c0;
        #         color: white;
        #         padding: 10px 24px;
        #         font-weight: bold;
        #         font-size: 14px;
        #         border-radius: 6px;
        #     }
        #     QPushButton:hover {
        #         background-color: #0d47a1;
        #     }
        # """)
        # overlayLayout.addWidget(self.saveDbConfigButton, alignment=QtCore.Qt.AlignRight)
        #
        # # === Center the Card in View ===
        # centerLayout = QtWidgets.QVBoxLayout()
        # centerLayout.setAlignment(QtCore.Qt.AlignCenter)
        # centerLayout.addWidget(overlayWidget)
        # centerLayout.addStretch(1)
        #
        # dbConfigMainLayout.addLayout(centerLayout)
        #
        # # Add to stack
        # self.stackedLayout.addWidget(self.dbConfigPage)

        # === Right Content Wrapper ===
        self.rightContentWrapper = QtWidgets.QFrame()
        self.rightContentWrapper.setStyleSheet("background-color: #f5f5f5;")  # background for entire right side
        self.rightContentLayout = QtWidgets.QVBoxLayout(self.rightContentWrapper)
        self.rightContentLayout.setContentsMargins(0, 0, 0, 0)
        self.rightContentLayout.setSpacing(0)

        # === Top Header with Company Logo (top-right corner) ===
        self.headerFrame = QtWidgets.QFrame()
        self.headerFrame.setFixedHeight(70)
        self.headerFrame.setStyleSheet("""
                    QFrame {
                        background-color: #f7f9fc;
                        border: none;
                    }
                """)
        headerLayout = QtWidgets.QHBoxLayout(self.headerFrame)
        headerLayout.setContentsMargins(20, 10, 20, 10)

        headerLayout.addStretch()
        self.companyLogo = QtWidgets.QLabel()
        pixmap = QtGui.QPixmap("icons/amazin_logo.png")
        self.companyLogo.setPixmap(pixmap.scaled(140, 60, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
        self.companyLogo.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        headerLayout.addWidget(self.companyLogo)
        self.rightContentLayout.addWidget(self.headerFrame)

        # === Content Frame (stacked pages) ===
        self.contentFrame = QtWidgets.QFrame()
        self.contentFrame.setStyleSheet("background-color: #f5f5f5;")
        self.contentFrame.setLayout(self.stackedLayout)
        self.rightContentLayout.addWidget(self.contentFrame)

        # === Footer ===
        self.footer = QtWidgets.QFrame()
        self.footer.setFixedHeight(35)
        self.footer.setStyleSheet("""
            QFrame {
                background-color: #f5f5f5;  /* same as main content background */
                border: none;               /* removes top/border line */
            }
            QLabel {
                color: #555555;
                font-size: 12px;
                font-weight: 600;
                letter-spacing: 0.5px;
            }
        """)

        footerLayout = QtWidgets.QHBoxLayout(self.footer)
        footerLayout.setContentsMargins(0, 0, 0, 0)
        footerLayout.addStretch()
        self.footerLabel = QtWidgets.QLabel("Powered by Amazin Automation © 2025")
        self.footerLabel.setAlignment(QtCore.Qt.AlignCenter)
        footerLayout.addWidget(self.footerLabel)
        footerLayout.addStretch()

        # Add footer to the vertical layout
        self.rightContentLayout.addWidget(self.footer)

        # Add sidebar + right content wrapper to main layout
        self.mainLayout.addWidget(self.rightContentWrapper)

        # === Final Setup ===
        MainWindow.setCentralWidget(self.centralwidget)
        self.statusBar = QtWidgets.QStatusBar(MainWindow)
        MainWindow.setStatusBar(self.statusBar)
        MainWindow.setWindowTitle("MRP Presence/Absence Monitoring")

        #
        # # === Page Connections (Updated) ===
        self.dashboardButton.clicked.connect(lambda: self.stackedLayout.setCurrentWidget(self.cameraDashboardPage))
        # self.installationButton.clicked.connect(lambda: self.stackedLayout.setCurrentWidget(self.installationPage))
        self.allCamsButton.clicked.connect(lambda: self.stackedLayout.setCurrentWidget(self.allCamsPage))

        # self.stackedLayout.addWidget(self.cameraSettingsPage)
        self.stackedLayout.setCurrentWidget(self.cameraDashboardPage)

    # --- ADD INSIDE class Ui_MainWindow(object): ---

    # def _build_page_maps(self):
    #     """Create name->widget and name->index maps after pages are created and added to stackedLayout."""
    #     self._pages = {
    #         "cameraDashboardPage": getattr(self, "cameraDashboardPage", None),
    #         "mrpConfigPage": getattr(self, "mrpConfigPage", None),
    #         "dataPrepPage": getattr(self, "dataPrepPage", None),
    #         "allCamsPage": getattr(self, "allCamsPage", None),
    #     }
    #     self._page_index = {}
    #     for name, w in self._pages.items():
    #         if w is None:
    #             print(f"[NAV] Page '{name}' is None (not created yet).")
    #             self._page_index[name] = -1
    #         else:
    #             idx = self.stackedLayout.indexOf(w)
    #             if idx == -1:
    #                 print(f"[NAV] Page '{name}' was NOT added to stackedLayout!")
    #             self._page_index[name] = idx
    #
    # def _page_by_name(self, name: str):
    #     return self._pages.get(name)
    #
    # def _current_page_name(self):
    #     w = self.stackedLayout.currentWidget()
    #     return w.objectName() if w else None
    #
    # def _goto_page_index(self, idx: int):
    #     if not (0 <= idx < len(self.page_order_names)):
    #         return
    #     target_name = self.page_order_names[idx]
    #     target_idx = self._page_index.get(target_name, -1)
    #     if target_idx == -1:
    #         print(f"[NAV] Target '{target_name}' is not in stackedLayout (index=-1)!")
    #         return
    #     self.stackedLayout.setCurrentIndex(target_idx)
    #
    # def _on_nav_next(self):
    #     cur = self._current_page_name()
    #     if not cur:
    #         return
    #     try:
    #         idx = self.page_order_names.index(cur)
    #     except ValueError:
    #         return
    #     is_last = (idx == len(self.page_order_names) - 1)
    #     if is_last:
    #         self._on_process_completed()
    #         return
    #     self._goto_page_index(idx + 1)
    #
    # def _on_nav_back(self):
    #     cur = self._current_page_name()
    #     if not cur:
    #         return
    #     try:
    #         idx = self.page_order_names.index(cur)
    #     except ValueError:
    #         return
    #     self._goto_page_index(idx - 1)
    #
    # def _update_nav_buttons(self):
    #     """Enable/disable Back/Next and tweak Next label based on current page."""
    #     try:
    #         cur = self._current_page_name()
    #         if not cur:
    #             return
    #         idx = self.page_order_names.index(cur)
    #         is_last = (idx == len(self.page_order_names) - 1)
    #
    #         # these are the actual footer buttons we create below
    #         self.navBackBtn.setEnabled(idx > 0)
    #         self.navNextBtn.setText("Process Completed" if is_last else "Next ▶")
    #         self.navNextBtn.setEnabled(True)
    #     except Exception as e:
    #         print(f"[_update_nav_buttons] {e}")
    #
    # def _on_process_completed(self):
    #     # What happens when user clicks "Process Completed" on the last page
    #     QtWidgets.QMessageBox.information(
    #         self._main,  # the real QMainWindow
    #         "Done",
    #         "All steps are completed. Cleanup will run now."
    #     )
    #     # optional hook into the real main window (CameraManager) if present
    #     if hasattr(self._main, "cleanup_after_process"):
    #         try:
    #             self._main.cleanup_after_process()
    #         except Exception as e:
    #             print(f"[cleanup_after_process] {e}")

    def update_camera_preview_panel(self):
        selected = self.loaderDropdown.currentText()
        if selected == "Select Loader":
            self.configPreview.setText("No Camera Selected")
            self.rtspDisplay.clear()
            return

        # Fetch RTSP or loader info (replace with your config dict access)
        loader_info = self.loader_configs.get(selected, {})
        rtsp_url = loader_info.get("rtsp", "Unavailable")
        self.rtspDisplay.setText(rtsp_url)

        # Show placeholder text or image
        self.configPreview.setText(f"Preview for {selected}")

    def apply_loader_config(self):
        selected = self.loaderDropdown.currentText()
        if selected == "Select Loader":
            QtWidgets.QMessageBox.warning(self, "Warning", "Please select a loader first.")
            return
        QtWidgets.QMessageBox.information(self, "Apply Config", f"Configuration applied for {selected}")

    def refresh_camera_preview(self):
        selected = self.loaderDropdown.currentText()
        if selected == "Select Loader":
            QtWidgets.QMessageBox.warning(self, "Warning", "Please select a loader to refresh preview.")
            return
        self.configPreview.setText(f"Refreshing preview for {selected}...")


if __name__ == "__main__":
    import sys
    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(MainWindow)
    MainWindow.showMaximized()
    sys.exit(app.exec_())
