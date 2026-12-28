"""Starts the app: photo-selector [folder]"""

from __future__ import annotations

import argparse
import sys
from importlib.resources import files
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication

from photo_selector import __version__, theme
from photo_selector.state import State
from photo_selector.window import MainWindow


def main() -> int:
    parser = argparse.ArgumentParser(prog="photo-selector", description="Pick the best photos in a folder, then copy or move them.")
    parser.add_argument("folder", nargs="?", help="folder with photos, or one photo in it")
    parser.add_argument("--state", type=Path, help="file that remembers your selection (default: in your user folder)")
    parser.add_argument("--version", action="version", version=f"Photo Selector {__version__}")
    options = parser.parse_args()

    if sys.platform == "win32":  # Own taskbar icon, instead of the one of Python.
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mvrk33.PhotoSelector")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Photo Selector")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    icon = QPixmap()
    icon.loadFromData(files("photo_selector").joinpath("assets/icon.png").read_bytes())
    app.setWindowIcon(QIcon(icon))
    theme.apply(app)
    app.styleHints().colorSchemeChanged.connect(lambda _: theme.apply(app))

    data = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    window = MainWindow(State(options.state or Path(data) / "state.json"))
    window.resize(1200, 800)
    window.show()
    if options.folder:
        window.open_path(options.folder)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
