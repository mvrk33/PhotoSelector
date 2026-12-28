"""The main window."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QProgressDialog, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from . import core
from .finish import FinishDialog, TransferThread, count
from .images import FULL, Loader
from .state import State
from .widgets import PhotoModel, PhotoView, ThumbList

KEPT_PHOTOS = 7  # Large photos kept in memory, so going back and forth is instant.


def button(text: str, action=None, name: str = "", tip: str = "", checkable: bool = False) -> QPushButton:
    result = QPushButton(text, objectName=name, toolTip=tip, checkable=checkable)
    # Clicking must not take the keyboard away from the photos. Tab still reaches every button.
    result.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    if action:
        result.clicked.connect(lambda: action())
    return result


def bar(*items: QWidget | int) -> QWidget:
    """A row of widgets. A 0 is a gap that stretches."""
    widget = QWidget(objectName="bar")
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(16, 10, 16, 10)
    layout.setSpacing(8)
    for item in items:
        layout.addStretch(1) if item == 0 else layout.addWidget(item)
    return widget


class MainWindow(QMainWindow):
    def __init__(self, state: State) -> None:
        super().__init__()
        self.state = state
        self.folder: core.Folder | None = None
        self.current: Path | None = None
        self.loader = Loader(self)
        self.model = PhotoModel(self.loader)
        self._photos: OrderedDict[Path, QPixmap] = OrderedDict()
        self._loading: set[Path] = set()
        self._banner_folder: Path | None = None
        self.loader.loaded.connect(self._photo_loaded)

        self.setWindowTitle("Photo Selector")
        self.setAcceptDrops(True)
        self.setMinimumSize(820, 560)
        self.pages = QStackedWidget()
        self.pages.addWidget(self._make_welcome())
        self.pages.addWidget(self._make_browser())
        self.setCentralWidget(self.pages)
        self._make_shortcuts()
        self._fill_recent()

    # Building the window

    def _make_welcome(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout()
        column.setSpacing(12)
        title = QLabel("Pick your best photos", objectName="title")
        text = QLabel("Open a folder, press Space on the photos you want,\nthen copy or move them all at once.", objectName="muted")
        for label in (title, text):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.open_first = button("Open folder…", self.choose_folder, "primary")
        hint = QLabel("or drop a folder here", objectName="muted", alignment=Qt.AlignmentFlag.AlignCenter)
        self.recent = QVBoxLayout()
        self.recent.setSpacing(6)
        for item in (title, text):
            column.addWidget(item)
        column.addSpacing(8)
        column.addWidget(self.open_first, 0, Qt.AlignmentFlag.AlignCenter)
        column.addWidget(hint)
        column.addSpacing(16)
        column.addLayout(self.recent)
        outer = QVBoxLayout(page)
        outer.addStretch(1)
        outer.addLayout(column)
        outer.addStretch(1)
        return page

    def _make_browser(self) -> QWidget:
        page = QWidget()
        self.folder_label = QLabel(objectName="strong")
        self.total_label = QLabel(objectName="muted")
        self.one_button = button("Photo", lambda: self.show_grid(False), tip="One photo at a time (G)", checkable=True)
        self.grid_button = button("Grid", lambda: self.show_grid(True), tip="All photos (G)", checkable=True)
        views = QButtonGroup(self)
        views.addButton(self.one_button)
        views.addButton(self.grid_button)
        self.one_button.setChecked(True)
        self.only_marked = button("Selected only", self.filter_changed, tip="Show only the photos you selected (F)", checkable=True)
        top = bar(
            button("Open folder…", self.choose_folder, tip="Ctrl+O"), self.folder_label, self.total_label, 0,
            self.only_marked, self.one_button, self.grid_button,
        )

        self.banner = QFrame(objectName="banner")
        self.banner_text = QLabel(wordWrap=True)
        self.banner_open = button("Show folder", self._open_banner_folder)
        line = QHBoxLayout(self.banner)
        line.setContentsMargins(16, 0, 16, 10)
        line.addWidget(self.banner_text, 1)
        line.addWidget(self.banner_open)
        line.addWidget(button("Dismiss", self.banner.hide))
        self.banner.hide()

        self.view = PhotoView()
        self.grid = ThumbList(self.model, QSize(208, 164), grid=True)
        self.strip = ThumbList(self.model, QSize(118, 92), grid=False)
        for thumbs in (self.grid, self.strip):
            thumbs.clicked.connect(lambda index: self.go_to(index.row()))
        self.grid.selectionModel().currentChanged.connect(lambda index, _: self.go_to(index.row()))
        self.grid.doubleClicked.connect(lambda _: self.show_grid(False))
        self.center = QStackedWidget()
        self.center.addWidget(self.view)
        self.center.addWidget(self.grid)

        self.name_label = QLabel(objectName="strong")
        self.name_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.position_label = QLabel(objectName="muted")
        self.previous = button("Previous", lambda: self.step(-1), tip="Left arrow")
        self.next = button("Next", lambda: self.step(1), tip="Right arrow")
        self.mark = button("Select", self.toggle_mark, tip="Space", checkable=True)
        self.mark.setMinimumWidth(110)
        self.finish = button("Finish", self.finish_selection, "primary", "Enter")
        left = QWidget()
        about = QVBoxLayout(left)
        about.setContentsMargins(0, 0, 0, 0)
        about.setSpacing(0)
        about.addWidget(self.name_label)
        about.addWidget(self.position_label)
        right = QWidget()
        end = QHBoxLayout(right)
        end.setContentsMargins(0, 0, 0, 0)
        end.addStretch(1)
        end.addWidget(self.finish)
        bottom = bar(left, self.previous, self.mark, self.next, right)
        bottom.layout().setStretchFactor(left, 1)
        bottom.layout().setStretchFactor(right, 1)
        for side in (left, right):  # Equal sides keep the three buttons in the middle.
            side.setMinimumWidth(200)
            policy = side.sizePolicy()
            policy.setHorizontalPolicy(policy.Policy.Ignored)
            side.setSizePolicy(policy)

        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        for item in (top, self.banner):
            layout.addWidget(item)
        layout.addWidget(self.center, 1)
        layout.addWidget(self.strip)
        layout.addWidget(bottom)
        return page

    def _make_shortcuts(self) -> None:
        for keys, action in (
            (("Left",), lambda: self.step(-1)), (("Right",), lambda: self.step(1)),
            (("Home",), lambda: self.go_to(0)), (("End",), lambda: self.go_to(len(self.model.rows) - 1)),
            (("Space",), lambda: self._press(self.toggle_mark)),
            (("Return", "Enter"), lambda: self._press(self.finish_selection)),
            (("G",), lambda: self.show_grid(not self.grid_button.isChecked())),
            (("F",), self.only_marked.click), (("Ctrl+O",), self.choose_folder),
        ):
            for key in keys:
                QShortcut(QKeySequence(key), self, activated=action)

    def _press(self, action) -> None:
        """Space and Enter press the button that Tab chose, if there is one."""
        focused = QApplication.focusWidget()
        if isinstance(focused, QAbstractButton):
            focused.click()
        else:
            action()

    def _fill_recent(self) -> None:
        while item := self.recent.takeAt(0):
            item.widget().deleteLater()
        for path in filter(lambda item: Path(item).is_dir(), self.state.recent):
            entry = button(Path(path).name or path, lambda path=path: self.open_folder(path), "recent", path)
            entry.setFixedWidth(360)
            self.recent.addWidget(entry, 0, Qt.AlignmentFlag.AlignCenter)

    # Folders

    def choose_folder(self) -> None:
        start = str(self.folder.path) if self.folder else next(iter(self.state.recent), "")
        if chosen := QFileDialog.getExistingDirectory(self, "Choose the folder with your photos", start):
            self.open_folder(chosen)

    def open_folder(self, path: str | Path, show: str = "") -> bool:
        try:
            folder = core.scan(path)
        except OSError as error:
            QMessageBox.warning(self, "Photo Selector", f"This folder can't be opened.\n{error.strerror or error}")
            return False
        if not folder.photos:
            more = f" It has {count(folder.unsupported)} in formats this app can't show, such as HEIC or RAW." if folder.unsupported else ""
            QMessageBox.information(self, "Photo Selector", f"There are no photos to show in “{folder.path.name}”.{more}")
            return False
        self.loader.reset()
        self.model.forget_images()
        self._photos.clear()
        self._loading.clear()
        self.folder = folder
        marked = set(self.state.marks.get(str(folder.path), ()))
        self.model.marks = {photo for photo in folder.photos if photo.name in marked}
        self.state.add_recent(folder.path)
        self.state.save()
        self.only_marked.setChecked(False)
        self.banner.hide()
        self.pages.setCurrentIndex(1)
        self._focus_photos()
        self._show_rows(folder.photos, folder.path / show if show else None)
        if folder.unsupported:
            self.say(f"{count(folder.unsupported)} in formats this app can't show, such as HEIC or RAW, are not listed here.")
        return True

    def _show_rows(self, rows: list[Path], keep: Path | None) -> None:
        old_row = max(0, self.model.row_of(self.current)) if self.current else 0
        self.model.show_photos(rows)
        row = self.model.row_of(keep) if keep else 0
        self.go_to(row if row >= 0 else min(old_row, len(rows) - 1))

    # Looking around

    def _focus_photos(self) -> None:
        """Give the keyboard to the photos, so Space selects and does not press a button."""
        self.center.currentWidget().setFocus()

    def step(self, by: int) -> None:
        if self.current:
            self.go_to(self.model.row_of(self.current) + by)

    def go_to(self, row: int) -> None:
        if not 0 <= row < len(self.model.rows):
            return
        self.current = self.model.rows[row]
        index = self.model.index(row)
        for thumbs in (self.grid, self.strip):
            if thumbs.currentIndex() != index:
                thumbs.setCurrentIndex(index)
            thumbs.scrollTo(index, thumbs.ScrollHint.EnsureVisible if thumbs is self.grid else thumbs.ScrollHint.PositionAtCenter)
            thumbs.viewport().update()
        if not self.grid_button.isChecked():
            for near in (row - 1, row + 1, row):  # The last request is loaded first.
                if 0 <= near < len(self.model.rows):
                    self._load(self.model.rows[near])
        self.refresh()

    def _load(self, photo: Path) -> None:
        if photo in self._photos:
            self._photos.move_to_end(photo)
        elif photo not in self._loading:
            if self.loader.request(FULL, photo, self.screen().size() * self.devicePixelRatioF()):
                self._loading.add(photo)

    def _photo_loaded(self, kind: str, photo: Path, image: QImage) -> None:
        if kind != FULL or photo not in self._loading:
            return
        self._loading.discard(photo)
        self._photos[photo] = QPixmap.fromImage(image)
        while len(self._photos) > KEPT_PHOTOS:
            self._photos.popitem(last=False)
        if photo == self.current:
            self.refresh()

    def show_grid(self, grid: bool) -> None:
        (self.grid_button if grid else self.one_button).setChecked(True)
        self.center.setCurrentIndex(int(grid))
        self.strip.setVisible(not grid)
        if self.current:
            self.go_to(self.model.row_of(self.current))
        self._focus_photos()

    def filter_changed(self) -> None:
        if not self.folder:
            return
        if self.only_marked.isChecked():
            rows = [photo for photo in self.folder.photos if photo in self.model.marks]
            if not rows:
                self.only_marked.setChecked(False)
                self.say("You have not selected any photos yet.")
                return
        else:
            rows = self.folder.photos
        self._show_rows(rows, self.current)

    # Selecting

    def toggle_mark(self) -> None:
        if not self.current or not self.folder:
            return
        self.model.marks ^= {self.current}
        self.model.refresh(self.current)
        self._save_marks()
        self.refresh()

    def _save_marks(self) -> None:
        names = [photo.name for photo in self.folder.photos if photo in self.model.marks]
        self.state.set_marks(self.folder.path, names)
        if not self.state.save():
            self.say("Your selection could not be saved. It is lost if you close the app.")

    def refresh(self) -> None:
        """Bring every label and button up to date."""
        photo, marks = self.current, self.model.marks
        if not photo or not self.folder:
            return
        row, rows = self.model.row_of(photo), self.model.rows
        marked = photo in marks
        pixmap = self._photos.get(photo)
        failed = pixmap is not None and pixmap.isNull()
        self.view.show_photo(pixmap, marked, "This photo can't be opened. The file may be damaged." if failed else "Loading…")
        self.view.setAccessibleName(f"{photo.name}, selected" if marked else photo.name)
        self.mark.setChecked(marked)
        self.mark.setText("Selected" if marked else "Select")
        for step, possible in ((self.previous, row > 0), (self.next, row < len(rows) - 1)):
            if step.hasFocus() and not possible:
                self._focus_photos()  # Or the focus jumps to another button.
            step.setEnabled(possible)
        self.name_label.setText(photo.name)
        self.name_label.setToolTip(photo.name)
        self.position_label.setText(f"{row + 1:,} of {len(rows):,}")
        self.folder_label.setText(self.folder.path.name or str(self.folder.path))
        self.folder_label.setToolTip(str(self.folder.path))
        self.total_label.setText(count(len(self.folder.photos)))
        self.finish.setEnabled(bool(marks))
        self.finish.setText(f"Finish with {count(len(marks))}" if marks else "Finish")
        self.setWindowTitle(f"{photo.name} – Photo Selector")

    # Finishing

    def finish_selection(self) -> None:
        if not self.folder:
            return
        photos = [photo for photo in self.folder.photos if photo in self.model.marks]
        if not photos:
            self.say("Select a photo first. Press Space on the ones you want.")
            return
        dialog = FinishDialog(self, self.folder.path, len(photos), self.state.destination)
        if dialog.exec() != FinishDialog.DialogCode.Accepted:
            return
        if dialog.names.isChecked():
            QGuiApplication.clipboard().setText("\n".join(photo.name for photo in photos))
            self.say(f"The names of {count(len(photos))} are ready to paste.")
            return
        self.state.destination = str(dialog.destination)
        self.state.save()
        self._transfer(photos, dialog.destination, dialog.move_.isChecked())

    def _transfer(self, photos: list[Path], destination: Path, move: bool) -> None:
        self.loader.pause()
        self.model.forget_requests()
        self._loading.clear()
        thread = TransferThread(self, photos, destination, move)
        progress = QProgressDialog("Moving photos…" if move else "Copying photos…", "Stop", 0, len(photos), self)
        progress.setWindowTitle("Photo Selector")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumWidth(360)
        progress.setMinimumDuration(400)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        thread.progressed.connect(progress.setValue)
        progress.canceled.connect(thread.stop.set)
        thread.finished.connect(lambda: self._transferred(thread, progress, move))
        self._thread = thread
        self.pages.setEnabled(False)
        thread.start()

    def _transferred(self, thread: TransferThread, progress: QProgressDialog, move: bool) -> None:
        progress.canceled.disconnect()
        progress.close()
        progress.deleteLater()
        self.pages.setEnabled(True)
        self._focus_photos()
        self.loader.paused = False
        self._thread = None
        result = thread.result
        thread.deleteLater()
        gone = {source for source, _ in result.done} if move else set()
        text = f"{'Moved' if move else 'Copied'} {count(len(result.done))} to “{thread.destination.name or thread.destination}”."
        if result.renamed:
            text += f" {count(result.renamed)} got a new name, because the old one was taken."
        if result.cancelled:
            text = "Stopped. " + text
        if gone:
            self.folder.photos = [photo for photo in self.folder.photos if photo not in gone]
            self.model.marks -= gone
            self._save_marks()
            if self.folder.photos:
                self.only_marked.setChecked(False)
                self._show_rows(self.folder.photos, self.current)
            else:
                self.current = self.folder = None
                self.model.show_photos([])
                self._fill_recent()
                self.pages.setCurrentIndex(0)
                self.setWindowTitle("Photo Selector")
        if self.folder:
            self.go_to(self.model.row_of(self.current))  # Load what was put off.
            self.say(text, thread.destination)
        elif not result.failed:
            QMessageBox.information(self, "Photo Selector", text)
        if result.failed:
            lines = [f"{photo.name}: {reason}" for photo, reason in result.failed]
            box = QMessageBox(QMessageBox.Icon.Warning, "Photo Selector", f"{text}\n\n{count(len(lines))} could not be {'moved' if move else 'copied'}. The originals are still in place.", parent=self)
            box.setInformativeText("\n".join(lines[:5]) + ("\n…" if len(lines) > 5 else ""))
            box.setDetailedText("\n".join(lines))
            box.exec()

    # Messages, dropping and closing

    def say(self, text: str, folder: Path | None = None) -> None:
        self.banner_text.setText(text)
        self._banner_folder = folder
        self.banner_open.setVisible(folder is not None)
        self.banner.show()

    def _open_banner_folder(self) -> None:
        if self._banner_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._banner_folder)))

    def dragEnterEvent(self, event) -> None:
        if any(url.isLocalFile() for url in event.mimeData().urls()) and self.pages.isEnabled():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        self.open_path(next(url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()))
        event.acceptProposedAction()

    def open_path(self, path: str | Path) -> bool:
        """Open a folder, or the folder of a photo with that photo in view."""
        path = Path(path)
        return self.open_folder(path.parent, path.name) if path.is_file() else self.open_folder(path)

    def closeEvent(self, event) -> None:
        if getattr(self, "_thread", None):
            event.ignore()  # Finish or stop the copying first.
            return
        self.loader.pause()
        super().closeEvent(event)
