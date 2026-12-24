# -*- coding: utf-8 -*-

"""ecs_core.ai.runtime
___________________________________________________________________________________________________
AI command and condition runtime implementations.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from contextlib import contextmanager
from typing import Any, Iterator, TYPE_CHECKING
from operator import eq, ne, lt, le, gt, ge
from random import randint
from ... import logger
from ...geometry import Vector2
from ...header import ComponentTypes as C

from .registry import AI_CMD_REGISTRY, AI_COND_REGISTRY, ai_command, ai_condition
from .action import distance_to_player
from .components import AICondition, AICommand, commands_of, signal_name
from ...managers.cinematic import CinematicManager
from ...managers.dialog import DialogManager
from ...managers.audio import AudioManager

if TYPE_CHECKING:
    from ..engine import Engine
    from ...level.level import Level
    from ...level.entity import EntityData
    from ..components import EntityProperty, Hitbox


def _cast_literal(value: Any) -> Any:
    if isinstance(value, str):
        lowered = value.lower()
        if lowered in ("true", "false"):
            return lowered == "true"
        try:
            if "." in value:
                return float(value)
            return int(value)
        except ValueError:
            return value
    return value


class AIRuntime:
    """Runtime wrapper for executing AI commands and conditions."""

    def resolve_condition(self,
                          cond_type: str,
                          params: dict,
                          eid: int,
                          engine: Engine,
                          level: Level) -> bool:
        func = AI_COND_REGISTRY.get(cond_type)
        if func:
            return func(eid, engine, level, **params)
        raise ValueError(f"AI Condition '{cond_type}' not found in registry.")

    def run_command(self,
                    cmd: str,
                    kargs: dict,
                    eid: int,
                    engine: Engine,
                    level: Level,
                    dt: float) -> int:
        func = AI_CMD_REGISTRY.get(cmd)
        if func:
            return func(eid, engine, level, dt, **kargs)
        raise ValueError(f"AI Command '{cmd}' not found in registry.")


# ----- AI commands ----- #
LABEL: int = 60                         # letters above an entity, at most

# ----- Flying ----- #
SHOULDER: tuple[int, int] = (44, -36)   # px from the player, behind and above
SLOWING: float = 60.0                   # px from the goal under which it slows down
CATCH_UP: float = 1.6                   # times its speed, at most, to follow the player
FAR: float = 120.0                      # px over which it may be left behind
LEFT_BEHIND: float = 2.0                # seconds far from the goal without getting closer


@ai_command("idle")
def ai_idle(eid: int, engine: Engine, level: Level, dt: float, **kwargs: dict) -> int:
    """AI idle command."""
    return 1


@ai_command("wait")
def ai_wait(eid: int, engine: Engine, level: Level, dt: float, duration: float = 1.0) -> int:
    """AI wait command."""
    cmd_state = engine.get_component(eid, "AI")._cmd_state
    timer = cmd_state.get("wait_timer", 0.0) + dt
    if timer >= duration:
        cmd_state.pop("wait_timer", None)
        return 1
    cmd_state["wait_timer"] = timer
    return 0


@ai_command("dialog")
def ai_dialog(eid: int, engine: Engine, level: Level, dt: float, name: str, force: bool = False) -> int:
    """Request a dialog through the global manager and wait for completion."""
    cmd_state = engine.get_component(eid, "AI")._cmd_state
    name = str(name)                    # a name like 12 is read as a number
    if "dialog" not in cmd_state:
        cmd_state["dialog"] = DialogManager.finished(name)
        DialogManager.enqueue(name, force=force)
    if DialogManager.finished(name) == cmd_state["dialog"]:
        return 0
    del cmd_state["dialog"]
    return 1


@ai_command("cinematic")
def ai_cinematic(eid: int, engine: Engine, level: Level, dt: float, name: str) -> int:
    """Play a scene and wait for its end. One already played is over at once."""
    cmd_state = engine.get_component(eid, "AI")._cmd_state
    name = str(name)
    if "cinematic" not in cmd_state:
        cmd_state["cinematic"] = CinematicManager.finished(name)
        CinematicManager.request(name, eid)
    if CinematicManager.finished(name) == cmd_state["cinematic"]:
        return 0
    del cmd_state["cinematic"]
    return 1


@ai_command("jump_to")
def ai_jump_to(eid: int, engine: Engine, level: Level, dt: float, commandline: int) -> int:
    """AI jump to command."""
    engine.get_component(eid, "AI").logic.goto(int(commandline))
    return 1


def _nav_service(level: Level):
    """The level's navigation service (created on first use for levels loaded without one)."""
    if getattr(level, "nav", None) is None:
        from ...navigation import nav_dt
        from ...navigation.service import NavService
        level.nav = NavService(level.tilemap, nav_dt())
    return level.nav


