from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, QRect, QPoint

class AnnotateLabel(QtWidgets.QLabel):
    def __init__(self):
        super().__init__()
        self.image_path = None
        self.orig_pixmap = None        # full-res image
        self.boxes = []                # [(QRect in IMAGE coords, class_name)]
        self.current_box = None        # QRect in IMAGE coords
        self.current_class = "ok"
        self.class_list = ["ok", "notok"]

        self.drawing = False
        self.dragging = False
        self.resizing = False
        self.resize_corner_threshold = 10  # in VIEW px (handled via transform)

        self.start_point_view = None   # QPoint in VIEW coords (mouse)
        self.start_drag_point_view = None
        self.selected_box_index = None

        # Viewport (fixed) size
        self._view_w = 960
        self._view_h = 540
        self.setFixedSize(self._view_w, self._view_h)
        self.setMouseTracking(True)

        # Transform (computed per image)
        self._scale = 1.0
        self._off_x = 0
        self._off_y = 0

    # ---------- Public API ----------

    def set_viewport_size(self, w: int, h: int):
        """Fix the canvas size; image will be letterboxed and scaled to fit."""
        self._view_w, self._view_h = int(w), int(h)
        self.setFixedSize(self._view_w, self._view_h)
        self.update()

    def load_image(self, image_path: str):
        """Load full-res image; do NOT resize the widget; recompute transform."""
        import os
        self.image_path = image_path
        self.orig_pixmap = QtGui.QPixmap(image_path)
        self.boxes = []  # clear boxes only if desired; comment out if you want to keep
        # Recompute transform for this image
        self._compute_view_transform()
        # Try to load annotations next to image
        label_path = image_path.replace(".jpg", ".txt").replace(".png", ".txt")
        if os.path.exists(label_path):
            self.load_annotations(label_path)
        self.update()

    def load_annotations(self, label_file):
        """Load YOLO txt -> image-space rects."""
        self.boxes.clear()
        if not self._has_image():
            return
        W, H = self._img_wh()
        with open(label_file, 'r') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) == 5:
                    class_id, x, y, w, h = parts
                    class_id = int(class_id)
                    label = self.class_list[class_id] if 0 <= class_id < len(self.class_list) else "unknown"
                    rect = self._yolo_to_img_rect(float(x), float(y), float(w), float(h), W, H)
                    self.boxes.append((rect, label))
        self.update()

    def set_class(self, class_name):
        self.current_class = class_name

    def delete_last_box(self):
        if self.boxes:
            self.boxes.pop()
            self.update()

    def get_yolo_annotations(self, img_width=None, img_height=None):
        """Export boxes from IMAGE space -> YOLO. If W/H omitted, take from current image."""
        if img_width is None or img_height is None:
            if not self._has_image():
                return []
            img_width, img_height = self._img_wh()

        yolo = []
        for rect, label in self.boxes:
            class_id = self.class_list.index(label) if label in self.class_list else 0
            x_center = (rect.x() + rect.width() / 2) / img_width
            y_center = (rect.y() + rect.height() / 2) / img_height
            width = rect.width() / img_width
            height = rect.height() / img_height
            yolo.append(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}")
        return yolo

    # ---------- Events ----------

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or not self._has_image():
            return

        pos_view = event.pos()
        pos_img = self._view_to_img_point(pos_view)
        self.selected_box_index = self._get_box_at_img_point(pos_img)
        self.dragging = False
        self.resizing = False

        if self.selected_box_index is not None:
            rect_img, _ = self.boxes[self.selected_box_index]
            if self._is_near_bottom_right_view(rect_img, pos_view):
                self.resizing = True
            else:
                self.dragging = True
                self.start_drag_point_view = pos_view
        else:
            # Start drawing in IMAGE coords
            self.drawing = True
            self.start_point_view = pos_view
            p_img = self._view_to_img_point(pos_view, clamp=True)
            self.current_box = QRect(p_img, p_img)

        self.update()

    def mouseMoveEvent(self, event):
        if not self._has_image():
            return

        pos_view = event.pos()
        if self.drawing and self.current_box is not None:
            p0_img = self._view_to_img_point(self.start_point_view, clamp=True)
            p1_img = self._view_to_img_point(pos_view, clamp=True)
            self.current_box = QRect(p0_img, p1_img).normalized()
            self.update()

        elif self.dragging and self.selected_box_index is not None:
            dx_view = pos_view.x() - self.start_drag_point_view.x()
            dy_view = pos_view.y() - self.start_drag_point_view.y()
            dx_img = int(round(dx_view / self._scale))
            dy_img = int(round(dy_view / self._scale))
            rect, label = self.boxes[self.selected_box_index]
            moved = QRect(rect)
            moved.translate(dx_img, dy_img)
            # Clamp to image bounds
            W, H = self._img_wh()
            moved = moved.intersected(QRect(0, 0, W, H))
            self.boxes[self.selected_box_index] = (moved, label)
            self.start_drag_point_view = pos_view
            self.update()

        elif self.resizing and self.selected_box_index is not None:
            rect, label = self.boxes[self.selected_box_index]
            p_img = self._view_to_img_point(pos_view, clamp=True)
            new_rect = QRect(rect.topLeft(), p_img).normalized()
            W, H = self._img_wh()
            new_rect = new_rect.intersected(QRect(0, 0, W, H))
            self.boxes[self.selected_box_index] = (new_rect, label)
            self.update()

    def mouseReleaseEvent(self, event):
        if self.drawing:
            if self.current_box and self.current_box.width() > 5 and self.current_box.height() > 5:
                self.boxes.append((self.current_box.normalized(), self.current_class))
            self.drawing = False
            self.current_box = None
        self.dragging = False
        self.resizing = False
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Delete and self.selected_box_index is not None:
            del self.boxes[self.selected_box_index]
            self.selected_box_index = None
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QtGui.QPainter(self)

        # Fill background
        painter.fillRect(0, 0, self._view_w, self._view_h, Qt.black)

        if not self._has_image():
            return

        # Draw scaled image
        W, H = self._img_wh()
        disp_w = int(round(W * self._scale))
        disp_h = int(round(H * self._scale))
        target = QtCore.QRect(int(self._off_x), int(self._off_y), disp_w, disp_h)
        painter.drawPixmap(target, self.orig_pixmap)

        # Draw boxes (transform image rect -> view rect)
        for i, (rect_img, label) in enumerate(self.boxes):
            rect_view = self._img_rect_to_view(rect_img)
            color = Qt.green if label == "ok" else Qt.red
            width = 3 if i == self.selected_box_index else 2
            pen = QtGui.QPen(color, width)
            painter.setPen(pen)
            painter.drawRect(rect_view)
            # Label text
            painter.drawText(rect_view.topLeft() + QPoint(3, -3), label)

        # Current drawing rect
        if self.current_box:
            rect_view = self._img_rect_to_view(self.current_box)
            pen = QtGui.QPen(Qt.blue, 2, Qt.DashLine)
            painter.setPen(pen)
            painter.drawRect(rect_view)

    # ---------- Internals: transforms & helpers ----------

    def _has_image(self):
        return self.orig_pixmap is not None and not self.orig_pixmap.isNull()

    def _img_wh(self):
        return self.orig_pixmap.width(), self.orig_pixmap.height()

    def _compute_view_transform(self):
        """Compute letterbox scale and offsets for current image -> fixed view."""
        if not self._has_image():
            self._scale, self._off_x, self._off_y = 1.0, 0, 0
            return
        W, H = self._img_wh()
        if W == 0 or H == 0:
            self._scale, self._off_x, self._off_y = 1.0, 0, 0
            return
        s = min(self._view_w / W, self._view_h / H)
        disp_w = W * s
        disp_h = H * s
        self._scale = s
        self._off_x = (self._view_w - disp_w) / 2.0
        self._off_y = (self._view_h - disp_h) / 2.0

    def _img_to_view_point(self, p: QPoint) -> QPoint:
        x = int(round(self._off_x + p.x() * self._scale))
        y = int(round(self._off_y + p.y() * self._scale))
        return QPoint(x, y)

    def _img_rect_to_view(self, r: QRect) -> QRect:
        tl = self._img_to_view_point(r.topLeft())
        br = self._img_to_view_point(r.bottomRight())
        return QRect(tl, br).normalized()

    def _view_to_img_point(self, p_view: QPoint, clamp=False) -> QPoint:
        x = (p_view.x() - self._off_x) / self._scale
        y = (p_view.y() - self._off_y) / self._scale
        xi, yi = int(round(x)), int(round(y))
        if clamp and self._has_image():
            W, H = self._img_wh()
            xi = max(0, min(W - 1, xi))
            yi = max(0, min(H - 1, yi))
        return QPoint(xi, yi)

    def _get_box_at_img_point(self, p_img: QPoint):
        for i, (rect, _) in enumerate(self.boxes):
            if rect.contains(p_img):
                return i
        return None

    def _is_near_bottom_right_view(self, rect_img: QRect, p_view: QPoint) -> bool:
        """Check proximity to bottom-right corner (in VIEW space)."""
        br_view = self._img_to_view_point(rect_img.bottomRight())
        return (abs(br_view.x() - p_view.x()) <= self.resize_corner_threshold and
                abs(br_view.y() - p_view.y()) <= self.resize_corner_threshold)

    def _yolo_to_img_rect(self, x, y, w, h, W, H) -> QRect:
        x_center = x * W
        y_center = y * H
        bw = w * W
        bh = h * H
        x1 = int(round(x_center - bw / 2))
        y1 = int(round(y_center - bh / 2))
        return QRect(x1, y1, int(round(bw)), int(round(bh)))


