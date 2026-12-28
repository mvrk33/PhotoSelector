"""Remembers marks, recent folders and the last destination between sessions."""

from __future__ import annotations

import json
import os
from pathlib import Path

MAX_FOLDERS = 50
MAX_RECENT = 5


class State:
    def __init__(self, file: Path) -> None:
        self.file = file
        self.marks: dict[str, list[str]] = {}
        self.recent: list[str] = []
        self.destination = ""
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
            self.marks = {str(k): [str(n) for n in v] for k, v in data["marks"].items()}
            self.recent = [str(folder) for folder in data["recent"]]
            self.destination = str(data["destination"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass  # First start, or a damaged file: begin with what could be read.

    def set_marks(self, folder: Path, names: list[str]) -> None:
        self.marks.pop(str(folder), None)
        if names:
            self.marks[str(folder)] = names  # The newest is last.
        for old in list(self.marks)[:-MAX_FOLDERS]:
            del self.marks[old]

    def add_recent(self, folder: Path) -> None:
        others = [item for item in self.recent if item != str(folder)]
        self.recent = [str(folder), *others][:MAX_RECENT]

    def save(self) -> bool:
        data = {"marks": self.marks, "recent": self.recent, "destination": self.destination}
        temporary = self.file.with_suffix(".tmp")
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(temporary, self.file)
            return True
        except OSError:
            return False
