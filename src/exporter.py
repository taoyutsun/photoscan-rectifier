from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import tempfile
from typing import Callable

import cv2
import img2pdf
import numpy as np
from PIL import Image

from .enhancer import apply_enhancement
from .models import DetectionStatus, ExportSettings, ImageItem, Project
from .rectifier import aspect_ratio_value, rectify_path


@dataclass
class ExportResult:
    image_count: int = 0
    pdf_path: str | None = None
    failed: list[tuple[str, str]] = field(default_factory=list)
    image_paths: list[str] = field(default_factory=list)
    canceled: bool = False


def _bgr_to_pil(image: np.ndarray) -> Image.Image:
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


def _save_image(image: np.ndarray, path: Path, image_format: str, quality: int) -> None:
    pil = _bgr_to_pil(image)
    if image_format.upper() in {"JPG", "JPEG"}:
        pil.save(path, "JPEG", quality=quality, optimize=True)
    else:
        pil.save(path, "PNG", optimize=True)


def _fit_to_ratio_canvas(image_path: Path, ratio_name: str, settings: ExportSettings, temp_dir: Path) -> Path:
    ratio = aspect_ratio_value(ratio_name, settings.custom_ratio_width, settings.custom_ratio_height)
    if not ratio:
        return image_path

    image = Image.open(image_path).convert("RGB")
    width, height = image.size
    current = width / height
    if abs(current - ratio) < 0.01:
        return image_path

    if current > ratio:
        canvas_w = width
        canvas_h = round(width / ratio)
    else:
        canvas_h = height
        canvas_w = round(height * ratio)

    canvas = Image.new("RGB", (canvas_w, canvas_h), "white")
    canvas.paste(image, ((canvas_w - width) // 2, (canvas_h - height) // 2))
    target = temp_dir / f"pdf_{image_path.stem}.jpg"
    canvas.save(target, "JPEG", quality=settings.jpg_quality, optimize=True)
    return target


def render_item(item: ImageItem, settings: ExportSettings) -> np.ndarray:
    image = rectify_path(
        item.path,
        item.corners,
        ratio_name=settings.output_ratio,
        output_width=settings.output_width,
        custom_width=settings.custom_width,
        custom_ratio=(settings.custom_ratio_width, settings.custom_ratio_height),
    )
    return apply_enhancement(image, item.image_settings)


def export_project(
    project: Project,
    output_dir: str | Path,
    progress_callback: Callable[[int, int, str], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> ExportResult:
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    settings = project.export_settings
    result = ExportResult()
    temp_dir_obj = tempfile.TemporaryDirectory(prefix="photoscan_rectifier_pdf_")
    temp_dir = Path(temp_dir_obj.name)

    image_format = settings.image_format.upper()
    extension = "jpg" if image_format in {"JPG", "JPEG"} else "png"
    pdf_sources: list[Path] = []
    total = len(project.items)

    try:
        for index, item in enumerate(project.items, start=1):
            if should_cancel and should_cancel():
                result.canceled = True
                break
            if progress_callback:
                progress_callback(index - 1, total, f"匯出第 {index} / {total} 張")
            try:
                rendered = render_item(item, settings)
                filename = f"{settings.filename_prefix}_{index:03d}.{extension}"
                image_path = target_dir / filename if settings.export_images else temp_dir / filename
                _save_image(rendered, image_path, image_format, settings.jpg_quality)
                pdf_sources.append(_fit_to_ratio_canvas(image_path, settings.output_ratio, settings, temp_dir))
                if settings.export_images:
                    result.image_count += 1
                    result.image_paths.append(str(image_path))
            except Exception as exc:
                result.failed.append((item.path, str(exc)))
                item.status = DetectionStatus.ERROR
                item.error = str(exc)

        if settings.export_pdf and pdf_sources and not result.canceled:
            pdf_path = target_dir / (settings.pdf_filename or "photoscan_rectifier_output.pdf")
            with pdf_path.open("wb") as handle:
                handle.write(img2pdf.convert([str(path) for path in pdf_sources]))
            result.pdf_path = str(pdf_path)

        if progress_callback:
            progress_callback(total, total, "匯出完成" if not result.canceled else "匯出已取消")
        return result
    finally:
        temp_dir_obj.cleanup()