# from PyQt5 import QtCore
# from PyQt5.QtWidgets import QLabel
# from PyQt5.QtGui import QPixmap, QPainter, QPen, QImage
# from PyQt5.QtCore import Qt, QRect, QPoint
#
#
# class AnnotateLabel(QLabel):
#     def __init__(self):
#         super().__init__()
#         self.image_path = None
#         self.pixmap = None
#         self.boxes = []  # List of (QRect, class_name)
#         self.current_box = None
#         self.current_class = "ok"
#         self.class_list = ["ok", "notok"]
#         self.drawing = False
#         self.dragging = False
#         self.resizing = False
#         self.resize_corner_threshold = 10
#         self.start_point = None
#         self.start_drag_point = None
#         self.selected_box_index = None
#         self.setMouseTracking(True)
#
#     # def load_image(self, image_path):
#     #     import os
#     #     self.image_path = image_path
#     #     self.pixmap = QPixmap(image_path)
#     #     self.setPixmap(self.pixmap)
#     #     self.boxes = []
#
#     def load_image(self, image_path):
#         import os
#         self.image_path = image_path
#         self.pixmap = QPixmap(image_path)
#
#         # Resize the QLabel to match the image size
#         self.setFixedSize(self.pixmap.size())
#
#         self.setPixmap(self.pixmap)
#         self.boxes = []
#
#         label_path = image_path.replace(".jpg", ".txt").replace(".png", ".txt")
#         if os.path.exists(label_path):
#             self.load_annotations(label_path)
#         self.update()
#
#     def load_annotations(self, label_file):
#         self.boxes.clear()
#         with open(label_file, 'r') as f:
#             for line in f:
#                 parts = line.strip().split()
#                 if len(parts) == 5:
#                     class_id, x, y, w, h = parts
#                     class_id = int(class_id)
#                     label = self.class_list[class_id] if class_id < len(self.class_list) else "unknown"
#                     rect = self.yolo_to_qrect(float(x), float(y), float(w), float(h))
#                     self.boxes.append((rect, label))
#         self.update()
#
#     def yolo_to_qrect(self, x, y, w, h):
#         if not self.pixmap:
#             return QRect()
#         img_width = self.pixmap.width()
#         img_height = self.pixmap.height()
#
#         x_center = x * img_width
#         y_center = y * img_height
#         box_width = w * img_width
#         box_height = h * img_height
#
#         x1 = int(x_center - box_width / 2)
#         y1 = int(y_center - box_height / 2)
#         return QRect(x1, y1, int(box_width), int(box_height))
#
#     def set_class(self, class_name):
#         self.current_class = class_name
#
#     def mousePressEvent(self, event):
#         if event.button() == Qt.LeftButton:
#             pos = event.pos()
#             self.selected_box_index = self.get_box_at_point(pos)
#             self.dragging = False
#             self.resizing = False
#
#             if self.selected_box_index is not None:
#                 rect, _ = self.boxes[self.selected_box_index]
#                 if self.is_near_corner(rect, pos):
#                     self.resizing = True
#                 else:
#                     self.dragging = True
#                     self.start_drag_point = pos
#             else:
#                 # Start drawing new box
#                 self.drawing = True
#                 self.start_point = pos
#                 self.current_box = QRect(self.start_point, self.start_point)
#             self.update()
#
#     def mouseMoveEvent(self, event):
#         pos = event.pos()
#         if self.drawing:
#             self.current_box = QRect(self.start_point, pos).normalized()
#             self.update()
#         elif self.dragging and self.selected_box_index is not None:
#             dx = pos.x() - self.start_drag_point.x()
#             dy = pos.y() - self.start_drag_point.y()
#             rect, label = self.boxes[self.selected_box_index]
#             moved_rect = QRect(rect.topLeft() + QPoint(dx, dy), rect.size())
#             self.boxes[self.selected_box_index] = (moved_rect, label)
#             self.start_drag_point = pos
#             self.update()
#         elif self.resizing and self.selected_box_index is not None:
#             rect, label = self.boxes[self.selected_box_index]
#             rect.setBottomRight(pos)
#             self.boxes[self.selected_box_index] = (rect.normalized(), label)
#             self.update()
#
#     def mouseReleaseEvent(self, event):
#         if self.drawing:
#             if self.current_box and self.current_box.width() > 10 and self.current_box.height() > 10:
#                 self.boxes.append((self.current_box.normalized(), self.current_class))
#             self.drawing = False
#             self.current_box = None
#         self.dragging = False
#         self.resizing = False
#         self.update()
#
#     def get_box_at_point(self, point):
#         for i, (rect, _) in enumerate(self.boxes):
#             if rect.contains(point):
#                 return i
#         return None
#
#     def is_near_corner(self, rect, point):
#         corner = rect.bottomRight()
#         return (abs(corner.x() - point.x()) <= self.resize_corner_threshold and
#                 abs(corner.y() - point.y()) <= self.resize_corner_threshold)
#
#     def paintEvent(self, event):
#         super().paintEvent(event)
#         if self.pixmap:
#             painter = QPainter(self)
#             for i, (rect, label) in enumerate(self.boxes):
#                 color = Qt.green if label == "ok" else Qt.red
#                 width = 3 if i == self.selected_box_index else 2
#                 pen = QPen(color, width)
#                 painter.setPen(pen)
#                 painter.drawRect(rect)
#                 painter.drawText(rect.topLeft() + QPoint(3, -3), label)
#
#             if self.current_box:
#                 pen = QPen(Qt.blue, 2, Qt.DashLine)
#                 painter.setPen(pen)
#                 painter.drawRect(self.current_box)
#
#     def keyPressEvent(self, event):
#         if event.key() == Qt.Key_Delete and self.selected_box_index is not None:
#             del self.boxes[self.selected_box_index]
#             self.selected_box_index = None
#             self.update()
#
#     def delete_last_box(self):
#         if self.boxes:
#             self.boxes.pop()
#             self.update()
#
#     def get_yolo_annotations(self, img_width, img_height):
#         yolo = []
#         for rect, label in self.boxes:
#             class_id = self.class_list.index(label) if label in self.class_list else 0
#             x_center = (rect.x() + rect.width() / 2) / img_width
#             y_center = (rect.y() + rect.height() / 2) / img_height
#             width = rect.width() / img_width
#             height = rect.height() / img_height
#             yolo.append(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}")
#         return yolo






