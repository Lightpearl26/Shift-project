# -*- coding: utf-8 -*-

"""
tests.test_editor_recovery
___________________________________________________________________________________________________
Description:
    Copies of the unsaved work kept by the editor, and taking it back after a crash.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy
from pathlib import Path

# import external modules
import pytest

# import editor
from editor import recovery as module
from editor.model import EditorModel
from editor.recovery import Recovery
from editor.storage import ExternalChange, Storage

from .helpers_editor import copy_project, snapshot


@pytest.fixture
def root(tmp_path) -> Path:
    return copy_project(tmp_path)


@pytest.fixture
def model(root) -> EditorModel:
    model = EditorModel(Storage(root))
    model.open_level("Tests")
    return model


@pytest.fixture
def folder(root) -> Path:
    return root / "cache/editor"


def _crash(recovery: Recovery) -> None:
    """The process stops without a word: only its lock is gone."""
    recovery.release()


def test_written_after_60s_when_dirty(model, root, folder) -> None:
    recovery, before = Recovery(folder), snapshot(root / "assets")
    recovery.update(100, model)
    assert not folder.exists()                              # nothing to keep
    model.paint({(5, 5): 1})
    recovery.update(59, model)
    assert not folder.exists()
    recovery.update(1, model)
    files = list(folder.glob("*/session.json"))
    assert len(files) == 1 and snapshot(root / "assets") == before
    stamp = files[0].stat().st_mtime_ns
    recovery.update(61, model)
    assert files[0].stat().st_mtime_ns == stamp             # nothing new
    model.paint({(6, 5): 1})
    recovery.update(61, model)
    assert files[0].stat().st_mtime_ns != stamp


def test_removed_once_saved(model, folder) -> None:
    recovery = Recovery(folder)
    model.paint({(5, 5): 1})
    recovery.write(model)
    model.save()
    recovery.update(0.01, model)
    assert not list(folder.glob("*"))
    _crash(recovery)
    assert Recovery(folder).pending() is None


def test_restore_marks_dirty_and_save_works(model, root, folder) -> None:
    recovery = Recovery(folder)
    model.paint({(5, 5): 1})
    wanted = deepcopy({key: doc.data for key, doc in model.documents.items()})
    recovery.write(model)
    _crash(recovery)

    other, again = EditorModel(Storage(root)), Recovery(folder)
    found = again.pending()
    assert found.level == "Tests" and found.date.year >= 2026
    again.restore(other)
    assert {key: doc.data for key, doc in other.documents.items()} == wanted
    assert other.dirty and other.level.name == "Tests" and not other.level.dirty
    assert other.save() == ["tests"]                        # the level was not modified
    again.update(0.01, other)
    assert not list(folder.glob("*"))


def test_restore_a_level_never_saved(root, folder) -> None:
    model, recovery = EditorModel(Storage(root)), Recovery(folder)
    model.new_level("Forêt", 5, 5, "Cave")
    recovery.write(model)
    _crash(recovery)
    other, again = EditorModel(Storage(root)), Recovery(folder)
    assert again.pending().level == "Forêt"
    again.restore(other)
    assert other.dirty and other.save() == ["Forêt", "Forêt"]


def test_restored_work_is_kept_until_saved(model, root, folder) -> None:
    """A second crash right after having taken the work back loses nothing."""
    recovery = Recovery(folder)
    model.paint({(5, 5): 1})
    recovery.write(model)
    _crash(recovery)
    again = Recovery(folder)
    again.pending()
    again.restore(EditorModel(Storage(root)))
    _crash(again)
    assert Recovery(folder).pending().level == "Tests"


def test_restore_still_sees_external_changes(model, root, folder) -> None:
    recovery = Recovery(folder)
    model.paint({(5, 5): 1})
    recovery.write(model)
    _crash(recovery)
    path = root / "assets/tilemaps/tests.json"
    path.write_text(path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    other, again = EditorModel(Storage(root)), Recovery(folder)
    again.pending()
    again.restore(other)
    with pytest.raises(ExternalChange):
        other.save()


@pytest.mark.parametrize("damage", [
    lambda text: text[:len(text) // 2], lambda text: "[]", lambda text: "{}",
    lambda text: text.replace('"tilemap": "tests"', '"tilemap": "other"'),
    lambda text: text.replace('"size"', '"taille"')])
def test_corrupt_recovery_is_ignored(model, folder, damage) -> None:
    recovery = Recovery(folder)
    model.paint({(5, 5): 1})
    recovery.write(model)
    _crash(recovery)
    path = next(folder.glob("*/session.json"))
    path.write_text(damage(path.read_text(encoding="utf-8")), encoding="utf-8")
    assert Recovery(folder).pending() is None
    assert not path.exists() and path.with_suffix(".bad").exists()
    assert Recovery(folder).pending() is None


def test_failed_recovery_write_does_not_crash(model, folder, monkeypatch) -> None:
    def refuse(*_):
        raise PermissionError(13, "denied")

    recovery = Recovery(folder)
    model.paint({(5, 5): 1})
    monkeypatch.setattr(module, "replace_file", refuse)
    assert "secours" in recovery.update(61, model)
    model.paint({(6, 5): 1})
    assert recovery.update(61, model) is None               # said once
    monkeypatch.undo()
    recovery.update(61, model)
    assert list(folder.glob("*/session.json"))


def test_two_editors_do_not_mix(model, root, folder) -> None:
    first, second = Recovery(folder), Recovery(folder)
    model.paint({(5, 5): 1})
    first.write(model)
    assert second.pending() is None                         # the first one is running
    other = EditorModel(Storage(root))
    other.open_level("Tuto-1")
    other.paint({(5, 5): 3})
    second.write(other)
    second.clear()
    _crash(first)
    assert Recovery(folder).pending().level == "Tests"


def test_discard(model, folder) -> None:
    recovery = Recovery(folder)
    model.paint({(5, 5): 1})
    recovery.write(model)
    _crash(recovery)
    again = Recovery(folder)
    again.pending()
    again.discard()
    assert not list(folder.glob("*"))


# ----- In the window ----- #
@pytest.mark.gpu
def test_crash_then_restart(app) -> None:
    app.open_level("Tests")
    app.model.paint({(5, 5): 1})
    app.recovery.write(app.model)
    app.recovery.release()

    app.model.save_as("Autre")          # stands for a new editor, with nothing modified
    app.recovery = Recovery(Path("cache/editor"))
    app.offer_recovery()
    app.drive.frame()
    assert "Tests" in app.dialog.text
    app.drive.click_on("dialog:0")
    assert app.model.level.name == "Tests" and app.model.dirty and app.level is not None


@pytest.mark.gpu
def test_playing_and_giving_up_keep_the_work(app, monkeypatch) -> None:
    app.open_level("Tests")
    app.model.paint({(20, 20): 1})
    assert app.play.start()
    assert len(list(Path("cache/editor").glob("*/session.json"))) == 1
    app.play.stop()
    app.recovery.clear()

    def always(*args, **kwargs):
        raise KeyError("something")

    monkeypatch.setattr(app.viewport, "render", always)
    app.drive.frame(3)
    assert app.failed
    app.shutdown_editor()
    assert Recovery(Path("cache/editor")).pending().level == "Tests"


@pytest.mark.gpu
def test_clean_exit_leaves_nothing(app) -> None:
    app.open_level("Tests")
    app.model.paint({(20, 20): 1})
    app.recovery.write(app.model)
    app.shutdown_editor()
    assert not list(Path("cache/editor").glob("*"))
