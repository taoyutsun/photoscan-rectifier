from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsPixmapItem, QGraphicsPolygonItem, QGraphicsScene, QGraphicsView


class DragHandle(QGraphicsEllipseItem):
    def __init__(self, kind: str, index: int, move_callback, finish_callback) -> None:
        radius = 8 if kind == "corner" else 6
        super().__init__(-radius, -radius, radius * 2, radius * 2)
        self.kind = kind
        self.index = index
        self.move_callback = move_callback
        self.finish_callback = finish_callback
        self.setBrush(QColor("#ffcf33") if kind == "corner" else QColor("#28d7cf"))
        self.setPen(QPen(QColor("#171717"), 2))
        self.setFlag(QGraphicsEllipseItem.ItemIsMovable, True)
        self.setFlag(QGraphicsEllipseItem.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsEllipseItem.ItemIgnoresTransformations, True)
        self.setAcceptedMouseButtons(Qt.LeftButton)
        self.setCursor(Qt.SizeAllCursor)
        self.setZValue(22 if kind == "corner" else 21)
        self.bounds = QRectF()
        self.enabled_callback = lambda: True

    def itemChange(self, change, value):
        if change == QGraphicsEllipseItem.ItemPositionChange and self.bounds.isValid():
            point = value
            x = min(max(point.x(), self.bounds.left()), self.bounds.right())
            y = min(max(point.y(), self.bounds.top()), self.bounds.bottom())
            return QPointF(x, y)
        if change == QGraphicsEllipseItem.ItemPositionHasChanged and self.enabled_callback():
            self.move_callback(self.kind, self.index, self.pos())
        return super().itemChange(change, value)

    def mousePressEvent(self, event) -> None:
        self.setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        self.setCursor(Qt.SizeAllCursor)
        self.finish_callback()


