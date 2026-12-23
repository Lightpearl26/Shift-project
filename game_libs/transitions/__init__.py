# -*- coding: utf-8 -*-

"""
SHIFT PROJECT Scenes - Transitions Package
____________________________________________________________________________________________________
Scene transition effects
version : 1.0
____________________________________________________________________________________________________
All transitions work with the static SceneManager architecture
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

from .base import BaseTransition
from .fade import FadeIn, FadeOut
from .light import LightIn, LightOut, light
from .video import VideoTransition
from .polygon import LeftHexagonTransition
from .particles import (
    DisintegrateRight,
    IntegrateRight,
    DisintegrateLeft,
    IntegrateLeft,
    DisintegrateUp,
    IntegrateUp,
    DisintegrateDown,
    IntegrateDown,
)

__all__ = [
    "BaseTransition",
    "FadeIn",
    "FadeOut",
    "LightIn",
    "LightOut",
    "light",
    "VideoTransition",
    "LeftHexagonTransition",
    "DisintegrateRight",
    "IntegrateRight",
    "DisintegrateLeft",
    "IntegrateLeft",
    "DisintegrateUp",
    "IntegrateUp",
    "DisintegrateDown",
    "IntegrateDown",
]
