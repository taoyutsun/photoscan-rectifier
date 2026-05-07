from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt

from ..app_meta import APP_TITLE, AUTHOR_FACEBOOK_URL, AUTHOR_NAME, AUTHOR_REPO_URL, AUTHOR_WEBSITE_URL, LICENSE_NAME
from ..models import ASPECT_RATIOS, FILTERS, PRESETS, ExportSettings, ImageSettings


class NoWheelSlider(QSlider):
    def wheelEvent(self, event) -> None:
        event.ignore()


class NoWheelComboBox(QComboBox):
    def wheelEvent(self, event) -> None:
        event.ignore()


class NoWheelSpinBox(QSpinBox):
    def wheelEvent(self, event) -> None:
        event.ignore()


class LabeledSlider(QWidget):
    value_changed = Signal(int)

    def __init__(self, label: str, minimum: int = -50, maximum: int = 50) -> None:
        super().__init__()
        self.slider = NoWheelSlider(Qt.Horizontal)
        self.slider.setToolTip("拖曳滑桿調整；滑鼠滾輪會捲動右側面板。")
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(0)
        self.value_label = QLabel("0")
        self.value_label.setMinimumWidth(34)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel(label))
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.value_label)
        self.slider.valueChanged.connect(self._on_change)

    def _on_change(self, value: int) -> None:
        self.value_label.setText(str(value))
        self.value_changed.emit(value)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, value: int) -> None:
        self.slider.setValue(value)


