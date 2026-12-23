# -*- coding: utf-8 -*-

"""
tests.test_editor_speech_choice
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Making and changing the choice of a dialog in the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
from pyvkgame import keys

# import editor
from editor import scene_edits as edits
from editor.speech import Answer, Choice, Speech

from .helpers_scene import asks, scene
from .test_editor_entity_panels import _click, _pick
from .test_editor_speech_panels import said, talk     # noqa: F401 (fixture)

pytestmark = pytest.mark.gpu


def asking(*answers: str, **more) -> Speech:
    return Speech("question", ["Avant"], choice=Choice("Tu viens ?", "", [Answer(text) for text in answers], **more))


@pytest.fixture
def ask(talk):                                      # noqa: F811
    """ask(*answers): the dialog "question" of the file "essai", opened."""
    def run(*answers: str, **more):
        app = talk((["un"], None), asking(*answers, **more))
        app.open_speech("essai", "question")
        app.drive.frame(2)
        return app
    return run


def choice(app) -> Choice | None:
    return said(app, "question").choice


def fill(app, id: str, text: str) -> None:
    app.drive.click_on(id)
    app.drive.ctrl("a")
    app.drive.type(text)
    app.drive.key(keys.TAB)
    app.drive.frame()


def scroll(app, notches: int) -> None:
    app.drive.move(900, 300)
    app.drive.scroll(notches)
    app.drive.frame(2)


def area(part: str | int, i: int) -> str:
    return f"speech:essai:question:{part}:{i}"


# ----- Changing ----- #
def test_make_a_choice_with_the_mouse(talk) -> None:   # noqa: F811
    app = talk((["un"], None))
    _click(app, "speech:choice")
    fill(app, "speech:essai:essai:question:0", "Tu viens ?")
    fill(app, "speech:answer:0", "D'accord")
    _click(app, "speech:answer:0:add")
    app.drive.type("Alors vite !")
    app.drive.key(keys.TAB)
    assert said(app).choice == Choice("Tu viens ?", "", [Answer("D'accord", ["Alors vite !"]), Answer("Non")])
    assert said(app).paragraphs == ["un"]


@pytest.mark.parametrize("action", [
    lambda e: e.set_answer(0, "Si"), lambda e: e.add_answer(), lambda e: e.move_answer(0, 1),
    lambda e: e.remove_answer(1), lambda e: e.set_answer_goto(0, "Lorem"), lambda e: e.add_paragraph(1),
    lambda e: e.set_speaker(("question", 0), "Mia"), lambda e: e.remove_paragraph(("after", 0)),
    lambda e: e.remove_choice()])
def test_each_change_is_one_undo(ask, action) -> None:
    app = ask("Oui", "Non", paragraphs=["Apres"])
    before = app.model.text("dialog", "essai")
    action(app.speech)
    assert app.model.text("dialog", "essai") != before and not app.message_error
    app.undo()
    assert app.model.text("dialog", "essai") == before


def test_an_answer_too_long_is_told(ask) -> None:
    def told(app) -> bool:
        from .test_editor_scene_passages import said as texts
        return any("Cette reponse depasse" in text for text, _ in texts(app))
    app = ask("Oui", "Non")
    assert not told(app)
    app.speech.set_answer(1, "un petit mot " * 30)
    app.drive.frame(2)
    assert told(app) and app.speech.answer_rows_of("un petit mot " * 30) > 3 and app.speech.answer_rows_of("Oui") == 1


def test_texts_of_every_part(ask) -> None:
    app = ask("Oui", "Non", paragraphs=["Apres"])
    app.speech.add_paragraph(0)
    app.drive.frame(2)
    fill(app, area(0, 0), "Vite")
    app.speech.add_paragraph(0)
    app.drive.frame(2)
    fill(app, area(0, 1), "Cours")
    scroll(app, -5)
    _click(app, f"{area(0, 1)}:up")
    scroll(app, -20)
    fill(app, area("after", 0), "Fin")
    fill(app, f"{area('after', 0)}:speaker", "Mia")
    scroll(app, -20)
    _pick(app, "speech:answer:1:goto", 2)
    assert choice(app) == Choice("Tu viens ?", "", [Answer("Oui", ["Cours", "Vite"]), Answer("Non", goto="Lorem")],
                                 ["Fin"], ["Mia"])


def test_no_more_than_four_answers(ask) -> None:
    app = ask("1", "2", "3")
    scroll(app, -20)
    _click(app, "speech:answer:add")
    app.drive.frame()
    assert [answer.text for answer in choice(app).answers] == ["1", "2", "3", "Reponse 4"]
    _click(app, "speech:answer:add")
    assert len(choice(app).answers) == 4


def test_the_last_answer_stays(ask) -> None:
    app = ask("Seule")
    _click(app, "speech:answer:0:remove")
    assert len(choice(app).answers) == 1


def test_removing_the_choice_keeps_the_texts_after_it(ask) -> None:
    app = ask("Oui", paragraphs=["Apres"])
    _click(app, "speech:choice:remove")
    assert said(app, "question").paragraphs == ["Avant", "Apres"] and choice(app) is None


# ----- Scenes ----- #
@pytest.fixture
def linked(ask):
    """The scene « evasion » says « essai », which leads to « question »; « Oui » has a passage."""
    def run():
        app = ask("Oui", "Non")
        app.speech.open("essai")
        app.speech.set_goto("question")
        app.speech.open("essai", "question")
        app.model.create_cinematic("evasion")
        data = scene(asks(1, "essai", Oui="Debut"), asks(2, "Lorem", Oui="Debut"), level="Tests")
        app.model.set_cinematic("evasion", data, "x")
        app.model.save()
        return app
    return run


def links(app) -> list[dict]:
    tracks = app.model.cinematic("evasion")["passages"][0]["tracks"]
    return [track["keys"][0]["answers"] for track in tracks]


def test_renaming_an_answer_follows_in_the_scenes(linked) -> None:
    app = linked()
    app.speech.set_answer(0, "D'accord")
    assert links(app) == [{"D'accord": "Debut"}, {"Oui": "Debut"}]
    app.undo()
    assert links(app)[0] == {"Oui": "Debut"} and choice(app).answers[0].text == "Oui" and not app.model.dirty


@pytest.mark.parametrize("text", ["Non", "", 'dit "oui"'])
def test_an_answer_refused_changes_nothing(linked, text) -> None:
    app = linked()
    app.speech.set_answer(0, text)
    assert app.message_error and links(app)[0] == {"Oui": "Debut"} and not app.model.dirty


# ----- Preview ----- #
def test_the_preview_plays_the_choice(ask) -> None:
    app = ask("Oui", "Non", paragraphs=["Apres"])
    app.drive.frame()
    _click(app, "speech:play")
    for _ in range(200):
        app.speech.update(0.05)
        if app.speech.runtime.choosing:
            break
    assert app.speech.runtime._lines == ["Tu viens ?"]
    for _ in range(100):
        app.speech.update(0.05)
    assert app.speech.runtime.choosing                 # it waits for a click
    app.drive.frame(2)
    app.drive.click_on("speech:preview:1")
    assert app.speech.runtime.answers == ["Non"] and app.speech.runtime._lines == ["Apres"]
    for _ in range(200):
        app.speech.update(0.05)
    assert not app.speech.playing


def test_the_preview_shows_the_answers_of_the_question(ask) -> None:
    app = ask("Oui", "Non")
    app.drive.click_on(area("question", 0))
    app.drive.frame(2)
    assert app.speech.runtime.options == ["Oui", "Non"] and "speech:preview:1" in app.drive.rects


def test_long_answers_leave_room_for_the_texts(ask) -> None:
    app = ask(*(f"{i} une reponse si longue qu'il lui faut bien trois lignes pour tenir ici" for i in range(4)))
    app.drive.click_on(area("question", 0))
    app.drive.frame(2)
    assert app.drive.rects["speech:play"].y > app.ui.gfx.size[1] * 0.4
