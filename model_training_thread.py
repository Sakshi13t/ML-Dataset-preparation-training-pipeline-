from PyQt5.QtCore import QThread, pyqtSignal
import sys, os, shutil, yaml
from datetime import datetime
from ultralytics import YOLO


class ModelTrainingThread(QThread):
    log = pyqtSignal(str)
    progress = pyqtSignal(int, int)  # current_epoch, total_epochs
    training_finished = pyqtSignal(str)
    training_stopped = pyqtSignal()

    def __init__(self, image_dir, label_dir, model_path, split, epochs, batch, img_size,
                 augment, device="cpu", freeze=0, patience=20):
        super().__init__()
        self.image_dir = image_dir
        self.label_dir = label_dir
        self.model_path = model_path
        self.split = split
        self.epochs = epochs
        self.batch = batch
        self.img_size = img_size
        self.augment = augment
        self.device = device
        self.freeze = freeze
        self.patience = patience
        self._stop_requested = False  # flag for manual stop

    # === Graceful stop support ===
    def stop(self):
        """Signal the thread to stop after the current epoch."""
        self._stop_requested = True
        self.log.emit("⚠️ Stop requested... finishing current epoch.")

    def run(self):
        try:
            self.log.emit("🚀 Preparing training...")
            self.log.emit("Preparing dataset...")

            # === Create dataset split directories ===
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_dir = os.path.join("training_runs", f"run_{timestamp}")
            os.makedirs(os.path.join(base_dir, "images", "train"), exist_ok=True)
            os.makedirs(os.path.join(base_dir, "images", "val"), exist_ok=True)
            os.makedirs(os.path.join(base_dir, "labels", "train"), exist_ok=True)
            os.makedirs(os.path.join(base_dir, "labels", "val"), exist_ok=True)

            img_files = sorted([f for f in os.listdir(self.image_dir) if f.lower().endswith(('.jpg', '.png'))])
            split_idx = int(len(img_files) * self.split)
            train_imgs, val_imgs = img_files[:split_idx], img_files[split_idx:]

            for img in train_imgs:
                shutil.copy(os.path.join(self.image_dir, img), os.path.join(base_dir, "images", "train", img))
                label_name = img.rsplit(".", 1)[0] + ".txt"
                shutil.copy(os.path.join(self.label_dir, label_name),
                            os.path.join(base_dir, "labels", "train", label_name))

            for img in val_imgs:
                shutil.copy(os.path.join(self.image_dir, img), os.path.join(base_dir, "images", "val", img))
                label_name = img.rsplit(".", 1)[0] + ".txt"
                shutil.copy(os.path.join(self.label_dir, label_name),
                            os.path.join(base_dir, "labels", "val", label_name))

            # === Write YOLO data.yaml ===
            data_yaml = {
                'train': os.path.abspath(os.path.join(base_dir, "images", "train")).replace('\\', '/'),
                'val': os.path.abspath(os.path.join(base_dir, "images", "val")).replace('\\', '/'),
                'nc': 2,
                'names': ['ok', 'notok']
            }
            yaml_path = os.path.join(base_dir, "data.yaml")
            with open(yaml_path, "w") as f:
                yaml.dump(data_yaml, f, default_flow_style=False)

            self.log.emit("🚀 Training started...")

            # === Load model ===
            model = YOLO(self.model_path)

            # === Callback for per-epoch updates ===
            def on_epoch_end(trainer):
                current = trainer.epoch + 1
                total = trainer.epochs
                metrics = trainer.metrics or {}
                loss = metrics.get("loss", 0)
                map50 = metrics.get("metrics/mAP50(B)", 0)

                # Log metrics
                self.log.emit(f"✅ Epoch {current}/{total} — Loss: {loss:.4f}, mAP50: {map50:.4f}")
                self.progress.emit(current, total)

                # Manual stop handling
                if self._stop_requested:
                    trainer.stop_training = True
                    self.log.emit("⛔ Stop requested. Finishing current epoch...")

            # === Register callback properly (new API) ===
            model.add_callback("on_train_epoch_end", on_epoch_end)

            # === Start training ===
            results = model.train(
                data=yaml_path,
                epochs=self.epochs,
                imgsz=self.img_size,
                batch=self.batch,
                augment=self.augment,
                save=True,
                device=self.device,
                freeze=self.freeze,
                patience=self.patience
            )

            # === Training finished ===
            best_model_path = os.path.join(results.save_dir, "weights", "best.pt")
            self.log.emit("🎉 Training completed successfully.")
            self.training_finished.emit(best_model_path)

        except Exception as e:
            self.log.emit(f"❌ Error during training: {str(e)}")


