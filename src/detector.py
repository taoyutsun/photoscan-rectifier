from __future__ import annotations

from dataclasses import dataclass
import math

import cv2
import numpy as np

from . import image_io
from .models import DetectionStatus
from .rectifier import order_points


@dataclass
class DetectionResult:
    corners: list[list[float]]
    confidence: float
    status: str
    message: str = ""


def _fallback_corners(width: int, height: int) -> list[list[float]]:
    margin_x = width * 0.08
    margin_y = height * 0.08
    return [
        [margin_x, margin_y],
        [width - margin_x, margin_y],
        [width - margin_x, height - margin_y],
        [margin_x, height - margin_y],
    ]


def _polygon_area(points: np.ndarray) -> float:
    return float(cv2.contourArea(points.astype("float32")))


def _angle_score(ordered: np.ndarray) -> float:
    scores: list[float] = []
    for i in range(4):
        p_prev = ordered[(i - 1) % 4]
        p = ordered[i]
        p_next = ordered[(i + 1) % 4]
        v1 = p_prev - p
        v2 = p_next - p
        denom = np.linalg.norm(v1) * np.linalg.norm(v2)
        if denom == 0:
            scores.append(0)
            continue
        cos_angle = abs(float(np.dot(v1, v2) / denom))
        scores.append(max(0.0, 1.0 - cos_angle))
    return sum(scores) / len(scores)


def _aspect_score(ordered: np.ndarray) -> float:
    tl, tr, br, bl = ordered
    width = max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl), 1.0)
    height = max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr), 1.0)
    ratio = width / height
    common = [16 / 9, 4 / 3, math.sqrt(2), 1 / math.sqrt(2), 8.5 / 11, 11 / 8.5, 1.0]
    best_delta = min(abs(math.log(ratio / target)) for target in common)
    return max(0.0, 1.0 - best_delta / 0.55)


def _center_score(ordered: np.ndarray, width: int, height: int) -> float:
    center = ordered.mean(axis=0)
    image_center = np.array([width / 2, height / 2], dtype="float32")
    max_dist = math.sqrt((width / 2) ** 2 + (height / 2) ** 2)
    dist = np.linalg.norm(center - image_center)
    return max(0.0, 1.0 - float(dist / max_dist))


def _edge_score(edges: np.ndarray, contour: np.ndarray) -> float:
    mask = np.zeros(edges.shape, dtype=np.uint8)
    cv2.polylines(mask, [contour.astype(np.int32)], isClosed=True, color=255, thickness=5)
    samples = edges[mask > 0]
    if samples.size == 0:
        return 0.0
    return float(np.count_nonzero(samples) / samples.size)


def _side_balance_score(ordered: np.ndarray) -> float:
    tl, tr, br, bl = ordered
    top = max(float(np.linalg.norm(tr - tl)), 1.0)
    bottom = max(float(np.linalg.norm(br - bl)), 1.0)
    left = max(float(np.linalg.norm(bl - tl)), 1.0)
    right = max(float(np.linalg.norm(br - tr)), 1.0)
    horizontal = min(top, bottom) / max(top, bottom)
    vertical = min(left, right) / max(left, right)
    return max(0.0, min(1.0, horizontal * vertical))


def _line_angle(a: np.ndarray, b: np.ndarray) -> float:
    angle = math.atan2(float(b[1] - a[1]), float(b[0] - a[0]))
    return angle % math.pi


def _parallel_score(ordered: np.ndarray) -> float:
    tl, tr, br, bl = ordered
    top = _line_angle(tl, tr)
    bottom = _line_angle(bl, br)
    left = _line_angle(tl, bl)
    right = _line_angle(tr, br)
    diff1 = min(abs(top - bottom), math.pi - abs(top - bottom))
    diff2 = min(abs(left - right), math.pi - abs(left - right))
    return max(0.0, 1.0 - (diff1 + diff2) / math.radians(45))


def _border_margin_score(ordered: np.ndarray, width: int, height: int) -> float:
    distances = []
    for x, y in ordered:
        distances.append(min(float(x), float(y), float(width - x), float(height - y)))
    min_distance = min(distances)
    target_margin = max(min(width, height) * 0.035, 1.0)
    return max(0.0, min(1.0, min_distance / target_margin))


