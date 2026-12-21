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