# from PyQt5.QtCore import QThread, pyqtSignal
# import sys, os, shutil, yaml
# from datetime import datetime
# from ultralytics import YOLO
#
# class ModelTrainingThread(QThread):
#     log = pyqtSignal(str)
#     training_finished = pyqtSignal(str)
#
#     def __init__(self, image_dir, label_dir, model_path, split, epochs, batch, img_size,
#                  augment, device="cpu", freeze=0, patience=20):
#         super().__init__()
#         self.image_dir = image_dir
#         self.label_dir = label_dir
#         self.model_path = model_path
#         self.split = split
#         self.epochs = epochs
#         self.batch = batch
#         self.img_size = img_size
#         self.augment = augment
#         self.device = device
#         self.freeze = freeze
#         self.patience = patience
#
#     def run(self):
#         try:
#             # === Step 1: Dataset Preparation ===
#             self.log.emit("Preparing dataset...")
#
#             timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#             base_dir = os.path.join("training_runs", f"run_{timestamp}")
#             os.makedirs(os.path.join(base_dir, "images", "train"), exist_ok=True)
#             os.makedirs(os.path.join(base_dir, "images", "val"), exist_ok=True)
#             os.makedirs(os.path.join(base_dir, "labels", "train"), exist_ok=True)
#             os.makedirs(os.path.join(base_dir, "labels", "val"), exist_ok=True)
#
#             img_files = sorted([f for f in os.listdir(self.image_dir) if f.lower().endswith(('.jpg', '.png'))])
#             split_idx = int(len(img_files) * self.split)
#             train_imgs, val_imgs = img_files[:split_idx], img_files[split_idx:]
#
#             for img in train_imgs:
#                 shutil.copy(os.path.join(self.image_dir, img), os.path.join(base_dir, "images", "train", img))
#                 label_name = img.rsplit(".", 1)[0] + ".txt"
#                 shutil.copy(os.path.join(self.label_dir, label_name), os.path.join(base_dir, "labels", "train", label_name))
#
#             for img in val_imgs:
#                 shutil.copy(os.path.join(self.image_dir, img), os.path.join(base_dir, "images", "val", img))
#                 label_name = img.rsplit(".", 1)[0] + ".txt"
#                 shutil.copy(os.path.join(self.label_dir, label_name), os.path.join(base_dir, "labels", "val", label_name))
#
#             # === Step 2: Write data.yaml ===
#             data_yaml = {
#                 'train': os.path.abspath(os.path.join(base_dir, "images", "train")).replace('\\', '/'),
#                 'val': os.path.abspath(os.path.join(base_dir, "images", "val")).replace('\\', '/'),
#                 'nc': 2,
#                 'names': ['ok', 'notok']
#             }
#             yaml_path = os.path.join(base_dir, "data.yaml")
#             with open(yaml_path, "w") as f:
#                 yaml.dump(data_yaml, f, default_flow_style=False)
#
#             # === Step 3: Start Training ===
#             self.log.emit("Training started... (see console for detailed logs)")
#             model = YOLO(self.model_path)
#
#             # NOTE: No redirect of stdout here → YOLO logs go directly to console
#             results = model.train(
#                 data=yaml_path,
#                 epochs=self.epochs,
#                 imgsz=self.img_size,
#                 batch=self.batch,
#                 augment=self.augment,
#                 save=True,
#                 device=self.device,
#                 freeze=self.freeze,
#                 patience=self.patience
#             )
#
#             # === Step 4: Wrap Up ===
#             best_model_path = os.path.join(results.save_dir, "weights", "best.pt")
#             self.log.emit("Training completed.")
#             self.training_finished.emit(best_model_path)
#
#         except Exception as e:
#             self.log.emit(f"Error during training: {str(e)}")
