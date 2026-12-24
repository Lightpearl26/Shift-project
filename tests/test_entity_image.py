# -*- coding: utf-8 -*-

"""
tests.test_entity_image
___________________________________________________________________________________________________
Description:
    The image that a script gives its entity, or takes away, and the entities that are not seen.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path

# import external modules
import pytest

# import game_libs
from game_libs import teleport
from game_libs.assets_registry import AssetsRegistry
from game_libs.header import ComponentTypes as C
from game_libs.net.protocol import ProtocolError
from game_libs.net.state import apply, capture
from game_libs.rendering import scenery
from game_libs.rendering.entity_renderer import EntityRenderer

from .helpers_scene import DT, FLOOR_Y, actor, entity, open_prison, run, scene, until
from .test_labels import mirror
from .test_perils import hands          # noqa: F401 (fixture)
from .test_pulse import picture

pytestmark = pytest.mark.gpu
WHOLE = (0, 0, 60 * 48, 26 * 48)


def steps(*pages: str) -> str:
    """A script whose situation n lasts as long as its variable « n » is n."""
    return "\n".join(f"page:\n    condition: variable(n=={i})\n    commands:\n"
                     + "".join(f"        {line}\n" for line in page.split("; ")) for i, page in enumerate(pages))


def able(kind: str) -> None:
    """Give a type a behaviour, when it has none."""
    data = json.loads(Path(f"assets/blueprints/{kind}.json").read_text(encoding="utf-8"))
    if "AI" not in data["components"]:
        AssetsRegistry.set_memory("blueprint", kind, {**data, "components": [*data["components"], "AI"]})


def opened(*pages: str, kind: str = "Levier", **options):
    """A game with an entity e1 that does the first page; go() starts another one."""
    able(kind)
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", kind, **options), scripts={"does": steps(*pages)})
    go(session, 0)
    return session, session.level.find("e1")


def go(session, n: int, seconds: float = 0.2) -> None:
    session.engine.get_component(session.level.find("e1").eid, C.AI)._ai_state["n"] = n
    run(session, seconds)


def test_an_entity_takes_another_image_and_its_first_one_again(hands) -> None:
    session, one = opened("show_image texte", "reset_image", "clear_image")
    assert one.sprite.name == "texte" and one.first_sprite.name == "levier"
    go(session, 1)
    assert one.sprite is one.first_sprite
    go(session, 2)
    assert one.sprite is None and session.level.ai_errors == {}


def test_the_look_is_forgotten_with_the_image(hands) -> None:
    session, one = opened("show_look 1", "show_image numero", "show_look 3", "reset_image")
    assert session.engine.looks == {one.eid: 1}
    go(session, 1)
    assert session.engine.looks == {}
    go(session, 2)
    assert session.engine.looks == {one.eid: 3}
    go(session, 3)
    assert session.engine.looks == {}


def test_the_image_may_be_a_setting(hands) -> None:
    one = entity(900, FLOOR_Y, "e1", "does", "Levier")
    one["overrides"]["AI"]["args"] = {"laquelle": "texte"}
    session = open_prison(one, scripts={"does": "args:\n    laquelle: image  # Image\n\npage:\n    condition: True\n"
                                                "    commands:\n        show_image $laquelle\n"})
    AssetsRegistry._spritesheets.pop("texte")
    AssetsRegistry.prepare(session.level)
    assert "texte" in AssetsRegistry._spritesheets          # read before it is needed
    run(session, 0.2)
    assert session.level.find("e1").sprite.name == "texte"


def test_a_missing_image_does_not_stop_the_level(hands) -> None:
    session, one = opened("show_image rien_de_tel")
    assert one.eid in session.level.ai_errors and one.sprite.name == "levier"


def test_without_image_nothing_is_drawn(hands) -> None:
    session, one = opened("clear_image")
    run(session, 1)
    seen = picture(session)
    session.engine.absent.add(one.eid)
    assert (picture(session) == seen).all()


def test_the_editor_still_sees_what_has_no_image(hands, monkeypatch) -> None:
    session, one = opened("clear_image")
    drawn = []
    gfx = type("Gfx", (), {"draw_rect": lambda self, rect, color: drawn.append(rect), "track_motion": lambda *_: None,
                           "draw_image": lambda *_, **__: None})()
    EntityRenderer.render(session.level, gfx, 1.0)
    assert drawn == []
    EntityRenderer.render(session.level, gfx, 1.0, bare=True)
    assert len(drawn) == 1


def test_a_puddle_without_image_is_still_drawn(hands) -> None:
    session, one = opened("clear_image", kind="Flaque")
    run(session, 1)
    seen = picture(session)
    session.engine.absent.add(one.eid)
    assert (picture(session) != seen).any()


def test_a_hidden_puddle_is_not_drawn(hands) -> None:
    session, one = opened("set_hidden True", kind="Flaque")
    run(session, 1)
    seen = picture(session)
    session.engine.absent.add(one.eid)
    assert (picture(session) == seen).all()


def test_hidden_neither_drawn_nor_lit_nor_shading_but_solid(hands) -> None:
    session, one = opened("idle", "set_hidden True", "set_hidden False", kind="Caisse_fissuree")
    rect = session.engine.get_component(one.eid, C.HITBOX).rect
    assert rect.size in [wall.size for wall in scenery.bodies(session.level, 1.0)[0]]
    go(session, 1, 1)
    assert session.engine.hidden == {one.eid} and scenery.bodies(session.level, 1.0)[0] == []
    seen = picture(session)
    session.engine.absent.add(one.eid)
    assert (picture(session) == seen).all()
    session.engine.absent.clear()
    teleport.at_once(session.level, session.level.player.eid, (rect.left - 60, FLOOR_Y))
    hands.down = {"RIGHT"}
    run(session, 1)
    assert session.engine.get_component(session.level.player.eid, C.HITBOX).rect.right <= rect.left + 1
    go(session, 2)
    assert session.engine.hidden == set()


def test_what_shines_does_not_when_hidden(hands) -> None:
    session, one = opened("set_hidden True", "set_hidden False", sprite="acolyte")
    assert scenery.shining(session.level, WHOLE, 1.0) == []
    go(session, 1)
    assert len(scenery.shining(session.level, WHOLE, 1.0)) == 1


def test_it_knows_that_it_is_hidden(hands) -> None:
    script = ("page:\n    condition: is_hidden()\n    commands:\n        set_variable su True\n\n"
              "page:\n    condition: True\n    commands:\n        set_hidden True\n")
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "Levier"), scripts={"does": script})
    run(session, 0.3)
    assert session.engine.get_component(session.level.find("e1").eid, C.AI)._ai_state["su"] is True


def test_hidden_still_shows_the_sign_of_action(hands) -> None:
    script = ("page:\n    condition: action_pressed(96)\n    commands:\n        idle\n\n"
              "page:\n    condition: True\n    commands:\n        set_hidden True\n")
    session = open_prison(entity(200, FLOOR_Y, "e1", "does", "Levier"), scripts={"does": script})
    run(session, 1)
    eid = session.level.find("e1").eid
    assert session.engine.hidden == {eid} and session.level.action.near == eid


def test_sora_sees_the_image_and_the_hiding(hands) -> None:
    session, one = opened("show_image texte; set_hidden True", "set_hidden False; clear_image", "reset_image")
    level = mirror(session)
    theirs = level.find("e1")
    assert theirs.sprite.name == "texte" and level.engine.hidden == {one.eid} and level.engine.labels == {}
    go(session, 1)
    session.engine.labels[one.eid] = "Ici"
    apply(level, capture(session))
    assert theirs.sprite is None and level.engine.hidden == set() and level.engine.labels == {one.eid: "Ici"}
    go(session, 2)
    apply(level, capture(session))
    assert theirs.sprite.name == "levier"


@pytest.mark.parametrize("extra", [["", 4], ["", "1"], ["", 0], [1, 1], ["Ici"], ["", 1, 0]])
def test_what_the_network_says_is_checked(hands, extra) -> None:
    session, _ = opened("idle")
    level, shown = mirror(session), capture(session)
    shown["entities"][1][7] = extra
    with pytest.raises(ProtocolError):
        apply(level, shown)


def test_starting_again_shows_the_first_image(hands) -> None:
    session, _ = opened("show_image texte; set_hidden True")
    session._again()
    assert session.level.find("e1").sprite.name == "levier" and session.engine.hidden == set()


@pytest.mark.parametrize("asked, after", [("show_image cle", "cle"), ("clear_image", ""), ("idle", "texte")])
def test_a_scene_wins_while_it_lasts(hands, asked, after) -> None:
    data = scene(actor("e1", {"t": 0, "sprite": "texte"}), length=1)
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "Levier"), start="scene", scenes={"scene": data},
                          scripts={"does": steps("wait 0.2; " + asked)})
    one = session.level.find("e1")
    go(session, 0, 0.6)
    assert session.cinematic is not None and one.sprite.name == "texte"
    until(session, lambda: session.cinematic is None)
    run(session, DT)
    assert (one.sprite.name if one.sprite else "") == after
