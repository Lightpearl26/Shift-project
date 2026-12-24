# -*- coding: utf-8 -*-

"""
editor.entity_rules
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Rules of the editor about entities, on the data of their files: speed on the ground, places on
    the grid, capabilities of a type, values in use.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from copy import deepcopy
from math import floor

# import game_libs
from game_libs import config
from game_libs.navigation import nav_dt

Point = tuple[float, float]

# capability -> (name shown, components, their settings when the type has none)
_CAPABILITIES: dict[str, tuple[str, str, dict]] = {
    "walk": ("Peut marcher", "Walk", {}),
    "jump": ("Peut sauter", "Jump", {}),
    "fly": ("Peut voler", "Fly", {}),
    "stick": ("S'accroche aux murs", "WallSticking", {}),
    "behaviour": ("A un comportement", "AI", {}),
    "push": ("Peut etre pousse", "EntityAction", {"action_name": "push_block"}),
    "slide": ("Coulisse, comme une porte", "Slide", {}),
}
CAPABILITIES: dict[str, str] = {name: label for name, (label, *_) in _CAPABILITIES.items()}
# property of EntityProperty -> (end of its id, name shown)
PROPERTIES: dict[int, tuple[str, str]] = {1: ("ghost", "Se laisse traverser"), 2: ("float", "Flotte")}
# values an entity has when neither it nor its type say them
_DEFAULTS: dict[str, dict] = {
    "Hitbox": {"width": 0, "height": 0},
    "Mass": {"value": 1.0},
    "Walk": {"run_speed": config.RUN_SPEED},
    "Exit": {"level": ""},
    "Properties": {"flags": 0},
}
# what the panels show; the rest is listed by advanced()
_SHOWN: dict[str, frozenset[str]] = {
    "Hitbox": frozenset(("x", "y", "width", "height")),
    "Mass": frozenset(("value",)),
    "Walk": frozenset(("run_speed",)),
    "AI": frozenset(("name", "script", "args")),
    "Exit": frozenset(("level",)),
    "Properties": frozenset(("flags",)),
}


# ----- Speed ----- #
def _seconds(mass: float) -> float:
    """
    Full speed on the ground / acceleration: physics.drag() then physics.move() at each tick,
    the drag never taking more than the whole speed.
    """
    dt = nav_dt()
    mass = mass if mass > 0 else 1.0        # only in a damaged file
    return dt / min(1.0, 10 * config.DRAG_BASE * dt * mass)


def speed_of(run_speed: float, mass: float) -> float:
    """Full speed on the ground, in pixels per second."""
    return run_speed * _seconds(mass)


def run_speed_for(speed: float, mass: float) -> float:
    """The "run_speed" giving this speed on the ground."""
    return round(speed / _seconds(mass), 3)


# ----- Grid ----- #
def snap(center: Point, size: tuple[float, float], tile: int) -> Point:
    """
    Centre of an entity put on the grid, as close as possible: standing on the bottom of a tile,
    with its left side on a line, or in the middle of a tile when it is narrower.
    """
    (x, y), (w, h) = center, size
    bottom = round((y + h / 2) / tile) * tile
    if w < tile:
        return (floor(x / tile) + 0.5) * tile, bottom - h / 2
    return round((x - w / 2) / tile) * tile + w / 2, bottom - h / 2


# ----- Capabilities ----- #
def capabilities(blueprint: dict) -> set[str]:
    """Names of CAPABILITIES that a type has."""
    found = {name for name, (_, component, _) in _CAPABILITIES.items()
             if component in blueprint.get("components", ())}
    if "push" in found and not _pushed(blueprint):
        found.remove("push")
    return found


def _pushed(blueprint: dict) -> bool:
    action = (blueprint.get("overrides") or {}).get("EntityAction") or {}
    return action.get("action_name") == "push_block"


def with_capability(blueprint: dict, name: str, on: bool) -> dict:
    """
    Copy of a type with a capability added or removed. Its settings stay when it is removed: the
    game ignores them, and they come back with it. An action unknown here is left alone.
    """
    data = deepcopy(blueprint)
    if (name in capabilities(data)) == on:
        return data
    _, component, values = _CAPABILITIES[name]
    if not on:
        data["components"].remove(component)
    elif component not in data["components"]:
        data["components"].append(component)
        if values:
            overrides = data.setdefault("overrides", {})
            overrides[component] = {**(overrides.get(component) or {}), **values}
    return data


# ----- Values ----- #
def effective(blueprint: dict, overrides: dict, component: str) -> dict:
    """Values of a component as the game reads them: defaults, then the type, then the entity."""
    base = (blueprint.get("overrides") or {}).get(component) or {}
    return {**_DEFAULTS.get(component, {}), **base, **(overrides.get(component) or {})}


def display_name(name: str, blueprint: dict) -> str:
    """Name of a type for the user."""
    return blueprint.get("label") or name


def advanced(blueprint: dict, overrides: dict) -> list[str]:
    """What the panels do not show of an entity or a type, one line per component."""
    lines = []
    base = blueprint.get("overrides") or {}
    for component in dict.fromkeys((*base, *overrides)):
        values = {**(base.get(component) or {}), **(overrides.get(component) or {})}
        if component == "EntityAction" and _pushed(blueprint):
            values.pop("action_name", None)
        hidden = [f"{key} = {value}" for key, value in values.items()
                  if key not in _SHOWN.get(component, ())]
        if hidden:
            lines.append(f"{component} : {', '.join(hidden)}")
    return lines
