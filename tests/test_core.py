import errno
import os
import stat

import pytest

from photo_selector import core
from photo_selector.state import State


@pytest.fixture
def folders(tmp_path):
    source, target = tmp_path / "source", tmp_path / "target"
    source.mkdir(), target.mkdir()
    for name in ("IMG_10.jpg", "IMG_2.JPG", "a.webp"):
        (source / name).write_bytes(name.encode())
    return source, target


def test_scan_sorts_naturally_and_counts_what_it_cannot_show(folders):
    source, _ = folders
    for name in ("x.heic", "y.CR3", "notes.txt", "._IMG_2.JPG"):
        (source / name).touch()
    (source / "folder.jpg").mkdir()
    found = core.scan(source)
    assert [p.name for p in found.photos] == ["a.webp", "IMG_2.JPG", "IMG_10.jpg"]
    assert found.unsupported == 2


def test_scan_handles_odd_names(tmp_path):
    for name in ("1.jpg", "a1.jpg", "².jpg", "1a.jpg", "é٣.jpg"):
        (tmp_path / name).touch()
    assert len(core.scan(tmp_path).photos) == 5


def test_scan_missing_folder(tmp_path):
    with pytest.raises(OSError):
        core.scan(tmp_path / "gone")


@pytest.mark.parametrize("move", [False, True])
def test_never_replaces_a_file(folders, move):
    source, target = folders
    (target / "IMG_10.jpg").write_text("OLD")
    (target / "IMG_10 (2).jpg").write_text("OLD 2")
    result = core.transfer([source / "IMG_10.jpg"], target, move=move)
    assert (target / "IMG_10.jpg").read_text() == "OLD"
    assert (target / "IMG_10 (2).jpg").read_text() == "OLD 2"
    assert (target / "IMG_10 (3).jpg").read_text() == "IMG_10.jpg"
    assert (source / "IMG_10.jpg").exists() is not move
    assert result.renamed == 1 and not result.failed


def test_copy_keeps_the_date(folders):
    source, target = folders
    os.utime(source / "a.webp", (1_500_000_000, 1_500_000_000))
    core.transfer([source / "a.webp"], target)
    assert (target / "a.webp").stat().st_mtime == 1_500_000_000


def other_drive(*_):
    raise OSError(errno.EXDEV, "other drive")


def test_move_to_another_drive(folders, monkeypatch):
    source, target = folders
    monkeypatch.setattr(core.os, "replace", other_drive)
    result = core.transfer([source / "a.webp"], target, move=True)
    assert len(result.done) == 1 and not (source / "a.webp").exists()
    assert (target / "a.webp").read_text() == "a.webp"


@pytest.mark.parametrize("readonly", [False, True])
def test_failed_move_keeps_the_original_and_leaves_no_copy(folders, monkeypatch, readonly):
    source, target = folders
    photo = source / "a.webp"
    if readonly:
        photo.chmod(stat.S_IREAD)
    real = core.Path.unlink

    def unlink(self, missing_ok=False):
        if self == photo:
            raise PermissionError(errno.EACCES, "in use")
        real(self, missing_ok=missing_ok)

    monkeypatch.setattr(core.os, "replace", other_drive)
    monkeypatch.setattr(core.Path, "unlink", unlink)
    result = core.transfer([photo], target, move=True)
    assert photo.read_text() == "a.webp" and result.failed == [(photo, "in use")]
    assert list(target.iterdir()) == []
    photo.chmod(stat.S_IREAD | stat.S_IWRITE)


def test_full_disk_leaves_no_partial_file(folders, monkeypatch):
    source, target = folders

    def full(src, dst):
        core.Path(dst).write_text("par")
        raise OSError(errno.ENOSPC, "No space left")

    monkeypatch.setattr(core.shutil, "copyfile", full)
    result = core.transfer([source / "a.webp"], target)
    assert result.failed[0][1] == "No space left" and list(target.iterdir()) == []


@pytest.mark.parametrize("move", [False, True])
def test_same_folder_is_refused(folders, move):
    source, _ = folders
    before = sorted(os.listdir(source))
    result = core.transfer([source / "a.webp"], source, move=move)
    assert result.failed and sorted(os.listdir(source)) == before


def test_missing_photo_does_not_stop_the_rest(folders):
    source, target = folders
    seen = []
    result = core.transfer([source / "gone.jpg", source / "a.webp"], target, progress=seen.append)
    assert len(result.failed) == len(result.done) == 1 and seen == [1, 2]
    assert [p.name for p in target.iterdir()] == ["a.webp"]


def test_cancel(folders):
    source, target = folders
    answers = iter([False, True])
    result = core.transfer(core.scan(source).photos, target, cancelled=lambda: next(answers))
    assert result.cancelled and len(result.done) == 1 == len(list(target.iterdir()))


def test_state_round_trip_and_damage(tmp_path):
    file = tmp_path / "deep" / "state.json"
    state = State(file)
    for number in range(60):
        state.set_marks(tmp_path / str(number), ["é.jpg"])
        state.add_recent(tmp_path / str(number))
    assert state.save()
    again = State(file)
    assert len(again.marks) == 50 and len(again.recent) == 5
    assert again.marks[str(tmp_path / "59")] == ["é.jpg"]
    for damage in ("{", "[]", '{"marks": 3}', "null"):
        file.write_text(damage)
        assert State(file).recent == []
