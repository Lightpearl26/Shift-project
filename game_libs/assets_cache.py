# -*- coding: utf-8 -*-

"""
game_libs.assets_cache
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Cache of the GPU textures and fonts loaded by the game. The DisplayManager hands its
    renderer over at init; everything is loaded once per path (and size for fonts).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyvkgame as pv

# import logger
from . import logger


# ----- AssetsCache class ----- #
class AssetsCache:
    """
    Cache of all loaded graphics
    """
    renderer: pv.Renderer | None = None
    _images: dict[str, pv.Texture] = {}
    _fonts: dict[tuple[str, int], pv.Font] = {}

    @classmethod
    def bind(cls, renderer: pv.Renderer) -> None:
        """Load from this renderer (a new renderer invalidates the cache)."""
        if renderer is not cls.renderer:
            cls._images.clear()
            cls._fonts.clear()
        cls.renderer = renderer

    @classmethod
    def load_image(cls, filepath: str) -> pv.Texture:
        """Load an image as a texture, once per path."""
        if filepath not in cls._images:
            cls._images[filepath] = cls.renderer.load_texture(filepath)
            logger.info(f"[AssetsCache] Image loaded: {filepath}")
        return cls._images[filepath]

    @classmethod
    def load_font(cls, filepath: str, size: int) -> pv.Font:
        """Load a font at a pixel size, once per (path, size)."""
        key = (filepath, size)
        if key not in cls._fonts:
            cls._fonts[key] = cls.renderer.load_font(filepath, size)
            logger.info(f"[AssetsCache] Font loaded: {filepath} (size: {size})")
        return cls._fonts[key]
