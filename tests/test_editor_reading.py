# -*- coding: utf-8 -*-

"""
tests.test_editor_reading
___________________________________________________________________________________________________
Description:
    Texts to read and story objects in the editor: written, checked, and tried.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import shutil

# import external modules
import pytest

# import game_libs
from game_libs.reading import HINT

# import editor
from editor import block_edits as edits
from editor.blocks import read, write
from editor.scripts import needs, settings
from editor.sentences import block_text
from editor.validation import check

from .test_editor_devices import ASSETS
from .test_editor_entity_panels import _click, _select

pytestmark = pytest.mark.gpu
BOOK, LETTER = 4, 5                             # added after the entities of the level "Tests"


@pytest.fixture
def level(app):
    """The level "Tests" with a text and a story object, as they are put there."""
    root = app.model.storage.root
    for name in ("Texte", "Objet_histoire"):
        shutil.copy(ASSETS / f"blueprints/{name}.json", root / "assets/blueprints")
        shutil.copy(ASSETS / f"ai_scripts/templates/{name.lower()}.ai", root / "assets/ai_scripts/templates")
        for end in (".json", ".png"):
            shutil.copy(ASSETS / f"sprites/{name.lower()}{end}", root / "assets/sprites")
    app.open_level("Tests")
    app.refresh_files()
    app.drive.frame()
    app.drive.click_on("tab:entities")
    app.model.add_entity("Texte", 312, 264)
    app.model.add_entity("Objet_histoire", 408, 264)
    _select(app, BOOK)
    return app


def _write(app, id: str, text: str) -> None:
    """Fill a text of several lines."""
    _click(app, id)
    app.drive.type(text)
    app.drive.ctrl("a")
    assert app.ui.state[f"{id}:edit"].text == text
    app.ui.focus = None                         # left for something else
    app.drive.frame()


def _said(app) -> list[tuple[int, bool, str]]:
    return [(one.entity, one.blocking, one.message) for one in check(app.model) if one.entity in (BOOK, LETTER)
            and "Pickup" not in one.message]        # the project of the tests has few sounds


def _set(app, index: int, **args) -> None:
    app.model.set_arguments(index, args)


def test_the_texts_are_written_in_the_panel(level) -> None:
    _write(level, f"entity:{BOOK}:arg:texte", "Deux mots")
    _write(level, f"entity:{BOOK}:arg:indice", "Regarde en haut")
    args = level.model.behaviour(BOOK)[1]
    assert (args["texte"], args["indice"]) == ("Deux mots", "Regarde en haut")
    assert not [one for one in _said(level) if one[0] == BOOK]


def test_what_is_empty_is_said_and_stops_nothing(level) -> None:
    said = _said(level)
    assert (BOOK, False, "Le texte de « Texte » est vide : la touche Action n'ouvrira rien.") in said
    _set(level, LETTER, titre="Lettre")
    assert (LETTER, False, "Le texte de l'objet d'histoire « Lettre » est vide.") in _said(level)
    _set(level, LETTER, titre="Lettre", texte="Mon cher Kael")
    _set(level, BOOK, texte="   ", indice="x" * (HINT + 1))
    assert [message.split(" :")[0] for index, _, message in _said(level)] == [
        "Le texte de « Texte » est vide", "L'indice de « Texte » est trop long"]


def test_two_objects_of_the_same_title(level) -> None:
    level.model.add_entity("Objet_histoire", 504, 264)
    for index in (LETTER, LETTER + 1):
        _set(level, index, titre="Lettre", texte="Mon cher Kael")
    assert sum("Deux objets d'histoire s'appellent « Lettre »" in one.message for one in check(level.model)) == 1


def test_sentences_and_settings(level) -> None:
    text = level.model.text("ai_script", "templates/texte")
    script = read(text)
    block = script.situations[0].blocks[0]
    assert block_text(block, script.args) == "Faire lire « Texte », avec pour Sora l'indice « Indice pour Sora »"
    found = needs(text, {"texte": "Un texte", "indice": None})
    assert found.reads == (("Un texte", ""),) and not found.unknown
    bare = read("page:\n    condition: True\n    commands:\n        idle\n")
    bare.situations[0].blocks[0].cmd, bare.situations[0].blocks[0].params = "read", {"text": None, "hint": None}
    for name in ("text", "hint"):
        edits.make_setting(bare, bare.situations[0].blocks[0], (name,), name)
    assert [one.type for one in settings(write(bare))] == ["words", "words"]


def test_reading_in_the_game_of_the_editor(level) -> None:
    _set(level, BOOK, texte="Deux mots", indice="Regarde")
    _set(level, LETTER, titre="Lettre", texte="Mon cher Kael")
    level.drive.click_on("play")
    level.drive.frame(10)
    session = level.play.session
    assert not session.notebook._path                       # what is found in a trial is not kept
    assert session.level.engine.get_component(session.level.entities[BOOK].eid, "AI").logic.reach == 96
