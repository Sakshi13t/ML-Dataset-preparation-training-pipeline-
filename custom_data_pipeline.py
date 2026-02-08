from PyQt5.QtCore import QThread, pyqtSignal
from ultralytics import YOLO
import cv2
import os
import shutil
import datetime

class FrameExtractorThread(QThread):
    progress = pyqtSignal(str)
    completed = pyqtSignal(int, str)  # frames_saved, output_path

    def __init__(self, video_path, model_path="BAG-DETECTOR/bag_detector.pt", confidence=0.7,
                 center_tolerance=0.2, min_area_ratio=0.10, parent=None):
        super().__init__(parent)
        self.video_path = video_path
        self.model_path = model_path
        self.confidence = confidence
        self.center_tolerance = center_tolerance
        self.min_area_ratio = min_area_ratio
        self.stop_requested = False  # <-- add stop flag

    def run(self):
        try:
            model = YOLO(self.model_path)
            cap = cv2.VideoCapture(self.video_path)

            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            video_name = os.path.splitext(os.path.basename(self.video_path))[0]
            output_dir = os.path.join("filtered_frames", f"{video_name}_{timestamp}")

            if os.path.exists(output_dir):
                shutil.rmtree(output_dir)
            os.makedirs(output_dir, exist_ok=True)

            count = 0
            saved = 0

            while cap.isOpened():
                if self.stop_requested:
                    self.progress.emit("Extraction stopped by user.")
                    break

                ret, frame = cap.read()
                if not ret:
                    break

                height, width = frame.shape[:2]
                results = model(frame)
                boxes = results[0].boxes

                if boxes is not None and len(boxes) > 0:
                    for box in boxes:
                        conf = box.conf.item()
                        if conf < self.confidence:
                            continue

                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        box_center_x = (x1 + x2) / 2
                        box_center_y = (y1 + y2) / 2
                        box_area = (x2 - x1) * (y2 - y1)
                        frame_area = width * height

                        frame_center_x, frame_center_y = width / 2, height / 2
                        x_offset = abs(box_center_x - frame_center_x) / width
                        y_offset = abs(box_center_y - frame_center_y) / height

                        if (
                            x_offset < self.center_tolerance and
                            y_offset < self.center_tolerance and
                            box_area / frame_area > self.min_area_ratio
                        ):
                            frame_path = os.path.join(output_dir, f"frame_{count}.jpg")
                            cv2.imwrite(frame_path, frame)
                            saved += 1
                            break

                count += 1
                if count % 50 == 0:
                    self.progress.emit(f"Checked {count} frames...")

            cap.release()
            self.completed.emit(saved, output_dir)

        except Exception as e:
            self.progress.emit(f"Error: {str(e)}")

    def stop(self):
        """Request the thread to stop gracefully"""
        self.stop_requested = True
