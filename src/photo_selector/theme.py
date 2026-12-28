"""Light and dark colours. The app follows the system setting."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class Colors:
    window: str
    surface: str
    raised: str
    border: str
    text: str
    muted: str
    accent: str
    on_accent: str


DARK = Colors("#17181a", "#202225", "#2d3034", "#3a3e43", "#f1f2f3", "#a9aeb4", "#3ecf6b", "#07210f")
LIGHT = Colors("#f4f5f6", "#ffffff", "#e8eaec", "#cfd3d7", "#1b1d1f", "#5a6067", "#18803d", "#ffffff")

STYLE = """
* {{ font-size: 14px; }}
QWidget#bar, QFrame#banner {{ background: {surface}; }}
QLabel {{ background: transparent; }}
QLabel#muted {{ color: {muted}; }}
QLabel#strong {{ font-weight: 600; }}
QLabel#title {{ font-size: 28px; font-weight: 600; }}
QLabel#heading {{ font-size: 18px; font-weight: 600; }}
QPushButton {{
    background: {raised}; color: {text}; border: 2px solid transparent;
    border-radius: 8px; padding: 7px 14px;
}}
QPushButton:hover {{ background: {border}; }}
QPushButton:focus {{ border-color: {text}; }}
QPushButton:disabled {{ color: {muted}; background: {surface}; }}
QPushButton:checked, QPushButton#primary {{ background: {accent}; color: {on_accent}; font-weight: 600; }}
QPushButton#primary:disabled {{ background: {raised}; color: {muted}; }}
QPushButton#recent {{ text-align: left; background: {surface}; }}
QPushButton#recent:hover {{ background: {raised}; }}
QListView {{ background: {window}; border: none; outline: none; }}
QLineEdit {{
    background: {surface}; color: {text}; border: 1px solid {border};
    border-radius: 8px; padding: 7px 10px;
}}
QRadioButton {{ spacing: 8px; padding: 4px 0; }}
QRadioButton::indicator {{
    width: 14px; height: 14px; border: 2px solid {muted}; border-radius: 9px; background: {surface};
}}
QRadioButton::indicator:checked {{
    width: 8px; height: 8px; border: 5px solid {accent}; border-radius: 9px; background: {on_accent};
}}
QRadioButton:focus {{ text-decoration: underline; }}
QToolTip {{ background: {raised}; color: {text}; border: 1px solid {border}; padding: 4px; }}
"""

current = DARK


def apply(app: QApplication) -> None:
    global current
    light = app.styleHints().colorScheme() == Qt.ColorScheme.Light
    current = LIGHT if light else DARK
    palette = QPalette()
    role = QPalette.ColorRole
    for name, color in (
        (role.Window, current.window), (role.Base, current.surface),
        (role.AlternateBase, current.raised), (role.Button, current.raised),
        (role.Text, current.text), (role.WindowText, current.text),
        (role.ButtonText, current.text), (role.PlaceholderText, current.muted),
        (role.Highlight, current.accent), (role.HighlightedText, current.on_accent),
        (role.Accent, current.accent), (role.Link, current.accent),
    ):
        palette.setColor(name, QColor(color))
    for name in (role.Text, role.WindowText, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, name, QColor(current.muted))
    app.setPalette(palette)
    app.setStyleSheet(STYLE.format(**vars(current)))
