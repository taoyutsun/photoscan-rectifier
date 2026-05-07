from __future__ import annotations

import hashlib
import tempfile
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import ExifTags, Image, ImageOps

from .models import SUPPORTED_IMAGE_EXTS


def is_supported_image(path: str | Path) -> bool:
    return Path(path).suffix.lower() in SUPPORTED_IMAGE_EXTS


def collect_image_paths(paths: list[str | Path]) -> list[str]:
    images: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            for ext in SUPPORTED_IMAGE_EXTS:
                images.extend(path.rglob(f"*{ext}"))
                images.extend(path.rglob(f"*{ext.upper()}"))
        elif path.is_file() and is_supported_image(path):
            images.append(path)
    unique = {str(path.resolve()): path.resolve() for path in images}
    return [str(path) for path in sorted(unique.values(), key=lambda p: p.name.lower())]


def load_pil_image(path: str | Path) -> Image.Image:
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def load_cv_image(path: str | Path) -> np.ndarray:
    image = load_pil_image(path)
    arr = np.array(image)
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


def get_image_size(path: str | Path) -> tuple[int, int]:
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        return image.size


def load_preview_pil(path: str | Path, max_dim: int = 2200) -> tuple[Image.Image, tuple[int, int]]:
    image = load_pil_image(path)
    original_size = image.size
    image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    return image.copy(), original_size


def default_thumbnail_cache_dir() -> Path:
    path = Path(tempfile.gettempdir()) / "photoscan_rectifier_thumbnails"
    path.mkdir(parents=True, exist_ok=True)
    return path


def create_thumbnail(path: str | Path, cache_dir: str | Path | None = None, size: tuple[int, int] = (180, 135)) -> str:
    source = Path(path)
    target_dir = Path(cache_dir) if cache_dir else default_thumbnail_cache_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    stat = source.stat()
    cache_key = f"{source.resolve()}:{stat.st_mtime_ns}:{size[0]}x{size[1]}"
    digest = hashlib.sha1(cache_key.encode("utf-8")).hexdigest()
    target = target_dir / f"{digest}.jpg"
    if target.exists():
        return str(target)

    image = load_pil_image(source)
    image.thumbnail(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, (32, 34, 37))
    x = (size[0] - image.width) // 2
    y = (size[1] - image.height) // 2
    canvas.paste(image, (x, y))
    canvas.save(target, "JPEG", quality=82)
    return str(target)


def get_exif_datetime(path: str | Path) -> datetime | None:
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            if not exif:
                return None
            name_to_id = {value: key for key, value in ExifTags.TAGS.items()}
            for key in ("DateTimeOriginal", "DateTimeDigitized", "DateTime"):
                tag_id = name_to_id.get(key)
                value = exif.get(tag_id) if tag_id else None
                if value:
                    return datetime.strptime(str(value), "%Y:%m:%d %H:%M:%S")
    except Exception:
        return None
    return None
