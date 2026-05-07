from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from .detector import detect_document
from .exporter import ExportResult, export_project
from .models import ImageItem, Project


class DetectWorker(QThread):
    progress = Signal(int, int, str)
    item_result = Signal(int, object)
    finished_summary = Signal(int, int)

    def __init__(self, indexed_items: list[tuple[int, ImageItem]], preset: str) -> None:
        super().__init__()
        self.indexed_items = indexed_items
        self.preset = preset
        self._canceled = False

    def cancel(self) -> None:
        self._canceled = True

    def run(self) -> None:
        total = len(self.indexed_items)
        done = 0
        failed = 0
        for offset, (index, item) in enumerate(self.indexed_items, start=1):
            if self._canceled:
                break
            self.progress.emit(offset - 1, total, f"偵測第 {offset} / {total} 張")
            try:
                result = detect_document(item.path, preset=self.preset)
                self.item_result.emit(index, result)
                done += 1
            except Exception as exc:
                failed += 1
                self.item_result.emit(index, exc)
        self.progress.emit(done + failed, total, "偵測完成" if not self._canceled else "偵測已取消")
        self.finished_summary.emit(done, failed)


class ExportWorker(QThread):
    progress = Signal(int, int, str)
    finished_result = Signal(object)
    failed_message = Signal(str)

    def __init__(self, project: Project, output_dir: str) -> None:
        super().__init__()
        self.project = project
        self.output_dir = output_dir
        self._canceled = False

    def cancel(self) -> None:
        self._canceled = True

    def _progress(self, current: int, total: int, message: str) -> None:
        self.progress.emit(current, total, message)

    def run(self) -> None:
        try:
            result: ExportResult = export_project(
                self.project,
                self.output_dir,
                progress_callback=self._progress,
                should_cancel=lambda: self._canceled,
            )
            self.finished_result.emit(result)
        except Exception as exc:
            self.failed_message.emit(str(exc))
