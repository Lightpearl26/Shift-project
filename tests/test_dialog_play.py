# -*- coding: utf-8 -*-

"""
tests.test_dialog_play
___________________________________________________________________________________________________
Description:
    Dialogs said by the entities of a level: shown once, to the end of their text, and never in
    the way of the next one.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs import config, logger
from game_libs.assets_registry import AssetsRegistry
from game_libs.dialog.runtime import DialogRuntime
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager
from game_libs.managers.dialog import DialogManager

pytestmark = pytest.mark.gpu
DT = 1.0 / config.TPS_MAX
PAGE = "page:\n    condition: {}\n    commands:\n"
SHORT = "    <paragraph>\n        Bonjour.\n    </paragraph>\n"       # 1.6 s


def page(*commands: str, condition: str = "True") -> str:
    return PAGE.format(condition) + "".join(f"        {command}\n" for command in commands)


@pytest.fixture
def play(dm, monkeypatch):
    """play(script, ..., name=text of the dialog) runs a level; its `shown` lists the dialogs."""
    AudioManager.init(pa.AudioSession.offline())
    shown = []
    start = DialogRuntime.start_autorun
    monkeypatch.setattr(DialogRuntime, "start_autorun",
                        lambda self, name: (shown.append(name), start(self, name))[1])

    def run(*scripts: str, **dialogs: str) -> LevelSession:
        AssetsRegistry.clear_cache()
        AssetsRegistry.set_memory("tilemap", "flat", {
            "size": [30, 7], "bgm": "", "bgs": "", "tileset": "Cave",
            "tiles": [[-1] * 30 for _ in range(6)] + [[0] * 30], "parallax": []})
        for name, text in dialogs.items():
            AssetsRegistry.set_memory("dialog", name, f'<dialog "{name}">\n{text}</dialog>\n')
        for i, script in enumerate(scripts):
            AssetsRegistry.set_memory("ai_script", f"s{i}", script)
        AssetsRegistry.set_memory("level", "flat", {
            "tilemap": "flat", "player": {"Hitbox": {"x": 72, "y": 264}}, "camera": {},
            "entities": [{"name": "TestAI", "overrides": {
                "Hitbox": {"x": 312 + 144 * i, "y": 264},
                "AI": {"name": "AIPageLogic", "script": f"s{i}", "args": {}}}}
                for i in range(len(scripts))]})
        session = LevelSession("flat")
        session.load()
        session.enter()
        session.shown = shown
        return session

    yield run
    DialogManager.clear()
    AssetsRegistry.clear_memory()
    AssetsRegistry.clear_cache()
    AudioManager.shutdown()


def wait(session, seconds: float) -> None:
    for _ in range(round(seconds / DT)):
        session.update(DT + 1e-9)


def memory(session, entity: int = 0) -> dict:
    """Script variables of an entity."""
    return session.engine.get_component(session.level.entities[entity].eid, C.AI)._ai_state


def test_dialog_is_shown_once(play) -> None:
    session = play(page("dialog a", "set_variable said True", "wait 100"), a=SHORT)
    wait(session, 1.0)
    assert "said" not in memory(session)
    wait(session, 6)
    assert session.shown == ["a"] and memory(session)["said"] is True


def test_two_entities_wait_for_the_same_dialog(play) -> None:
    script = page("dialog a", "set_variable said True", "wait 100")
    session = play(script, script, a=SHORT)
    wait(session, 6)
    assert session.shown == ["a"]
    assert memory(session, 0)["said"] and memory(session, 1)["said"]


def test_dialog_run_again_later(play) -> None:
    session = play(page("dialog a", "set_variable said 1", "dialog a", "set_variable said 2", "wait 100"),
                   a=SHORT)
    wait(session, 2.5)
    assert memory(session)["said"] == 1
    wait(session, 4)
    assert memory(session)["said"] == 2 and session.shown == ["a", "a"]


def test_page_left_during_a_dialog(play) -> None:
    session = play(page("wait 100", condition="variable(away==True)")
                   + page("dialog a", "set_variable said True", "wait 100"), a=SHORT)
    wait(session, 0.5)
    memory(session)["away"] = True
    wait(session, 3)                    # the dialog ends while nobody waits for it
    memory(session)["away"] = False
    wait(session, 1)
    assert session.shown == ["a", "a"] and "said" not in memory(session)
    wait(session, 2)
    assert memory(session)["said"]


CHOICE = '    <choice>\n        <option "Oui">\n        </option>\n    </choice>\n'


@pytest.mark.parametrize("text", ["", CHOICE], ids=["empty", "choice"])
def test_empty_dialog_does_not_block_the_next_one(play, text) -> None:
    session = play(page("dialog a", "dialog b", "set_variable said True", "wait 100"), a=text, b=SHORT)
    wait(session, 4)
    assert session.shown == ["a", "b"] and memory(session)["said"]


def test_missing_goto_ends_the_dialog(play) -> None:
    session = play(page("dialog a", "set_variable said True", "wait 100"),
                   a=SHORT + '    <goto "nowhere" />\n')
    known = len(logger.logs)
    wait(session, 4)
    assert memory(session)["said"] and session.shown == ["a"]
    assert any("nowhere" in str(log) for log in logger.logs[known:])


def test_long_line_is_typed_to_its_end(play) -> None:
    session = play(page("dialog a", "wait 100"), a=f"    <paragraph>\n        {'mot ' * 50}\n    </paragraph>\n")
    most = 0
    for _ in range(200):
        session.update(DT + 1e-9)
        if session._dialog and session._dialog.active:
            most = max(most, session._dialog._char_index)
    assert most == 199


def test_dialogs_of_the_project_keep_their_pace(dm) -> None:
    for name in ("Lorem", "Main"):
        runtime = DialogRuntime(AssetsRegistry.load_dialog)
        runtime.start_autorun(name)
        while runtime.active:
            assert runtime._time_left == pytest.approx(1.6 * len(runtime._lines))
            runtime._advance()


def test_rows_are_those_of_the_box(dm) -> None:
    runtime = DialogRuntime.for_game()
    assert runtime.rows(["Bonjour.", "", "Au revoir."]) == 3
    assert runtime.rows(["mot " * 100]) > 1
    assert runtime.rows([]) == 0