# from PyQt5 import QtCore
# from PyQt5.QtWidgets import QLabel
# from PyQt5.QtGui import QPixmap, QPainter, QPen, QImage
# from PyQt5.QtCore import Qt, QRect
#
# class AnnotateLabel(QLabel):
#     def __init__(self):
#         super().__init__()
#         self.image_path = None
#         self.pixmap = None
#         self.boxes = []  # List of (QRect, class_name)
#         self.current_box = None
#         self.current_class = "ok"
#         self.class_list = ["ok", "notok"]
#         self.drawing = False
#         self.start_point = None
#         self.selected_box_index = -1
#         self.dragging = False
#         self.selected_box_index = None
#         self.start_drag_point = None
#         self.setMouseTracking(True)
#
#     def load_image(self, image_path):
#         import os
#
#         self.image_path = image_path
#         self.pixmap = QPixmap(image_path)
#         self.setPixmap(self.pixmap)
#         self.boxes = []
#
#         # Check for matching annotation file
#         label_path = image_path.replace(".jpg", ".txt").replace(".png", ".txt")
#         if os.path.exists(label_path):
#             self.load_annotations(label_path)
#
#         self.update()
#
#     def load_annotations(self, label_file):
#         self.boxes.clear()
#         with open(label_file, 'r') as f:
#             for line in f:
#                 parts = line.strip().split()
#                 if len(parts) == 5:
#                     class_id, x, y, w, h = parts
#                     class_id = int(class_id)
#                     label = self.class_list[class_id] if class_id < len(self.class_list) else "unknown"
#                     rect = self.yolo_to_qrect(float(x), float(y), float(w), float(h))
#                     self.boxes.append((rect, label))
#         self.update()
#
#     def yolo_to_qrect(self, x, y, w, h):
#         if not self.pixmap:
#             return QRect()
#
#         img_width = self.pixmap.width()
#         img_height = self.pixmap.height()
#
#         x_center = x * img_width
#         y_center = y * img_height
#         box_width = w * img_width
#         box_height = h * img_height
#
#         x1 = int(x_center - box_width / 2)
#         y1 = int(y_center - box_height / 2)
#         return QRect(x1, y1, int(box_width), int(box_height))
#
#     def set_class(self, class_name):
#         self.current_class = class_name
#
#     def mousePressEvent(self, event):
#         if event.button() == Qt.LeftButton:
#             pos = event.pos()
#             self.selected_box_index = None
#             self.dragging = False
#
#             # Check if clicked inside any existing box
#             for i, (rect, label) in enumerate(self.boxes):
#                 if rect.contains(pos):
#                     self.selected_box_index = i
#                     self.start_drag_point = pos
#                     self.dragging = True
#                     return  # No new box drawing
#
#             # Otherwise, start drawing a new box
#             self.drawing = True
#             self.start_point = pos
#             self.current_box = QRect(self.start_point, self.start_point)
#             self.update()
#
#     def mouseMoveEvent(self, event):
#         pos = event.pos()
#
#         if self.drawing:
#             self.current_box = QRect(self.start_point, pos).normalized()
#             self.update()
#
#         elif self.dragging and self.selected_box_index is not None:
#             dx = pos.x() - self.start_drag_point.x()
#             dy = pos.y() - self.start_drag_point.y()
#
#             rect, label = self.boxes[self.selected_box_index]
#             moved_rect = QRect(rect.topLeft() + QtCore.QPoint(dx, dy), rect.size())
#
#             self.boxes[self.selected_box_index] = (moved_rect, label)
#             self.start_drag_point = pos
#             self.update()
#
#     def mouseReleaseEvent(self, event):
#         if self.drawing:
#             if self.current_box and self.current_box.width() > 10 and self.current_box.height() > 10:
#                 self.boxes.append((self.current_box, self.current_class))
#             self.drawing = False
#             self.current_box = None
#             self.update()
#
#         elif self.dragging:
#             self.dragging = False
#             self.selected_box_index = None
#
#     def keyPressEvent(self, event):
#         if event.key() == Qt.Key_Delete and self.boxes:
#             self.boxes.pop()
#             self.update()
#
#     def delete_last_box(self):
#         if self.boxes:
#             self.boxes.pop()
#             self.update()
#
#
#     def paintEvent(self, event):
#         super().paintEvent(event)
#         if self.pixmap:
#             painter = QPainter(self)
#             for rect, label in self.boxes:
#                 pen = QPen(Qt.green if label == "ok" else Qt.red, 2)
#                 painter.setPen(pen)
#                 painter.drawRect(rect)
#                 painter.drawText(rect.topLeft(), label)
#
#             if self.current_box:
#                 pen = QPen(Qt.blue, 2, Qt.DashLine)
#                 painter.setPen(pen)
#                 painter.drawRect(self.current_box)
#
#     def get_yolo_annotations(self, img_width, img_height):
#         yolo = []
#         for rect, label in self.boxes:
#             class_id = 0 if label == "ok" else 1
#             x_center = (rect.x() + rect.width() / 2) / img_width
#             y_center = (rect.y() + rect.height() / 2) / img_height
#             width = rect.width() / img_width
#             height = rect.height() / img_height
#             yolo.append(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}")
#         return yolo
#
