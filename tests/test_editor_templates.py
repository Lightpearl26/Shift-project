# -*- coding: utf-8 -*-

"""
tests.test_editor_templates
___________________________________________________________________________________________________
Description:
    Behaviours delivered with the editor, and choosing the behaviour of an entity.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager

# import editor
from editor.block_edits import uses
from editor.blocks import read, title, write
from editor.entity_settings import behaviours
from editor.storage import Storage
from editor.validation import check

from .helpers_editor import snapshot
from .helpers_scene import HERO, Hands, entity, forget_prison, open_prison, run, until
from .test_dialog_play import SHORT, play, wait            # noqa: F401 (play: fixture)
from .test_editor_entity_panels import _click, _name, _pick, _select, level        # noqa: F401 (level: fixture)

pytestmark = pytest.mark.gpu
CHASER, BLOCK, PATROL, TALKER = range(4)
TEMPLATES = {"action": "Repond a la touche Action", "cle": "Cle a ramasser", "garde": "Garde", "lanceur": "Lanceur : lance une entite a intervalle regulier",
             "levier": "Levier",
             "levier_minute": "Levier qui revient seul",
             "levier_niveau": "Levier qui mene a un niveau",
             "levier_signal": "Levier qui envoie un signal",
             "levier_teleporteur": "Levier qui teleporte Kael, et Sora avec lui",
             "numero": "Panneau qui porte un numero",
             "objet_histoire": "Objet d'histoire a ramasser", "panneau": "Panneau : un texte au-dessus",
             "parole": "Parle quand le joueur approche",
             "patrouille": "Patrouille entre deux points", "pics_rentrants": "Pics qui rentrent, puis ressortent",
             "plaque": "Plaque",
             "porte": "Porte ouverte par des mecanismes", "porte_a_cle": "Porte ouverte par une cle",
             "poursuite": "Poursuit le joueur",
             "projectile": "Projectile : disparait des que quelque chose l'arrete",
             "saut": "Saute sur place", "texte": "Texte a lire"}
HOME = 600
WALK = {"point_a_x": 456, "point_a_y": 264, "point_b_x": 744, "point_b_y": 264}


def row(app, name: str | None) -> int:
    """Line of a behaviour in the list."""
    return [script for script, _ in behaviours(app)].index(name)


# ----- In the game ----- #
@pytest.fixture
def game(play):                                             # noqa: F811
    """game(template, **settings): a level where the entity uses a template."""
    def run(template: str, **args) -> LevelSession:
        play("page:\n    condition: True\n    commands:\n        idle\n", bonjour=SHORT)
        AssetsRegistry.set_memory("level", "flat", {
            "tilemap": "flat", "player": {"Hitbox": {"x": 72, "y": 264}}, "camera": {},
            "entities": [{"name": "TestAI", "overrides": {
                "Hitbox": {"x": HOME, "y": 264},
                "AI": {"name": "AIPageLogic", "script": f"templates/{template}", "args": args}}}]})
        session = LevelSession("flat")
        session.load()
        session.enter()
        session.shown = []
        return session
    return run


def xs(session, seconds: float) -> list[float]:
    """Places of the entity, every tenth of a second."""
    found = []
    for _ in range(round(seconds * 10)):
        wait(session, 0.1)
        found.append(session.engine.get_component(session.level.entities[0].eid, "Hitbox").pos[0])
    assert session.level.ai_errors == {}
    return found


def put_player(session, x: float) -> None:
    eid = session.level.player.eid
    session.engine.get_component(eid, "Hitbox").pos.x = x
    session.engine.get_component(eid, "NextPosition").x = x


def test_patrol(game) -> None:
    places = xs(game("patrouille", **WALK), 10)
    assert min(places) < 470 and max(places) > 730


def test_chase(game) -> None:
    session = game("poursuite", distance=400)
    assert set(xs(session, 2)) == {HOME}
    put_player(session, 300)
    assert abs(xs(session, 4)[-1] - 300) < 80


def test_guard(game) -> None:
    session = game("garde", distance=200, **WALK)
    places = xs(session, 8)
    assert min(places) < 470 and max(places) > 730
    put_player(session, places[-1] - 150)
    assert abs(xs(session, 3)[-1] - (places[-1] - 150)) < 80


def test_talk_once_each_time_the_player_comes(game, monkeypatch) -> None:
    from game_libs.dialog.runtime import DialogRuntime
    shown, start = [], DialogRuntime.start_autorun
    monkeypatch.setattr(DialogRuntime, "start_autorun",
                        lambda self, name: (shown.append(name), start(self, name))[1])
    session = game("parole", dialogue="bonjour")
    xs(session, 2)
    assert shown == []
    for number in (1, 2):
        put_player(session, 500)
        xs(session, 4)
        assert shown == ["bonjour"] * number
        put_player(session, 72)
        xs(session, 1)


def test_answer_the_action_key(dm, monkeypatch) -> None:
    AudioManager.init(pa.AudioSession.offline())
    hands = Hands(monkeypatch)
    hero = entity(HERO[0] + 60, HERO[1], "e1", None)
    hero["overrides"]["AI"] = {"name": "AIPageLogic", "script": "templates/action", "args": {"dialogue": "evasion"}}
    session = open_prison(hero)
    run(session, 1)
    who = session.level.find("e1").eid
    assert session._dialog is None and session.level.action.near == who
    for _ in range(2):                                      # again and again
        hands.tap(session, "ACTION")
        run(session, 0.2)
        assert session._dialog.active and session.level.action.near is None
        until(session, lambda: not session._dialog.active)  # the text goes on by itself
        run(session, 0.2)
        assert not session._dialog.active and session.level.action.near == who
    forget_prison()
    AudioManager.shutdown()


def test_jump_on_the_spot(game) -> None:
    session = game("saut", pause=0.5)
    heights = []
    for _ in range(100):
        wait(session, 0.1)
        heights.append(session.engine.get_component(session.level.entities[0].eid, "Hitbox").pos[1])
    high = [y < 240 for y in heights]
    assert sum(b and not a for a, b in zip(high, high[1:])) >= 3 and session.level.ai_errors == {}


# ----- Files ----- #
def test_templates_are_blocks() -> None:
    storage = Storage()
    assert storage.templates() == [f"templates/{name}" for name in TEMPLATES]
    for name, shown in TEMPLATES.items():
        text = storage.read("ai_script", f"templates/{name}")["text"]
        script = read(text)
        assert title(text) == shown and write(script) == text
        assert all(uses(script, arg.name) for arg in script.args)


# ----- Choosing ----- #
def test_list_of_behaviours(level) -> None:                 # noqa: F811
    rows = behaviours(level)
    assert rows[0] == (None, "Immobile")
    assert [text for script, text in rows if str(script).startswith("templates/")] == sorted(TEMPLATES.values())
    names = [script for script, _ in rows]
    assert [n for n in names if n and not n.startswith("templates/")] == level.scripts
    assert names[1] == "" and names.index("templates/saut") < names.index("", 2) < names.index("patrol")
    _select(level, PATROL)
    _pick(level, "entity:2:script", 1)                      # a title cannot be chosen
    assert level.model.behaviour(PATROL)[0] == "patrol"


def test_points_without_value_block_the_game(level) -> None:    # noqa: F811
    _select(level, PATROL)
    _pick(level, "entity:2:script", row(level, "templates/garde"))
    assert level.model.behaviour(PATROL) == ("templates/garde", {"distance": 200, "pause": 1.0})
    found = [p for p in check(level.model) if p.entity == PATROL]
    assert [(p.blocking, p.message) for p in found] == [
        (True, "Donnez une valeur a « Point A » pour « Patrouilleur ».")]
    assert level.model.fixed_entities() == []               # nothing to leave behind yet
    _click(level, "entity:2:point:point_a_x")
    level.drive.click(*level.drive.screen(700, 300))
    level.drive.frame()
    assert level.model.behaviour(PATROL)[1]["point_a_x"] == 696


def test_dialog_setting_is_a_list(level) -> None:           # noqa: F811
    _select(level, PATROL)
    _pick(level, "entity:2:script", row(level, "templates/parole"))
    _pick(level, "entity:2:arg:dialogue", level.dialogs.index("Main"))
    assert level.model.behaviour(PATROL)[1]["dialogue"] == "Main"


def test_sound_setting_is_a_list(level, monkeypatch) -> None:       # noqa: F811
    level.model.create_text("ai_script", "bruit", "args:\n    son: sound  # Son\n\npage:\n    condition: True\n"
                                                  "    commands:\n        play_sound $son\n")
    level.refresh_files()
    level.sounds["se"] = ["JUMP", "autre"]
    _select(level, PATROL)
    _pick(level, "entity:2:script", row(level, "bruit"))
    _pick(level, "entity:2:arg:son", 1)
    assert level.model.behaviour(PATROL)[1]["son"] == "autre"
    heard = []
    monkeypatch.setattr("editor.app.AudioManager.play_se", lambda name: heard.append(name) or True)
    _click(level, "entity:2:arg:son:listen")
    assert heard == ["autre"] and level.listening is None


# ----- Editing the actions ----- #
def _edit(app, id: str = "entity:2:edit") -> None:
    _click(app, id)
    app.drive.frame()


def test_edit_shared_script(level) -> None:                 # noqa: F811
    level.model.add_entity("TestAI", 100, 100)
    _select(level, PATROL)
    _edit(level)
    assert level.dialog.text == ("2 entites l'utilisent (Tests), ainsi que le type « Patrouilleur ».")
    assert level.dialog.buttons == ("Pour toutes", "Pour celle-ci seulement", "Annuler")
    _click(level, "dialog:0")
    assert level.blocks.name == "patrol" and level.dialog is None


def test_edit_for_one_makes_a_copy(level) -> None:          # noqa: F811
    level.model.set_arguments(PATROL, {"wait_time": 4.0})
    before, old = level.model.behaviour(PATROL), level.model.text("ai_script", "patrol")
    _select(level, PATROL)
    _edit(level)
    _click(level, "dialog:1")
    assert level.dialog.name == "patrol 2"
    _name(level, "Ronde")
    assert level.blocks.name == "Ronde" and "Ronde" in level.scripts
    assert level.model.behaviour(PATROL) == ("Ronde", before[1])
    assert level.model.text("ai_script", "patrol") == level.model.text("ai_script", "Ronde") == old
    level.model.undo()
    assert level.model.behaviour(PATROL) == before


def test_script_of_one_entity_opens_at_once(level) -> None:     # noqa: F811
    _select(level, TALKER)
    _edit(level, "entity:3:edit")
    assert level.dialog is None and level.blocks.name == "dialog_trigger"


def test_template_is_copied(level) -> None:                 # noqa: F811
    folder = level.model.storage.path("ai_script", "x").parent / "templates"
    before = snapshot(folder)
    _select(level, PATROL)
    _pick(level, "entity:2:script", row(level, "templates/garde"))
    _edit(level)
    assert level.dialog.name == "Garde"
    _click(level, "dialog:0")
    assert level.blocks.name == "Garde" and level.model.behaviour(PATROL)[0] == "Garde"
    assert snapshot(folder) == before and title(level.model.text("ai_script", "Garde")) is None


def test_edit_from_a_type(level) -> None:                   # noqa: F811
    level.model.set_behaviour(PATROL, "example")            # nobody but the type runs patrol
    _click(level, "type:TestAI")
    _edit(level, "type:TestAI:edit")
    assert level.dialog is None and level.blocks.name == "patrol"
    level.blocks.close()
    level.model.set_behaviour(CHASER, "patrol")
    level.select_type("TestAI")
    level.drive.frame(2)
    _edit(level, "type:TestAI:edit")
    assert level.dialog.buttons == ("Pour toutes", "Pour ce type seulement", "Annuler")
    _click(level, "dialog:1")
    _name(level, "Ronde")
    assert level.model.type_behaviour("TestAI")[0] == "Ronde" and level.model.behaviour(CHASER)[0] == "patrol"
