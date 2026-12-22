# -*- coding: utf-8 -*-

"""
editor.scene_settings
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Panel of a track of a scene: what it is asked at the instant of the cursor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs.cinematic.script import ANIMATIONS, MAX_ZOOM
from game_libs.geometry import Rect
from game_libs.header import ComponentTypes as C
from game_libs.ui import cut_right, dropdown, number_field, text_field, theme

# import editor
from . import scene_edits as edits
from .entity_model import PLAYER
from .entity_settings import FAR, Lines
from .panels import TILE, dialog_picker, name_picker, sound_picker
from .scene_passages import answers_lines
from .timeline import seconds
from .viewport import thumbnail

if TYPE_CHECKING:
    from .app import EditorApp

EASE_NAMES: dict[str, str] = {"linear": "Régulier", "smooth": "Adouci", "step": "D'un coup", "jump": "En sautant"}
ANIM_NAMES: dict[str, str] = {
    "idle": "Immobile", "walk": "Marche", "fall": "Chute", "jump": "Saut", "crouch": "Accroupi",
    "hang": "Suspendu", "wall": "Contre un mur", "climb": "Grimpe", "dash": "Élan"}
SOUND_NAMES: dict[str, str] = {"se": "Bruitage", "bgm": "Musique", "bgs": "Ambiance"}
SCREEN_NAMES: dict[str, str] = {"black": "Noir", "bars": "Bandes"}


# ----- TrackPanel class ----- #
class TrackPanel:
    """Lines of a track. What is asked is done once everything is drawn: it changes the scene."""

    def __init__(self, app: EditorApp, lines: Lines, track: int) -> None:
        self.app, self.ui, self.scene, self.lines, self.track = app, app.ui, app.scene, lines, track
        self.data: dict = edits.tracks(self.scene.data)[track]
        self.t: float = self.scene.cursor
        self.key: dict = edits.key_at(self.scene.data, track, self.t) or {}
        self.action: Callable[[], object] | None = None

    def draw(self) -> None:
        """Every line, then the change asked."""
        ui, scene, lines = self.ui, self.scene, self.lines
        ui.label(lines.line(), scene.timeline.label(self.track), color=theme.ACCENT)
        if self.track in scene.broken:
            lines.text(scene.broken[self.track], theme.ERROR)
        else:
            lines.text(f"À {seconds(self.t)} :" if self.key else
                       f"À {seconds(self.t)}, aucun point clé : une valeur changée ici en crée un.")
            getattr(self, f"_{self.data['kind']}")()
        if self.key and ui.button("track:key:remove", lines.line(), "Supprimer ce point clé", tooltip="Suppr"):
            self.action = lambda: scene.edit("Supprimer un point clé",
                                             lambda data: edits.remove_keys(data, [(self.track, self.t)]))
        if ui.button("track:remove", lines.line(), "Supprimer la piste"):
            self.action = lambda: scene.remove_track(self.track)
        if self.action is not None:
            self.action()

    # ----- Helpers ----- #
    def _put(self, values: dict, ease: str | None = None) -> None:
        self.action = lambda: self.scene.edit("Changer un point clé", lambda data: self.scene.placed(
            edits.put(data, self.track, self.t, values, ease)))

    def _put_lens(self, name: str, value: float, before: float) -> None:
        """Set the zoom or the shake. The first of the track also gets what was seen at the start, to go from there."""
        def change(data: dict) -> tuple[int, float]:
            keys = edits.tracks(data)[self.track]["keys"]
            if self.t > 0 and not any(name in key for key in keys if key["t"] <= self.t):
                edits.put(data, self.track, 0, {name: _tidy(round(before * 100))})
            return edits.put(data, self.track, self.t, {name: value})
        self.action = lambda: self.scene.edit("Changer un point clé", lambda data: self.scene.placed(change(data)))

    def _value(self, name: str) -> object | None:
        """What is asked now, by this key or by the last one saying it."""
        return edits.last_value(self.scene.data, self.track, self.t, name)

    def _field(self, label: str, *names: str) -> Rect:
        """Place of a field; the button beside it lets this key say nothing about it."""
        place, button = self.lines.field(label)
        if any(name in self.key for name in names) and self.ui.button(
                f"track:{names[0]}:none", button, "", icon="×", tooltip="Ne rien demander à cet instant"):
            self.action = lambda: self.scene.edit("Changer un point clé", lambda data: edits.drop(
                data, self.track, self.t, names))
        return place

    def link(self, answer: str, target: str | None) -> None:
        """Choose the passage an answer leads to; None: the scene goes on."""
        self.action = lambda: self.scene.edit("Changer la suite d'une réponse", lambda data: edits.link_answer(
            data, self.track, self.t, answer, target))

    def _choice(self, label: str, name: str, options: dict[object, str], current: object) -> None:
        values = list(options)
        chosen = dropdown(self.ui, f"track:{name}", self._field(label, name), list(options.values()),
                          values.index(current) if current in values else -1)
        if chosen is not None:
            self._put({name: values[chosen]})

    def _position(self, x: float, y: float) -> None:
        for name, value in (("x", x), ("y", y)):
            place = self._field(name.upper(), "pos") if name == "x" else self.lines.field("Y")[0]
            new = number_field(self.ui, f"track:{name}", place, round(value), lo=0, hi=FAR, step=8, unit="px",
                               integer=True)
            if new is not None:
                self._put({"pos": [new, round(y)] if name == "x" else [round(x), new]})
        if "pos" in self.key and self.key["pos"] is None:
            self.lines.text("Là où il se trouve quand la scène commence." if self.data["kind"] == "entity" else
                            "Là où elle se trouve quand la scène commence.")
        elif self.ui.button("track:here", self.lines.line(), "Sa place du début",
                            tooltip="Là où il se trouve quand la scène commence, où que ce soit"):
            self._put({"pos": None})

    def _ease(self, *names: str) -> None:
        """How this key is reached from the one before."""
        if not edits.arrives(self.scene.data, self.track, self.t):
            return
        options = {ease: EASE_NAMES[ease] for ease in names}
        chosen = dropdown(self.ui, "track:ease", self.lines.field("Arrivée")[0], list(options.values()),
                          list(options).index(self.key.get("ease", "linear")) if self.key.get("ease", "linear")
                          in options else -1)
        if chosen is not None:
            self._put({}, list(options)[chosen])

    # ----- Kinds ----- #
    def _entity(self) -> None:
        scene, engine = self.scene, self.scene.level.engine
        entity = scene.level.find(self.data["entity"])
        if entity is None:                      # the copy of the level is about to be made again
            return
        self._position(*engine.get_component(entity.eid, C.HITBOX).pos)
        self._ease("linear", "smooth", "step", "jump")
        xdir = engine.get_component(entity.eid, C.XDIRECTION)
        if xdir is not None:
            self._choice("Regard", "facing", {1: "Droite", -1: "Gauche"}, 1 if xdir.value > 0 else -1)
        self._choice("Geste", "anim", {None: "Selon son mouvement", **{name: ANIM_NAMES[name] for name in ANIMATIONS}},
                     self._value("anim"))
        self._choice("Présence", "visible", {True: "Visible", False: "Absent"}, entity.eid not in engine.absent)
        rank = scene.rank_of(self.data["entity"])
        current = self._value("sprite") or (self.app.model.sprite(rank) if rank is not None else None) or ""
        sprite = name_picker(self.ui, "track:sprite", self._field("Image", "sprite"), self.app.sprites, current)
        if sprite:
            self._put({"sprite": sprite})

    def _camera(self) -> None:
        scene, model = self.scene, self.app.model
        self._position(*scene.level.camera.pos)
        ranks = [PLAYER, *range(len(model.entities()))]
        follow = self._value("follow") if not self._later("pos", "follow") else None
        now = scene.rank_of(follow) if follow else None
        chosen = dropdown(self.ui, "track:follow", self._field("Suivre", "follow"),
                          ["Personne", *(scene.who(rank) for rank in ranks)], ranks.index(now) + 1 if now in ranks
                          else 0)
        if chosen == 0 and now is not None:
            self._put({"pos": [round(n) for n in scene.level.camera.pos]})
        elif chosen:
            self.action = lambda: scene.follow(self.track, self.t, ranks[chosen - 1])
        for name, label, shown, lo, hi in (("zoom", "Zoom", scene.frame.zoom, 100, round(MAX_ZOOM * 100)),
                                           ("shake", "Secousse", scene.frame.shake, 0, 100)):
            new = number_field(self.ui, f"track:{name}", self._field(label, name), round(shown * 100), lo=lo, hi=hi,
                               step=10, unit="%", integer=True)
            if new is not None:
                self._put_lens(name, _tidy(new), shown)
        self.lines.text("Zoom : 100 % montre l'image normale. Secousse : comme un choc ou un séisme ; 0 pour l'arrêter.")
        self._ease("linear", "smooth", "step")

    def _later(self, name: str, other: str) -> bool:
        """name was asked after other."""
        keys = [key for key in self.data["keys"] if key["t"] <= self.t and (name in key or other in key)]
        return bool(keys) and name in keys[-1]

    def _tiles(self) -> None:
        ui, scene = self.ui, self.scene
        name = text_field(ui, "track:name", self.lines.field("Nom")[0], self.data["name"])
        if name is not None and name.strip() and name.strip() != self.data["name"]:
            self.action = lambda: scene.rename_group(self.track, name.strip())
        count = len(self.key.get("cells", ()))
        if count:
            self.lines.text(f"{count} tuile{'s' if count > 1 else ''} change{'nt' if count > 1 else ''} ici.")
        if scene.tool.cells is None:
            self.lines.text("Tracez un rectangle sur la carte pour choisir les tuiles à changer.")
        else:
            tiles_lines(self.app, self.lines)

    def _dialog(self) -> None:
        current = self.key.get("dialog", "")

        def say(name: str) -> None:
            scene.edit("Changer un point clé", lambda data: scene.placed(edits.put(data, track, t, {"dialog": name})))

        scene, track, t = self.scene, self.track, self.t
        chosen = dialog_picker(self.app, self._field("Dire", "dialog"), "track:dialog", current, say)
        if chosen:
            self._put({"dialog": chosen})
        self.lines.text("La scène attend la fin du dialogue pour continuer.")
        if current:
            answers_lines(self)

    def _sound(self) -> None:
        for category, label in SOUND_NAMES.items():
            self.ui.label(self.lines.line(gap=0), label, color=theme.DIM)
            place = self.lines.line()
            button, place = cut_right(place, theme.ROW)
            if category in self.key and self.ui.button(f"track:{category}:none", button, "", icon="×",
                                                       tooltip="Ne rien demander à cet instant"):
                self.action = lambda category=category: self.scene.edit("Changer un point clé", lambda data: edits.drop(
                    data, self.track, self.t, [category]))
            chosen = sound_picker(self.app, cut_right(place, 4)[1], category, self.key.get(category, ""),
                                  id=f"track:{category}")
            if chosen:
                self._put({category: chosen})
            if category != "se" and category in self.key and not self.key[category]:
                self.lines.text("Silence.")
            elif category != "se" and self.key.get(category) != "" and self.ui.button(
                    f"track:{category}:stop", self.lines.line(), "Silence"):
                self._put({category: ""})

    def _screen(self) -> None:
        shown = {"black": self.scene.frame.black, "bars": self.scene.frame.bars}
        for name, label in SCREEN_NAMES.items():
            new = number_field(self.ui, f"track:{name}", self._field(label, name), round(shown[name] * 100), lo=0,
                               hi=100, step=10, unit="%", integer=True)
            if new is not None:
                self._put({name: 1 if new == 100 else new / 100})
        self.lines.text("Noir : l'image s'assombrit jusqu'au noir complet. Bandes : en haut et en bas, comme au cinéma.")
        self._ease("linear", "smooth", "step")


# ----- Tiles ----- #
def tiles_lines(app: EditorApp, lines: Lines) -> None:
    """What becomes of the tiles chosen on the map."""
    ui, scene = app.ui, app.scene
    ui.label(lines.line(), "Changer ces tuiles à cet instant :")
    tiles, step = scene.level.tilemap.tileset.tiles, TILE + 6
    columns = max(1, round(lines.area.w) // step)
    choice: Callable[[], object] | None = None
    if ui.button("tile:none", lines.line(), "Rien (elles disparaissent)"):
        choice = lambda: scene.change_tiles(-1)
    if scene.tiles_changed() and ui.button("tile:keep", lines.line(), "Ne plus les changer ici"):
        choice = scene.keep_tiles
    rows = lines.line(-(-len(tiles) // columns) * step)
    for i, tile in enumerate(tiles):
        place = Rect(rows.x + i % columns * step, rows.y + i // columns * step, TILE, TILE)
        hovered, _, clicked = ui.interact(f"tile:{i}", place)
        ui.gfx.draw_rect(tuple(place), (0, 0, 0))
        ui.gfx.draw_image(thumbnail(tile), place.x, place.y, size=(TILE, TILE))
        if hovered:
            ui.gfx.draw_rect(tuple(place), theme.TEXT, thickness=2)
        ui.tooltip(f"tile:{i}", place, "Solide : on ne la traverse pas." if tile.hitbox else
                   "Décor : on passe devant.")
        if clicked:
            choice = lambda i=i: scene.change_tiles(i)
    if choice is not None:
        choice()


def _tidy(percent: float) -> float:
    """A percentage as the files write it: 1 rather than 1.0."""
    return percent // 100 if percent % 100 == 0 else percent / 100