@ai_command("move_to")
def ai_move_to(eid: int, engine: Engine, level: Level, dt: float, target: Any,
               y: Any = None, tolerance: float = 8.0) -> int:
    """
    Run (and jump) to a target with the game's physics: `move_to player` chases the player until
    contact, `move_to x y` goes to a point. One that flies goes straight, and to the shoulder of the player. Ends when reached; when the target is unreachable it
    ends too and sets the script variable move_failed to True.
    """
    from ...navigation.follower import PathFollower, Target
    from ..ai_input import release_ai_keys
    from ..physics import Body

    if eid in engine.vanished:
        return 1
    if engine.has_component(eid, "Fly"):
        return _fly_to(eid, engine, level, dt, target, y, float(tolerance))
    ai_comp = engine.get_component(eid, "AI")
    follower = ai_comp._cmd_state.get("follower")
    if follower is None:
        ai_comp._ai_state["move_failed"] = False
        nav = _nav_service(level)
        follower = PathFollower(nav.graph_for(Body.from_engine(engine, eid)), nav, float(tolerance))
        if y is None and str(target) == "player":
            goal = Target("player", Vector2(0, 0), level.player.eid)
        else:
            try:
                goal = Target("point", Vector2(float(target), float(y)))
            except (TypeError, ValueError):
                logger.error(f"move_to: expected `player` or `x y`, got {target!r} {y!r}")
                ai_comp._ai_state["move_failed"] = True
                return 1
        ai_comp._cmd_state["follower"] = follower
        ai_comp._cmd_state["follower_target"] = goal

    status = follower.update(engine, eid, level, ai_comp._cmd_state["follower_target"], dt)
    if status == "running":
        return 0
    if status == "failed":
        ai_comp._ai_state["move_failed"] = True
    release_ai_keys(engine, eid)
    ai_comp._cmd_state.pop("follower", None)
    ai_comp._cmd_state.pop("follower_target", None)
    return 1


def _fly_to(eid: int, engine: Engine, level: Level, dt: float, target: Any, y: Any, tolerance: float) -> int:
    """move_to for one that flies: straight, slowing down on arrival."""
    fly, ai_comp = engine.get_component(eid, "Fly"), engine.get_component(eid, "AI")
    chasing = y is None and str(target) == "player"
    if chasing:
        hero = level.player.eid
        xdir = engine.get_component(hero, "XDirection")
        side = -1 if xdir is None or xdir.value >= 0 else 1
        goal = engine.get_component(hero, "Hitbox").pos + Vector2(side * SHOULDER[0], SHOULDER[1])
    else:
        try:
            goal = Vector2(float(target), float(y))
        except (TypeError, ValueError):
            logger.error(f"move_to: expected `player` or `x y`, got {target!r} {y!r}")
            ai_comp._ai_state["move_failed"] = True
            return 1
    way = goal - engine.get_component(eid, "Hitbox").pos
    distance = way.length()
    ai_comp._ai_state["move_failed"] = False
    if distance <= tolerance:
        ai_comp._cmd_state.pop("behind", None)
        return 1
    fly.aim = way * (min(distance / SLOWING, CATCH_UP if chasing else 1.0) / distance)
    if distance <= FAR:
        ai_comp._cmd_state.pop("behind", None)
        return 0
    best, since = ai_comp._cmd_state.get("behind", (distance, 0.0))
    since = 0.0 if distance < best - 1 else since + dt
    ai_comp._cmd_state["behind"] = min(best, distance), since
    if since < LEFT_BEHIND:
        return 0
    ai_comp._cmd_state.pop("behind")
    if chasing:
        if fly.rejoin:
            from ...partner import rejoin       # the partner imports this package
            rejoin(level, eid)
        return 0
    ai_comp._ai_state["move_failed"] = True     # a wall is in the way
    return 1


