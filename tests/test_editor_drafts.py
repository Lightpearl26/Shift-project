# -*- coding: utf-8 -*-

"""
tests.test_editor_drafts
___________________________________________________________________________________________________
Description:
    What the editor saves waits apart: the game only changes when it is published.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path

# import external modules
import pytest

# import editor
import game
from editor import drafts as drafts_module
from editor.app import EditorApp
from editor.model import EditorModel
from editor.storage import ExternalChange, Storage, StorageError
from game_libs.assets_registry import AssetsRegistry
from game_libs.net.protocol import fingerprint

from .helpers_editor import copy_project, snapshot


@pytest.fixture
def storage(tmp_path, monkeypatch) -> Storage:
    copy_project(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(AssetsRegistry, "drafts", "brouillons")
    AssetsRegistry.clear_cache()
    yield Storage(Path("."), Path("brouillons"))
    AssetsRegistry.clear_cache()


def _assets() -> dict[str, bytes]:
    return snapshot(Path("assets"))


def _what(storage) -> list[tuple[str, str, str]]:
    return [(draft.kind, draft.name, draft.what) for draft in storage.waiting()]


def test_saving_leaves_the_game_alone_until_published(storage) -> None:
    before = _assets()
    model = EditorModel(storage)
    model.open_level("Tuto-1")
    model.move_player(500, 300)
    model.save()
    assert _assets() == before and _what(storage) == [("level", "Tuto-1", "modifie")]
    again = Storage(Path("."), Path("brouillons"))      # the editor is started again
    assert again.read("level", "Tuto-1") == model.level.data == AssetsRegistry._read("level", "Tuto-1")
    again.publish(again.waiting())
    after = _assets()
    assert [name for name in after if after[name] != before.get(name)] == ["levels/Tuto-1.json"]
    assert again.waiting() == [] and again.read("level", "Tuto-1") == model.level.data
    assert not [path for path in Path("brouillons").rglob("*") if path.is_file()]


def test_the_editor_goes_on_after_publishing(storage) -> None:
    model = EditorModel(storage)
    model.open_level("Tuto-1")
    for x in (500, 600):
        model.move_player(x, 300)
        model.save()
        storage.publish(storage.waiting())
    model.move_player(700, 300)
    model.save()                                        # not taken for a change made outside


def test_back_to_the_same_is_no_draft(storage) -> None:
    data = storage.read("ai_script", "patrol") if storage.exists("ai_script", "patrol") else None
    name = "patrol" if data else storage.names("ai_script")[0]
    data = storage.read("ai_script", name)
    storage.write("ai_script", name, {"text": data["text"] + "\n# more"})
    assert len(storage.waiting()) == 1
    storage.write("ai_script", name, data)
    assert storage.waiting() == []
    storage.write("ai_script", name, {"text": data["text"] + "\n# again"})


def test_new_and_removed(storage) -> None:
    gone = storage.names("ai_script")[0]
    storage.write("ai_script", "essai", {"text": "# new"})
    storage.delete("ai_script", gone)
    assert "essai" in storage.names("ai_script") and gone not in storage.names("ai_script")
    assert sorted(AssetsRegistry.list_assets("ai_script"), key=str.casefold) == storage.names("ai_script")
    assert AssetsRegistry.exists("ai_script", "essai") and not AssetsRegistry.exists("ai_script", gone)
    with pytest.raises(StorageError):
        storage.read("ai_script", gone)
    assert sorted(_what(storage)) == sorted([("ai_script", "essai", "nouveau"), ("ai_script", gone, "supprime")])
    storage.publish(storage.waiting())
    assert Path("assets/ai_scripts/essai.ai").exists() and not Path(f"assets/ai_scripts/{gone}.ai").exists()


def test_giving_up(storage) -> None:
    before, gone = _assets(), storage.names("ai_script")[0]
    storage.write("ai_script", "essai", {"text": "# new"})
    storage.delete("ai_script", gone)
    storage.abandon(storage.waiting())
    assert storage.waiting() == [] and _assets() == before
    assert gone in storage.names("ai_script") and "essai" not in storage.names("ai_script")


def test_a_new_draft_removed_leaves_nothing(storage) -> None:
    storage.write("ai_script", "essai", {"text": "# new"})
    storage.delete("ai_script", "essai")
    assert storage.waiting() == []


def test_what_changed_in_the_game_meanwhile_is_said(storage) -> None:
    name = storage.names("ai_script")[0]
    stable = Path(f"assets/ai_scripts/{name}.ai")
    storage.read("ai_script", name)
    storage.write("ai_script", name, {"text": "# mine"})
    raw = stable.read_bytes()
    stable.write_bytes(raw.replace(b"\r\n", b"\n") if b"\r\n" in raw else raw.replace(b"\n", b"\r\n"))
    assert not storage.waiting()[0].conflict            # only Git, writing its lines another way
    stable.write_bytes(raw + b"\n# from the other player")
    assert storage.waiting()[0].conflict


def test_a_draft_changed_outside_is_not_overwritten(storage) -> None:
    storage.write("ai_script", "essai", {"text": "# new"})
    Path("brouillons/assets/ai_scripts/essai.ai").write_text("# other", encoding="utf-8")
    with pytest.raises(ExternalChange):
        storage.write("ai_script", "essai", {"text": "# mine"})


def test_publishing_is_all_or_nothing(storage, monkeypatch) -> None:
    gone, kept = storage.names("ai_script")[:2]
    storage.read("ai_script", kept)
    storage.delete("ai_script", gone)
    storage.write("ai_script", kept, {"text": "# mine"})
    storage.write("level", "Essai", {"tilemap": "x"})
    before, real = _assets(), drafts_module.replace_file

    def broken(path, raw) -> None:
        if path.name == "Essai.json":
            raise OSError(28, "No space left")
        real(path, raw)
    monkeypatch.setattr(drafts_module, "replace_file", broken)
    with pytest.raises(StorageError):
        storage.publish(storage.waiting())
    assert _assets() == before and len(storage.waiting()) == 3


def test_another_game_with_drafts_is_another_version(storage, monkeypatch) -> None:
    with_none = fingerprint()
    storage.write("ai_script", "essai", {"text": "# new"})
    with_one = fingerprint()
    monkeypatch.setattr(AssetsRegistry, "drafts", None)
    assert len({with_none, with_one, fingerprint()}) == 3


def test_the_game_only_reads_drafts_when_asked(storage) -> None:
    storage.write("level", "Essai", storage.read("level", "Tuto-1"))
    with pytest.raises(SystemExit):
        game.read_arguments(["--heberger", "Essai", "--local"])
    assert AssetsRegistry.drafts is None
    game.read_arguments(["--heberger", "Essai", "--local", "--brouillons"])
    assert AssetsRegistry.drafts == "brouillons"
    game.read_arguments(["--rejoindre", "127.0.0.1", "--brouillons"])
    for wrong in (["--brouillons"], ["--heberger", "Essai", "--brouillons"]):
        with pytest.raises(SystemExit):
            game.read_arguments(wrong)


# ----- In the window ----- #
@pytest.fixture
def drafting(app, monkeypatch):
    """The editor as Editeur.bat starts it."""
    monkeypatch.setattr(AssetsRegistry, "drafts", None)
    storage = app.model.storage = Storage(Path("."), Path("brouillons"))
    AssetsRegistry.drafts = "brouillons"
    yield app
    AssetsRegistry.drafts = None
    assert storage is app.model.storage


def _button(app, label: str) -> None:
    app.drive.frame()
    app.drive.click_on(f"dialog:{app.dialog.buttons.index(label)}")
    app.drive.frame()


@pytest.mark.gpu
def test_saving_publishing_and_giving_up_with_the_mouse(drafting) -> None:
    app = drafting
    before = _assets()
    app.open_level("Tuto-1")
    app.dialog = None
    app.model.move_player(500, 300)
    app.drive.frame(2)
    app.drive.click_on("save")
    assert app.waiting == 1 and _assets() == before
    app.drive.frame()
    app.drive.click_on("publish")
    _button(app, "Publier")
    published = _assets()
    assert app.dialog is None and app.waiting == 0 and published != before

    place = app.model.level.data["player"]["Hitbox"]["x"]
    app.model.move_player(900, 300)
    app.drive.frame()
    app.drive.click_on("publish")                       # saves first
    assert app.waiting == 1 and not app.model.dirty
    _button(app, "Abandonner...")
    _button(app, "Tous les brouillons")
    app.dialog = None
    assert app.waiting == 0 and app.model.level.data["player"]["Hitbox"]["x"] == place
    assert _assets() == published
    app.drive.frame(2)


@pytest.mark.gpu
def test_giving_up_a_level_that_only_was_a_draft(drafting) -> None:
    app = drafting
    app.model.new_level("Essai", 30, 20, app.model.storage.names("tileset")[0])
    app.save()
    assert app.waiting == 2
    app.ask_abandon()
    _button(app, "Tous les brouillons")
    app.dialog = None
    assert app.model.level.name != "Essai" and app.waiting == 0
    app.drive.frame(2)


def test_the_editor_is_started_with_drafts(tmp_path) -> None:
    app = EditorApp(tmp_path, Path("brouillons"))
    assert app.model.storage.drafts.folder == tmp_path / "brouillons"
    assert AssetsRegistry.drafts == str(tmp_path / "brouillons")
    AssetsRegistry.drafts = None
