# -*- coding: utf-8 -*-

"""
game_libs.scenes.duo
___________________________________________________________________________________________________
Description:
    The two menus that bring the players together: one gives a code and waits, the other asks for
    it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..net.link import Link, connect, join
from ..net.share import LETTERS, SIX, CodeError, clean, pretty
from ..transitions import FadeIn, FadeOut
from ..rendering.menu_view import AMBER, FAINT, TEAL, WHITE, draw_backdrop, draw_hints, draw_panel
from .base import BaseScene, MenuScene

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

COPY, ALONE, BACK = "Copier le code", "Commencer sans attendre", "Retour"
ALERT = AMBER
WRONG: str = "Ce code est mal recopie"


class HostScene(MenuScene):
    """« Lancer la partie »: gives the code, and starts the game once the other player is there."""
    way_back = BACK
    top = 664

    def __init__(self) -> None:
        super().__init__("Host", "LANCER LA PARTIE", [COPY, ALONE, BACK], centered=True)
        self.message: str = ""          # why it is not possible
        self._copied: bool = False
        self._big = self._small = None

    def init(self) -> None:
        super().init()
        self._big, self._small = self._title_font, self._options_font

    @property
    def _game(self):
        return self.scene_manager.get_scene("Game")

    def on_enter(self) -> None:
        super().on_enter()
        self._copied = False
        self.message = self._game.open()

    def enabled(self, option: str) -> bool:
        return option == BACK or not self.message

    def on_select(self, option: str) -> None:
        if option == BACK:
            self._go("MainMenu")
        elif self.message:
            return
        elif option == ALONE:
            self._go("Game")
        elif self._game.code:
            self.event_manager.copy(pretty(self._game.code))
            self._copied = True

    def handle_events(self) -> None:
        if not self.message and self._game.expected:
            self._go("Game")
            return
        super().handle_events()

    def _go(self, scene: str) -> None:
        self.scene_manager.change_scene(scene, transition_in=FadeIn(500), transition_out=FadeOut(500))

    def notes(self) -> list[str]:
        """What to know about the code."""
        code = self._game.code
        if self._game.nowhere:
            return ["Aucun reseau : personne ne peut vous rejoindre."]
        if not code:
            return ["Votre box ouvre le passage, un instant..."]
        lines = ["Code copie !" if self._copied else "Donnez ce code a l'autre joueur"]
        if not self._game.outside:
            lines += ["Il ne marche que chez vous : votre box n'a pas ouvert de passage vers Internet."]
        elif len(code) == SIX:
            lines += ["L'autre joueur doit avoir une connexion IPv6."]
            if not self._game.sure:
                lines += ["S'il n'arrive pas a rejoindre, autorisez Shift dans le pare-feu IPv6 de votre box."]
        return [*lines, "Si Windows le demande, autorisez Shift sur le reseau."]

    def render(self, gfx: Gfx) -> None:
        super().render(gfx)
        x, y = gfx.size[0] // 2, 180
        draw_panel(gfx, (x - 640, y + 40, 1280, 420))
        if self.message:
            gfx.draw_text(self._small, self.message, x, y + 110, ALERT, center=True)
            return
        code = self._game.code
        if code:
            gfx.draw_text(self._big, pretty(code), x, y + 90, TEAL, center=True)
        for i, line in enumerate(self.notes()):
            gfx.draw_text(self._small, line, x, y + 150 + 28 * i, FAINT, center=True)
        gfx.draw_text(self._small, "En attente de Sora...", x, 560, WHITE, center=True)


class JoinScene(BaseScene):
    """« Rejoindre la partie »: asks for the code, then shows the game."""

    def __init__(self) -> None:
        super().__init__("Join")
        self.code: str = ""
        self.message: str = ""          # what went wrong
        self._link: Link | None = None
        self._ready: bool = False       # what was held in the last scene has been let go
        self._title_font = self._font = self._hints_font = None

    def init(self) -> None:
        from ..assets_cache import AssetsCache
        from .base import FONT_PATH
        self._title_font, self._font = AssetsCache.load_font(FONT_PATH, 64), AssetsCache.load_font(FONT_PATH, 32)
        self._hints_font = AssetsCache.load_font(FONT_PATH, 24)

    def on_enter(self) -> None:
        """The last code is still there, to come back after a cut."""
        self._ready = False

    def on_exit(self) -> None:
        """Forget what went wrong."""
        self.message = ""
        if self._link is not None:
            self._link.close()
            self._link = None

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)

    def write(self, text: str) -> None:
        """Add what was typed or pasted; what no code holds is left out."""
        letters = "".join(letter for letter in clean(text) if letter in LETTERS)
        if len(letters) > 1:                    # pasted: it replaces the last one
            self.code = ""
        self.code = (self.code + letters)[:SIX]

    def call(self) -> None:
        """Look for the game the code leads to."""
        self.message = ""
        try:
            self._link = join(self.code)
        except CodeError:
            self.message = WRONG

    def call_at(self, address: str, port: int, patience: float) -> None:
        """Look for a game without a code, on this computer, for some seconds."""
        self._link = connect(address, port, patience=patience)

    def handle_events(self) -> None:
        events, down = self.event_manager, self.event_manager.keys_down()
        if events.KEY_BACK in down:
            if self._link is not None:
                self._link.close()
                self._link = None
            else:
                self.scene_manager.change_scene("MainMenu", transition_in=FadeIn(500), transition_out=FadeOut(500))
            return
        if not self._ready:
            self._ready = events.nothing_held()
        elif self._link is None:
            self.write(events.typed())
            if events.KEY_ERASE in down:
                self.code = self.code[:-1]
            if events.KEY_VALID in down and self.code:
                self.call()
        if self._link is None:
            return
        if self._link.alive:
            self.scene_manager.get_scene("Joined").open(self._link)
            self._link = None
            self.scene_manager.change_scene("Joined", transition_in=FadeIn(500), transition_out=FadeOut(500))
        elif self._link.reason:
            self.message, self._link = self._link.reason, None

    def render(self, gfx: Gfx) -> None:
        x, y = gfx.size[0] // 2, 240
        draw_backdrop(gfx)
        draw_panel(gfx, (x - 640, y + 60, 1280, 290))
        gfx.draw_text(self._title_font, "REJOINDRE LA PARTIE", x, y, center=True)
        gfx.draw_text(self._font, "Tapez le code de l'autre joueur, ou collez-le avec Ctrl + V", x, y + 120, FAINT, center=True)
        draw_panel(gfx, (x - 520, y + 165, 1040, 90))
        gfx.draw_text(self._title_font, pretty(self.code) or "_", x, y + 210, TEAL, center=True)
        state = "Connexion..." if self._link is not None else self.message
        gfx.draw_text(self._font, state, x, y + 300, WHITE if self._link is not None else ALERT, center=True)
        draw_hints(gfx, self._hints_font, [(["Entree"], "Se connecter"), (["Echap"], "Retour")])