def _preset_aspect_score(ordered: np.ndarray, preset: str) -> float:
    tl, tr, br, bl = ordered
    width = max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl), 1.0)
    height = max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr), 1.0)
    ratio = width / height
    if preset == "投影片 / 投影幕":
        common = [16 / 9, 4 / 3]
    elif preset == "紙本文件":
        common = [math.sqrt(2), 1 / math.sqrt(2), 8.5 / 11, 11 / 8.5]
    else:
        common = [16 / 9, 4 / 3, math.sqrt(2), 1 / math.sqrt(2), 8.5 / 11, 11 / 8.5, 1.0]
    best_delta = min(abs(math.log(ratio / target)) for target in common)
    return max(0.0, 1.0 - best_delta / 0.45)


def _score_candidate(contour: np.ndarray, image_w: int, image_h: int, edges: np.ndarray, preset: str = "") -> float:
    ordered = order_points(contour.reshape(4, 2))
    image_area = image_w * image_h
    area_ratio = _polygon_area(ordered) / max(image_area, 1)
    if area_ratio < 0.08 or area_ratio > 0.98:
        area_score = 0.1
    elif 0.18 <= area_ratio <= 0.92:
        area_score = 1.0
    else:
        area_score = 0.55

    aspect = max(_aspect_score(ordered), _preset_aspect_score(ordered, preset))
    score = (
        area_score * 22
        + _angle_score(ordered) * 18
        + _center_score(ordered, image_w, image_h) * 10
        + aspect * 14
        + min(1.0, _edge_score(edges, ordered) * 8) * 8
        + _border_margin_score(ordered, image_w, image_h) * 12
        + _side_balance_score(ordered) * 8
        + _parallel_score(ordered) * 8
    )
    return float(max(0.0, min(100.0, score)))


def _status_from_confidence(confidence: float) -> str:
    if confidence >= 76:
        return DetectionStatus.SUCCESS
    if confidence >= 52:
        return DetectionStatus.WARNING
    return DetectionStatus.FAILED


def _line_intersection(line_a: np.ndarray, line_b: np.ndarray) -> tuple[float, float] | None:
    x1, y1, x2, y2 = [float(v) for v in line_a]
    x3, y3, x4, y4 = [float(v) for v in line_b]
    denominator = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denominator) < 1e-6:
        return None
    px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denominator
    py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denominator
    return px, py


def _add_candidate(candidates: list[tuple[float, np.ndarray]], quad: np.ndarray, w: int, h: int, edges: np.ndarray, preset: str) -> None:
    quad = np.array(quad, dtype=np.float32).reshape(4, 2)
    quad[:, 0] = np.clip(quad[:, 0], 0, w - 1)
    quad[:, 1] = np.clip(quad[:, 1], 0, h - 1)
    ordered = order_points(quad)
    if not cv2.isContourConvex(ordered.astype(np.int32).reshape(-1, 1, 2)):
        return
    area_ratio = _polygon_area(ordered) / max(w * h, 1)
    if area_ratio < 0.06 or area_ratio > 0.97:
        return
    score = _score_candidate(ordered, w, h, edges, preset)
    candidates.append((score, ordered))


