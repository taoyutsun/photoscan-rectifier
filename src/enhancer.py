from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageOps

from .models import ImageSettings


def _bgr_to_pil(image: np.ndarray) -> Image.Image:
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


def _pil_to_bgr(image: Image.Image) -> np.ndarray:
    rgb = np.array(image.convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _gray_world_white_balance(image: np.ndarray) -> np.ndarray:
    result = image.astype(np.float32)
    avg_b, avg_g, avg_r = np.mean(result[:, :, 0]), np.mean(result[:, :, 1]), np.mean(result[:, :, 2])
    gray = (avg_b + avg_g + avg_r) / 3
    for channel, avg in enumerate((avg_b, avg_g, avg_r)):
        if avg > 1:
            result[:, :, channel] *= gray / avg
    return np.clip(result, 0, 255).astype(np.uint8)


def _apply_clahe_luminance(image: np.ndarray, clip_limit: float = 2.0) -> np.ndarray:
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
    l = clahe.apply(l)
    return cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)


def _unsharp_mask(image: np.ndarray, amount: float = 0.45) -> np.ndarray:
    blurred = cv2.GaussianBlur(image, (0, 0), sigmaX=1.2)
    return cv2.addWeighted(image, 1 + amount, blurred, -amount, 0)


def preset_settings(preset: str) -> ImageSettings:
    if preset == "紙本文件":
        return ImageSettings(filter_name="Document clean", contrast=8, sharpness=8, clahe=True)
    if preset == "白板 / 黑板":
        return ImageSettings(filter_name="Whiteboard style", contrast=12, sharpness=10, clahe=True)
    if preset == "海報 / 公告":
        return ImageSettings(filter_name="Enhance", saturation=4, sharpness=6)
    return ImageSettings(filter_name="Original")


def apply_enhancement(image: np.ndarray, settings: ImageSettings | None = None) -> np.ndarray:
    settings = settings or ImageSettings()
    result = image.copy()

    if settings.filter_name == "Enhance":
        result = _gray_world_white_balance(result)
        result = _apply_clahe_luminance(result, 1.6)
        result = _unsharp_mask(result, 0.25)
    elif settings.filter_name == "High contrast":
        result = _apply_clahe_luminance(result, 2.8)
        result = cv2.convertScaleAbs(result, alpha=1.18, beta=4)
        result = _unsharp_mask(result, 0.45)
    elif settings.filter_name == "Whiteboard style":
        result = _gray_world_white_balance(result)
        result = _apply_clahe_luminance(result, 3.0)
        result = cv2.convertScaleAbs(result, alpha=1.16, beta=12)
        result = _unsharp_mask(result, 0.35)
    elif settings.filter_name == "Dark room slide style":
        result = cv2.fastNlMeansDenoisingColored(result, None, 4, 4, 7, 21)
        result = cv2.convertScaleAbs(result, alpha=1.08, beta=10)
        result = _unsharp_mask(result, 0.25)
    elif settings.filter_name == "Document clean":
        result = _gray_world_white_balance(result)
        result = _apply_clahe_luminance(result, 2.4)
        result = cv2.convertScaleAbs(result, alpha=1.12, beta=8)

    if settings.clahe and settings.filter_name == "Original":
        result = _apply_clahe_luminance(result, 2.0)
    if settings.denoise and settings.filter_name not in {"Dark room slide style"}:
        result = cv2.fastNlMeansDenoisingColored(result, None, 3, 3, 7, 21)

    pil = _bgr_to_pil(result)
    if settings.brightness:
        pil = ImageEnhance.Brightness(pil).enhance(max(0.1, 1.0 + settings.brightness / 100))
    if settings.contrast:
        pil = ImageEnhance.Contrast(pil).enhance(max(0.1, 1.0 + settings.contrast / 100))
    if settings.saturation:
        pil = ImageEnhance.Color(pil).enhance(max(0.0, 1.0 + settings.saturation / 100))
    if settings.sharpness:
        pil = ImageEnhance.Sharpness(pil).enhance(max(0.0, 1.0 + settings.sharpness / 50))

    return _pil_to_bgr(ImageOps.exif_transpose(pil))
