from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4


SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


class DetectionStatus:
    PENDING = "pending"
    SUCCESS = "success"
    WARNING = "warning"
    FAILED = "failed"
    MANUAL = "manual"
    ERROR = "error"


STATUS_LABELS = {
    DetectionStatus.PENDING: "尚未偵測",
    DetectionStatus.SUCCESS: "自動成功",
    DetectionStatus.WARNING: "建議檢查",
    DetectionStatus.FAILED: "需要修正",
    DetectionStatus.MANUAL: "已手動確認",
    DetectionStatus.ERROR: "處理錯誤",
}


STATUS_COLORS = {
    DetectionStatus.PENDING: "#8f949b",
    DetectionStatus.SUCCESS: "#1f9d55",
    DetectionStatus.WARNING: "#d6a400",
    DetectionStatus.FAILED: "#d64242",
    DetectionStatus.MANUAL: "#2f80ed",
    DetectionStatus.ERROR: "#a8327e",
}


PRESETS = [
    "投影片 / 投影幕",
    "紙本文件",
    "白板 / 黑板",
    "海報 / 公告",
]


ASPECT_RATIOS = [
    "Auto",
    "16:9",
    "4:3",
    "A4 portrait",
    "A4 landscape",
    "Letter portrait",
    "Letter landscape",
    "Custom",
]


FILTERS = [
    "Original",
    "Enhance",
    "High contrast",
    "Whiteboard style",
    "Dark room slide style",
    "Document clean",
]


@dataclass
class ImageSettings:
    filter_name: str = "Original"
    brightness: int = 0
    contrast: int = 0
    saturation: int = 0
    sharpness: int = 0
    denoise: bool = False
    clahe: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ImageSettings":
        if not data:
            return cls()
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class ExportSettings:
    export_images: bool = True
    export_pdf: bool = True
    image_format: str = "JPG"
    output_ratio: str = "Auto"
    output_width: str = "Original"
    custom_width: int = 1920
    custom_ratio_width: float = 1.0
    custom_ratio_height: float = 1.0
    jpg_quality: int = 92
    filename_prefix: str = "page"
    pdf_filename: str = "photoscan_rectifier_output.pdf"

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ExportSettings":
        if not data:
            return cls()
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class ImageItem:
    path: str
    order: int = 0
    id: str = field(default_factory=lambda: uuid4().hex)
    corners: list[list[float]] | None = None
    confidence: float | None = None
    status: str = DetectionStatus.PENDING
    thumbnail_path: str | None = None
    error: str | None = None
    blur_score: float | None = None
    possible_duplicate: bool = False
    image_settings: ImageSettings = field(default_factory=ImageSettings)

    @property
    def name(self) -> str:
        return Path(self.path).name

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["path"] = str(Path(self.path))
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ImageItem":
        copied = dict(data)
        copied["image_settings"] = ImageSettings.from_dict(copied.get("image_settings"))
        return cls(**copied)


@dataclass
class Project:
    app_name: str = "PhotoScan Rectifier"
    version: str = "0.1.0"
    preset: str = PRESETS[0]
    sort_mode: str = "filename"
    items: list[ImageItem] = field(default_factory=list)
    export_settings: ExportSettings = field(default_factory=ExportSettings)
    project_path: str | None = None

    def reorder(self) -> None:
        for index, item in enumerate(self.items):
            item.order = index

    def to_dict(self) -> dict[str, Any]:
        return {
            "app_name": self.app_name,
            "version": self.version,
            "preset": self.preset,
            "sort_mode": self.sort_mode,
            "items": [item.to_dict() for item in self.items],
            "export_settings": asdict(self.export_settings),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        project = cls(
            app_name=data.get("app_name", "PhotoScan Rectifier"),
            version=data.get("version", "0.1.0"),
            preset=data.get("preset", PRESETS[0]),
            sort_mode=data.get("sort_mode", "filename"),
            items=[ImageItem.from_dict(item) for item in data.get("items", [])],
            export_settings=ExportSettings.from_dict(data.get("export_settings")),
        )
        project.reorder()
        return project
