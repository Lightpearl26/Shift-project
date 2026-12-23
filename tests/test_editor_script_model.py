# -*- coding: utf-8 -*-

"""
tests.test_editor_script_model
___________________________________________________________________________________________________
Description:
    Scripts and dialogs opened like the other documents: undo, saving, recovery, playing.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path
import json

# import external modules
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry

# import editor
from editor.model import EditorModel
from editor.recovery import Recovery
from editor.storage import ExternalChange, Storage, StorageError, check_word
from editor.validation import check

from .helpers_editor import copy_project, snapshot

PATROL, TALKER = 2, 3
PAGE = "page:\n    condition: True\n    commands:\n"
SAY = '<dialog "{}">\n    <paragraph>\n        Bonjour.\n    </paragraph>\n</dialog>\n'


@pytest.fixture
def model(tmp_path) -> EditorModel:
    model = EditorModel(Storage(copy_project(tmp_path)))
    model.open_level("Tests")
    return model


def _file(model, kind: str, name: str) -> str:
    return model.storage.path(kind, name).read_text(encoding="utf-8")


def _edit_json(model, kind: str, name: str, change) -> None:
    path = model.storage.path(kind, name)
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_text_not_saved_is_used_everywhere(model) -> None:
    new = "args:\n    home_x: int = 5  # Maison X\n    home_y: int = 6  # Maison Y\n\n" + PAGE + "        jump_high\n"
    model.set_text("ai_script", "patrol", new, "Modifier")
    assert [s.name for s in model.script_settings("patrol")] == ["home_x", "home_y"]
    assert model.behaviour(PATROL)[1]["home_x"] == 5
    assert any("jump_high" in p.message for p in check(model))
    assert "jump_high" not in _file(model, "ai_script", "patrol")


def test_undo_save_and_change_outside(model) -> None:
    changes = []
    model.listeners.append(lambda change: changes.append(change.kind))
    old = model.text("ai_script", "patrol")
    model.set_text("ai_script", "patrol", old, "Rien")
    assert not model.dirty and changes == []
    model.set_text("ai_script", "patrol", old + "# fin\n", "Noter")
    assert model.undo() == "Noter" and not model.dirty and model.text("ai_script", "patrol") == old
    model.redo()
    assert model.save() == ["patrol"] and _file(model, "ai_script", "patrol") == old + "# fin\n"
    model.set_text("dialog", "Lorem", SAY.format("Lorem"), "Ecrire")
    assert changes == ["script"] * 3 + ["dialog"]
    model.storage.path("dialog", "Lorem").write_text("autre", encoding="utf-8")
    with pytest.raises(ExternalChange):
        model.save()


def test_recovery_keeps_scripts_and_dialogs(model, tmp_path) -> None:
    model.set_text("ai_script", "patrol", PAGE + "        idle\n", "Modifier")
    model.set_text("dialog", "Lorem", SAY.format("Lorem"), "Ecrire")
    first = Recovery(tmp_path / "cache")
    first.write(model)
    first.release()
    other, again = EditorModel(Storage(tmp_path)), Recovery(tmp_path / "cache")
    assert again.pending().level == "Tests"
    again.restore(other)
    assert other.text("ai_script", "patrol") == PAGE + "        idle\n"
    assert other.text("dialog", "Lorem") == SAY.format("Lorem")
    other.save()
    assert _file(other, "ai_script", "patrol") == PAGE + "        idle\n"
    again.release()


def test_damaged_recovery_is_refused(model) -> None:
    model.set_text("ai_script", "patrol", PAGE, "Modifier")
    documents = list(model.documents.values())
    documents[-1].data = {"text": 5}
    with pytest.raises(StorageError):
        EditorModel.check_documents(documents)


def test_save_as_keeps_them_shared(model) -> None:
    model.set_text("ai_script", "patrol", PAGE + "        idle\n", "Modifier")
    model.save_as("Copie")
    assert "idle" in _file(model, "ai_script", "patrol") and not model.dirty
    assert "patrol" in _file(model, "level", "Copie")


def test_create_and_delete(model) -> None:
    model.create_text("ai_script", "Garde de nuit", PAGE)
    assert _file(model, "ai_script", "Garde de nuit") == PAGE
    for kind, name in (("ai_script", "garde DE nuit"), ("ai_script", "a/b"), ("ai_script", ""),
                       ("dialog", "La fin"), ("dialog", "12")):
        with pytest.raises(StorageError):
            model.create_text(kind, name, PAGE)
    model.set_text("ai_script", "Garde de nuit", PAGE + "        idle\n", "Modifier")
    model.delete_text("ai_script", "Garde de nuit")
    assert not model.storage.exists("ai_script", "Garde de nuit") and not model.dirty


def test_uses_across_levels_and_types(model) -> None:
    assert model.script_uses("patrol") == {"Tests": 1}
    assert model.script_types("patrol") == ["TestAI"]
    _edit_json(model, "level", "Caves", lambda d: d.update(entities=[{"name": "TestAI", "overrides": {}}] * 2))
    model.set_behaviour(PATROL, "example")
    assert model.script_uses("patrol") == {"Caves": 2}
    model.set_type_behaviour("TestAI", "example")
    assert model.script_uses("patrol") == {} and model.script_types("patrol") == []
    assert model.script_uses("example")["Caves"] == 2


def test_idle_does_not_use_a_script(model) -> None:
    model.set_behaviour(PATROL, None)
    assert model.script_uses("patrol") == {}


def test_dialog_uses(model) -> None:
    assert model.dialog_uses("Lorem") == ["le comportement « dialog_trigger »"]
    model.set_text("dialog", "Main", model.text("dialog", "Main") + '\n<dialog "x">\n    <goto "Lorem" />\n</dialog>\n',
                   "Ecrire")
    assert "le dialogue « Main »" in model.dialog_uses("Lorem")
    assert model.dialog_uses("Main") == []          # its own dialogs do not count
    model.create_text("ai_script", "parle", "args:\n    quoi: dialog  # Dialogue\n\n" + PAGE + "        dialog $quoi\n")
    model.set_behaviour(TALKER, "parle")
    model.set_arguments(TALKER, {"quoi": "Main"})
    assert model.dialog_uses("Main") == ["le niveau « Tests »"]
    model.set_type_behaviour("TestAI", "parle")
    model.set_type_arguments("TestAI", {"quoi": "Main"})
    assert "le type d'entite « Patrouilleur »" in model.dialog_uses("Main")


def test_what_is_used_cannot_be_deleted(model) -> None:
    for kind, name in (("ai_script", "patrol"), ("dialog", "Lorem")):
        with pytest.raises(StorageError):
            model.delete_text(kind, name)
    model.set_behaviour(TALKER, "patrol")           # the file of the level still runs dialog_trigger
    assert model.script_uses("dialog_trigger") == {}
    with pytest.raises(StorageError, match="Enregistrez"):
        model.delete_text("ai_script", "dialog_trigger")
    model.save()
    model.delete_text("ai_script", "dialog_trigger")
    model.delete_text("dialog", "Lorem")


def test_looking_for_uses_does_not_hide_a_change_outside(model) -> None:
    model.move_entities({PATROL: (400, 400)})
    path = model.storage.path("level", "Tests")
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    model.script_uses("patrol"), model.dialog_uses("Lorem")
    with pytest.raises(ExternalChange):
        model.save()


def test_template_is_never_written(model) -> None:
    folder = model.storage.path("ai_script", "x").parent / "templates"
    folder.mkdir(exist_ok=True)
    (folder / "essai.ai").write_text(PAGE + "        idle\n", encoding="utf-8")
    assert "templates/essai" in model.storage.templates()
    assert "essai" not in " ".join(model.storage.names("ai_script"))
    before = snapshot(folder)
    for action in (lambda: model.set_text("ai_script", "templates/essai", PAGE, "Modifier"),
                   lambda: model.create_text("ai_script", "templates/autre", PAGE),
                   lambda: model.delete_text("ai_script", "templates/essai")):
        with pytest.raises(StorageError):
            action()
    model.set_behaviour(PATROL, "templates/essai")
    model.save()
    assert snapshot(folder) == before and model.script_uses("templates/essai") == {"Tests": 1}


@pytest.mark.parametrize("name, good", [("la_fin", True), ("Garde-1", True), ("\u00c9t\u00e9", True), ("La fin", False),
                                        ("12", False), ("true", False), ("a#b", False), ("a(b)", False),
                                        ("$a", False), ('a"b', False), ("", False)])
def test_check_word(name, good) -> None:
    assert (check_word(name) is None) == good


def test_opening_a_level_forgets_the_documents_of_the_other_one(model) -> None:
    old = model.text("ai_script", "patrol")
    model.set_text("ai_script", "patrol", PAGE, "Modifier")
    model.open_level("Caves")
    assert model.text("ai_script", "patrol") == old


@pytest.mark.gpu
def test_play_uses_the_text_not_saved(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.model.set_text("ai_script", "patrol", PAGE + "        set_variable here True\n        wait 100\n", "Modifier")
    assert app.play.start()
    app.drive.frame(2)
    session = app.play.session
    for _ in range(5):
        session.update(0.05)
    assert session.engine.get_component(session.level.entities[PATROL].eid, "AI")._ai_state == {"here": True}
    app.play.stop()
    app.drive.frame()
    assert app.model.text("ai_script", "patrol").endswith("wait 100\n")


@pytest.mark.gpu
def test_level_is_drawn_with_a_script_not_saved(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    app.drive.frame()
    drawn = len(app.level.entities)
    app.model.set_text("ai_script", "patrol", PAGE + "        idle\n", "Modifier")
    Path("assets/ai_scripts/patrol.ai").unlink()
    app.model.move_entities({PATROL: (400, 400)})
    app.drive.frame()
    assert len(app.level.entities) == drawn
    assert AssetsRegistry.load_ai_script("patrol")["pages"][0]["commands"][0]["cmd"] == "idle"
