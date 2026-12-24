# -*- coding: utf-8 -*-

"""
SHIFT PROJECT libs - Header
Minimal runtime header. ComponentTypes, and who something of a level is for.
All other types are defined in their respective modules.
Type annotations should use string literals or from __future__ import annotations.
"""

from __future__ import annotations

from enum import Enum

KAEL, SORA, BOTH = "kael", "sora", "both"


class ComponentTypes(str, Enum):
    """Enum for mapping any component name"""
    AI = "AI"
    CAMERAFOLLOW = "CameraFollow"
    COLLISIONACTION = "CollisionAction"
    CONTROLLED = "Controlled"
    CRACKED = "Cracked"
    CRUSHER = "Crusher"
    DANGER = "Danger"
    SLIDE = "Slide"
    ENTITYCOLLISION = "EntityCollision"
    ENTITYACTION = "EntityAction"
    EXIT = "Exit"
    FLY = "Fly"
    HITBOX = "Hitbox"
    JUMP = "Jump"
    LEAK = "Leak"
    MAPCOLLISION = "MapCollision"
    MASS = "Mass"
    NEXTPOSITION = "NextPosition"
    PROPERTIES = "Properties"
    PULSED = "Pulsed"
    STATE = "State"
    VELOCITY = "Velocity"
    WATER = "Water"
    WALK = "Walk"
    WALLSTICKING = "WallSticking"
    XDIRECTION = "XDirection"

    @classmethod
    def from_str(cls, name: str) -> ComponentTypes:
        """Convert a string to a ComponentTypes enum member."""
        for member in cls:
            if member.value == name:
                return member
        raise ValueError(f"No ComponentTypes member with value '{name}' found.")


__all__ = ["ComponentTypes", "KAEL", "SORA", "BOTH"]
