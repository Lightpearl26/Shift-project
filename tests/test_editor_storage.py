# -*- coding: utf-8 -*-

"""
tests.test_editor_storage
___________________________________________________________________________________________________
Description:
    Editor files: format, safe writing, changes made outside the editor, names and imports.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
import re
from pathlib import Path

# import external modules
import pytest

# import editor
from editor import storage as storage_module
from editor.storage import ExternalChange, Storage, StorageError, check_name, dump

from .helpers_editor import copy_project

LEVELS = sorted(Path("assets/levels").glob("*.json"))
TILEMAPS = sorted(Path("assets/tilemaps").glob("*.json"))


@pytest.fixture
def storage(tmp_path) -> Storage:
    """Storage on a copy of the data files of the project."""
    return Storage(copy_project(tmp_path))


def _files(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


# ----- Format ----- #
@pytest.mark.parametrize("path", LEVELS + TILEMAPS, ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_round_trip(path) -> None:
    kind = path.parent.name.lower().rstrip("s")
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    dumped = dump(kind, data)
    assert json.loads(dumped) == data and list(json.loads(dumped)) == list(data)
    if kind == "tilemap":
        assert dumped == text       # saving without a change leaves no difference in git


def test_dump_one_row_per_line() -> None:
    data = {"size": [70, 40], "tileset": "Cave", "tiles": [[-1, 100] * 35 for _ in range(40)],
            "parallax": [{"type": "img", "path": "\u00e9.png"}], "note": {"a": 1}}
    text = dump("tilemap", data)
    assert len(re.findall(r"^\t\t\[[-\d, ]+\],?$", text, re.M)) == 40
    assert "\u00e9.png" in text and json.loads(text) == data


def test_unknown_keys_kept(storage) -> None:
    for kind in ("level", "tilemap"):
        data = storage.read(kind, "temp")
        data["from_the_future"] = {"x": [1, 2]}
        storage.write(kind, "temp", data)
        assert storage.read(kind, "temp") == data


def test_scripts_and_dialogs_are_texts(storage) -> None:
    data = storage.read("ai_script", "patrol")
    assert data["text"] == Path("assets/ai_scripts/patrol.ai").read_text(encoding="utf-8")
    storage.write("ai_script", "patrol", {"text": "# \u00e9t\u00e9\n"})
    assert storage.read("ai_script", "patrol") == {"text": "# \u00e9t\u00e9\n"}


# ----- Reading ----- #
def test_names(storage, tmp_path) -> None:
    (tmp_path / "assets/levels/notes.txt").write_text("")
    assert storage.names("level") == ["Caves", "empty", "temp", "Tests", "Tuto-1"]
    assert Storage(tmp_path / "new").names("level") == []      # no folder yet
    assert storage.exists("level", "caves") and not storage.exists("level", "nothing")


def test_read_reports_bad_json(storage, tmp_path) -> None:
    (tmp_path / "assets/levels/Caves.json").write_text('{\n"a": 1,\n"b" 2}', encoding="utf-8")
    with pytest.raises(StorageError, match=r"Caves.*ligne 3"):
        storage.read("level", "Caves")


@pytest.mark.parametrize("content", [b"[1, 2]", b"\xff\xfe\x00", b""])
def test_read_reports_what_is_not_a_level(storage, tmp_path, content) -> None:
    (tmp_path / "assets/levels/Caves.json").write_bytes(content)
    with pytest.raises(StorageError, match="Caves"):
        storage.read("level", "Caves")


def test_read_reports_missing_file(storage) -> None:
    with pytest.raises(StorageError, match="Nulle part"):
        storage.read("tilemap", "Nulle part")


def test_levels_using(storage, tmp_path) -> None:
    (tmp_path / "assets/levels/broken.json").write_text("{", encoding="utf-8")
    assert storage.levels_using("temp") == ["Caves", "temp"]
    assert storage.levels_using("TEMP") == ["Caves", "temp"]    # same file for Windows


# ----- Writing ----- #
def test_failed_write_keeps_original(storage, tmp_path, monkeypatch) -> None:
    folder = tmp_path / "assets/levels"
    data, before, files = storage.read("level", "temp"), (folder / "temp.json").read_bytes(), _files(folder)

    def refuse(*_):
        raise PermissionError(13, "denied")

    with monkeypatch.context() as patch:
        patch.setattr(storage_module.os, "replace", refuse)
        with pytest.raises(StorageError, match="temp"):
            storage.write("level", "temp", {**data, "x": 1})
    assert (folder / "temp.json").read_bytes() == before and _files(folder) == files
    storage.write("level", "temp", {**data, "x": 1})
    assert storage.read("level", "temp")["x"] == 1


def test_external_change_detected(storage, tmp_path) -> None:
    path = tmp_path / "assets/levels/temp.json"
    data = storage.read("level", "temp")
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ExternalChange, match="temp"):
        storage.write("level", "temp", data)
    assert path.read_text(encoding="utf-8") == "{}"
    storage.write("level", "temp", data, force=True)
    assert storage.read("level", "temp") == data


def test_unknown_existing_file_is_not_overwritten(storage) -> None:
    with pytest.raises(ExternalChange):
        storage.write("level", "Caves", {})


def test_rewrite_after_write_is_not_external(storage) -> None:
    storage.write("level", "Nouveau", {"a": 1})
    storage.write("level", "Nouveau", {"a": 2})
    assert storage.read("level", "Nouveau") == {"a": 2}


def test_write_refuses_bad_name(storage, tmp_path) -> None:
    with pytest.raises(StorageError):
        storage.write("level", "../../out", {})
    assert not (tmp_path / "out.json").exists()


# ----- Names ----- #
@pytest.mark.parametrize("bad", ["", " ", "a/b", "CON", "nul", "x.", "a?", "a" * 101, " a", "a\n",
                                 "con.old", ".."])
def test_bad_names(bad) -> None:
    assert check_name(bad)


@pytest.mark.parametrize("good", ["Tuto-1", "For\u00eat 2", "Caves", "Console"])
def test_good_names(good) -> None:
    assert check_name(good) is None


def test_free_name(storage) -> None:
    assert storage.free_name("level", "Neuf") == "Neuf"
    assert storage.free_name("level", "caves") == "caves 2"
    assert storage.free_name("level", "Falls_test") == "Falls_test 2"       # a map has it


# ----- Imports ----- #
def _source(tmp_path, name: str, content: bytes) -> Path:
    source = tmp_path / "disk" / name
    source.parent.mkdir(exist_ok=True)
    source.write_bytes(content)
    return source


def test_import_does_not_overwrite(storage, tmp_path) -> None:
    first = storage.import_file(_source(tmp_path, "name.png", b"one"), "parallax")
    assert first == "assets/parallax/name.png"
    assert (tmp_path / first).read_bytes() == b"one"
    assert storage.import_file(_source(tmp_path, "name.png", b"two"), "parallax") \
        == "assets/parallax/name-2.png"
    assert storage.import_file(_source(tmp_path, "name.png", b"one"), "parallax") == first
    assert storage.import_file(_source(tmp_path, "name.png", b"two"), "parallax") \
        == "assets/parallax/name-2.png"
    assert (tmp_path / first).read_bytes() == b"one"


def test_import_of_a_project_file_keeps_it(storage, tmp_path) -> None:
    path = storage.import_file(_source(tmp_path, "a.png", b"one"), "parallax")
    assert storage.import_file(tmp_path / path, "parallax") == path


def test_imported_sounds_have_distinct_names(storage, tmp_path) -> None:
    """The game knows a sound by its file name without extension."""
    assert storage.import_file(_source(tmp_path, "theme.ogg", b"one"), "bgm") \
        == "assets/audio/bgm/theme.ogg"
    assert storage.import_file(_source(tmp_path, "theme.mp3", b"two"), "bgm") \
        == "assets/audio/bgm/theme-2.mp3"


@pytest.mark.parametrize("name, category", [("a.exe", "parallax"), ("a.png", "bgm"),
                                            ("a.mp3", "parallax")])
def test_import_refuses_other_formats(storage, tmp_path, name, category) -> None:
    with pytest.raises(StorageError, match="a\\."):
        storage.import_file(_source(tmp_path, name, b"x"), category)


def test_import_reports_unreadable_source(storage, tmp_path) -> None:
    with pytest.raises(StorageError):
        storage.import_file(tmp_path / "missing.png", "parallax")


def test_imported_files_are_listed(storage, tmp_path) -> None:
    assert storage.files("parallax") == []
    storage.import_file(_source(tmp_path, "b.png", b"one"), "parallax")
    storage.import_file(_source(tmp_path, "A.jpg", b"one"), "parallax")
    (tmp_path / "assets/parallax/notes.txt").write_text("")
    assert storage.files("parallax") == ["assets/parallax/A.jpg", "assets/parallax/b.png"]
