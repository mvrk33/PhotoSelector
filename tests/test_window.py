import time

import pytest
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage, QImageIOHandler, QImageWriter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from photo_selector import theme
from photo_selector.finish import FinishDialog
from photo_selector.images import read_image
from photo_selector.state import State
from photo_selector.window import MainWindow

Key = Qt.Key
SMALL_GIF = bytes.fromhex("47494638396101000100800000ffffff0000002c00000000010001000002024401003b")


@pytest.fixture(scope="session")
def app():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    theme.apply(app)
    return app


@pytest.fixture
def boxes(monkeypatch):
    seen = []
    for name in ("information", "warning"):
        monkeypatch.setattr(QMessageBox, name, lambda *args: seen.append(args[2]))
    monkeypatch.setattr(QMessageBox, "exec", lambda self: seen.append(self.text()))
    return seen


@pytest.fixture
def photos(tmp_path):
    folder = tmp_path / "photos"
    folder.mkdir()
    for number, color in enumerate(("red", "green", "blue", "orange"), 1):
        image = QImage(300, 200, QImage.Format.Format_RGB32)
        image.fill(QColor(color))
        assert image.save(str(folder / f"{number}.png"))
    return folder


@pytest.fixture
def window(app, photos, tmp_path, boxes):
    window = MainWindow(State(tmp_path / "state.json"))
    window.show()
    assert QTest.qWaitForWindowActive(window)
    assert window.open_folder(photos)
    yield window
    wait(lambda: not getattr(window, "_thread", None))
    window.close()


def wait(done, seconds=5):
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, "took too long"
        QTest.qWait(10)


def press(window, *keys):
    if not window.isActiveWindow():  # The offscreen display does not do this after a dialog.
        window.activateWindow()
        assert QTest.qWaitForWindowActive(window)
    for key in keys:
        QTest.keyClick(window, key)


def names(window):
    return sorted(photo.name for photo in window.model.marks)


def finish(window, change):
    def answer():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, FinishDialog)
        change(dialog)
        dialog.go.click() if dialog.go.isEnabled() else dialog.reject()

    QTimer.singleShot(50, answer)
    window.finish_selection()
    wait(lambda: not getattr(window, "_thread", None))


def test_keyboard(window):
    press(window, Key.Key_Left, Key.Key_Space, Key.Key_Right, Key.Key_Space, Key.Key_End, Key.Key_Right, Key.Key_Space)
    assert names(window) == ["1.png", "2.png", "4.png"] and window.current.name == "4.png"
    press(window, Key.Key_Space, Key.Key_Home)
    assert names(window) == ["1.png", "2.png"] and window.current.name == "1.png"
    assert window.mark.text() == "Selected" and window.finish.text() == "Finish with 2 photos"


def test_keys_work_in_the_grid_and_after_a_click(window):
    QTest.mouseClick(window.mark, Qt.MouseButton.LeftButton)
    press(window, Key.Key_Right, Key.Key_Space, Key.Key_G)
    assert window.center.currentWidget() is window.grid
    for key in (Key.Key_Right, Key.Key_Space):
        QTest.keyClick(window.grid, key)
    assert names(window) == ["1.png", "2.png", "3.png"]


def test_space_presses_the_button_that_tab_chose(window):
    window.next.setFocus(Qt.FocusReason.TabFocusReason)
    press(window, Key.Key_Space)
    assert window.current.name == "2.png" and names(window) == []


def test_photo_and_thumbnails_load(window):
    wait(lambda: window.view.pixmap is not None)
    assert window.view.pixmap.size() == QSize(300, 200)
    wait(lambda: len(window.model._thumbs) == 4)


def test_selection_is_remembered(window, photos, tmp_path):
    press(window, Key.Key_Space, Key.Key_End, Key.Key_Space)
    again = MainWindow(State(tmp_path / "state.json"))
    again.open_folder(photos)
    assert names(again) == ["1.png", "4.png"]
    again.close()


def test_only_selected(window):
    press(window, Key.Key_F)
    assert len(window.model.rows) == 4 and not window.only_marked.isChecked()
    press(window, Key.Key_Space, Key.Key_End, Key.Key_Space, Key.Key_F)
    assert [photo.name for photo in window.model.rows] == ["1.png", "4.png"]
    press(window, Key.Key_F)
    assert len(window.model.rows) == 4 and window.current.name == "4.png"


