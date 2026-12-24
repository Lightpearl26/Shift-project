# -*- coding: utf-8 -*-

"""
tests.test_labels
___________________________________________________________________________________________________
Description:
    The text that a script writes above its entity, on both computers.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.net.protocol import ProtocolError
from game_libs.net.state import apply, capture

from .helpers_scene import DT, FLOOR_Y, entity, open_prison, run
from .test_perils import hands          # noqa: F401 (fixture)
from .test_pulse import picture

pytestmark = pytest.mark.gpu

WRITES = """args:
    nom: words  # Nom

page:
    condition: variable(fini==True)
    commands:
        show_text $vide

page:
    condition: True
    commands:
        show_text $nom
"""


def written(text: str):
    """A game whose entity e1 writes a text above it."""
    one = entity(900, FLOOR_Y, "e1", "writes")
    one["overrides"]["AI"]["args"] = {"nom": text}
    session = open_prison(one, scripts={"writes": WRITES.replace("    nom: words  # Nom\n",
                                                                 "    nom: words  # Nom\n    vide: words  # Rien\n")})
    run(session, 2 * DT)
    return session, session.level.find("e1").eid


def mirror(session):
    """The same level on the computer of Sora."""
    level = AssetsRegistry.load_level("Prison", Engine(), nav=False)
    apply(level, capture(session))
    return level


def test_a_text_is_shown_and_taken_away(hands) -> None:
    session, eid = written("Limites")
    assert session.engine.labels == {eid: "Limites"}
    session.engine.get_component(eid, "AI")._ai_state["fini"] = True
    run(session, 2 * DT)
    assert session.engine.labels == {}


def test_a_long_text_is_cut_on_one_line(hands) -> None:
    session, eid = written(" a\n b ")
    assert session.engine.labels[eid] == "a b"
    session, eid = written("x" * 200)
    assert session.engine.labels[eid] == "x" * 60


def test_it_is_drawn_above_the_entity_and_not_when_it_is_gone(hands) -> None:
    session, eid = written("Limites")
    run(session, 1)
    shown = picture(session)
    session.engine.labels.clear()
    changed = abs(picture(session) - shown).max(axis=2) > 3
    top = session.engine.get_component(eid, "Hitbox").rect.top
    left, high = session.level.camera.rect.topleft
    rows = changed.any(axis=1).nonzero()[0]
    assert changed.any() and top - 72 - 70 < rows.min() + high and rows.max() + high < top - 71
    session.engine.labels[eid] = "Limites"
    session.engine.absent.add(eid)
    without = picture(session)
    session.engine.labels.clear()
    assert (picture(session) == without).all()


def test_sora_sees_the_text(hands) -> None:
    session, eid = written("Limites")
    level = mirror(session)
    assert level.engine.labels == {eid: "Limites"}
    session.engine.labels.clear()
    apply(level, capture(session))
    assert level.engine.labels == {}


@pytest.mark.parametrize("extra", [["x" * 61, 0], [3, 0], "abc", ["a\nb", 0], [None, 0], ["", 0]])
def test_a_text_from_the_network_is_checked(hands, extra) -> None:
    session, _ = written("Limites")
    level, shown = mirror(session), capture(session)
    shown["entities"][1][7] = extra
    with pytest.raises(ProtocolError):
        apply(level, shown)


def test_starting_again_forgets_the_text(hands) -> None:
    session, _ = written("Limites")
    session._again()
    assert session.engine.labels == {}