def _add_hough_candidates(candidates: list[tuple[float, np.ndarray]], edges: np.ndarray, w: int, h: int, preset: str) -> None:
    threshold = max(70, min(w, h) // 9)
    min_length = max(80, int(min(w, h) * 0.22))
    max_gap = max(12, int(min(w, h) * 0.035))
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=threshold, minLineLength=min_length, maxLineGap=max_gap)
    if lines is None:
        return

    horizontal: list[tuple[float, float, np.ndarray]] = []
    vertical: list[tuple[float, float, np.ndarray]] = []
    for raw in lines[:, 0, :]:
        x1, y1, x2, y2 = [float(v) for v in raw]
        length = math.hypot(x2 - x1, y2 - y1)
        if length < min_length:
            continue
        angle = abs(math.degrees(math.atan2(y2 - y1, x2 - x1)))
        angle = angle if angle <= 90 else 180 - angle
        midpoint_x = (x1 + x2) / 2
        midpoint_y = (y1 + y2) / 2
        if angle <= 18:
            horizontal.append((midpoint_y, length, raw.astype(np.float32)))
        elif angle >= 62:
            vertical.append((midpoint_x, length, raw.astype(np.float32)))

    top_lines = sorted([item for item in horizontal if item[0] < h * 0.52], key=lambda item: item[1] * (1 - item[0] / h), reverse=True)[:5]
    bottom_lines = sorted([item for item in horizontal if item[0] > h * 0.45], key=lambda item: item[1] * (item[0] / h), reverse=True)[:5]
    left_lines = sorted([item for item in vertical if item[0] < w * 0.52], key=lambda item: item[1] * (1 - item[0] / w), reverse=True)[:5]
    right_lines = sorted([item for item in vertical if item[0] > w * 0.45], key=lambda item: item[1] * (item[0] / w), reverse=True)[:5]

    for top in top_lines:
        for bottom in bottom_lines:
            if bottom[0] - top[0] < h * 0.18:
                continue
            for left in left_lines:
                for right in right_lines:
                    if right[0] - left[0] < w * 0.18:
                        continue
                    tl = _line_intersection(top[2], left[2])
                    tr = _line_intersection(top[2], right[2])
                    br = _line_intersection(bottom[2], right[2])
                    bl = _line_intersection(bottom[2], left[2])
                    if None in (tl, tr, br, bl):
                        continue
                    quad = np.array([tl, tr, br, bl], dtype=np.float32)
                    _add_candidate(candidates, quad, w, h, edges, preset)


def _add_bright_region_candidates(candidates: list[tuple[float, np.ndarray]], gray: np.ndarray, edges: np.ndarray, w: int, h: int, preset: str) -> None:
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:10]:
        if cv2.contourArea(contour) < w * h * 0.08:
            continue
        perimeter = cv2.arcLength(contour, True)
        for epsilon_factor in (0.015, 0.025, 0.04, 0.06):
            approx = cv2.approxPolyDP(contour, epsilon_factor * perimeter, True)
            if len(approx) == 4 and cv2.isContourConvex(approx):
                _add_candidate(candidates, approx.reshape(4, 2), w, h, edges, preset)
                break


def detect_document(path: str, max_dim: int = 1400, preset: str = "") -> DetectionResult:
    image = image_io.load_cv_image(path)
    original_h, original_w = image.shape[:2]
    scale = min(max_dim / max(original_w, original_h), 1.0)
    if scale < 1.0:
        resized = cv2.resize(image, (int(original_w * scale), int(original_h * scale)), interpolation=cv2.INTER_AREA)
    else:
        resized = image.copy()

    h, w = resized.shape[:2]
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    median = float(np.median(blurred))
    lower = int(max(0, 0.66 * median))
    upper = int(min(255, 1.33 * median + 25))
    edges = cv2.Canny(blurred, lower, upper)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
    edges = cv2.dilate(edges, None, iterations=1)

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates: list[tuple[float, np.ndarray]] = []
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:18]:
        area = cv2.contourArea(contour)
        if area < (w * h * 0.04):
            continue
        perimeter = cv2.arcLength(contour, True)
        for epsilon_factor in (0.015, 0.02, 0.03, 0.04):
            approx = cv2.approxPolyDP(contour, epsilon_factor * perimeter, True)
            if len(approx) == 4 and cv2.isContourConvex(approx):
                _add_candidate(candidates, approx.reshape(4, 2), w, h, edges, preset)
                break

    _add_hough_candidates(candidates, edges, w, h, preset)
    _add_bright_region_candidates(candidates, gray, edges, w, h, preset)

    if candidates:
        score, quad = max(candidates, key=lambda item: item[0])
        ordered = order_points(quad) / scale
        corners = [[float(x), float(y)] for x, y in ordered]
        return DetectionResult(corners=corners, confidence=round(score, 1), status=_status_from_confidence(score))

    corners = _fallback_corners(original_w, original_h)
    return DetectionResult(
        corners=corners,
        confidence=25.0,
        status=DetectionStatus.FAILED,
        message="未找到清楚四邊形，已套用中央預設裁切。",
    )
