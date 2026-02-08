from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtGui import QImage
import cv2
import os
import time

class CameraStreamThread(QThread):
    frame_received = pyqtSignal(QImage, object, object)
    stream_disconnected = pyqtSignal(object)

    def __init__(self, rtsp_url, camera_id=None):
        super().__init__()
        self.rtsp_url = rtsp_url
        self.camera_id = camera_id or "default"
        self.running = False
        self.reconnect_attempts = 0

    def run(self):
        print(f"[{self.camera_id}] Starting stream thread...")
        self.running = True

        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
        cap = self.open_stream()

        if not cap or not cap.isOpened():
            print(f"[{self.camera_id}] Failed to open stream.")
            self.stream_disconnected.emit(self.camera_id)
            return

        while self.running:
            ret, frame = cap.read()
            if not ret or frame is None:
                print(f"[{self.camera_id}] Frame read failed. Reconnecting...")
                self.reconnect_attempts += 1
                if self.reconnect_attempts > 5:
                    print(f"[{self.camera_id}] Too many failures.")
                    self.stream_disconnected.emit(self.camera_id)
                    break
                cap.release()
                time.sleep(1)
                cap = self.open_stream()
                continue

            self.reconnect_attempts = 0

            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb.shape
                bytes_per_line = ch * w
                qimage = QImage(rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)

                if self.running:
                    self.frame_received.emit(qimage.copy(), frame.copy(), self.camera_id)
            except Exception as e:
                print(f"[{self.camera_id}] Frame conversion error: {e}")

            time.sleep(0.03)  # ~30 FPS

        if cap and cap.isOpened():
            cap.release()

    def open_stream(self):
        try:
            cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            return cap
        except Exception as e:
            print(f"[{self.camera_id}] open_stream() error: {e}")
            return None

    def stop(self):
        print(f"[{self.camera_id}] Stopping stream thread.")
        self.running = False
        self.quit()
        self.wait(2000)
