from PyQt5.QtWidgets import QLabel
from PyQt5.QtGui import QPixmap, QPainter, QColor, QFont
from PyQt5.QtCore import Qt

class VideoFrameWidget(QLabel):
    def __init__(self, camera_id="", parent=None):
        super(VideoFrameWidget, self).__init__(parent)
        self.pixmap = None
        self.camera_id = camera_id  # for overlay
        self.setAlignment(Qt.AlignCenter)

    def update_frame(self, qimage):
        self.pixmap = QPixmap.fromImage(qimage)
        self.update()

    def paintEvent(self, event):
        super(VideoFrameWidget, self).paintEvent(event)
        if self.pixmap:
            painter = QPainter(self)
            scaled = self.pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)

            # === Draw Camera ID (e.g., TL-1) ===
            painter.setPen(QColor(255, 0, 0))  # red color
            painter.setFont(QFont("Arial", 14, QFont.Bold))
            painter.drawText(x + 10, y + 25, self.camera_id)  # Top-left corner of video
            painter.end()

    def clear(self):
        self.pixmap = None
        self.update()
