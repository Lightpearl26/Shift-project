# -*- coding: utf-8 -*-

"""
tests.test_editor_history
___________________________________________________________________________________________________
Description:
    Undo and redo of the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import editor
from editor.history import History


class Log:
    """A history whose actions add letters to a list."""

    def __init__(self) -> None:
        self.history, self.items = History(), []

    def add(self, item: str) -> None:
        """Do an action."""
        self.history.apply(f"Ajouter {item}", lambda: self.items.append(item), self.items.pop)


@pytest.fixture
def log() -> Log:
    return Log()


def test_undo_redo_order(log) -> None:
    for item in "abc":
        log.add(item)
    assert log.history.undo() == "Ajouter c" and log.history.undo() == "Ajouter b"
    assert log.items == ["a"]
    assert log.history.redo() == "Ajouter b"
    assert log.items == ["a", "b"]


def test_nothing_to_undo(log) -> None:
    assert log.history.undo() is None and log.history.redo() is None


def test_group_is_one_step(log) -> None:
    log.add("a")
    log.history.begin("Trait")
    log.add("b")
    log.add("c")
    log.history.end()
    assert log.history.undo() == "Trait" and log.items == ["a"]
    assert log.history.redo() == "Trait" and log.items == ["a", "b", "c"]


def test_empty_group_no_step(log) -> None:
    log.add("a")
    state = log.history.state
    log.history.begin("Trait")
    log.history.end()
    assert log.history.state == state and log.history.undo() == "Ajouter a"


def test_nested_group_is_one_step(log) -> None:
    log.history.begin("Tout")
    log.add("a")
    log.history.begin("Dedans")
    log.add("b")
    log.history.end()
    log.history.end()
    assert log.history.undo() == "Tout" and log.items == []


def test_undo_during_a_group_closes_it(log) -> None:
    log.history.begin("Trait")
    log.add("a")
    assert log.history.undo() == "Trait" and log.items == []
    log.history.end()                   # the release of the mouse button comes later
    assert log.history.redo() == "Trait"


def test_new_action_clears_redo(log) -> None:
    log.add("a")
    log.history.undo()
    log.add("b")
    assert log.history.redo() is None and log.items == ["b"]


def test_state_token_returns_after_undo(log) -> None:
    start = log.history.state
    log.add("a")
    one = log.history.state
    log.add("b")
    log.history.undo()
    assert log.history.state == one
    log.history.undo()
    assert log.history.state == start
    log.history.redo()
    assert log.history.state == one
    log.history.undo()
    log.add("c")
    assert log.history.state not in (start, one)


def test_do_error_leaves_history_unchanged(log) -> None:
    log.add("a")
    log.history.undo()
    state = log.history.state

    def fail() -> None:
        raise ValueError

    with pytest.raises(ValueError):
        log.history.apply("Rater", fail, fail)
    assert log.history.state == state and log.history.redo() == "Ajouter a"


def test_can_undo_and_redo(log) -> None:
    assert not log.history.can_undo and not log.history.can_redo
    log.add("a")
    assert log.history.can_undo and not log.history.can_redo
    log.history.undo()
    assert not log.history.can_undo and log.history.can_redo


def test_cancel_forgets_the_group(log) -> None:
    log.add("a")
    log.history.begin("Trait")
    log.add("b")
    log.history.cancel()
    assert log.items == ["a"] and not log.history.can_redo
    log.history.end()
    log.history.cancel()                # no group: nothing happens
    assert log.items == ["a"] and log.history.undo() == "Ajouter a"
