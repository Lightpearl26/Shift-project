# -*- coding: utf-8 -*-

"""
tests.test_ai_vocabulary
___________________________________________________________________________________________________
Description:
    Every command and condition of the scripts has its French sentence for the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import re

# import external modules
import pytest

# import game_libs
from game_libs.ecs_core.ai import runtime                   # fills the registries
from game_libs.ecs_core.ai.registry import AI_CMD_ARGS, AI_COND_ARGS
from game_libs.ecs_core.ai.vocabulary import COMMANDS, CONDITIONS, KINDS, Phrase, phrase_of

ALL = [(phrase, args) for phrases, args in ((COMMANDS, AI_CMD_ARGS), (CONDITIONS, AI_COND_ARGS))
       for phrase in phrases]


def test_every_command_and_condition_has_words() -> None:
    commands = {name for name in AI_CMD_ARGS if not name.startswith("_test")}
    assert commands == {p.name for p in COMMANDS} | {"if"}
    assert set(AI_COND_ARGS) == {p.name for p in CONDITIONS}


@pytest.mark.parametrize("phrase, args", ALL, ids=lambda v: v.text if isinstance(v, Phrase) else "")
def test_params_exist_in_the_registry(phrase, args) -> None:
    assert set(phrase.params) | set(phrase.fixed) <= set(args[phrase.name])
    assert not set(phrase.params) & set(phrase.fixed)
    assert all(param.kind in KINDS for param in phrase.params.values())


@pytest.mark.parametrize("phrase", [p for p, _ in ALL], ids=lambda p: p.text)
def test_every_param_is_in_the_sentence(phrase) -> None:
    assert re.findall(r"\{(\w+)\}", phrase.text) == list(phrase.params)


def test_no_internal_name_outside_advanced() -> None:
    for phrase, _ in ALL:
        if phrase.category != "Avance":
            assert "_" not in re.sub(r"\{\w+\}", "", phrase.text)


def test_action_can_be_chosen() -> None:
    from game_libs.ecs_core.ai.components import parse_condition
    assert parse_condition("action_pressed(96)") == {"type": "action_pressed", "params": {"distance": 96}}
    phrase = phrase_of("action_pressed", {"distance": 96}, CONDITIONS)
    assert phrase.offered and phrase.text == "le joueur appuie sur Action pres de moi, a moins de {distance}"
    assert phrase.params["distance"].default == 96


def test_most_precise_phrase() -> None:
    def text(name: str, params: dict, phrases=CONDITIONS) -> str:
        return phrase_of(name, params, phrases).text

    assert text("variable", {"name": "move_failed", "operator": "==", "value": True}) == "je n'ai pas pu arriver"
    assert text("variable", {"name": "move_failed", "operator": "==", "value": 1}) == "ma variable {name} {operator} {value}"
    assert text("distance_to_player", {"operator": "<", "distance": 5}) == "le joueur est a moins de {distance}"
    assert "{operator}" in text("distance_to_player", {"operator": "<=", "distance": 5})
    assert text("move_to", {"target": "player"}, COMMANDS) == "Aller vers le joueur"
    assert text("move_to", {"target": 1, "y": 2}, COMMANDS) == "Aller a {target}"
    assert phrase_of("danser", {}, COMMANDS) is None


@pytest.mark.parametrize("phrases", [COMMANDS, CONDITIONS], ids=["commands", "conditions"])
def test_every_name_in_the_lists_is_clear(phrases) -> None:
    from editor.sentences import menu_text
    names = [menu_text(phrase) for phrase in phrases if phrase.offered]
    assert len(names) == len(set(names))
    assert not [name for name in names if "… …" in name or name.startswith("…")]


def test_titles_of_the_two_comparisons() -> None:
    from editor.sentences import menu_text
    titles = {phrase.name: menu_text(phrase) for phrase in CONDITIONS if phrase.offered and not phrase.fixed}
    assert titles["variable"] == "Comparer une variable retenue"
    assert titles["component_value"] == "Comparer une valeur interne du moteur"
    assert titles["touches_player"] == "Le joueur me touche"
