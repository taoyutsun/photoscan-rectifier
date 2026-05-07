from __future__ import annotations

import math
from typing import Iterable

import cv2
import numpy as np

from . import image_io


def order_points(points: Iterable[Iterable[float]]) -> np.ndarray:
    pts = np.array(points, dtype="float32")
    if pts.shape != (4, 2):
        raise ValueError("corners must contain four x/y points")

    ordered = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    diff = np.diff(pts, axis=1).reshape(-1)
    ordered[0] = pts[np.argmin(s)]
    ordered[2] = pts[np.argmax(s)]
    ordered[1] = pts[np.argmin(diff)]
    ordered[3] = pts[np.argmax(diff)]
    return ordered


def aspect_ratio_value(name: str, custom_width: float = 1.0, custom_height: float = 1.0) -> float | None:
    ratios = {
        "16:9": 16 / 9,
        "4:3": 4 / 3,
        "A4 portrait": 1 / math.sqrt(2),
        "A4 landscape": math.sqrt(2),
        "Letter portrait": 8.5 / 11,
        "Letter landscape": 11 / 8.5,
    }
    if name == "Custom" and custom_width > 0 and custom_height > 0:
        return custom_width / custom_height
    return ratios.get(name)


def _base_output_size(ordered: np.ndarray, ratio_name: str = "Auto", custom_ratio: tuple[float, float] = (1, 1)) -> tuple[int, int]:
    tl, tr, br, bl = ordered
    width_a = np.linalg.norm(br - bl)
    width_b = np.linalg.norm(tr - tl)
    height_a = np.linalg.norm(tr - br)
    height_b = np.linalg.norm(tl - bl)
    width = max(int(round(width_a)), int(round(width_b)), 1)
    height = max(int(round(height_a)), int(round(height_b)), 1)

    ratio = aspect_ratio_value(ratio_name, custom_ratio[0], custom_ratio[1])
    if not ratio:
        return width, height

    natural_area = max(width * height, 1)
    target_width = int(round(math.sqrt(natural_area * ratio)))
    target_height = int(round(target_width / ratio))
    return max(target_width, 1), max(target_height, 1)


def apply_output_width(size: tuple[int, int], output_width: str = "Original", custom_width: int = 1920) -> tuple[int, int]:
    width, height = size
    if output_width == "Original":
        return width, height

    if output_width == "Custom":
        requested = int(custom_width)
    else:
        requested = int(output_width)

    if requested <= 0 or requested >= width:
        return width, height

    ratio = height / width
    return requested, max(1, int(round(requested * ratio)))


def rectify_image(
    image: np.ndarray,
    corners: list[list[float]] | np.ndarray | None,
    ratio_name: str = "Auto",
    output_width: str = "Original",
    custom_width: int = 1920,
    custom_ratio: tuple[float, float] = (1, 1),
) -> np.ndarray:
    height, width = image.shape[:2]
    if corners is None:
        corners = [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]]

    ordered = order_points(corners)
    out_width, out_height = _base_output_size(ordered, ratio_name, custom_ratio)
    out_width, out_height = apply_output_width((out_width, out_height), output_width, custom_width)
    destination = np.array(
        [[0, 0], [out_width - 1, 0], [out_width - 1, out_height - 1], [0, out_height - 1]],
        dtype="float32",
    )
    matrix = cv2.getPerspectiveTransform(ordered, destination)
    return cv2.warpPerspective(image, matrix, (out_width, out_height), flags=cv2.INTER_CUBIC)


def rectify_path(
    path: str,
    corners: list[list[float]] | None,
    ratio_name: str = "Auto",
    output_width: str = "Original",
    custom_width: int = 1920,
    custom_ratio: tuple[float, float] = (1, 1),
) -> np.ndarray:
    return rectify_image(
        image_io.load_cv_image(path),
        corners,
        ratio_name=ratio_name,
        output_width=output_width,
        custom_width=custom_width,
        custom_ratio=custom_ratio,
    )