@ai_command("move_to_player")
def ai_move_to_player(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """Chase the player until contact (alias of `move_to player`)."""
    return ai_move_to(eid, engine, level, dt, "player")


@contextmanager
def _alone(level: Level) -> Iterator[None]:
    """Neither Action nor a signal is seen inside: they start a whole page, never a branch alone."""
    action, signals = getattr(level, "action", None), getattr(level, "signals", None)
    asked = action.asked if action is not None else None
    if action is not None:
        action.asked = None
    if signals is not None:
        signals.muted = True
    try:
        yield
    finally:
        if action is not None:
            action.asked = asked
        if signals is not None:
            signals.muted = False


@ai_command("if")
def ai_if(
    eid: int,
    engine: Engine,
    level: Level,
    dt: float,
    condition: dict,
    then: list,
    otherwise: list = None
) -> int:
    """
    Conditional command for AI scripts.
    The condition is evaluated once when the command starts; the chosen branch then runs
    in sequence (each command once) until its end, even if the condition changes meanwhile.
    """
    ai_comp = engine.get_component(eid, "AI")
    runtime = ai_comp.runtime
    key = ("if", id(condition))
    progress = ai_comp._cmd_state.get(key)
    if progress is None:
        with _alone(level):
            branch = AICondition.from_dict(condition).resolve(runtime, eid, engine, level)
        progress = ai_comp._cmd_state[key] = {"branch": branch, "index": 0}
    cmds = then if progress["branch"] else (otherwise or [])
    while progress["index"] < len(cmds):
        cmd = AICommand.from_dict(cmds[progress["index"]])
        if cmd.run(runtime, eid, engine, level, dt) == 0:
            return 0
        progress["index"] += 1
    del ai_comp._cmd_state[key]
    return 1


@ai_command("jump")
def ai_jump(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """Initialize a jump and wait until landing."""
    jump = engine.get_component(eid, "Jump")
    state = engine.get_component(eid, "State")
    if engine.has_component(eid, "Fly") or eid in engine.vanished:      # it does not jump
        return 1
    ai_state = engine.get_component(eid, "AI")._cmd_state
    jumping = ai_state.get("jump", False)
    if not jumping:
        if state.has_flag("CAN_JUMP"):
            jump.direction = 90.0
            jump.time_left = jump.duration
            jump.forced = True
            ai_state["jump"] = True
            AudioManager.play_se("JUMP", position=tuple(engine.get_component(eid, "Hitbox").pos))
        return 0
    if state.has_flag("ON_GROUND"):
        ai_state.pop("jump", None)
        return 1
    return 0


def _move_by(eid: int, engine: Engine, level: Level, dt: float, dx: float) -> int:
    """Move `dx` pixels from where the entity stood when the command started."""
    cmd_state = engine.get_component(eid, "AI")._cmd_state
    pos = engine.get_component(eid, "Hitbox").pos
    target = cmd_state.setdefault("move_by_target", (pos.x + dx, pos.y))
    result = ai_move_to(eid, engine, level, dt, *target)
    if result == 1:
        cmd_state.pop("move_by_target", None)
    return result


@ai_command("move_left")
def ai_move_left(eid: int, engine: Engine, level: Level, dt: float, distance: float = 48) -> int:
    """Move the entity `distance` pixels to the left."""
    return _move_by(eid, engine, level, dt, -float(distance))


@ai_command("move_right")
def ai_move_right(eid: int, engine: Engine, level: Level, dt: float, distance: float = 48) -> int:
    """Move the entity `distance` pixels to the right."""
    return _move_by(eid, engine, level, dt, float(distance))


@ai_command("change_state")
def ai_change_state(eid: int, engine: Engine, level: Level, dt: float, flag: str, value: str = "add") -> int:
    """Add or remove a state flag."""
    state = engine.get_component(eid, "State")
    if state:
        if value == "remove":
            state.remove_flag(flag)
        else:
            state.add_flag(flag)
    return 1


def _property(name: Any) -> EntityProperty:
    from ..components import EntityProperty                 # it imports the scripts
    if name not in ("PHASABLE", "FLOATING"):
        raise ValueError(f"unknown property {name}")
    return EntityProperty[name]


@ai_command("set_property")
def ai_set_property(eid: int, engine: Engine, level: Level, dt: float, property: str, value: bool = True) -> int:
    """Let the others go through the entity (PHASABLE), or not once nobody is in it; float, or not (FLOATING)."""
    from ..pushes import occupied
    flag, on = _property(property), _cast_literal(value) is True
    if engine.get_component(eid, "Properties") is None:
        engine.add_component(eid, C.PROPERTIES, {})
    props = engine.get_component(eid, "Properties")
    if on:
        props.add_flag(flag)
    elif props.has_all_flags(flag):
        if property == "PHASABLE" and eid not in engine.absent and occupied(level, eid):
            return 0
        props.remove_flag(flag)
    return 1


@ai_command("set_variable")
def ai_set_variable(eid: int, engine: Engine, level: Level, dt: float, name: str, value: any) -> int:
    """Set an AI state variable."""
    ai_comp = engine.get_component(eid, "AI")
    if ai_comp:
        ai_comp._ai_state[name] = value
    return 1


@ai_command("set_random")
def ai_set_random(eid: int, engine: Engine, level: Level, dt: float, name: str, lo: int = 1, hi: int = 6) -> int:
    """Remember a whole number drawn between two others, which may come out too."""
    first, last = sorted((int(lo), int(hi)))
    engine.get_component(eid, "AI")._ai_state[name] = randint(first, last)
    return 1


@ai_command("share")
def ai_share(eid: int, engine: Engine, level: Level, dt: float, name: Any, value: Any) -> int:
    """Set a variable that all the scripts of the level read, until it starts again."""
    engine.shared[str(name)] = value
    return 1


@ai_command("face_player")
def ai_face_player(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """Look to the side where the player is."""
    side = engine.get_component(eid, "XDirection")
    hero, own = (engine.get_component(one, "Hitbox").pos.x for one in (level.player.eid, eid))
    if side is not None and hero != own:
        side.value = 1.0 if hero > own else -1.0
    return 1


@ai_command("set_pace")
def ai_set_pace(eid: int, engine: Engine, level: Level, dt: float, percent: float = 100) -> int:
    """Walk or fly at a part of the speed it had at the start: from 10 to 300 percent."""
    set_pace(engine, eid, float(percent))
    return 1


def set_pace(engine: Engine, eid: int, percent: float) -> None:
    """Change the speeds of an entity, compared to those of the start."""
    walk, fly = engine.get_component(eid, "Walk"), engine.get_component(eid, "Fly")
    part = max(10.0, min(300.0, percent)) / 100
    usual = engine.paces.setdefault(eid, (walk.walk_speed, walk.run_speed) if walk else (fly.speed,) if fly else ())
    if walk is not None:
        walk.walk_speed, walk.run_speed = usual[0] * part, usual[1] * part
    elif fly is not None:
        fly.speed = usual[0] * part


def paces_of(engine: Engine, eid: int) -> list[float]:
    """The speeds that the script of an entity gives it, in percent; that of the start is the last."""
    asked = {float(kargs.get("percent", 100)) for name, kargs in commands_of(engine.get_component(eid, "AI").logic)
             if name == "set_pace" and isinstance(kargs.get("percent", 100), (int, float))}
    return [*sorted(asked - {100.0}), 100.0]


@ai_command("initiate_jump")
def ai_initiate_jump(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """Initiate a jump without blocking."""
    jump = engine.get_component(eid, "Jump")
    state = engine.get_component(eid, "State")
    if state and state.has_flag("CAN_JUMP") and jump and eid not in engine.vanished:
        jump.direction = 90.0
        jump.time_left = jump.duration
        jump.forced = True
        AudioManager.play_se("JUMP", position=tuple(engine.get_component(eid, "Hitbox").pos))
    return 1


@ai_command("send_signal")
def ai_send_signal(eid: int, engine: Engine, level: Level, dt: float, name: Any) -> int:
    """Say something to all the other entities, which hear it at the next tick."""
    level.signals.sent.append((signal_name(name), eid))
    return 1


@ai_command("play_sound")
def ai_play_sound(eid: int, engine: Engine, level: Level, dt: float, name: str) -> int:
    """Play a sound effect at the entity's position."""
    AudioManager.play_se(name, position=tuple(engine.get_component(eid, "Hitbox").pos))
    return 1


@ai_command("set_active")
def ai_set_active(eid: int, engine: Engine, level: Level, dt: float, value: bool = True) -> int:
    """Become active or not: other entities know it (device_active), and the image shows it."""
    (engine.switched.add if _cast_literal(value) is True else engine.switched.discard)(eid)
    return 1


@ai_command("countdown")
def ai_countdown(eid: int, engine: Engine, level: Level, dt: float, duration: float = 5.0) -> int:
    """Wait, showing the time left, with a sound that goes faster and faster."""
    cmd_state = engine.get_component(eid, "AI")._cmd_state
    if "counting" not in cmd_state:
        cmd_state["counting"] = True
        engine.timers[eid] = [float(duration), float(duration), min(1.0, float(duration) / 5)]
    if engine.timers.get(eid, (0,))[0] > 0:
        return 0
    engine.timers.pop(eid, None)
    del cmd_state["counting"]
    return 1


def _data(level: Level, eid: int) -> EntityData:
    return next(one for one in (level.player, *level.entities) if one.eid == eid)


@ai_command("show_image")
def ai_show_image(eid: int, engine: Engine, level: Level, dt: float, image: Any) -> int:
    """Take another image, with its usual look. The body keeps its size."""
    from ...assets_registry import AssetsRegistry           # it imports the engine
    _data(level, eid).sprite = AssetsRegistry.load_spritesheet(str(image))
    engine.looks.pop(eid, None)
    return 1


@ai_command("clear_image")
def ai_clear_image(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """Have no image: nothing is drawn."""
    _data(level, eid).sprite = None
    engine.looks.pop(eid, None)
    return 1


@ai_command("reset_image")
def ai_reset_image(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """Take back the image it had when the level started."""
    entity = _data(level, eid)
    entity.sprite = entity.first_sprite
    engine.looks.pop(eid, None)
    return 1


@ai_command("set_hidden")
def ai_set_hidden(eid: int, engine: Engine, level: Level, dt: float, value: bool = True) -> int:
    """Be seen or not. A hidden one keeps its image, and is still in the way."""
    (engine.hidden.add if _cast_literal(value) is True else engine.hidden.discard)(eid)
    return 1


@ai_command("show_look")
def ai_show_look(eid: int, engine: Engine, level: Level, dt: float, look: Any) -> int:
    """Show a row of its image, by its name in the file of the image or its number."""
    entity = _data(level, eid)
    if entity.sprite is not None:
        engine.looks[eid] = entity.sprite.row_of(look)
    return 1


@ai_command("show_text")
def ai_show_text(eid: int, engine: Engine, level: Level, dt: float, text: Any = None) -> int:
    """
    Write a text above the entity, on one line; an empty one takes it away. It comes from a setting
    (`show_text $nom`): a script cannot hold spaces.
    """
    line = " ".join(str("" if text is None else text).split())[:LABEL].strip()
    if line:
        engine.labels[eid] = line
    else:
        engine.labels.pop(eid, None)
    return 1


@ai_command("vanish")
def ai_vanish(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """
    Leave the level. The script goes on to the end of its page, then only hears signals: reappear
    brings the entity back, and starting the level again too.
    """
    engine.absent.add(eid)
    engine.vanished[eid] = True
    return 1


@ai_command("reappear")
def ai_reappear(eid: int, engine: Engine, level: Level, dt: float) -> int:
    """Come back where it was, once nobody is there if it is solid. The page goes on to its end."""
    from ..components import EntityProperty                 # it imports the scripts
    from ..pushes import occupied
    if eid not in engine.vanished:
        return 1
    props = engine.get_component(eid, "Properties")
    if not (props and props.has_all_flags(EntityProperty.PHASABLE)) and occupied(level, eid):
        return 0
    engine.absent.discard(eid)
    engine.get_component(eid, "AI").logic.unfinished = engine.vanished.pop(eid)
    return 1


@ai_command("set_danger")
def ai_set_danger(eid: int, engine: Engine, level: Level, dt: float, value: bool = True) -> int:
    """Hurt who touches the entity, except along the edges that its type gives, or no more."""
    from ...assets_registry import AssetsRegistry           # it imports the engine
    if _cast_literal(value) is not True:
        engine.remove_component(eid, C.DANGER)
    elif not engine.has_component(eid, C.DANGER):
        one = _data(level, eid)
        usual = AssetsRegistry.load_blueprint(one.kind).overrides.get("Danger", {}) if one.kind else {}
        engine.add_component(eid, C.DANGER, {**usual, **one.overrides.get("Danger", {})})
    return 1


@ai_command("create")
def ai_create(eid: int, engine: Engine, level: Level, dt: float, kind: Any, x: Any, y: Any) -> int:
    """Make an entity of a type at a place, or at the nearest free one."""
    return _ask(level, eid, str(kind), place=Vector2(float(x), float(y)))


@ai_command("create_here")
def ai_create_here(eid: int, engine: Engine, level: Level, dt: float, kind: Any) -> int:
    """Make an entity of a type where this one is."""
    return _ask(level, eid, str(kind))


@ai_command("launch")
def ai_launch(eid: int, engine: Engine, level: Level, dt: float, kind: Any, direction: str = "ahead",
              speed: float = 300) -> int:
    """Launch an entity of a type: left, right, up, down, ahead, or to where the player is now."""
    from ... import spawning                                # it imports the engine
    lo, hi = spawning.SPEEDS
    return _ask(level, eid, str(kind), way=spawning.direction(level, eid, direction),
                speed=max(lo, min(hi, float(speed))))


def _ask(level: Level, eid: int, kind: str, **birth: Any) -> int:
    from ... import spawning
    spawning.check_kind(kind, "way" in birth)
    level.births.append(spawning.Birth(kind, eid, **birth))
    return 1


@ai_command("give_item")
def ai_give_item(eid: int, engine: Engine, level: Level, dt: float, item: str, look: Any = 0) -> int:
    """Give the player something, drawn with a look of an image."""
    from ...assets_registry import AssetsRegistry           # it imports the engine
    AssetsRegistry.load_spritesheet(str(item)).row_of(look)
    level.items.append((str(item), str(look)))
    return 1


@ai_command("take_item")
def ai_take_item(eid: int, engine: Engine, level: Level, dt: float, item: str, look: Any = 0) -> int:
    """Take something from the player, if they have it."""
    if (str(item), str(look)) in level.items:
        level.items.remove((str(item), str(look)))
    return 1


@ai_command("read")
def ai_read(eid: int, engine: Engine, level: Level, dt: float, text: Any, hint: Any = None) -> int:
    """
    Give the player something to read, and wait until they have finished. Sora only sees signs, and
    the hint for her. Both come from settings (`read $texte $indice`): a script cannot hold spaces.
    """
    from ...reading import Reading                          # it imports the scripts
    cmd_state = engine.get_component(eid, "AI")._cmd_state
    if "read" not in cmd_state:
        if not str(text or "").strip():
            return 1
        if level.reading is not None:                       # something else is being read
            return 0
        level.reading = cmd_state["read"] = Reading(eid, str(text), str(hint or ""))
    if level.reading is cmd_state["read"]:
        return 0
    del cmd_state["read"]
    return 1


@ai_command("collect")
def ai_collect(eid: int, engine: Engine, level: Level, dt: float, title: Any, text: Any) -> int:
    """Put a story object in the notebook of the player, who keeps it once the level is finished."""
    if str(title or "").strip():
        level.found.append((str(title).strip(), str(text or "")))
    return 1


@ai_command("slide")
def ai_slide(eid: int, engine: Engine, level: Level, dt: float, open: bool = True) -> int:
    """Open or close what slides; the script goes on meanwhile."""
    body = engine.get_component(eid, "Slide")
    if body is None:
        raise ValueError("this type of entity does not slide")
    if eid not in engine.vanished:
        body.open = _cast_literal(open) is True
    return 1


@ai_command("teleport")
def ai_teleport(eid: int, engine: Engine, level: Level, dt: float, who: str, to: str, x: Any = None,
                y: Any = None) -> int:
    """
    `teleport player here 600 900`: put the player (or `me`) at a point of this level. With the name
    of a level instead of `here`, the player goes there, at this point; `teleport player Name start`:
    at its start.
    """
    from ... import teleport                                # it imports the managers
    if who not in ("player", "me"):
        raise ValueError(f"teleport: expected `player` or `me`, got {who!r}")
    start, same = x == "start", str(to) in ("here", level.name)
    point = None if start else (float(x), float(y))
    if start or not same:
        if who == "me":
            raise ValueError("teleport: only the player goes to another level")
        level.sent = level.name if str(to) == "here" else str(to), point
        return 1
    teleport.at_once(level, level.player.eid if who == "player" else eid, point)
    return 1


# ----- AI conditions ----- #
@ai_condition("True")
def ai_condition_true(eid: int, engine: Engine, level: Level, **kwargs: dict) -> bool:
    """AI condition that is always true."""
    return True


@ai_condition("False")
def ai_condition_false(eid: int, engine: Engine, level: Level, **kwargs: dict) -> bool:
    """AI condition that is always false."""
    return False


@ai_condition("not")
def ai_condition_not(eid, engine, level, condition: dict) -> bool:
    """Negate another condition."""
    runtime = engine.get_component(eid, "AI").runtime
    cond = AICondition(**condition)
    return not cond.resolve(runtime, eid, engine, level)


@ai_condition("and")
def ai_condition_and(eid: int, engine: Engine, level: Level, conditions: list[dict]) -> bool:
    """Check if all conditions are true."""
    runtime = engine.get_component(eid, "AI").runtime
    return all(AICondition(**cond).resolve(runtime, eid, engine, level) for cond in conditions)


@ai_condition("or")
def ai_condition_or(eid: int, engine: Engine, level: Level, conditions: list[dict]) -> bool:
    """Check if at least one condition is true."""
    runtime = engine.get_component(eid, "AI").runtime
    return any(AICondition(**cond).resolve(runtime, eid, engine, level) for cond in conditions)


@ai_condition("component_value")
def ai_condition_component_value(
    eid: int,
    engine: Engine,
    level: Level,
    component_path: str,
    expected_value: Any = None,
    operator: str = "="
) -> bool:
    """Test a component attribute with a dotted path."""
    ops = {
        "=": eq, "==": eq,
        "!=": ne,
        "<": lt,
        "<=": le,
        ">": gt,
        ">=": ge,
    }
    if component_path is None or expected_value is None:
        return False

    parts = component_path.split(".")
    comp = engine.get_component(eid, parts[0])
    if not comp:
        return False

    value = comp
    for attr in parts[1:]:
        value = getattr(value, attr)
    op_func = ops.get(operator)
    if not op_func:
        raise ValueError(f"Unknown operator '{operator}' in component_value condition.")
    return op_func(value, expected_value)


@ai_condition("has_component")
def ai_condition_has_component(
    eid: int,
    engine: Engine,
    level: Level,
    component_name: str,
    **kwargs: dict
) -> bool:
    """Check if the entity has a specific component."""
    comp = engine.get_component(eid, component_name)
    return comp is not None


@ai_condition("variable")
def ai_condition_variable(
    eid: int,
    engine: Engine,
    level: Level,
    name: str,
    operator: str,
    value: Any
) -> bool:
    """Check a variable stored in AI state."""
    ai_comp = engine.get_component(eid, "AI")
    return name in ai_comp._ai_state and _compare(ai_comp._ai_state[name], operator, value)


@ai_condition("shared")
def ai_condition_shared(eid: int, engine: Engine, level: Level, name: Any, operator: str, value: Any) -> bool:
    """Check a variable of the level; false until a script has set it."""
    return str(name) in engine.shared and _compare(engine.shared[str(name)], operator, value)


def _compare(left: Any, operator: str, right: Any) -> bool:
    ops = {"=": eq, "==": eq, "!=": ne, "<": lt, "<=": le, ">": gt, ">=": ge}
    if operator not in ops:
        raise ValueError(f"Unknown operator '{operator}' in variable condition.")
    return ops[operator](_cast_literal(left), _cast_literal(right))


@ai_condition("device_active")
def ai_condition_device_active(eid: int, engine: Engine, level: Level, device: str) -> bool:
    """The entity of this name is active."""
    from ... import devices
    return devices.is_on(level, str(device))


@ai_condition("devices_active")
def ai_condition_devices_active(eid: int, engine: Engine, level: Level, any: bool = False,
                                devices: str = "") -> bool:
    """These entities, whose names are separated by spaces, are active: all of them, or any of them."""
    from ...devices import is_on
    states = [is_on(level, name) for name in str(devices or "").split()]
    return bool(states) and (True in states if _cast_literal(any) is True else all(states))


@ai_condition("is_active")
def ai_condition_is_active(eid: int, engine: Engine, level: Level) -> bool:
    """The entity is active."""
    return eid in engine.switched


@ai_condition("is_hidden")
def ai_condition_is_hidden(eid: int, engine: Engine, level: Level) -> bool:
    """The entity is hidden by set_hidden."""
    return eid in engine.hidden


@ai_condition("blocked")
def ai_condition_blocked(eid: int, engine: Engine, level: Level) -> bool:
    """A wall or something solid is against the entity; the ground counts only for one that floats."""
    from ..components import EntityProperty                 # it imports the scripts
    props = engine.get_component(eid, "Properties")
    floats = props is not None and props.has_all_flags(EntityProperty.FLOATING)
    return any(one is not None and (one.left or one.right or one.top or one.bottom and floats)
               for one in (engine.get_component(eid, "MapCollision"), engine.get_component(eid, "EntityCollision")))


@ai_condition("weighed")
def ai_condition_weighed(eid: int, engine: Engine, level: Level) -> bool:
    """The player or a block is on the entity."""
    from ...devices import weighed
    return weighed(level, eid)


@ai_condition("touches_player")
def ai_condition_touches_player(eid: int, engine: Engine, level: Level) -> bool:
    """The player touches the entity."""
    hero = level.player.eid
    return hero not in engine.absent and engine.get_component(eid, "Hitbox").rect.colliderect(
        engine.get_component(hero, "Hitbox").rect)


@ai_condition("has_item")
def ai_condition_has_item(eid: int, engine: Engine, level: Level, item: str, look: Any = 0) -> bool:
    """The player has something that give_item gave."""
    return (str(item), str(look)) in level.items


@ai_condition("distance_to_player")
def ai_condition_distance_to_player(
    eid: int,
    engine: Engine,
    level: Level,
    operator: str,
    distance: float
) -> bool:
    """Check distance from entity to player."""
    player_eid = level.player.eid
    entity_pos_comp: Vector2 = engine.get_component(eid, "Hitbox").pos
    player_pos_comp: Vector2 = engine.get_component(player_eid, "Hitbox").pos

    dist = entity_pos_comp.distance_to(player_pos_comp)
    distance = _cast_literal(distance)
    if isinstance(distance, str):
        try:
            distance = float(distance)
        except ValueError:
            return False

    ops = {
        "=": eq, "==": eq,
        "!=": ne,
        "<": lt,
        "<=": le,
        ">": gt,
        ">=": ge,
    }
    op_func = ops.get(operator)
    if not op_func:
        raise ValueError(f"Unknown operator '{operator}' in distance_to_player condition.")
    return op_func(dist, distance)


@ai_condition("has_flag")
def ai_condition_has_flag(eid: int, engine: Engine, level: Level, flag: str) -> bool:
    """Check if the entity has a specific state flag."""
    state = engine.get_component(eid, "State")
    if state:
        return state.has_flag(flag)
    return False


@ai_condition("has_property")
def ai_condition_has_property(eid: int, engine: Engine, level: Level, property: str) -> bool:
    """The entity has a property of set_property."""
    flag, props = _property(property), engine.get_component(eid, "Properties")
    return props is not None and props.has_all_flags(flag)


@ai_condition("line_of_sight")
def ai_condition_line_of_sight(
    eid: int,
    engine: Engine,
    level: Level,
    target_eid: int = None
) -> bool:
    """True when no solid tile lies between the entity's center and the target's center."""
    target_eid = level.player.eid if target_eid is None else int(target_eid)
    start = engine.get_component(eid, "Hitbox").pos
    end = engine.get_component(target_eid, "Hitbox").pos
    return level.tilemap.line_is_clear(start, end)


@ai_condition("action_pressed")
def ai_condition_action_pressed(eid: int, engine: Engine, level: Level, distance: float) -> bool:
    """The player has pressed Action near the entity; true until the end of the page it starts."""
    action = level.action
    return eid in action.answering or action.asked == eid and distance_to_player(level, eid) < float(distance)


@ai_condition("signal")
def ai_condition_signal(eid: int, engine: Engine, level: Level, name: str) -> bool:
    """The entity has heard a signal; true until the end of the page it starts."""
    return level.signals.hears(eid, signal_name(name))


@ai_condition("collision_at")
def ai_condition_collision_at(
    eid: int,
    engine: Engine,
    level: Level,
    direction: str
) -> bool:
    """Check collision in a given direction."""
    col = engine.get_component(eid, "MapCollision")
    return getattr(col, direction, False)
