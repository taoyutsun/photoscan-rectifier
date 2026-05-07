from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from pathlib import Path

import cv2
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .. import image_io, project_io
from ..detector import DetectionResult
from ..enhancer import apply_enhancement, preset_settings
from ..models import DetectionStatus, ExportSettings, ImageItem, ImageSettings, Project
from ..rectifier import rectify_path
from ..workers import DetectWorker, ExportWorker
from .control_panel import ControlPanel
from .image_viewer import ImageViewer
from .thumbnail_list import ThumbnailList


def pil_to_pixmap(image: Image.Image) -> QPixmap:
    image = image.convert("RGB")
    data = image.tobytes("raw", "RGB")
    qimage = QImage(data, image.width, image.height, image.width * 3, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(qimage)


def cv_to_pixmap(image) -> QPixmap:
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    h, w, channels = rgb.shape
    qimage = QImage(rgb.data, w, h, channels * w, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(qimage)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.project = Project()
        self.detect_worker: DetectWorker | None = None
        self.export_worker: ExportWorker | None = None
        self._loading_controls = False
        self._updating_preview = False
        self._pending_thumbnail_row: int | None = None
        self.setWindowTitle("PhotoScan Rectifier - 照片掃描校正器")
        self.resize(1420, 880)
        self.setAcceptDrops(True)

        self.thumbnail_list = ThumbnailList()
        self.viewer = ImageViewer()
        self.controls = ControlPanel()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.status_label = QLabel("拖放圖片或資料夾到視窗，或使用右側按鈕加入。")

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.thumbnail_list)
        splitter.addWidget(self.viewer)
        splitter.addWidget(self.controls)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([260, 850, 330])

        bottom = QHBoxLayout()
        bottom.addWidget(self.progress, 1)
        bottom.addWidget(self.status_label, 2)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(10)
        layout.addWidget(self._build_header())
        layout.addWidget(splitter, 1)
        layout.addLayout(bottom)
        self.setCentralWidget(central)

        self._apply_styles()
        self._connect_signals()
        self._install_shortcuts()

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("Header")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        title = QLabel("PhotoScan Rectifier")
        title.setObjectName("AppTitle")
        subtitle = QLabel("照片掃描校正器")
        subtitle.setObjectName("AppSubtitle")
        badge = QLabel("本機處理")
        badge.setObjectName("LocalBadge")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addStretch()
        layout.addWidget(badge)
        return header

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #1f2329;
                color: #edf2f7;
                font-family: "Microsoft JhengHei UI", "Segoe UI", sans-serif;
                font-size: 12px;
            }
            QFrame#Header {
                background: #252a31;
                border: 1px solid #343b45;
                border-radius: 8px;
            }
            QLabel#AppTitle {
                color: #f8fafc;
                font-size: 20px;
                font-weight: 700;
            }
            QLabel#AppSubtitle {
                color: #b8c2d0;
                font-size: 13px;
                padding-left: 6px;
            }
            QLabel#LocalBadge {
                color: #9cebdc;
                background: #163b39;
                border: 1px solid #2c726e;
                border-radius: 8px;
                padding: 4px 10px;
                font-weight: 600;
            }
            QSplitter::handle {
                background: #2b3139;
                width: 5px;
            }
            QListWidget {
                background: #171b20;
                border: 1px solid #343b45;
                border-radius: 8px;
                padding: 6px;
            }
            QListWidget::item {
                background: #232931;
                border: 1px solid #343b45;
                border-radius: 7px;
                padding: 7px;
                margin: 2px;
            }
            QListWidget::item:selected {
                background: #1d3f58;
                border: 1px solid #3aa1d8;
            }
            QGroupBox {
                background: #252a31;
                border: 1px solid #363d48;
                border-radius: 8px;
                margin-top: 10px;
                padding: 12px 8px 8px 8px;
                font-weight: 700;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #f3f6fb;
            }
            QPushButton {
                background: #303844;
                border: 1px solid #46515f;
                border-radius: 7px;
                color: #f8fafc;
                padding: 7px 10px;
            }
            QPushButton:hover {
                background: #3a4655;
                border-color: #5b697b;
            }
            QPushButton:pressed {
                background: #1f78a6;
                border-color: #58b4e5;
            }
            QComboBox, QLineEdit, QSpinBox {
                background: #171b20;
                border: 1px solid #3e4652;
                border-radius: 6px;
                color: #f3f6fb;
                padding: 5px 7px;
            }
            QScrollArea {
                border: none;
            }
            QProgressBar {
                background: #171b20;
                border: 1px solid #343b45;
                border-radius: 6px;
                text-align: center;
                height: 18px;
            }
            QProgressBar::chunk {
                background: #28b6a8;
                border-radius: 5px;
            }
            """
        )

    def _connect_signals(self) -> None:
        self.thumbnail_list.currentRowChanged.connect(self._on_current_row_changed)
        self.viewer.corners_changed.connect(self._on_viewer_corners_changed)
        self.viewer.corners_edit_finished.connect(self._on_viewer_corners_committed)
        self.controls.add_images_requested.connect(self.add_images_dialog)
        self.controls.add_folder_requested.connect(self.add_folder_dialog)
        self.controls.clear_requested.connect(self.clear_project)
        self.controls.save_requested.connect(self.save_project)
        self.controls.open_requested.connect(self.open_project)
        self.controls.export_requested.connect(self.export_dialog)
        self.controls.detect_current_requested.connect(self.detect_current)
        self.controls.detect_all_requested.connect(self.detect_all)
        self.controls.cancel_requested.connect(self.cancel_workers)
        self.controls.delete_current_requested.connect(self.delete_current)
        self.controls.move_up_requested.connect(self.move_current_up)
        self.controls.move_down_requested.connect(self.move_current_down)
        self.controls.sort_filename_requested.connect(self.sort_by_filename)
        self.controls.sort_exif_requested.connect(self.sort_by_exif)
        self.controls.preview_mode_changed.connect(lambda *_: self.update_preview())
        self.controls.preset_changed.connect(self._on_preset_changed)
        self.controls.image_settings_changed.connect(self._on_image_settings_changed)
        self.controls.export_settings_changed.connect(self._on_export_settings_changed)
        self.controls.reset_corners_requested.connect(self.reset_current_corners)
        self.controls.apply_corners_next_requested.connect(self.apply_corners_next)
        self.controls.apply_corners_selected_requested.connect(self.apply_corners_selected)
        self.controls.apply_corners_all_requested.connect(self.apply_corners_all)
        self.controls.apply_image_settings_all_requested.connect(self.apply_image_settings_all)
        self.controls.apply_image_settings_selected_requested.connect(self.apply_image_settings_selected)

    def _install_shortcuts(self) -> None:
        shortcuts = {
            "A": self.detect_current,
            "B": self.detect_all,
            "R": self.detect_current,
            "Left": self.previous_image,
            "Right": self.next_image,
            "Delete": self.delete_current,
            "Space": self.toggle_preview_mode,
            "Ctrl+S": self.save_project,
            "Ctrl+O": self.open_project,
            "Ctrl+E": self.export_dialog,
            "Ctrl+-": self.viewer.zoom_out,
            "Ctrl+0": self.viewer.fit_to_window,
        }
        for key, callback in shortcuts.items():
            QShortcut(QKeySequence(key), self, activated=callback)
        QShortcut(QKeySequence("Ctrl++"), self, activated=self.viewer.zoom_in)
        QShortcut(QKeySequence("Ctrl+="), self, activated=self.viewer.zoom_in)

    def current_index(self) -> int:
        row = self.thumbnail_list.currentRow()
        return row if 0 <= row < len(self.project.items) else -1

    def current_item(self) -> ImageItem | None:
        index = self.current_index()
        if index < 0:
            return None
        return self.project.items[index]

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)
        self.statusBar().showMessage(text, 5000)

    def add_images_dialog(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "加入圖片",
            "",
            "Images (*.jpg *.jpeg *.png *.webp)",
        )
        if paths:
            self.add_paths(paths)

    def add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "加入資料夾")
        if folder:
            self.add_paths([folder])

    def add_paths(self, paths: list[str]) -> None:
        image_paths = image_io.collect_image_paths(paths)
        existing = {str(Path(item.path).resolve()).lower() for item in self.project.items}
        added = 0
        for path in image_paths:
            resolved = str(Path(path).resolve())
            if resolved.lower() in existing:
                continue
            item = ImageItem(path=resolved, order=len(self.project.items))
            try:
                item.thumbnail_path = image_io.create_thumbnail(resolved)
            except Exception as exc:
                item.error = str(exc)
                item.status = DetectionStatus.ERROR
            self.project.items.append(item)
            existing.add(resolved.lower())
            added += 1
        if added:
            self.sort_by_filename(keep_selection=False)
            self.thumbnail_list.rebuild(self.project.items)
            if self.thumbnail_list.currentRow() < 0 and self.project.items:
                self.thumbnail_list.setCurrentRow(0)
            self.set_status(f"已加入 {added} 張照片。")
        else:
            self.set_status("沒有找到新的支援圖片。")

    def clear_project(self) -> None:
        if not self.project.items:
            return
        answer = QMessageBox.question(self, "清空專案", "確定要清空目前專案嗎？")
        if answer != QMessageBox.Yes:
            return
        self.project = Project()
        self.thumbnail_list.clear()
        self.viewer.clear_view()
        self.progress.setValue(0)
        self.controls.set_export_settings(self.project.export_settings)
        self.set_status("專案已清空。")

    def sort_by_filename(self, keep_selection: bool = True) -> None:
        selected_id = self.current_item().id if keep_selection and self.current_item() else None
        self.project.items.sort(key=lambda item: Path(item.path).name.lower())
        self.project.sort_mode = "filename"
        self.project.reorder()
        self.thumbnail_list.rebuild(self.project.items)
        self._restore_selection(selected_id)
        self.set_status("已依檔名排序。")

    def sort_by_exif(self) -> None:
        selected_id = self.current_item().id if self.current_item() else None

        def sort_key(item: ImageItem):
            captured = image_io.get_exif_datetime(item.path)
            return (captured is None, captured or datetime.max, Path(item.path).name.lower())

        self.project.items.sort(key=sort_key)
        self.project.sort_mode = "exif_datetime"
        self.project.reorder()
        self.thumbnail_list.rebuild(self.project.items)
        self._restore_selection(selected_id)
        self.set_status("已依 EXIF 拍攝時間排序；沒有拍攝時間的照片排在後面。")

    def _restore_selection(self, selected_id: str | None) -> None:
        if not self.project.items:
            return
        if selected_id:
            for index, item in enumerate(self.project.items):
                if item.id == selected_id:
                    self.thumbnail_list.setCurrentRow(index)
                    return
        self.thumbnail_list.setCurrentRow(0)

    def _on_current_row_changed(self, row: int) -> None:
        item = self.current_item()
        self._loading_controls = True
        if item:
            self.controls.set_image_settings(item.image_settings)
        self._loading_controls = False
        self.update_preview()

    def update_preview(self) -> None:
        if self._updating_preview:
            return
        item = self.current_item()
        if not item:
            self.viewer.clear_view()
            return
        self._updating_preview = True
        try:
            if self.controls.preview_combo.currentText() == "校正後照片":
                rendered = rectify_path(
                    item.path,
                    item.corners,
                    ratio_name=self.project.export_settings.output_ratio,
                    output_width="1920",
                    custom_width=1920,
                    custom_ratio=(
                        self.project.export_settings.custom_ratio_width,
                        self.project.export_settings.custom_ratio_height,
                    ),
                )
                rendered = apply_enhancement(rendered, item.image_settings)
                pixmap = cv_to_pixmap(rendered)
                self.viewer.set_pixmap(pixmap, show_handles=False)
            else:
                image, original_size = image_io.load_preview_pil(item.path)
                pixmap = pil_to_pixmap(image)
                self.viewer.set_pixmap(pixmap, original_size=original_size, corners=item.corners, show_handles=True)
            self.set_status(f"目前頁：{item.name}")
        except Exception as exc:
            item.status = DetectionStatus.ERROR
            item.error = str(exc)
            self.refresh_thumbnail_row(self.current_index())
            self.viewer.clear_view()
            self.set_status(f"預覽失敗：{exc}")
        finally:
            self._updating_preview = False

    def refresh_thumbnail_row(self, row: int) -> None:
        if 0 <= row < len(self.project.items):
            self.thumbnail_list.update_row(row, self.project.items[row])

    def detect_current(self) -> None:
        index = self.current_index()
        if index >= 0:
            self._start_detection([index])

    def detect_all(self) -> None:
        if self.project.items:
            self._start_detection(list(range(len(self.project.items))))

    def _start_detection(self, indices: list[int]) -> None:
        if self.detect_worker and self.detect_worker.isRunning():
            QMessageBox.information(self, "處理中", "批次偵測仍在進行中。")
            return
        indexed_items = [(index, self.project.items[index]) for index in indices]
        self.detect_worker = DetectWorker(indexed_items, self.project.preset)
        self.detect_worker.progress.connect(self._on_worker_progress)
        self.detect_worker.item_result.connect(self._on_detection_result)
        self.detect_worker.finished_summary.connect(self._on_detection_finished)
        self.progress.setValue(0)
        self.detect_worker.start()
        self.set_status("開始自動偵測。")

    def _on_detection_result(self, index: int, result: object) -> None:
        item = self.project.items[index]
        if isinstance(result, DetectionResult):
            item.corners = result.corners
            item.confidence = result.confidence
            item.status = result.status
            item.error = result.message or None
        elif isinstance(result, Exception):
            item.status = DetectionStatus.ERROR
            item.confidence = 0
            item.error = str(result)
        self.refresh_thumbnail_row(index)
        if index == self.current_index():
            self.update_preview()

    def _on_detection_finished(self, done: int, failed: int) -> None:
        self.set_status(f"偵測完成：成功處理 {done} 張，錯誤 {failed} 張。")

    def _on_worker_progress(self, current: int, total: int, message: str) -> None:
        percent = 0 if total <= 0 else int(current / total * 100)
        self.progress.setValue(percent)
        self.status_label.setText(message)

    def _on_viewer_corners_changed(self, corners: list[list[float]]) -> None:
        item = self.current_item()
        if not item:
            return
        item.corners = corners
        item.status = DetectionStatus.MANUAL
        item.confidence = 100
        item.error = None
        self._pending_thumbnail_row = self.current_index()
        self.status_label.setText("角點已更新；放開滑鼠後會更新頁面狀態。")

    def _on_viewer_corners_committed(self, corners: list[list[float]]) -> None:
        self._on_viewer_corners_changed(corners)
        row = self._pending_thumbnail_row
        if row is not None:
            self.refresh_thumbnail_row(row)
        self._pending_thumbnail_row = None
        self.set_status("手動修正已套用；切換到校正後照片可確認結果。")

    def reset_current_corners(self) -> None:
        item = self.current_item()
        if not item:
            return
        item.corners = None
        item.confidence = None
        item.status = DetectionStatus.PENDING
        item.error = None
        self.refresh_thumbnail_row(self.current_index())
        self.update_preview()

    def _copy_current_corners_to(self, indices: list[int]) -> None:
        source = self.current_item()
        if not source or not source.corners:
            QMessageBox.information(self, "沒有角點", "目前頁沒有可套用的角點。")
            return
        for index in indices:
            if 0 <= index < len(self.project.items):
                self.project.items[index].corners = deepcopy(source.corners)
                self.project.items[index].status = DetectionStatus.MANUAL
                self.project.items[index].confidence = 100
                self.project.items[index].error = None
                self.refresh_thumbnail_row(index)
        self.update_preview()
        self.set_status(f"已套用角點到 {len(indices)} 張。")

    def apply_corners_next(self) -> None:
        index = self.current_index()
        if index >= 0:
            self._copy_current_corners_to(list(range(index + 1, len(self.project.items))))

    def apply_corners_selected(self) -> None:
        self._copy_current_corners_to(self.thumbnail_list.selected_rows())

    def apply_corners_all(self) -> None:
        self._copy_current_corners_to(list(range(len(self.project.items))))

    def _on_image_settings_changed(self, settings: ImageSettings) -> None:
        if self._loading_controls:
            return
        item = self.current_item()
        if not item:
            return
        item.image_settings = settings
        if self.controls.preview_combo.currentText() == "校正後照片":
            self.update_preview()

    def apply_image_settings_selected(self) -> None:
        settings = deepcopy(self.controls.current_image_settings())
        rows = self.thumbnail_list.selected_rows()
        for row in rows:
            self.project.items[row].image_settings = deepcopy(settings)
        self.set_status(f"已套用影像設定到 {len(rows)} 張。")
        self.update_preview()

    def apply_image_settings_all(self) -> None:
        settings = deepcopy(self.controls.current_image_settings())
        for item in self.project.items:
            item.image_settings = deepcopy(settings)
        self.set_status(f"已套用影像設定到全部 {len(self.project.items)} 張。")
        self.update_preview()

    def _on_export_settings_changed(self, settings: ExportSettings) -> None:
        if self._loading_controls:
            return
        self.project.export_settings = settings
        if self.controls.preview_combo.currentText() == "校正後照片":
            self.update_preview()

    def _on_preset_changed(self, preset: str) -> None:
        self.project.preset = preset
        self._loading_controls = True
        if preset == "投影片 / 投影幕":
            self.controls.ratio_combo.setCurrentText("16:9")
            if self.controls.prefix_edit.text().strip() in {"page", ""}:
                self.controls.prefix_edit.setText("slide")
        elif preset == "紙本文件":
            self.controls.ratio_combo.setCurrentText("A4 portrait")
            if self.controls.prefix_edit.text().strip() in {"slide", ""}:
                self.controls.prefix_edit.setText("page")
        else:
            self.controls.ratio_combo.setCurrentText("Auto")
            if self.controls.prefix_edit.text().strip() in {"slide", ""}:
                self.controls.prefix_edit.setText("page")
        self.project.export_settings = self.controls.current_export_settings()
        self.controls.set_image_settings(preset_settings(preset))
        self._loading_controls = False
        self._on_image_settings_changed(self.controls.current_image_settings())
        self.update_preview()

    def save_project(self) -> None:
        if not self.project.project_path:
            path, _ = QFileDialog.getSaveFileName(self, "儲存專案", "", "PhotoScan Rectifier Project (*.psrproj)")
            if not path:
                return
        else:
            path = self.project.project_path
        try:
            self.project.export_settings = self.controls.current_export_settings()
            project_io.save_project(self.project, path)
            self.set_status(f"專案已儲存：{path}")
        except Exception as exc:
            QMessageBox.critical(self, "儲存失敗", str(exc))

    def open_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "開啟專案", "", "PhotoScan Rectifier Project (*.psrproj);;JSON (*.json)")
        if not path:
            return
        try:
            self.project = project_io.load_project(path)
            for item in self.project.items:
                try:
                    item.thumbnail_path = image_io.create_thumbnail(item.path)
                except Exception as exc:
                    item.status = DetectionStatus.ERROR
                    item.error = str(exc)
            self._loading_controls = True
            self.controls.preset_combo.setCurrentText(self.project.preset)
            self.controls.set_export_settings(self.project.export_settings)
            self._loading_controls = False
            self.thumbnail_list.rebuild(self.project.items)
            if self.project.items:
                self.thumbnail_list.setCurrentRow(0)
            missing = project_io.missing_image_paths(self.project)
            if missing:
                QMessageBox.warning(self, "找不到部分原始圖片", "有部分原始圖片路徑失效，請將照片放回原路徑後再處理。")
            self.set_status(f"已開啟專案：{path}")
        except Exception as exc:
            QMessageBox.critical(self, "開啟失敗", str(exc))

    def export_dialog(self) -> None:
        if not self.project.items:
            QMessageBox.information(self, "沒有照片", "請先加入照片。")
            return
        red_items = [item for item in self.project.items if item.status in {DetectionStatus.FAILED, DetectionStatus.ERROR}]
        if red_items:
            answer = QMessageBox.question(
                self,
                "仍有需要檢查的頁面",
                f"目前有 {len(red_items)} 張需要檢查或修正。仍要繼續匯出嗎？",
            )
            if answer != QMessageBox.Yes:
                return
        folder = QFileDialog.getExistingDirectory(self, "選擇輸出資料夾")
        if not folder:
            return
        if self.export_worker and self.export_worker.isRunning():
            QMessageBox.information(self, "處理中", "匯出仍在進行中。")
            return
        self.project.export_settings = self.controls.current_export_settings()
        self.export_worker = ExportWorker(self.project, folder)
        self.export_worker.progress.connect(self._on_worker_progress)
        self.export_worker.finished_result.connect(self._on_export_finished)
        self.export_worker.failed_message.connect(lambda msg: QMessageBox.critical(self, "匯出失敗", msg))
        self.progress.setValue(0)
        self.export_worker.start()
        self.set_status("開始匯出。")

    def _on_export_finished(self, result: object) -> None:
        pdf_path = getattr(result, "pdf_path", None)
        image_count = getattr(result, "image_count", 0)
        failed = getattr(result, "failed", [])
        canceled = getattr(result, "canceled", False)
        title = "匯出已取消" if canceled else "匯出完成"
        lines = [f"成功匯出圖片：{image_count} 張"]
        if pdf_path:
            lines.append(f"PDF：{pdf_path}")
        if failed:
            lines.append(f"失敗頁面：{len(failed)} 張")
        QMessageBox.information(self, title, "\n".join(lines))
        self.thumbnail_list.rebuild(self.project.items)
        self.update_preview()
        self.set_status(title)

    def cancel_workers(self) -> None:
        canceled = False
        if self.detect_worker and self.detect_worker.isRunning():
            self.detect_worker.cancel()
            canceled = True
        if self.export_worker and self.export_worker.isRunning():
            self.export_worker.cancel()
            canceled = True
        self.set_status("已要求取消批次處理。" if canceled else "目前沒有批次處理。")

    def delete_current(self) -> None:
        index = self.current_index()
        if index < 0:
            return
        del self.project.items[index]
        self.project.reorder()
        self.thumbnail_list.rebuild(self.project.items)
        if self.project.items:
            self.thumbnail_list.setCurrentRow(min(index, len(self.project.items) - 1))
        else:
            self.viewer.clear_view()
        self.set_status("已刪除目前頁。")

    def move_current_up(self) -> None:
        index = self.current_index()
        if index <= 0:
            return
        self.project.items[index - 1], self.project.items[index] = self.project.items[index], self.project.items[index - 1]
        self.project.reorder()
        self.thumbnail_list.rebuild(self.project.items)
        self.thumbnail_list.setCurrentRow(index - 1)

    def move_current_down(self) -> None:
        index = self.current_index()
        if index < 0 or index >= len(self.project.items) - 1:
            return
        self.project.items[index + 1], self.project.items[index] = self.project.items[index], self.project.items[index + 1]
        self.project.reorder()
        self.thumbnail_list.rebuild(self.project.items)
        self.thumbnail_list.setCurrentRow(index + 1)

    def previous_image(self) -> None:
        row = self.current_index()
        if row > 0:
            self.thumbnail_list.setCurrentRow(row - 1)

    def next_image(self) -> None:
        row = self.current_index()
        if row < len(self.project.items) - 1:
            self.thumbnail_list.setCurrentRow(row + 1)

    def toggle_preview_mode(self) -> None:
        combo = self.controls.preview_combo
        combo.setCurrentIndex(1 if combo.currentIndex() == 0 else 0)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.add_paths(paths)
            event.acceptProposedAction()
