"""Finding photos and copying or moving them. Nothing in here needs Qt."""

from __future__ import annotations

import os
import re
import shutil
import stat
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

PHOTO_TYPES = frozenset({".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff"})
# Photos the app cannot show. They are counted, so nobody thinks they are lost.
UNSUPPORTED_TYPES = frozenset(
    {".heic", ".heif", ".avif", ".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".orf", ".rw2"}
)


@dataclass
class Folder:
    path: Path
    photos: list[Path]
    unsupported: int


@dataclass
class Result:
    done: list[tuple[Path, Path]] = field(default_factory=list)  # (from, to)
    failed: list[tuple[Path, str]] = field(default_factory=list)  # (photo, reason)
    cancelled: bool = False

    @property
    def renamed(self) -> int:
        return sum(source.name != target.name for source, target in self.done)


def natural_key(name: str) -> list[tuple[int, int, str]]:
    """Sort IMG_2 before IMG_10."""
    return [
        (0, int(part), "") if part.isdecimal() else (1, 0, part)
        for part in re.split(r"(\d+)", name.casefold())
        if part
    ]


def scan(path: str | Path) -> Folder:
    """List the photos directly inside a folder. Raises OSError if it cannot be read."""
    path = Path(path).absolute()
    photos, unsupported = [], 0
    with os.scandir(path) as entries:
        for entry in entries:
            kind = os.path.splitext(entry.name)[1].lower()
            # macOS leaves "._name.jpg" files on USB sticks. They are not photos.
            if entry.name.startswith("._") or kind not in PHOTO_TYPES | UNSUPPORTED_TYPES:
                continue
            if not entry.is_file():
                continue
            if kind in PHOTO_TYPES:
                photos.append(path / entry.name)
            else:
                unsupported += 1
    photos.sort(key=lambda photo: (natural_key(photo.name), photo.name))
    return Folder(path, photos, unsupported)


def same_folder(a: str | Path, b: str | Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _reserve(folder: Path, name: str) -> Path:
    """Create an empty file under a free name, so no existing file is ever replaced."""
    stem, suffix = os.path.splitext(name)
    number = 1
    while True:
        target = folder / (name if number == 1 else f"{stem} ({number}){suffix}")
        if not os.path.lexists(target):
            try:
                os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return target
            except FileExistsError:
                pass
        number += 1


def _discard(target: Path) -> None:
    """Remove a file that _reserve made, even if it has become read-only."""
    try:
        target.unlink(missing_ok=True)
    except PermissionError:
        os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
        target.unlink(missing_ok=True)


def _copy(source: Path, target: Path) -> None:
    shutil.copyfile(source, target)
    if source.stat().st_size != target.stat().st_size:
        raise OSError("The copy is not complete")
    shutil.copystat(source, target)


def _place(source: Path, folder: Path, move: bool) -> Path:
    if not source.is_file():
        raise FileNotFoundError("The photo is no longer there")
    target = _reserve(folder, source.name)
    try:
        if move:
            try:
                os.replace(source, target)
                return target
            except OSError:
                pass  # Another drive: copy first, then remove the original.
        _copy(source, target)
        if move:
            source.unlink()
    except BaseException:
        _discard(target)
        raise
    return target


def transfer(
    photos: Iterable[Path],
    folder: str | Path,
    *,
    move: bool = False,
    progress: Callable[[int], None] = lambda count: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Result:
    """Copy or move photos. One that fails is reported and the others still go on."""
    folder, result = Path(folder), Result()
    for count, photo in enumerate(photos, 1):
        if cancelled():
            result.cancelled = True
            break
        try:
            if same_folder(photo.parent, folder):
                raise OSError("The photo is already in this folder")
            result.done.append((photo, _place(photo, folder, move)))
        except OSError as error:
            result.failed.append((photo, error.strerror or str(error)))
        progress(count)
    return result