def test_copy(window, tmp_path):
    target = tmp_path / "out"
    target.mkdir()
    (target / "1.png").write_text("OLD")
    press(window, Key.Key_Space)
    finish(window, lambda dialog: dialog.folder.setText(str(target)))
    assert (target / "1.png").read_text() == "OLD" and (target / "1 (2).png").exists()
    assert "Copied 1 photo" in window.banner_text.text() and "new name" in window.banner_text.text()
    assert names(window) == ["1.png"]


def test_move_some_then_all(window, photos, tmp_path):
    target = tmp_path / "out"
    target.mkdir()

    def move(dialog):
        dialog.move_.setChecked(True)
        dialog.folder.setText(str(target))

    press(window, Key.Key_Right, Key.Key_Space)
    finish(window, move)
    assert [p.name for p in window.model.rows] == ["1.png", "3.png", "4.png"]
    assert window.current.name == "3.png" and names(window) == []
    for _ in range(3):
        press(window, Key.Key_Home if _ == 0 else Key.Key_Right, Key.Key_Space)
    finish(window, move)
    assert window.pages.currentIndex() == 0 and list(photos.iterdir()) == []
    assert len(list(target.iterdir())) == 4
    assert window.open_folder(target)


def test_photos_can_be_moved_while_they_load(window, photos, tmp_path):
    target = tmp_path / "out"
    target.mkdir()
    for _ in range(5):
        for folder, other in ((photos, target), (target, photos)):
            window.open_folder(folder)
            window.model.marks = set(window.folder.photos)
            QApplication.processEvents()
            window._transfer(window.folder.photos, other, move=True)
            wait(lambda: not window._thread)
            assert len(list(other.iterdir())) == 4


def test_same_or_missing_folder_is_refused(window, photos):
    press(window, Key.Key_Space)
    for folder in (photos, photos / "gone", "", "."):
        finish(window, lambda dialog, f=folder: (dialog.folder.setText(str(f)), check(dialog)))
    assert len(list(photos.iterdir())) == 4


def check(dialog):
    assert not dialog.go.isEnabled()


def test_names(window):
    press(window, Key.Key_Space, Key.Key_End, Key.Key_Space)
    finish(window, lambda dialog: dialog.names.setChecked(True))
    assert QGuiApplication.clipboard().text() == "1.png\n4.png"


def test_failed_photos_are_reported(window, photos, tmp_path, boxes):
    press(window, Key.Key_Space)
    wait(lambda: not window.model._waiting and not window._loading)  # Windows locks files that are read.
    (photos / "1.png").unlink()
    finish(window, lambda dialog: dialog.folder.setText(str(tmp_path)))
    assert "1 photo could not be copied" in boxes[-1]


def test_damaged_photo(window, photos):
    (photos / "0.jpg").write_text("not a photo")
    window.open_folder(photos)
    wait(lambda: window.view.pixmap is not None)
    assert window.view.pixmap.isNull() and "can't be opened" in window.view.message


def test_empty_and_missing_folders(window, tmp_path, boxes):
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "a.heic").touch()
    assert not window.open_folder(empty) and "HEIC" in boxes[-1]
    assert not window.open_folder(tmp_path / "gone")
    assert window.current.name == "1.png"  # The old folder stays open.


def test_cancelled_folder_choice(window, monkeypatch):
    monkeypatch.setattr("photo_selector.window.QFileDialog.getExistingDirectory", lambda *args: "")
    window.choose_folder()
    assert window.current.name == "1.png"


def test_opening_a_photo_shows_that_photo(window, photos):
    window.open_path(photos / "3.png")
    assert window.current.name == "3.png"


def test_turned_photo_and_other_formats(app, tmp_path):
    image = QImage(400, 200, QImage.Format.Format_RGB32)
    image.fill(QColor("red"))
    writer = QImageWriter(str(tmp_path / "turned.jpg"))
    writer.setTransformation(QImageIOHandler.Transformation.TransformationRotate90)
    assert writer.write(image)
    assert read_image(tmp_path / "turned.jpg", QSize(1000, 100)).size() == QSize(50, 100)
    for kind in ("webp", "tiff", "bmp"):
        assert image.save(str(tmp_path / f"a.{kind}"))
        assert read_image(tmp_path / f"a.{kind}", QSize(100, 100)).size() == QSize(100, 50)
    (tmp_path / "a.gif").write_bytes(SMALL_GIF)
    assert read_image(tmp_path / "a.gif", QSize(100, 100)).size() == QSize(1, 1)
