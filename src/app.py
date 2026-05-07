from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PhotoScan Rectifier")
    app.setOrganizationName("LocalTools")
    window = MainWindow()
    window.show()
    return app.exec()
