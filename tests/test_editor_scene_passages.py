# -*- coding: utf-8 -*-

"""
tests.test_editor_scene_passages
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Tabs of the passages of a scene, what comes after them and after each answer.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import editor
from editor import scene_edits as edits

from .helpers_scene import asks, cave, passage, scene
from .test_editor_entity_panels import _click
from .test_editor_scene import branches, stage, two_ways     # noqa: F401 (fixtures)

pytestmark = pytest.mark.gpu
ON = "La scène continue"


def said(app) -> list[tuple]:
    """Every text of the next frame, with its place: [(text, rect)]."""
    found = []
    with pytest.MonkeyPatch.context() as patch:
        for name in ("label", "paragraph"):
            method = getattr(app.ui, name)

            def recorded(rect, text, *args, method=method, **more):
                found.append((text, rect))
                return method(rect, text, *args, **more)
            patch.setattr(app.ui, name, recorded)
        app.drive.frame()
    return found


def options(app, id: str) -> list[tuple]:
    """Open a list; the texts of its lines, with their place."""
    before = len(said(app))
    _click(app, id)
    return said(app)[before:]


def pick(app, id: str, text: str) -> None:
    """Choose a line of a list."""
    rect = next(rect for found, rect in options(app, id) if found == text)
    app.drive.click(*rect.center)
    app.drive.frame(2)


def shown(app, start: str) -> bool:
    return any(id.startswith(start) for id in app.drive.rects)


def link(app) -> dict:
    """What the first dialog of « Début » does with its answers."""
    return app.model.cinematic("evasion")["passages"][0]["tracks"][0]["keys"][0].get("answers", {})


def select_dialog(app) -> None:
    app.scene.move_cursor(2)
    app.scene.placed((0, 2))
    app.drive.frame(2)


def asking(**answers: str) -> dict:
    return scene(asks(2, **answers))


def fill(app, id: str, text: str) -> None:
    from pyvkgame import keys
    app.drive.click_on(id)
    app.drive.ctrl("a")
    app.drive.type(text)
    app.drive.key(keys.ENTER)
    app.drive.frame()


# ----- Answers ----- #
def test_a_scene_without_choice_does_not_speak_of_passages(stage) -> None:       # noqa: F811
    app = stage()
    texts = " ".join(text for text, _ in said(app)).casefold()
    assert not shown(app, "passage:name") and not shown(app, "passage:remove") and "passage" not in texts


def test_make_a_passage_for_an_answer(stage) -> None:      # noqa: F811
    app = stage(scenes={"evasion": asking()})
    select_dialog(app)
    texts = [text for text, _ in said(app)]
    assert texts.count(ON) == 2 and "« Oui »" in texts and "« Non »" in texts
    pick(app, "answer:0:to", "Nouveau passage")
    assert app.scene.shown == "Oui"
    assert link(app) == {"Oui": "Oui"} and shown(app, "passage:Oui")
    app.undo()
    assert app.scene.shown == "Début" and link(app) == {} and not app.model.dirty


def test_link_to_a_passage_that_exists_then_none(branches) -> None:       # noqa: F811
    app = branches()
    select_dialog(app)
    pick(app, "answer:1:to", "Aider")
    assert link(app) == {"Oui": "Aider", "Non": "Aider"}
    pick(app, "answer:1:to", ON)
    assert link(app) == {"Oui": "Aider"}


def test_answers_of_the_dialogs_that_follow(stage) -> None:      # noqa: F811
    app = stage(scenes={"evasion": scene(asks(2, "avant"))},
                dialogs={"avant": '<dialog "avant">\n<goto "question" />\n</dialog>\n'})
    select_dialog(app)
    assert [text for text, _ in said(app) if text in ("« Oui »", "« Non »")] == ["« Oui »", "« Non »"]


def test_changing_the_dialog_forgets_its_answers(branches) -> None:       # noqa: F811
    app = branches()
    select_dialog(app)
    pick(app, "track:dialog", "Lorem")
    assert link(app) == {}
    app.undo()
    _click(app, "track:dialog:none")
    assert app.model.cinematic("evasion")["passages"][0]["tracks"][0]["keys"] == [] and not app.message_error


def test_pasting_an_answer_whose_passage_is_not_there(branches) -> None:        # noqa: F811
    app = branches(others=["suite"])
    select_dialog(app)
    app.scene.copy_keys()
    app.scene.move_cursor(3)
    app.scene.paste_keys()                      # same scene: the link stays
    assert [key["answers"] for key in edits.tracks(app.scene.data)[0]["keys"]] == [{"Oui": "Aider"}] * 2
    app.open_scene("suite")
    app.drive.frame(2)
    app.scene.paste_keys()
    pasted = [key for track in edits.tracks(app.scene.data) if track["kind"] == "dialog" for key in track["keys"]]
    assert [key["dialog"] for key in pasted] == ["question"] and "answers" not in pasted[0]
    assert "réponses" in app.message and not app.message_error


def test_an_answer_that_is_gone_can_be_unlinked(stage) -> None:         # noqa: F811
    app = stage(scenes={"evasion": scene(passages=[passage("Début", asks(2, Oui="Aider", Peut="Aider")),
                                                   passage("Aider")])})
    select_dialog(app)
    _click(app, "answer:lost:0")
    assert link(app) == {"Oui": "Aider"}


def test_a_dialog_with_a_choice_ends_with_a_mark(branches) -> None:      # noqa: F811
    assert "question ?" in [text for text, _ in said(branches())]


# ----- Passages ----- #
def test_what_comes_after_a_passage(branches) -> None:   # noqa: F811
    app = branches(others=["suite"])
    _click(app, "passage:Aider")
    assert [text for text, _ in options(app, "passage:next")] == ["Rendre la main", "Passages", "Début",
                                                                  "Cinématiques", "suite", "Aller au niveau", *levels(app)]
    app.drive.click_on("passage:next")
    app.drive.frame()
    pick(app, "passage:next", "suite")
    assert app.model.cinematic("evasion")["passages"][1]["next"] == {"cinematic": "suite"}
    assert app.model.cinematic_uses("suite") == ["la cinématique « evasion »"]
    pick(app, "passage:next", "Début")
    assert app.model.cinematic("evasion")["passages"][1]["next"] == {"passage": "Début"}
    pick(app, "passage:next", "Rendre la main")
    assert "next" not in app.model.cinematic("evasion")["passages"][1]


def test_its_tab_gives_back_the_settings_of_a_passage(branches) -> None:    # noqa: F811
    app = branches()
    _click(app, "passage:Aider")
    _click(app, "timeline:track:0")
    assert app.scene.track == 0 and not shown(app, "passage:next")
    app.scene.move_cursor(1)
    _click(app, "passage:Aider")
    assert shown(app, "passage:next") and app.scene.track is None and app.scene.cursor == 1


def test_rename_a_passage(branches) -> None:        # noqa: F811
    app = branches()
    _click(app, "passage:Aider")
    app.scene.move_cursor(1)
    app.drive.frame()
    fill(app, "passage:name", "Début")
    assert app.message_error and app.scene.shown == "Aider"
    fill(app, "passage:name", "Secours")
    assert (app.scene.shown, app.scene.cursor) == ("Secours", 1) and link(app) == {"Oui": "Secours"}
    app.undo()
    assert app.scene.shown == "Aider" and link(app) == {"Oui": "Aider"}


def test_remove_a_passage_asks_when_something_leads_to_it(branches) -> None:    # noqa: F811
    app = branches()
    _click(app, "passage:Aider")
    _click(app, "passage:remove")
    assert "Oui" in app.dialog.text
    app.drive.click_on("dialog:0")
    app.drive.frame(2)
    assert app.scene.shown == "Début" and not shown(app, "passage:name") and link(app) == {}


def test_remove_a_passage_nothing_leads_to(stage) -> None:       # noqa: F811
    app = stage(scenes={"evasion": scene(passages=[passage("Début"), passage("Perdu")])})
    assert app.scene.lost == {"Perdu"} and "! Perdu" in [text for text, _ in said(app)]
    _click(app, "passage:Perdu")
    _click(app, "passage:remove")
    assert app.dialog is None and [p["name"] for p in app.model.cinematic("evasion")["passages"]] == ["Début"]


def test_the_first_passage_cannot_be_removed(branches) -> None:         # noqa: F811
    app = branches()
    _click(app, "passage:remove")
    assert app.dialog is None and len(app.model.cinematic("evasion")["passages"]) == 2


def test_choose_the_way_with_the_mouse(two_ways) -> None:        # noqa: F811
    app = two_ways()
    assert "passage:way" not in app.drive.rects
    _click(app, "passage:Fin")
    pick(app, "passage:way", "Vu après : Début → Fuir")
    assert app.scene.way == 1 and not app.model.dirty


def test_every_tab_can_be_reached(stage) -> None:   # noqa: F811
    names = [f"Un passage au nom assez long {i}" for i in range(12)]
    app = stage(scenes={"evasion": scene(passages=[passage("Début"), *map(passage, names)])})
    row = app.drive.rects["passages"]
    app.drive.move(*row.center)
    app.drive.scroll(-100)
    app.drive.frame()
    last = app.drive.rects[f"passage:{names[-1]}"]
    assert last.right <= row.right
    _click(app, f"passage:{names[-1]}")
    assert app.scene.shown == names[-1]
    app.scene.show_passage("Début")
    app.drive.frame(2)
    assert app.drive.rects["passage:Début"].x >= row.x
    assert edits.passage_of(app.scene.whole, "Début") is app.scene.data


# ----- Other levels ----- #
SOUVENIR = scene(level="Grotte")


def levels(app) -> list[str]:
    return app.model.storage.names("level")


def test_going_to_a_level(stage) -> None:           # noqa: F811
    """Even from a scene made of only one passage."""
    app = stage(more=cave())
    assert not shown(app, "passage:name")
    texts = [text for text, _ in options(app, "passage:next")]
    assert texts == ["Rendre la main", "Aller au niveau", *levels(app)]
    app.drive.click_on("passage:next")
    app.drive.frame()
    pick(app, "passage:next", "Grotte")
    assert app.model.cinematic("evasion")["passages"][0]["next"] == {"level": "Grotte"}
    app.undo()
    app.drive.frame()
    assert "next" not in app.model.cinematic("evasion")["passages"][0]


def test_a_scene_of_another_level_can_follow(stage) -> None:        # noqa: F811
    app = stage(more=cave(scenes={"souvenir": SOUVENIR}))
    texts = [text for text, _ in options(app, "passage:next")]
    assert texts[:4] == ["Rendre la main", "Cinématiques d'autres niveaux", "souvenir (Grotte)", "Aller au niveau"]
    app.drive.click_on("passage:next")
    app.drive.frame()
    pick(app, "passage:next", "souvenir (Grotte)")
    assert app.model.cinematic("evasion")["passages"][0]["next"] == {"cinematic": "souvenir"}
    assert "Elle se passe dans « Grotte », puis le jeu revient ici." in [text for text, _ in said(app)]


def test_starting_with_a_scene_of_another_level(stage) -> None:     # noqa: F811
    app = stage(opened=None, more=cave(scenes={"souvenir": SOUVENIR, "perdue": scene(level="Nulle part")}))
    app.open_tab("scenery")
    app.drive.frame()
    assert [text for text, _ in options(app, "start_scene")] == [
        "Aucune", "evasion", "souvenir (Grotte)", "Nouvelle cinématique…"]
    app.drive.click_on("start_scene")
    app.drive.frame()
    pick(app, "start_scene", "souvenir (Grotte)")
    assert app.model.level.data["cinematic"] == "souvenir"
    assert "Elle se passe dans « Grotte », puis le jeu revient ici." in [text for text, _ in said(app)]


def test_a_level_that_is_gone_stays_in_the_list(stage) -> None:     # noqa: F811
    app = stage(scenes={"evasion": scene(passages=[passage("A", next={"level": "Z"})])})
    assert options(app, "passage:next")[-1][0] == "Z (introuvable)"
