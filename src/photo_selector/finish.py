"""The Finish window, and the copying or moving that follows."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QVBoxLayout, QWidget,
)

from . import core


def count(number: int) -> str:
    return "1 photo" if number == 1 else f"{number:,} photos"


class FinishDialog(QDialog):
    def __init__(self, parent: QWidget, source: Path, number: int, destination: str) -> None:
        super().__init__(parent)
        self.source, self.number = source, number
        self.setWindowTitle("Finish")
        self.setMinimumWidth(520)
        heading = QLabel(f"What should happen with {count(number)}?", objectName="heading")
        self.copy = QRadioButton("&Copy to a folder. The originals stay where they are.")
        self.move_ = QRadioButton("&Move to a folder")
        self.names = QRadioButton("Copy the file &names, to paste into a message")
        self.copy.setChecked(True)

        self.folder = QLineEdit(destination if Path(destination or "?").is_dir() else "")
        self.folder.setPlaceholderText("Choose a folder")
        self.folder.setAccessibleName("Destination folder")
        self.browse = QPushButton("&Browse…", clicked=self._browse)
        row = QHBoxLayout()
        row.addWidget(self.folder, 1)
        row.addWidget(self.browse)

        self.note = QLabel(objectName="muted", wordWrap=True)
        self.note.setMinimumHeight(40)
        cancel = QPushButton("Cancel", clicked=self.reject)
        self.go = QPushButton(objectName="primary", clicked=self.accept)
        self.go.setDefault(True)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(self.go)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)
        for item in (heading, self.copy, self.move_, self.names):
            layout.addWidget(item)
        layout.addLayout(row)
        layout.addWidget(self.note)
        layout.addLayout(buttons)
        for option in (self.copy, self.move_, self.names):
            option.toggled.connect(self._update)
        self.folder.textChanged.connect(self._update)
        self._update()

    @property
    def destination(self) -> Path:
        return Path(self.folder.text().strip())

    def _browse(self) -> None:
        start = self.folder.text() or str(self.source.parent)
        if chosen := QFileDialog.getExistingDirectory(self, "Choose where the photos go", start):
            self.folder.setText(str(Path(chosen)))

    def _update(self) -> None:
        names = self.names.isChecked()
        self.folder.setEnabled(not names)
        self.browse.setEnabled(not names)
        text = self.folder.text().strip()
        ready, note = True, "Files that are already in the folder are never replaced. A photo with the same name gets a number."
        if names:
            note = "One name per line."
        elif not text:
            ready = False
        elif not (self.destination.is_absolute() and self.destination.is_dir()):
            ready, note = False, "This folder does not exist."
        elif core.same_folder(self.destination, self.source):
            ready, note = False, "The photos are already in this folder. Choose another one."
        self.note.setText(note)
        self.go.setEnabled(ready)
        verb = "Move" if self.move_.isChecked() else "Copy"
        self.go.setText("Copy names" if names else f"{verb} {count(self.number)}")


class TransferThread(QThread):
    progressed = Signal(int)

    def __init__(self, parent: QWidget, photos: list[Path], destination: Path, move: bool) -> None:
        super().__init__(parent)
        self.photos, self.destination, self.move = photos, destination, move
        self.stop = threading.Event()
        self.result = core.Result()

    def run(self) -> None:
        self.result = core.transfer(
            self.photos, self.destination, move=self.move,
            progress=self.progressed.emit, cancelled=self.stop.is_set,
        )
