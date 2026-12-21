#-*- coding: utf-8 -*-

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
ui package
version : 1.0
____________________________________________________________________________________________________
Immediate mode interface toolkit drawn by the game renderer: every frame, calling a widget draws
it and returns what the user did with it. Knows nothing about the applications using it.
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

from .input import InputFrame, KeyPress, Mods, LEFT, MIDDLE, RIGHT
from .layout import cut_bottom, cut_left, cut_right, cut_top, pad
from .core import Ui, contains
from .widgets import (checkbox, drag_source, drop_target, dropdown, list_box, number_field,
                      scroll_area, text_field)
from .text_area import text_area, text_height

__all__ = ["InputFrame", "KeyPress", "Mods", "LEFT", "MIDDLE", "RIGHT", "Ui",
           "cut_bottom", "cut_left", "cut_right", "cut_top", "pad", "contains",
           "checkbox", "drag_source", "drop_target", "dropdown", "list_box", "number_field",
           "scroll_area", "text_area", "text_field", "text_height"]