class ControlPanel(QScrollArea):
    add_images_requested = Signal()
    add_folder_requested = Signal()
    clear_requested = Signal()
    save_requested = Signal()
    open_requested = Signal()
    export_requested = Signal()
    detect_current_requested = Signal()
    detect_all_requested = Signal()
    cancel_requested = Signal()
    delete_current_requested = Signal()
    move_up_requested = Signal()
    move_down_requested = Signal()
    sort_filename_requested = Signal()
    sort_exif_requested = Signal()
    preview_mode_changed = Signal(str)
    preset_changed = Signal(str)
    image_settings_changed = Signal(object)
    export_settings_changed = Signal(object)
    reset_corners_requested = Signal()
    apply_corners_next_requested = Signal()
    apply_corners_selected_requested = Signal()
    apply_corners_all_requested = Signal()
    apply_image_settings_all_requested = Signal()
    apply_image_settings_selected_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setMinimumWidth(310)
        root = QWidget()
        self.setWidget(root)
        layout = QVBoxLayout(root)

        import_box = QGroupBox("匯入 / 專案")
        import_layout = QVBoxLayout(import_box)
        self.add_images_btn = QPushButton("加入圖片")
        self.add_folder_btn = QPushButton("加入資料夾")
        self.clear_btn = QPushButton("清空專案")
        row = QHBoxLayout()
        row.addWidget(self.add_images_btn)
        row.addWidget(self.add_folder_btn)
        import_layout.addLayout(row)
        import_layout.addWidget(self.clear_btn)
        row2 = QHBoxLayout()
        self.open_btn = QPushButton("開啟專案")
        self.save_btn = QPushButton("儲存專案")
        row2.addWidget(self.open_btn)
        row2.addWidget(self.save_btn)
        import_layout.addLayout(row2)
        row3 = QHBoxLayout()
        self.sort_filename_btn = QPushButton("依檔名排序")
        self.sort_exif_btn = QPushButton("依拍攝時間")
        row3.addWidget(self.sort_filename_btn)
        row3.addWidget(self.sort_exif_btn)
        import_layout.addLayout(row3)
        row4 = QHBoxLayout()
        self.move_up_btn = QPushButton("上移")
        self.move_down_btn = QPushButton("下移")
        self.delete_btn = QPushButton("刪除目前頁")
        row4.addWidget(self.move_up_btn)
        row4.addWidget(self.move_down_btn)
        import_layout.addLayout(row4)
        import_layout.addWidget(self.delete_btn)
        layout.addWidget(import_box)

        preset_box = QGroupBox("使用情境")
        preset_layout = QFormLayout(preset_box)
        self.preset_combo = NoWheelComboBox()
        self.preset_combo.addItems(PRESETS)
        preset_layout.addRow("Preset", self.preset_combo)
        hint = QLabel("適合研討會投影片、文件、白板、海報與螢幕照片。")
        hint.setWordWrap(True)
        preset_layout.addRow(hint)
        layout.addWidget(preset_box)

        detect_box = QGroupBox("自動偵測 / 手動修正")
        detect_layout = QVBoxLayout(detect_box)
        self.detect_current_btn = QPushButton("自動偵測目前頁")
        self.detect_all_btn = QPushButton("批次自動偵測全部頁")
        self.cancel_btn = QPushButton("取消批次處理")
        self.reset_corners_btn = QPushButton("重設角點")
        self.apply_next_btn = QPushButton("套用目前角點到後續頁")
        self.apply_selected_btn = QPushButton("套用目前角點到選取頁")
        self.apply_all_btn = QPushButton("套用目前角點到全部頁")
        detect_layout.addWidget(self.detect_current_btn)
        detect_layout.addWidget(self.detect_all_btn)
        detect_layout.addWidget(self.cancel_btn)
        detect_layout.addWidget(self.reset_corners_btn)
        detect_layout.addWidget(self.apply_next_btn)
        detect_layout.addWidget(self.apply_selected_btn)
        detect_layout.addWidget(self.apply_all_btn)
        layout.addWidget(detect_box)

        preview_box = QGroupBox("預覽")
        preview_layout = QFormLayout(preview_box)
        self.preview_combo = NoWheelComboBox()
        self.preview_combo.addItems(["原始照片", "校正後照片"])
        preview_layout.addRow("顯示", self.preview_combo)
        layout.addWidget(preview_box)

        enhance_box = QGroupBox("影像增強")
        enhance_layout = QVBoxLayout(enhance_box)
        self.filter_combo = NoWheelComboBox()
        self.filter_combo.addItems(FILTERS)
        form = QFormLayout()
        form.addRow("濾鏡", self.filter_combo)
        enhance_layout.addLayout(form)
        self.brightness_slider = LabeledSlider("Brightness")
        self.contrast_slider = LabeledSlider("Contrast")
        self.saturation_slider = LabeledSlider("Saturation")
        self.sharpness_slider = LabeledSlider("Sharpness")
        enhance_layout.addWidget(self.brightness_slider)
        enhance_layout.addWidget(self.contrast_slider)
        enhance_layout.addWidget(self.saturation_slider)
        enhance_layout.addWidget(self.sharpness_slider)
        self.clahe_check = QCheckBox("CLAHE 局部對比")
        self.denoise_check = QCheckBox("去噪")
        enhance_layout.addWidget(self.clahe_check)
        enhance_layout.addWidget(self.denoise_check)
        self.apply_settings_all_btn = QPushButton("套用影像設定到全部頁")
        self.apply_settings_selected_btn = QPushButton("套用影像設定到選取頁")
        enhance_layout.addWidget(self.apply_settings_all_btn)
        enhance_layout.addWidget(self.apply_settings_selected_btn)
        layout.addWidget(enhance_box)

        export_box = QGroupBox("匯出設定")
        export_layout = QFormLayout(export_box)
        self.export_images_check = QCheckBox("批次匯出圖片")
        self.export_images_check.setChecked(True)
        self.export_pdf_check = QCheckBox("合併匯出 PDF")
        self.export_pdf_check.setChecked(True)
        self.format_combo = NoWheelComboBox()
        self.format_combo.addItems(["JPG", "PNG"])
        self.ratio_combo = NoWheelComboBox()
        self.ratio_combo.addItems(ASPECT_RATIOS)
        self.width_combo = NoWheelComboBox()
        self.width_combo.addItems(["Original", "1920", "2560", "3840", "Custom"])
        self.custom_width_spin = NoWheelSpinBox()
        self.custom_width_spin.setRange(320, 12000)
        self.custom_width_spin.setValue(1920)
        self.prefix_edit = QLineEdit("page")
        self.pdf_name_edit = QLineEdit("photoscan_rectifier_output.pdf")
        export_layout.addRow(self.export_images_check)
        export_layout.addRow(self.export_pdf_check)
        export_layout.addRow("圖片格式", self.format_combo)
        export_layout.addRow("頁面比例", self.ratio_combo)
        export_layout.addRow("輸出寬度", self.width_combo)
        export_layout.addRow("自訂寬度", self.custom_width_spin)
        export_layout.addRow("檔名前綴", self.prefix_edit)
        export_layout.addRow("PDF 檔名", self.pdf_name_edit)
        self.export_btn = QPushButton("匯出")
        export_layout.addRow(self.export_btn)
        layout.addWidget(export_box)

        author_box = QGroupBox("關於作者")
        author_layout = QVBoxLayout(author_box)
        author_intro = QLabel(
            f"{APP_TITLE} 由 {AUTHOR_NAME} 設計與維護，採 {LICENSE_NAME} 授權。歡迎使用與分享，並保留原作者與來源資訊。"
        )
        author_intro.setWordWrap(True)
        author_name = QLabel(f"作者：{AUTHOR_NAME}")
        author_name.setStyleSheet("font-weight: 700;")
        author_links = QLabel(
            f'<a href="{AUTHOR_WEBSITE_URL}" style="color:#8fdcff; text-decoration:none;">亞瑟 ASK 部落格</a>'
            f' &nbsp;|&nbsp; <a href="{AUTHOR_FACEBOOK_URL}" style="color:#8fdcff; text-decoration:none;">Facebook</a>'
            f' &nbsp;|&nbsp; <a href="{AUTHOR_REPO_URL}" style="color:#8fdcff; text-decoration:none;">檢視原始碼</a>'
        )
        author_links.setOpenExternalLinks(True)
        author_links.setTextFormat(Qt.TextFormat.RichText)
        author_links.setWordWrap(True)
        author_layout.addWidget(author_intro)
        author_layout.addWidget(author_name)
        author_layout.addWidget(author_links)
        layout.addWidget(author_box)
        layout.addStretch()

        self._connect_signals()

    def _connect_signals(self) -> None:
        self.add_images_btn.clicked.connect(self.add_images_requested)
        self.add_folder_btn.clicked.connect(self.add_folder_requested)
        self.clear_btn.clicked.connect(self.clear_requested)
        self.save_btn.clicked.connect(self.save_requested)
        self.open_btn.clicked.connect(self.open_requested)
        self.export_btn.clicked.connect(self.export_requested)
        self.detect_current_btn.clicked.connect(self.detect_current_requested)
        self.detect_all_btn.clicked.connect(self.detect_all_requested)
        self.cancel_btn.clicked.connect(self.cancel_requested)
        self.delete_btn.clicked.connect(self.delete_current_requested)
        self.move_up_btn.clicked.connect(self.move_up_requested)
        self.move_down_btn.clicked.connect(self.move_down_requested)
        self.sort_filename_btn.clicked.connect(self.sort_filename_requested)
        self.sort_exif_btn.clicked.connect(self.sort_exif_requested)
        self.reset_corners_btn.clicked.connect(self.reset_corners_requested)
        self.apply_next_btn.clicked.connect(self.apply_corners_next_requested)
        self.apply_selected_btn.clicked.connect(self.apply_corners_selected_requested)
        self.apply_all_btn.clicked.connect(self.apply_corners_all_requested)
        self.apply_settings_all_btn.clicked.connect(self.apply_image_settings_all_requested)
        self.apply_settings_selected_btn.clicked.connect(self.apply_image_settings_selected_requested)
        self.preview_combo.currentTextChanged.connect(self.preview_mode_changed)
        self.preset_combo.currentTextChanged.connect(self.preset_changed)

        for widget in (
            self.filter_combo,
            self.brightness_slider,
            self.contrast_slider,
            self.saturation_slider,
            self.sharpness_slider,
            self.clahe_check,
            self.denoise_check,
        ):
            if hasattr(widget, "currentTextChanged"):
                widget.currentTextChanged.connect(lambda *_: self.image_settings_changed.emit(self.current_image_settings()))
            elif hasattr(widget, "value_changed"):
                widget.value_changed.connect(lambda *_: self.image_settings_changed.emit(self.current_image_settings()))
            else:
                widget.stateChanged.connect(lambda *_: self.image_settings_changed.emit(self.current_image_settings()))

        for widget in (
            self.export_images_check,
            self.export_pdf_check,
            self.format_combo,
            self.ratio_combo,
            self.width_combo,
            self.custom_width_spin,
            self.prefix_edit,
            self.pdf_name_edit,
        ):
            if hasattr(widget, "currentTextChanged"):
                widget.currentTextChanged.connect(lambda *_: self.export_settings_changed.emit(self.current_export_settings()))
            elif hasattr(widget, "valueChanged"):
                widget.valueChanged.connect(lambda *_: self.export_settings_changed.emit(self.current_export_settings()))
            elif hasattr(widget, "textChanged"):
                widget.textChanged.connect(lambda *_: self.export_settings_changed.emit(self.current_export_settings()))
            else:
                widget.stateChanged.connect(lambda *_: self.export_settings_changed.emit(self.current_export_settings()))

    def current_image_settings(self) -> ImageSettings:
        return ImageSettings(
            filter_name=self.filter_combo.currentText(),
            brightness=self.brightness_slider.value(),
            contrast=self.contrast_slider.value(),
            saturation=self.saturation_slider.value(),
            sharpness=self.sharpness_slider.value(),
            denoise=self.denoise_check.isChecked(),
            clahe=self.clahe_check.isChecked(),
        )

    def set_image_settings(self, settings: ImageSettings) -> None:
        self.filter_combo.setCurrentText(settings.filter_name)
        self.brightness_slider.setValue(settings.brightness)
        self.contrast_slider.setValue(settings.contrast)
        self.saturation_slider.setValue(settings.saturation)
        self.sharpness_slider.setValue(settings.sharpness)
        self.denoise_check.setChecked(settings.denoise)
        self.clahe_check.setChecked(settings.clahe)

    def current_export_settings(self) -> ExportSettings:
        prefix = self.prefix_edit.text().strip() or "page"
        pdf_name = self.pdf_name_edit.text().strip() or "photoscan_rectifier_output.pdf"
        if not pdf_name.lower().endswith(".pdf"):
            pdf_name += ".pdf"
        return ExportSettings(
            export_images=self.export_images_check.isChecked(),
            export_pdf=self.export_pdf_check.isChecked(),
            image_format=self.format_combo.currentText(),
            output_ratio=self.ratio_combo.currentText(),
            output_width=self.width_combo.currentText(),
            custom_width=self.custom_width_spin.value(),
            filename_prefix=prefix,
            pdf_filename=pdf_name,
        )

    def set_export_settings(self, settings: ExportSettings) -> None:
        self.export_images_check.setChecked(settings.export_images)
        self.export_pdf_check.setChecked(settings.export_pdf)
        self.format_combo.setCurrentText(settings.image_format)
        self.ratio_combo.setCurrentText(settings.output_ratio)
        self.width_combo.setCurrentText(settings.output_width)
        self.custom_width_spin.setValue(settings.custom_width)
        self.prefix_edit.setText(settings.filename_prefix)
        self.pdf_name_edit.setText(settings.pdf_filename)
