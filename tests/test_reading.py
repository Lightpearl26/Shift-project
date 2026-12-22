# -*- coding: utf-8 -*-

"""
tests.test_reading
___________________________________________________________________________________________________
Description:
    What is written in a level: read by Kael, seen as signs by Sora, alone or on two computers; the
    story objects, and the notebook that keeps them.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json

# import external modules
import pytest

# import game_libs
from game_libs import partner
from game_libs.cinematic.stage import move
from game_libs.net.protocol import ProtocolError, write
from game_libs.net.state import apply, capture
from game_libs.notebook import Notebook, titles, veiled
from game_libs.reading import HINT, SIGNS, WORDS, mark, signs
from game_libs.rendering.reading_view import pages

from .helpers_scene import DT, FLOOR_Y, open_prison, pos, run, until, write_cave
from .test_net_play import sora, world                      # noqa: F401
from .test_perils import begun_again, hands, spikes, thing, way_out        # noqa: F401

pytestmark = pytest.mark.gpu
TEXT = "Le gardien compte trois tours avant de dormir"
CLUE = "Le deuxieme tour est faux"
X = 800


def book(x: float = X, text: str | None = TEXT, hint: str | None = CLUE) -> dict:
    return thing("Texte", x, FLOOR_Y, AI={"args": {"texte": text, "indice": hint}})


def story(x: float, title: str = "Lettre", text: str = "Mon cher Kael") -> dict:
    return thing("Objet_histoire", x, FLOOR_Y, AI={"args": {"titre": title, "texte": text}})


def open_book(hands, session) -> None:                      # noqa: F811
    run(session, DT)
    hands.tap(session, "ACTION")


# ----- Signs ----- #
def test_signs_are_always_the_same_and_say_nothing() -> None:
    assert mark(TEXT) == mark(TEXT) != mark(TEXT + " !")
    drawn = signs(*mark(TEXT))
    assert drawn == signs(*mark(TEXT)) and len(drawn) == len(TEXT.split())
    assert all(0 <= sign < SIGNS for word in drawn for sign in word)
    assert mark("mot " * 500)[1] == WORDS and mark("")[1] == 1


# ----- Kael ----- #
def test_kael_reads_without_moving_while_the_level_goes_on(hands) -> None:     # noqa: F811
    session = open_prison(book(), sora(600), hero=(X - 60, FLOOR_Y))
    run(session, DT)
    assert session.level.action.near is not None
    hands.tap(session, "ACTION")
    level = session.level
    assert (level.reading.text, level.reading.hint) == (TEXT, CLUE) and level.action.near is None
    place = pos(session, "player")
    level.stunned = 0.5
    hands.down = {"RIGHT"}
    run(session, 1)
    assert pos(session, "player") == place and level.stunned == 0 and level.reading is not None
    hands.down = set()
    hands.tap(session, "ACTION")
    assert level.reading is None
    run(session, 0.3)
    assert level.reading is None and level.action.near is not None
    hands.down = {"RIGHT"}
    run(session, 0.5)
    assert pos(session, "player")[0] > place[0]


def test_a_long_text_has_pages(hands) -> None:              # noqa: F811
    text = "\n".join(f"Ligne {i}" for i in range(25))
    assert len(pages(text)) == 3
    session = open_prison(book(text=text), hero=(X - 60, FLOOR_Y))
    open_book(hands, session)
    for page in range(3):
        assert session.level.reading.page == page
        hands.tap(session, "ACTION")
    assert session.level.reading is None


def test_jump_closes_and_does_not_jump(hands) -> None:      # noqa: F811
    session = open_prison(book(), hero=(X - 60, FLOOR_Y))
    open_book(hands, session)
    height = pos(session, "player")[1]
    hands.down = {"JUMP"}
    run(session, 0.3)
    assert session.level.reading is None and pos(session, "player")[1] == height


def test_an_empty_text_opens_nothing(hands) -> None:        # noqa: F811
    session = open_prison(book(text=None, hint=None), hero=(X - 60, FLOOR_Y))
    open_book(hands, session)
    run(session, 0.3)
    assert session.level.reading is None and session.level.ai_errors == {}


def test_failing_closes_the_text(hands) -> None:            # noqa: F811
    session = open_prison(book(), hero=(X - 60, FLOOR_Y))
    open_book(hands, session)
    session.level.crushed.add(session.level.player.eid)
    session._fail()
    begun_again(session)
    assert session.level.reading is None


# ----- Sora, on the same computer ----- #
def test_changing_hands_shows_both_versions(hands, dm) -> None:     # noqa: F811
    session = open_prison(book(), sora(X + 40, FLOOR_Y - 60), hero=(X - 60, FLOOR_Y))
    open_book(hands, session)
    assert session.level.signs == (*mark(TEXT), CLUE)
    assert session.swap() and session.level.watched is not None
    light = partner.find(session.level).eid
    hands.down = {"RIGHT"}
    run(session, 0.5)                                       # she flies meanwhile, he still reads
    assert session.engine.get_component(light, "Hitbox").pos.x > X + 60 and session.level.reading is not None
    hands.down = set()
    session.swap()
    run(session, DT)
    hands.tap(session, "ACTION")
    assert session.level.reading is None and session.level.signs is None


def test_sora_looks_alone(hands) -> None:                   # noqa: F811
    session = open_prison(book(), sora(X + 40, FLOOR_Y - 40), hero=(200, FLOOR_Y))
    run(session, DT)
    session.swap()
    level, light = session.level, partner.find(session.level).eid
    move(level, light, (X + 40, FLOOR_Y - 40))
    run(session, DT)
    assert level.glance == level.entities[0].eid and level.signs is None
    hands.tap(session, "ACTION")
    assert level.signs == (*mark(TEXT), CLUE) and level.reading is None and level.glance is None
    hands.tap(session, "ACTION")
    assert level.signs is None
    hands.tap(session, "ACTION")
    move(level, light, (X + 500, FLOOR_Y - 40))             # gone away
    run(session, DT)
    assert level.signs is None and level.glance is None


# ----- Sora, on another computer ----- #
def sent(duo) -> list[str]:
    """Everything the host says from now on."""
    link, said = duo.host._link, []
    send = link.send

    def listening(message, sure=True):
        said.append(write(message).decode())
        return send(message, sure=sure)
    link.send = listening
    return said


def test_the_text_never_leaves_the_computer_of_kael(world) -> None:         # noqa: F811
    duo = world(book(), story(X - 60, "Un titre secret", "Un recit secret"), sora(X + 40, FLOOR_Y - 60),
                hero=(400, FLOOR_Y))
    said = sent(duo)
    move(duo.host.level, duo.host.level.player.eid, (X - 60, FLOOR_Y))
    duo.together(0.2)
    world.hands.down = {"ACTION"}
    duo.together(0.1)
    world.hands.down = set()
    duo.together(0.3)
    duo.settle()
    assert duo.host.level.reading is not None and duo.host.level.found
    assert duo.guest.level.signs == (*mark(TEXT), CLUE) and duo.guest.level.reading is None
    assert duo.guest.story() == (veiled([("Un titre secret", "Un recit secret", False)]), duo.host.story()[1])
    everything = "".join(said)
    assert CLUE in everything and '"notebook"' in everything
    for secret in (TEXT, "gardien", "Un titre secret", "recit"):
        assert secret not in everything
    assert duo.host.level.watched is None                   # what shows the hint is not on this screen


def test_sora_looks_alone_from_her_computer(world) -> None:                 # noqa: F811
    duo = world(book(), sora(X + 40, FLOOR_Y - 60), hero=(200, FLOOR_Y))
    duo.together(0.2)
    move(duo.host.level, partner.find(duo.host.level).eid, (X + 40, FLOOR_Y - 60))
    duo.together(0.3)
    duo.settle()
    assert duo.guest.level.glance == duo.guest.level.entities[0].eid
    duo.keys = {"ACTION"}
    duo.together(0.2)
    duo.keys = set()
    duo.together(0.2)
    duo.settle()
    assert duo.guest.level.signs == (*mark(TEXT), CLUE) and duo.host.level.reading is None


@pytest.mark.parametrize("bad", [
    {"signs": [1, 2]}, {"signs": [-1, 2, ""]}, {"signs": [1, WORDS + 1, ""]}, {"signs": [1, 2, "x" * (HINT + 1)]},
    {"signs": [1.5, 2, ""]}, {"signs": "abc"}, {"glance": 99}, {"glance": -1}, {"glance": "a"}])
def test_impossible_signs_are_refused(hands, bad) -> None:  # noqa: F811
    session = open_prison(book())
    with pytest.raises(ProtocolError):
        apply(session.level, {**capture(session), **bad})


@pytest.mark.parametrize("bad", [{}, {"entries": 3, "missing": 0}, {"entries": [[1]], "missing": 0},
                                 {"entries": [], "missing": -1}, {"entries": [[[1, 1], "texte", True]], "missing": 0}])
def test_an_impossible_notebook_is_refused(world, bad) -> None:             # noqa: F811
    duo = world()
    with pytest.raises(ProtocolError):
        duo.guest._take({"kind": "notebook", **bad})


# ----- Notebook ----- #
def test_kael_alone_picks_up(hands) -> None:                # noqa: F811
    session = open_prison(story(X), sora(X, FLOOR_Y), hero=(400, FLOOR_Y))
    run(session, 0.5)
    move(session.level, partner.find(session.level).eid, (X, FLOOR_Y))
    run(session, 0.2)
    assert session.level.found == []
    move(session.level, session.level.player.eid, (X, FLOOR_Y))
    run(session, 0.3)
    assert session.level.found == [("Lettre", "Mon cher Kael")] and session.named == "Carnet : Lettre"
    assert session.story()[0] == [("Lettre", "Mon cher Kael", False)]
    session.level.watched = partner.find(session.level).eid
    assert session.story()[0] == veiled([("Lettre", "Mon cher Kael", False)])


def test_kept_only_once_the_level_is_finished(hands, tmp_path) -> None:     # noqa: F811
    file = tmp_path / "notebook.json"
    session = open_prison(story(X), spikes(1000), way_out(1300), hero=(X - 100, FLOOR_Y))
    session.notebook = Notebook(file)
    hands.down = {"RIGHT"}
    until(session, lambda: session.level.found)
    until(session, lambda: session.travel is not None)      # the spikes
    hands.down = set()
    begun_again(session)
    assert session.level.found == [] and not file.exists() and session.notebook.notes == []
    move(session.level, session.level.player.eid, (X, FLOOR_Y))
    until(session, lambda: session.level.found)
    move(session.level, session.level.player.eid, (1300, FLOOR_Y))
    until(session, lambda: session.finished)
    assert Notebook(file).notes == [("Prison", "Lettre", "Mon cher Kael")]


def test_kept_on_the_way_to_the_next_level(hands, tmp_path) -> None:        # noqa: F811
    write_cave()
    session = open_prison(story(X), way_out(X + 200, "Grotte"), hero=(X - 100, FLOOR_Y))
    session.notebook = Notebook(tmp_path / "notebook.json")
    hands.down = {"RIGHT"}
    until(session, lambda: session.level.name == "Grotte")
    assert session.level.found == [] and session.story()[0] == [("Lettre", "Mon cher Kael", True)]


def test_the_file_of_the_notebook(tmp_path) -> None:
    file = tmp_path / "there" / "notebook.json"
    one, two = Notebook(file), Notebook(file)
    one.keep("A", [("Lettre", "un")])
    two.keep("B", [("Lettre", "deux")])                     # another game, at the same time
    one.keep("A", [("Lettre", "trois")])
    assert Notebook(file).notes == [("A", "Lettre", "trois"), ("B", "Lettre", "deux")]
    file.write_text("{", "utf-8")
    damaged = Notebook(file)
    assert damaged.notes == []
    damaged.keep("A", [("Lettre", "un")])
    assert Notebook(file).notes == [("A", "Lettre", "un")]
    assert file.with_suffix(".damaged.json").read_text("utf-8") == "{"
    memory = Notebook()
    memory.keep("A", [("Lettre", "un")])
    memory.keep("B", [("Carte", "deux")])
    assert len(memory.notes) == 2 and json.loads(file.read_text("utf-8"))["version"] == 1


def test_what_is_missing(monkeypatch, hands) -> None:       # noqa: F811
    open_prison(story(X, "Un"), story(X + 99, "Deux"), book())
    assert titles("Prison") == ["Un", "Deux"] and titles("Nulle part") == []
    monkeypatch.setattr("game_libs.notebook.everywhere", lambda: {("Prison", "Un"), ("Prison", "Deux"), ("A", "Un")})
    notebook = Notebook()
    assert notebook.missing() == 3 and notebook.missing("Prison", [("Un", "")]) == 2
    notebook.keep("A", [("Un", "")])
    assert notebook.missing("Prison", [("Un", ""), ("Deux", "")]) == 0
