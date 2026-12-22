# -*- coding: utf-8 -*-

"""
tests.test_dialog_manual
___________________________________________________________________________________________________
Description:
    Dialogs the player goes through with a button, and the name of who speaks.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pytest

# import game_libs
from game_libs import config
from game_libs.dialog.parser import parse_dialog_blocks, parse_dialogs
from game_libs.dialog.runtime import DialogRuntime

DT = 1 / 20
TEXT = ('<dialog "a">\n<paragraph "Acolyte">\nTe voilà enfin !\n</paragraph>\n<paragraph>\nSors-moi de là !\n'
        '</paragraph>\n<goto "b" />\n</dialog>\n<dialog "b">\n<paragraph>\nAllons-y.\n</paragraph>\n</dialog>\n')


def test_a_paragraph_may_have_a_speaker() -> None:
    assert [getattr(block, "speaker", None) for block in parse_dialog_blocks(TEXT)["a"]] == ["Acolyte", "", None]
    assert parse_dialogs(TEXT)["a"].paragraph.speaker == "Acolyte"
    choice = parse_dialogs('<dialog "c">\n<choice>\n<paragraph "Garde">\nOui ?\n</paragraph>\n'
                           '<option "Non">\n</option>\n</choice>\n</dialog>')["c"]
    assert choice.paragraph.speaker == "Garde"


@pytest.fixture
def talk(dm) -> DialogRuntime:
    runtime = DialogRuntime.for_game(parse_dialogs(TEXT).__getitem__)
    runtime.start("a")
    return runtime


def run(runtime: DialogRuntime, seconds: float) -> None:
    for _ in range(round(seconds / DT)):
        runtime.update(DT)


@pytest.mark.gpu
def test_nothing_goes_on_alone(talk) -> None:
    run(talk, 0.1)
    assert talk.active and not talk.waiting
    run(talk, 60)
    assert talk.active and talk.waiting and talk._lines == ["Te voilà enfin !"]


@pytest.mark.gpu
def test_first_press_writes_all_then_goes_on(talk) -> None:
    run(talk, 0.1)
    said = []
    for _ in range(3):
        talk.press()
        assert talk.waiting
        said.append((talk._speaker, talk._lines))
        talk.press()
    assert said == [("Acolyte", ["Te voilà enfin !"]), ("", ["Sors-moi de là !"]), ("", ["Allons-y."])]
    assert not talk.active


@pytest.mark.gpu
def test_an_autorun_after_goes_on_alone(talk) -> None:
    talk.stop()
    talk.start_autorun("b")
    run(talk, 1.5)
    assert talk.active
    run(talk, 0.2)
    assert not talk.active


@pytest.mark.gpu
def test_the_speaker_and_the_sign_are_drawn(dm, talk) -> None:
    def image() -> np.ndarray:
        dm.begin_frame()
        with dm.gfx.ui():
            talk.render(dm.gfx)
        dm.gfx.end()
        return dm.renderer.end_frame(capture=True)[..., :3]

    left, top = (round(value) for value in talk.panel(dm.gfx.size)[:2])
    talk.show(["Bonjour"])
    plain = image()
    talk.show(["Bonjour"], "Acolyte")
    named = image()
    assert (named[:top] != plain[:top]).any() and (named[top + 40:] == plain[top + 40:]).all()
    talk.start("b")
    run(talk, 0.1)
    typing = image()
    run(talk, 5)
    assert (image()[top + 60:, dm.gfx.size[0] // 2:] != typing[top + 60:, dm.gfx.size[0] // 2:]).any()


# ----- Choices ----- #
def text(*lines: str) -> str:
    return "".join(f"<paragraph>\n{line}\n</paragraph>\n" for line in lines)


def dialog(name: str, inside: str) -> str:
    return f'<dialog "{name}">\n{inside}</dialog>\n'


def option(name: str, inside: str = "") -> str:
    return f'<option "{name}">\n{inside}</option>\n'


def said(*lines: str, inside: str = "", auto: bool = False) -> DialogRuntime:
    runtime = DialogRuntime.for_game(parse_dialogs(dialog("q", text(*lines) + inside)).__getitem__)
    (runtime.start_autorun if auto else runtime.start)("q")
    return runtime


@pytest.fixture
def ask(dm):
    choice = ("<choice>\n" + text("Tu viens ?") + option("Oui", text("Vite !")) + option("Non")
              + option("Peut-être", '<goto "q" />\n') + "</choice>\n" + text("Fin."))
    return lambda auto=False: said(inside=choice, auto=auto)


@pytest.fixture
def ask_five(dm) -> DialogRuntime:
    return said(inside="<choice>\n" + text("?") + "".join(option(str(i)) for i in range(1, 6)) + "</choice>\n")


@pytest.fixture
def ask_long(dm, monkeypatch, size) -> DialogRuntime:
    monkeypatch.setattr(config, "WINDOW_HEIGHT", size[1])       # the size of the text comes from it
    long = "Une réponse vraiment très longue que personne ne devrait écrire ainsi, mais sait-on jamais"
    return choosing(said(inside="<choice>\n" + text("?") + "".join(option(f"{long} {i}") for i in range(4))
                         + "</choice>\n"))


@pytest.fixture
def endless(dm) -> DialogRuntime:
    return said("Encore", inside='<goto "q" />\n')


def choosing(runtime: DialogRuntime) -> DialogRuntime:
    """The answers show, and presses count."""
    runtime.press()
    run(runtime, 0.5)
    return runtime


@pytest.mark.gpu
def test_answers_show_once_the_question_is_written(ask) -> None:
    talk = ask()
    assert not talk.choosing
    talk.press()
    assert talk.choosing and talk.options == ["Oui", "Non", "Peut-être"] and talk.selected == 0


@pytest.mark.gpu
def test_presses_are_ignored_at_first(ask) -> None:
    talk = ask()
    for _ in range(4):                          # hammering
        talk.press()
        talk.update(0.05)
    assert talk.choosing and talk.answers == []
    talk.update(0.3)
    talk.press()
    assert talk.answers == ["Oui"] and talk._lines == ["Vite !"]


@pytest.mark.gpu
@pytest.mark.parametrize("every", [0.1, 0.15, 0.2, 0.25])
def test_hammering_never_answers(ask, every) -> None:
    talk = ask()
    for _ in range(int(3 / every)):
        talk.press()
        talk.update(every)
    assert talk.choosing and talk.answers == []


@pytest.mark.gpu
def test_move_goes_round(ask) -> None:
    talk = choosing(ask())                      # past the delay
    assert [(talk.move(step), talk.selected)[1] for step in (1, 1, 1, -1)] == [1, 2, 0, 2]


@pytest.mark.gpu
def test_the_text_after_a_choice_is_said(ask) -> None:
    talk = choosing(ask())
    talk.move(1)
    talk.press()
    assert talk.answers == ["Non"] and talk._lines == ["Fin."]


@pytest.mark.gpu
def test_an_answer_may_ask_again(ask) -> None:
    talk = choosing(ask())
    talk.move(-1)
    talk.press()
    assert talk._lines == ["Tu viens ?"] and not talk.choosing and talk.answers == ["Peut-être"]


@pytest.mark.gpu
def test_skip_stops_at_a_choice(ask) -> None:
    talk = ask()
    assert talk.skip() and talk.choosing and talk.answers == []
    assert not said("Un", "Deux").skip()


@pytest.mark.gpu
def test_skip_leaves_an_endless_dialog(endless) -> None:
    assert not endless.skip() and not endless.active


@pytest.mark.gpu
def test_choice_still_stops_a_dialog_going_on_alone(ask) -> None:
    talk = ask(auto=True)
    assert not talk.active


@pytest.mark.gpu
def test_a_choice_without_answers_is_a_text(dm) -> None:
    talk = said(inside="<choice>\n" + text("Seul") + "</choice>\n" + text("Fin."))
    choosing(talk)
    assert not talk.choosing and talk._lines == ["Seul"]
    talk.press()
    assert talk._lines == ["Fin."]


@pytest.mark.gpu
def test_no_more_than_four(ask_five) -> None:
    assert choosing(ask_five).options == ["1", "2", "3", "4"]


@pytest.mark.gpu
@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080)])
def test_answers_fit(ask_long, size) -> None:
    """Four long answers: on the screen, apart from each other, from the box and from the name."""
    places = ask_long.answer_places(size)
    assert len(places) == 4 and all(0 <= p.x and p.right <= size[0] and p.y >= 0 for p in places)
    assert all(a.bottom <= b.y for a, b in zip(places, places[1:]))
    assert places[-1].bottom <= ask_long.panel(size)[1] - ask_long.speaker_height
    assert [ask_long.answer_at(p.center, size) for p in places] == [0, 1, 2, 3]