class ImageViewer(QGraphicsView):
    corners_changed = Signal(object)
    corners_edit_finished = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setBackgroundBrush(QColor("#1f2227"))
        self.pixmap_item: QGraphicsPixmapItem | None = None
        self.polygon_item: QGraphicsPolygonItem | None = None
        self.corner_handles: list[DragHandle] = []
        self.edge_handles: list[DragHandle] = []
        self.original_size = (1, 1)
        self.preview_size = (1, 1)
        self._updating = False
        self._fit_on_next = True
        self._show_handles = True
        self._edge_pairs = [(0, 1), (1, 2), (2, 3), (3, 0)]
        self._edge_positions: dict[int, QPointF] = {}

    def clear_view(self) -> None:
        self.scene.clear()
        self.pixmap_item = None
        self.polygon_item = None
        self.corner_handles = []
        self.edge_handles = []
        self._edge_positions = {}

    def set_pixmap(
        self,
        pixmap: QPixmap,
        original_size: tuple[int, int] | None = None,
        corners: list[list[float]] | None = None,
        show_handles: bool = True,
    ) -> None:
        self._updating = True
        self.clear_view()
        self._show_handles = show_handles
        self.original_size = original_size or (pixmap.width(), pixmap.height())
        self.preview_size = (pixmap.width(), pixmap.height())
        self.pixmap_item = self.scene.addPixmap(pixmap)
        self.pixmap_item.setZValue(0)
        self.scene.setSceneRect(QRectF(0, 0, pixmap.width(), pixmap.height()))
        if corners and show_handles:
            self._create_overlay(corners)
        self._updating = False
        if self._fit_on_next:
            self.fit_to_window()

    def _scale_to_preview(self, point: list[float]) -> QPointF:
        ox, oy = self.original_size
        px, py = self.preview_size
        return QPointF(point[0] * px / ox, point[1] * py / oy)

    def _scale_to_original(self, point: QPointF) -> list[float]:
        ox, oy = self.original_size
        px, py = self.preview_size
        return [float(point.x() * ox / px), float(point.y() * oy / py)]

    def _create_overlay(self, corners: list[list[float]]) -> None:
        points = [self._scale_to_preview(point) for point in corners]
        polygon = QPolygonF(points)
        self.polygon_item = self.scene.addPolygon(polygon, QPen(QColor("#24d6c8"), 3))
        self.polygon_item.setZValue(10)
        bounds = QRectF(0, 0, self.preview_size[0], self.preview_size[1])
        self.corner_handles = []
        self.edge_handles = []
        for index, point in enumerate(points):
            handle = DragHandle("corner", index, self._handle_moved, self._handle_released)
            handle.bounds = bounds
            handle.enabled_callback = lambda: not self._updating
            handle.setPos(point)
            self.scene.addItem(handle)
            self.corner_handles.append(handle)
        for index in range(4):
            handle = DragHandle("edge", index, self._handle_moved, self._handle_released)
            handle.bounds = bounds
            handle.enabled_callback = lambda: not self._updating
            self.scene.addItem(handle)
            self.edge_handles.append(handle)
        self._sync_overlay(emit=False)

    def _handle_moved(self, kind: str, index: int, point: QPointF) -> None:
        if self._updating or not self.corner_handles:
            return
        if kind == "edge":
            self._move_edge(index, point)
        self._sync_overlay(emit=True)

    def _handle_released(self) -> None:
        if not self.corner_handles:
            return
        self.corners_edit_finished.emit(self.current_corners())

    def _corner_points(self) -> list[QPointF]:
        return [handle.pos() for handle in self.corner_handles]

    def _clamp_point(self, point: QPointF) -> QPointF:
        bounds = QRectF(0, 0, self.preview_size[0], self.preview_size[1])
        return QPointF(
            min(max(point.x(), bounds.left()), bounds.right()),
            min(max(point.y(), bounds.top()), bounds.bottom()),
        )

    def _move_edge(self, index: int, point: QPointF) -> None:
        previous = self._edge_positions.get(index, point)
        delta = point - previous
        first, second = self._edge_pairs[index]
        self._updating = True
        try:
            for corner_index in (first, second):
                current = self.corner_handles[corner_index].pos()
                self.corner_handles[corner_index].setPos(self._clamp_point(current + delta))
        finally:
            self._updating = False

    def _sync_overlay(self, emit: bool) -> None:
        points = self._corner_points()
        if self.polygon_item:
            self.polygon_item.setPolygon(QPolygonF(points))
        self._updating = True
        try:
            self._edge_positions = {}
            for index, handle in enumerate(self.edge_handles):
                first, second = self._edge_pairs[index]
                midpoint = QPointF(
                    (points[first].x() + points[second].x()) / 2,
                    (points[first].y() + points[second].y()) / 2,
                )
                self._edge_positions[index] = midpoint
                handle.setPos(midpoint)
        finally:
            self._updating = False
        if emit:
            self.corners_changed.emit(self.current_corners())

    def current_corners(self) -> list[list[float]]:
        return [self._scale_to_original(item) for item in self._corner_points()]

    def set_corners(self, corners: list[list[float]] | None) -> None:
        if not self.pixmap_item:
            return
        self._updating = True
        for handle in self.corner_handles + self.edge_handles:
            self.scene.removeItem(handle)
        self.corner_handles = []
        self.edge_handles = []
        if self.polygon_item:
            self.scene.removeItem(self.polygon_item)
            self.polygon_item = None
        if corners and self._show_handles:
            self._create_overlay(corners)
        self._updating = False

    def wheelEvent(self, event) -> None:
        if event.angleDelta().y() > 0:
            self.zoom_in()
        else:
            self.zoom_out()

    def zoom_in(self) -> None:
        self._fit_on_next = False
        self.scale(1.18, 1.18)

    def zoom_out(self) -> None:
        self._fit_on_next = False
        self.scale(1 / 1.18, 1 / 1.18)

    def fit_to_window(self) -> None:
        self._fit_on_next = True
        if self.scene.sceneRect().isValid():
            self.resetTransform()
            self.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def actual_size(self) -> None:
        self._fit_on_next = False
        self.resetTransform()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._fit_on_next:
            self.fit_to_window()
