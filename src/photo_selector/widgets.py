"""The large photo, the thumbnails and the list behind them."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QModelIndex, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QListView, QStyledItemDelegate, QWidget

from . import theme
from .images import THUMB, THUMB_SIZE, Loader

MARKED = Qt.ItemDataRole.UserRole + 1
FAILED = Qt.ItemDataRole.UserRole + 2
SMOOTH = QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
MAX_THUMBS = 500


def draw_check(painter: QPainter, center: QPointF, radius: float) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(theme.current.accent))
    painter.drawEllipse(center, radius, radius)
    tick = QPainterPath(center + QPointF(-0.42, 0.02) * radius)
    tick.lineTo(center + QPointF(-0.10, 0.34) * radius)
    tick.lineTo(center + QPointF(0.44, -0.30) * radius)
    pen = QPen(QColor(theme.current.on_accent), radius * 0.2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(pen)
    painter.drawPath(tick)


class PhotoModel(QAbstractListModel):
    def __init__(self, loader: Loader) -> None:
        super().__init__()
        self.loader = loader
        self.rows: list[Path] = []
        self.marks: set[Path] = set()
        self._thumbs: OrderedDict[Path, QPixmap] = OrderedDict()
        self._waiting: set[Path] = set()
        self._row_of: dict[Path, int] = {}
        loader.loaded.connect(self._loaded)

    def show_photos(self, rows: list[Path]) -> None:
        self.beginResetModel()
        self.rows = rows
        self._row_of = {photo: row for row, photo in enumerate(rows)}
        self.endResetModel()

    def forget_images(self) -> None:
        self._thumbs.clear()
        self.forget_requests()

    def forget_requests(self) -> None:
        self._waiting.clear()

    def row_of(self, photo: Path) -> int:
        return self._row_of.get(photo, -1)

    def refresh(self, photo: Path) -> None:
        if (row := self.row_of(photo)) >= 0:
            self.dataChanged.emit(self.index(row), self.index(row))

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        photo = self.rows[index.row()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return photo.name
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return f"{photo.name}, selected" if photo in self.marks else photo.name
        if role == MARKED:
            return photo in self.marks
        if role == FAILED:
            return photo in self._thumbs and self._thumbs[photo].isNull()
        if role == Qt.ItemDataRole.DecorationRole:
            if photo in self._thumbs:
                self._thumbs.move_to_end(photo)
                return self._thumbs[photo]
            if photo not in self._waiting and self.loader.request(THUMB, photo, THUMB_SIZE):
                self._waiting.add(photo)
        return None

    def _loaded(self, kind: str, photo: Path, image: QImage) -> None:
        if kind != THUMB or photo not in self._waiting:
            return
        self._waiting.discard(photo)
        self._thumbs[photo] = QPixmap.fromImage(image)
        while len(self._thumbs) > MAX_THUMBS:
            self._thumbs.popitem(last=False)
        self.refresh(photo)


class ThumbDelegate(QStyledItemDelegate):
    def __init__(self, cell: QSize, parent: QWidget) -> None:
        super().__init__(parent)
        self.cell = cell

    def sizeHint(self, option, index) -> QSize:
        return self.cell

    def paint(self, painter: QPainter, option, index) -> None:
        colors = theme.current
        painter.save()
        painter.setRenderHints(SMOOTH)
        box = QRectF(option.rect).adjusted(5, 5, -5, -5)
        shape = QPainterPath()
        shape.addRoundedRect(box, 6, 6)
        painter.fillPath(shape, QColor(colors.raised))
        thumb = index.data(Qt.ItemDataRole.DecorationRole)
        if thumb is not None and not thumb.isNull():
            size = thumb.size().scaled(box.size().toSize(), Qt.AspectRatioMode.KeepAspectRatioByExpanding)
            place = QRect(0, 0, size.width(), size.height())
            place.moveCenter(box.center().toPoint())
            painter.setClipPath(shape)
            painter.drawPixmap(place, thumb)
            painter.setClipping(False)
        elif index.data(FAILED):
            painter.setPen(QColor(colors.muted))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, "Can't open")
        marked = index.data(MARKED)
        is_current = index == option.widget.currentIndex()
        if marked or is_current:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors.text if is_current else colors.accent), 3))
            painter.drawRoundedRect(box.adjusted(-2, -2, 2, 2), 8, 8)
        if marked:
            draw_check(painter, box.topRight() + QPointF(-14, 14), 10)
        painter.restore()


class ThumbList(QListView):
    """One row of thumbnails, or a grid of them."""

    def __init__(self, model: PhotoModel, cell: QSize, grid: bool) -> None:
        super().__init__()
        self.setModel(model)
        self.setItemDelegate(ThumbDelegate(cell, self))
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(grid)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setAccessibleName("All photos")
        off = Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        self.setHorizontalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        if grid:
            self.setHorizontalScrollBarPolicy(off)
            self.setViewportMargins(12, 10, 4, 0)
        else:
            self.setViewportMargins(12, 0, 12, 0)
            self.setVerticalScrollBarPolicy(off)
            self.setHorizontalScrollBarPolicy(off)
            self.setFixedHeight(cell.height())
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def wheelEvent(self, event) -> None:
        if self.isWrapping():
            super().wheelEvent(event)
            return
        delta = event.angleDelta()
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() - (delta.y() or delta.x()))
        event.accept()


class PhotoView(QWidget):
    """The large photo."""

    def __init__(self) -> None:
        super().__init__()
        self.pixmap: QPixmap | None = None
        self.marked = False
        self.message = ""
        self.setMinimumSize(240, 160)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def show_photo(self, pixmap: QPixmap | None, marked: bool, message: str = "") -> None:
        self.pixmap, self.marked, self.message = pixmap, marked, message
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHints(SMOOTH)
        area = self.rect().adjusted(16, 16, -16, -16)
        if self.pixmap is None or self.pixmap.isNull():
            painter.setPen(QColor(theme.current.muted))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, self.message)
            return
        size = self.pixmap.size()
        ratio = self.devicePixelRatioF()
        natural = QSize(round(size.width() / ratio), round(size.height() / ratio))
        if natural.width() > area.width() or natural.height() > area.height():
            natural = natural.scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
        place = QRect(0, 0, natural.width(), natural.height())
        place.moveCenter(area.center())
        painter.drawPixmap(place, self.pixmap)
        if self.marked:
            painter.setPen(QPen(QColor(theme.current.accent), 5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(place.adjusted(-3, -3, 3, 3), 4, 4)
            draw_check(painter, QPointF(place.topRight()) + QPointF(-30, 30), 18)
