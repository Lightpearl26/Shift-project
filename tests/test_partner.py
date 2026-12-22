# -*- coding: utf-8 -*-

"""
tests.test_partner
___________________________________________________________________________________________________
Description:
    Sora, the second character: found or made, directed by a player or by its script, alone with F2
    or at the same time as Kael.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs import partner
from game_libs.header import ComponentTypes as C
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.navigation import service

from .helpers_scene import CAVE_HERO, FLOOR_Y, Hands, entity, forget_prison, open_prison, pos, run

pytestmark = pytest.mark.gpu


@pytest.fixture
def hands(dm, monkeypatch, tmp_path):
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", str(tmp_path))
    yield Hands(monkeypatch)
    DialogManager.clear()
    CinematicManager.clear()
    forget_prison()
    AudioManager.shutdown()


def sora(x: float = 1200, id: str = "sora") -> dict:
    """Sora, whose script walks to the hero."""
    return entity(x, FLOOR_Y, id, kind="Acolyte")


# ----- Taken, given back ----- #
def test_sora_is_the_first_acolyte(hands) -> None:
    session = open_prison(entity(900, FLOOR_Y, "other"), sora(), sora(1500, "late"))
    assert partner.find(session.level).id == "sora"
    assert session.level.player.kind == "player"


def test_taken_sora_no_longer_follows_its_script(hands) -> None:
    session = open_prison(sora(), hero=CAVE_HERO)       # no bars between them
    run(session, 0.5)
    assert pos(session, "sora")[0] < 1190               # it was on its way
    assert partner.take(session.level)
    run(session, 1.5)                                   # it slows down, as the hero does
    x = pos(session, "sora")[0]
    run(session, 1)
    assert abs(pos(session, "sora")[0] - x) < 2
    partner.give_back(session.level)
    assert partner.directed(session.level) is None
    run(session, 1)
    assert pos(session, "sora")[0] < x - 20


def test_sora_is_created_beside_the_hero(hands) -> None:
    session = open_prison(entity(1200, FLOOR_Y, "e1"))
    count = len(session.level.entities)
    assert partner.take(session.level)
    made = partner.find(session.level)
    assert len(session.level.entities) == count + 1 and partner.directed(session.level) == made.eid
    where = session.engine.get_component(made.eid, C.HITBOX).pos
    assert abs(where.x - pos(session, "player")[0]) <= partner.BESIDE
    assert partner.summon(session.level) is made        # never two of them


def test_hidden_sora_cannot_be_taken(hands) -> None:
    session = open_prison(sora())
    session.engine.absent.add(session.level.find("sora").eid)
    assert not partner.take(session.level) and partner.directed(session.level) is None


def test_sora_whose_script_failed_can_be_taken(hands) -> None:
    session = open_prison(sora())
    session.level.ai_errors[session.level.find("sora").eid] = "ValueError: x"
    assert partner.take(session.level)
