"""Loads photos in the background, so the window never freezes."""

from __future__ import annotations

import itertools
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QImage, QImageIOHandler, QImageReader

THUMB = "thumb"
FULL = "full"
THUMB_SIZE = QSize(320, 240)


def read_image(path: Path, box: QSize) -> QImage:
    """Read a photo the right way up, no larger than box. A null image means it failed."""
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    reader.setDecideFormatFromContent(True)
    size = reader.size()
    if size.isValid():
        turned = QImageIOHandler.Transformation.TransformationRotate90
        if (reader.transformation() & turned) == turned:
            box = box.transposed()
        if size.width() > box.width() or size.height() > box.height():
            fitted = size.scaled(box, Qt.AspectRatioMode.KeepAspectRatio)
            reader.setScaledSize(fitted.expandedTo(QSize(1, 1)))
    return reader.read()


class _Task(QRunnable):
    def __init__(self, loader: Loader, kind: str, path: Path, box: QSize) -> None:
        super().__init__()
        self.loader, self.kind, self.path, self.box = loader, kind, path, box
        self.generation = loader.generation

    def run(self) -> None:
        if self.generation == self.loader.generation:
            image = read_image(self.path, self.box)
            self.loader.loaded.emit(self.kind, self.path, image)


class Loader(QObject):
    loaded = Signal(str, object, QImage)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        QImageReader.setAllocationLimit(1024)  # MB. Large panoramas need more than the default.
        self.generation = 0
        self.paused = False
        self._order = itertools.count()
        self._pools = {THUMB: QThreadPool(self), FULL: QThreadPool(self)}
        cores = QThreadPool.globalInstance().maxThreadCount()
        self._pools[THUMB].setMaxThreadCount(max(1, min(4, cores - 2)))
        self._pools[FULL].setMaxThreadCount(2)

    def request(self, kind: str, path: Path, box: QSize) -> bool:
        if self.paused:
            return False
        # The newest request goes first: it is what the person is looking at now.
        self._pools[kind].start(_Task(self, kind, path, box), next(self._order))
        return True

    def reset(self) -> None:
        self.generation += 1
        for pool in self._pools.values():
            pool.clear()

    def pause(self) -> None:
        """Let go of every file. Windows cannot move a file that is being read."""
        self.paused = True
        self.reset()
        for pool in self._pools.values():
            pool.waitForDone()
