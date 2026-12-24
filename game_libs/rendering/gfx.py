# -*- coding: utf-8 -*-

"""
game_libs.rendering.gfx
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.1
___________________________________________________________________________________________________
Description:
    Gfx is the only drawing entry point of the game: scenes, renderers and transitions draw
    through it, and it alone talks to pyvkgame. Colours are Shift's (r, g, b[, a]) ints in
    0-255. Two passes: world() draws under the world camera in 1920x1080 world units
    whatever the canvas size (reduced in gameplay for DLSS / the upscaler), ui() draws the
    interface in 1920x1080 units, into the full-resolution UI layer when it is enabled.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from contextlib import contextmanager
from typing import Hashable, Iterator, NamedTuple, Sequence

# import external modules
import numpy as np
import pyvkgame as pv

# import logger
from .. import logger

Color = Sequence[int]
Box = tuple[float, float, float, float]
COLOR_GRADE_SHADER: str = "assets/shaders/color_grade.frag"
SHOCKWAVE_SHADER: str = "assets/shaders/shockwave.frag"
MOTION_BUFFERS: int = 3     # one more than the frames in flight: never rewrite one being read
_ALIGN = {"left": pv.TextAlign.LEFT, "center": pv.TextAlign.CENTER, "right": pv.TextAlign.RIGHT}


def _c(color: Color) -> tuple[float, ...]:
    """Shift 0-255 colour to pyvkgame 0-1 floats (ints <= 1 would be read as floats)."""
    return tuple(v / 255 for v in color)


class _Moving(NamedTuple):
    """Something tracked for DLSS: its place in the world, and x0, y0, x1, y1 on the canvas."""
    place: tuple[float, float]
    box: Box
    parts: list[Box]


def _meet(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


# ----- Gfx class ----- #
class Gfx:
    """
    Gfx object

    Wraps the pyvkgame Renderer with Shift's drawing vocabulary.
    """

    def __init__(self, renderer: pv.Renderer, logical_size: tuple[int, int]) -> None:
        """
        Args:
            - renderer (pv.Renderer): The renderer to draw with.
            - logical_size (tuple[int, int]): Canvas size the game draws in.
        """
        self.renderer: pv.Renderer = renderer
        self.size: tuple[int, int] = logical_size
        self.color_grade: pv.Effect | None = None
        self._shockwave: pv.Effect | None = None
        self._behind: pv.Texture | None = None      # the world, while a wave runs through it
        self._effects: dict[str, pv.Effect] = {}
        self._targets: dict[str, pv.Texture] = {}
        self._world_camera: pv.Camera = pv.Camera()
        self._ui_camera: pv.Camera = pv.Camera()
        self._ui_layer: pv.Texture | None = None
        self._in_ui: bool = False
        self._target: pv.Texture | None = None      # render target of the innermost layer()
        self._polygons: dict[tuple, tuple[pv.Texture, tuple[int, int]]] = {}
        # DLSS motion: what moves in this frame and in the previous one
        self._motion: bool = False
        self._motion_depth: pv.Texture | None = None
        self._motion_buffers: list[pv.Buffer | None] = [None] * MOTION_BUFFERS
        self._moving: dict[Hashable, _Moving] = {}
        self._last_moving: dict[Hashable, _Moving] = {}

    def use_ui_layer(self, enabled: bool) -> None:
        """Draw the interface into a full-resolution layer over the scaled canvas, or not."""
        self._ui_layer = None
        self.renderer.set_ui_layer(None)
        if enabled:
            self._ui_layer = self.renderer.create_render_target(*self.renderer.swapchain_size)
            self.renderer.set_ui_layer(self._ui_layer)

    # ----- DLSS motion ----- #
    def use_motion(self, enabled: bool) -> None:
        """Tell DLSS every frame how the world camera and the tracked things moved, or not."""
        self._motion = enabled
        self._moving, self._last_moving = {}, {}
        self.renderer.motion_view_proj = self.renderer.motion_depth = None
        self.renderer.set_motion_sprites(None)

    def track_motion(self, key: Hashable, x: float, y: float, w: float, h: float,
                     parts: Sequence[Box] | None = None) -> None:
        """
        Something drawn at this place of the world (under the world camera) moves by itself:
        without this DLSS believes that it moves with the scenery, and smears it.

        Args:
            - key (Hashable): Identifies it from one frame to the next.
            - x, y, w, h (float): Its rectangle, in world units.
            - parts (Sequence[Box]): x, y, w, h, from its corner, of what is drawn of it: the
                scenery seen through the rest does not move with it, and would be wiped. The
                whole rectangle by default.
        """
        if not self._motion or parts is not None and not parts:         # nothing of it is seen
            return
        cam, (cw, ch) = self._world_camera, self.size

        def on_canvas(left: float, top: float, wide: float, high: float) -> Box:
            x0 = (left - cam.x - cw / 2) * cam.zoom + cw / 2
            y0 = (top - cam.y - ch / 2) * cam.zoom + ch / 2
            return x0, y0, x0 + wide * cam.zoom, y0 + high * cam.zoom

        self._moving[key] = _Moving((x, y), on_canvas(x, y, w, h),
                                    [on_canvas(x + px, y + py, pw, ph) for px, py, pw, ph in parts or ()])

    def _send_motion(self) -> None:
        """
        Give this frame's motion to DLSS. pyvkgame only takes per-sprite motion along with a
        view-projection and a depth: the 2D camera as a matrix, and a constant depth.
        """
        r, cam, (cw, ch) = self.renderer, self._world_camera, self.size
        if self._motion_depth is None or self._motion_depth.size != (cw, ch):
            self._motion_depth = r.create_depth_target(cw, ch)      # stays at 1.0
        sx, sy = 2 * cam.zoom / cw, 2 * cam.zoom / ch
        r.motion_view_proj = np.array([[sx, 0, 0, -(cam.x + cw / 2) * sx],
                                       [0, sy, 0, -(cam.y + ch / 2) * sy],
                                       [0, 0, 1, 0], [0, 0, 0, 1]])
        r.motion_depth = self._motion_depth
        # what stands still moves on screen like what is seen through it: one rectangle is enough,
        # unless something that moves is seen there
        known = [(one, last) for key, one in self._moving.items() if (last := self._last_moving.get(key)) is not None]
        moved = [one.box for one, last in known if one.place != last.place]
        # the first matching rectangle wins: the last drawn, on top, goes first
        records = [(*box, 1.0, 0.0, last.box[0] - one.box[0], last.box[1] - one.box[1])
                   for one, last in reversed(known)
                   for box in (one.parts if one.parts and any(_meet(one.box, other) for other in moved) else (one.box,))]
        self._last_moving, self._moving = self._moving, {}
        if not records:
            r.set_motion_sprites(None)
            return
        data = np.array(records, np.float32)
        buffer = self._motion_buffers.pop(0)
        if buffer is None or buffer.size < data.nbytes:
            buffer = r.create_buffer(data.nbytes * 2, memory=pv.BufferMemory.DYNAMIC)
        self._motion_buffers.append(buffer)
        buffer.write(data)
        r.set_motion_sprites(buffer, len(data))

    # ----- Frame and passes ----- #
    def begin(self) -> None:
        """Start drawing a frame: clear the UI layer and fit its camera to the canvas."""
        self.renderer.camera = None
        self.size = self.renderer.logical_size      # follows the window without a fixed canvas
        if self._ui_layer is None:
            return
        if self._ui_layer.size != self.renderer.swapchain_size:
            self.use_ui_layer(True)
        with self.layer(self._ui_layer):
            self.renderer.clear()
        x, y, w, h = self.renderer.viewport
        lw, lh = self._ui_layer.size
        cam = self._ui_camera
        cam.zoom = w / self.size[0]
        cam.x = self.size[0] / 2 - lw / 2 - (x + w / 2 - lw / 2) / cam.zoom
        cam.y = self.size[1] / 2 - lh / 2 - (y + h / 2 - lh / 2) / cam.zoom

    def end(self) -> None:
        """Finish drawing a frame."""
        self.renderer.camera = None
        if self._motion:
            self._send_motion()

    def set_world_camera(self, x: float, y: float, zoom: float = 1.0) -> None:
        """Place the world camera: (x, y) is the world point at the top-left of the view."""
        cam = self._world_camera
        cam.x, cam.y, cam.zoom = x, y, zoom

    @contextmanager
    def world(self) -> Iterator[None]:
        """Draw under the world camera."""
        previous, self.renderer.camera = self.renderer.camera, self._world_camera
        yield
        self.renderer.camera = previous

    @contextmanager
    def ui(self) -> Iterator[None]:
        """Draw the interface (nested calls stay in the same pass)."""
        if self._in_ui:
            yield
            return
        previous, self._in_ui = self.renderer.camera, True
        if self._ui_layer is not None:
            self.renderer.set_target(self._ui_layer)
        self.renderer.camera = self._ui_camera if self._ui_layer is not None else None
        try:
            yield
        finally:
            if self._ui_layer is not None:
                self.renderer.set_target(None)
            self.renderer.camera, self._in_ui = previous, False

    @property
    def surface(self) -> tuple[int, int]:
        """Size of what is drawn into: the innermost layer(), or the canvas."""
        return tuple(self._target.size if self._target is not None else self.size)

    def target(self, name: str, width: int, height: int) -> pv.Texture:
        """A render target kept from one frame to the next under a name."""
        kept = self._targets.get(name)
        if kept is None or tuple(kept.size) != (width, height):
            kept = self._targets[name] = self.renderer.create_render_target(width, height)
        return kept

    def effect(self, path: str, blend: pv.BlendMode = pv.BlendMode.NONE) -> pv.Effect:
        """An effect, loaded the first time."""
        if path not in self._effects:
            self._effects[path] = self.renderer.load_effect(path, blend=blend)
        return self._effects[path]

    @contextmanager
    def layer(self, target: pv.Texture) -> Iterator[None]:
        """Draw into a render target, then back into the previous one (or the canvas)."""
        previous, self._target = self._target, target
        self.renderer.set_target(target)
        try:
            yield
        finally:
            self._target = previous
            self.renderer.set_target(previous)

    @contextmanager
    def view(self, target: pv.Texture, x: float, y: float, zoom: float = 1.0) -> Iterator[None]:
        """
        Draw the world into a render target, cleared to black first: the world point (x, y) is
        at its top-left whatever the zoom.
        """
        w, h = target.size
        previous = self.renderer.camera
        with self.layer(target):
            self.renderer.clear((0.0, 0.0, 0.0, 1.0))
            # pyvkgame zooms around the centre of the target
            self.renderer.camera = pv.Camera(x + (w / zoom - w) / 2, y + (h / zoom - h) / 2, zoom)
            try:
                yield
            finally:
                self.renderer.camera = previous

    # ----- Drawing ----- #
    def fill(self, color: Color) -> None:
        """Cover the whole canvas (blended when color has alpha)."""
        with self.ui():
            self.renderer.draw_rect(0, 0, *self.size, _c(color))

    def draw_image(self, image: pv.Texture | pv.Region, x: float, y: float, *,
                   size: tuple[float, float] | None = None,
                   src: tuple[int, int, int, int] | None = None, flip_x: bool = False,
                   alpha: float = 1.0, tint: Color | None = None, smooth: bool = False) -> None:
        """Draw a texture or atlas region with its top-left at (x, y) (smooth: LINEAR filter)."""
        color = None
        if tint is not None or alpha != 1.0:
            r, g, b = _c(tint[:3]) if tint is not None else (1.0, 1.0, 1.0)
            color = (r, g, b, alpha)
        w, h = size if size is not None else (None, None)
        self.renderer.draw_sprite(image, x, y, w, h, src=src, color=color, flip_x=flip_x,
                                  filter=pv.Filter.LINEAR if smooth else pv.Filter.NEAREST)

    @staticmethod
    def pack_color(color: Color) -> int:
        """Colour packed for draw_rects."""
        return pv.pack_color(_c(color))

    def draw_rects(self, pos: np.ndarray, size: float, colors: np.ndarray) -> None:
        """
        Many plain squares in one call.

        Args:
            - pos (np.ndarray): (n, 2) top-left corners.
            - size (float): Side of every square.
            - colors (np.ndarray): (n,) colours from pack_color.
        """
        sprites = pv.sprite_array(len(pos))
        sprites["pos"], sprites["size"], sprites["color"] = pos, size, colors
        self.renderer.draw_sprites(sprites)

    def draw_rect(self, rect: Sequence[float], color: Color, thickness: float = 0) -> None:
        """Filled rectangle (x, y, w, h), or its outline when thickness > 0."""
        x, y, w, h = rect
        self.renderer.draw_rect(x, y, w, h, _c(color), thickness)

    def draw_line(self, p1: Sequence[float], p2: Sequence[float], color: Color,
                  thickness: float = 1) -> None:
        """Line between two points."""
        self.renderer.draw_line(p1[0], p1[1], p2[0], p2[1], _c(color), thickness)

    def draw_circle(self, center: Sequence[float], radius: float, color: Color,
                    thickness: float = 0) -> None:
        """Disc, or a ring when thickness > 0."""
        self.renderer.draw_circle(center[0], center[1], radius, _c(color), thickness)

    def draw_text(self, font: pv.Font, text: str, x: float, y: float,
                  color: Color = (255, 255, 255), max_width: float = 0,
                  align: str = "left", center: bool = False) -> tuple[float, float]:
        """
        Draw text with the top-left of its box at (x, y), or its centre when center is True;
        returns the box size.
        """
        if center:
            w, h = font.measure(text, max_width)
            x, y = x - w / 2, y - h / 2
        return self.renderer.draw_text(font, text, x, y, _c(color), max_width, _ALIGN[align])

    @staticmethod
    def measure_text(font: pv.Font, text: str, max_width: float = 0) -> tuple[float, float]:
        """Size of the text box."""
        return font.measure(text, max_width)

    def polygon_texture(self, points: Sequence[Sequence[float]], color: Color, border: int = 0,
                        border_color: Color = (0, 0, 0)) -> tuple[pv.Texture, tuple[int, int]]:
        """
        Rasterise a polygon once into a cached texture.

        Args:
            - points: Polygon vertices, relative to any origin.
            - color: Fill colour.
            - border (int): Outline width in pixels (0: none).
            - border_color: Outline colour.

        Returns the texture and the offset of its top-left from the points' origin.
        """
        key = (tuple(map(tuple, points)), tuple(color), border, tuple(border_color))
        if key not in self._polygons:
            pts = np.asarray(points, dtype=np.float64)
            ox, oy = np.floor(pts.min(axis=0)).astype(int)
            w, h = np.ceil(pts.max(axis=0)).astype(int) - (ox, oy)
            xs, ys = np.meshgrid(np.arange(w) + ox + 0.5, np.arange(h) + oy + 0.5)
            inside = np.zeros((h, w), bool)
            dist = np.full((h, w), np.inf)
            for (x1, y1), (x2, y2) in zip(pts, np.roll(pts, -1, axis=0)):
                crosses = (y1 > ys) != (y2 > ys)
                with np.errstate(divide="ignore", invalid="ignore"):
                    inside ^= crosses & (xs < (x2 - x1) * (ys - y1) / (y2 - y1) + x1)
                dx, dy = x2 - x1, y2 - y1
                t = np.clip(((xs - x1) * dx + (ys - y1) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
                dist = np.minimum(dist, np.hypot(xs - x1 - t * dx, ys - y1 - t * dy))
            img = np.zeros((h, w, 4), np.uint8)
            img[inside] = (*color[:3], 255)
            if border:
                img[inside & (dist <= border)] = (*border_color[:3], 255)
            self._polygons[key] = (self.renderer.create_texture(img), (int(ox), int(oy)))
        return self._polygons[key]

    # ----- Post-process ----- #
    def load_shockwave(self) -> pv.Effect:
        """Load the effect of shockwave(), ahead of the first one."""
        self._shockwave = self.renderer.load_effect(SHOCKWAVE_SHADER)
        return self._shockwave

    @contextmanager
    def shockwave(self, x: float, y: float, radius: float, width: float, bend: float, light: float) -> Iterator[None]:
        """
        Bend what is drawn inside, under the world camera, along a wave. It covers the whole target.

        Args:
            - x, y (float): Centre of the wave, in the world.
            - radius, width, bend (float): Where it is, how thick, and how far it moves things, in world units.
            - light (float): Of its crest, from 0 to 1.
        """
        if self._behind is None or self._behind.size != tuple(self.size):
            self._behind = self.renderer.create_render_target(*self.size)
        with self.layer(self._behind):
            self.renderer.clear((0.0, 0.0, 0.0, 1.0))
            yield
        cam, (w, h) = self._world_camera, self.size
        center = (x - cam.x - w / 2) * cam.zoom + w / 2, (y - cam.y - h / 2) * cam.zoom + h / 2
        self.renderer.apply(self._shockwave or self.load_shockwave(), self._behind, {
            "center": center, "radius": radius * cam.zoom, "width": width * cam.zoom, "bend": bend * cam.zoom,
            "light": light})

    def load_color_grade(self) -> pv.Effect:
        """Load the luminosity / contrast / gamma / colorblind effect (identity values)."""
        self.color_grade = self.renderer.load_effect(COLOR_GRADE_SHADER)
        for name in ("luminosity", "contrast", "gamma"):
            self.color_grade[name] = 1.0
        self.color_grade["colorblind_mode"] = 0
        logger.info("[Gfx] Color grade effect loaded")
        return self.color_grade
