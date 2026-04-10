"""
theme.py
========
Frontend Module 2 — Visual Theme System
Defines colour palettes and exposes a singleton theme accessor.
Compatible with Python 3.10.11
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

Color = tuple[int, int, int]


@dataclass(frozen=True)
class Theme:
    name:           str
    bg:             Color
    floor:          Color
    wall:           Color
    outline:        Color
    text:           Color
    dim:            Color
    accent:         Color
    gold:           Color
    danger:         Color
    player:         Color
    player_outline: Color
    start_color:    Color
    hint_color:     Color
    hud_bg:         Color
    grid_line:      Color


# ======================================================================
# Built-in themes
# ======================================================================

THEMES: dict[str, Theme] = {
    "dark": Theme(
        name           = "Dark",
        bg             = (10,  12,  20),
        floor          = (20,  24,  40),
        wall           = (60,  80, 120),
        outline        = (80, 100, 150),
        text           = (220, 230, 255),
        dim            = (100, 110, 140),
        accent         = (90, 150, 255),
        gold           = (255, 215,   0),
        danger         = (255,  60,  60),
        player         = (0,  220, 180),
        player_outline = (0,  255, 200),
        start_color    = (60, 180,  80),
        hint_color     = (255, 200,  50),
        hud_bg         = (12,  15,  28),
        grid_line      = (20,  24,  36),
    ),
    "neon": Theme(
        name           = "Neon",
        bg             = (5,    0,  15),
        floor          = (10,   0,  30),
        wall           = (180,   0, 255),
        outline        = (220,  50, 255),
        text           = (240, 240, 255),
        dim            = (130, 100, 160),
        accent         = (0,  255, 200),
        gold           = (255, 230,   0),
        danger         = (255,  30,  80),
        player         = (255,  80, 200),
        player_outline = (255, 150, 240),
        start_color    = (0,  255, 120),
        hint_color     = (0,  200, 255),
        hud_bg         = (8,    0,  20),
        grid_line      = (15,   0,  35),
    ),
    "forest": Theme(
        name           = "Forest",
        bg             = (10,  20,  10),
        floor          = (20,  40,  20),
        wall           = (60, 100,  50),
        outline        = (80, 130,  65),
        text           = (210, 240, 200),
        dim            = (100, 130,  90),
        accent         = (100, 200,  80),
        gold           = (255, 210,  30),
        danger         = (220,  50,  50),
        player         = (255, 200,  50),
        player_outline = (255, 230, 100),
        start_color    = (50, 160,  80),
        hint_color     = (255, 255, 100),
        hud_bg         = (8,   16,   8),
        grid_line      = (15,  28,  12),
    ),
    "ice": Theme(
        name           = "Ice",
        bg             = (5,   15,  40),
        floor          = (15,  30,  70),
        wall           = (130, 180, 230),
        outline        = (160, 210, 255),
        text           = (220, 240, 255),
        dim            = (100, 140, 180),
        accent         = (80, 200, 255),
        gold           = (255, 220,  50),
        danger         = (255,  70,  70),
        player         = (255, 100,  80),
        player_outline = (255, 150, 120),
        start_color    = (50, 220, 180),
        hint_color     = (255, 255, 160),
        hud_bg         = (5,   12,  30),
        grid_line      = (10,  20,  50),
    ),
}

# ======================================================================
# Singleton
# ======================================================================

_current: Optional[Theme] = None
_current_name: str = "dark"


def set_theme(name: str) -> None:
    global _current, _current_name
    if name not in THEMES:
        raise ValueError(f"Unknown theme: {name!r}. Available: {list(THEMES)}")
    _current      = THEMES[name]
    _current_name = name


def get_theme() -> Theme:
    global _current
    if _current is None:
        _current = THEMES["dark"]
    return _current


def current_theme_name() -> str:
    return _current_name


def next_theme() -> str:
    """Cycle to the next theme and return its name."""
    keys = list(THEMES.keys())
    idx  = keys.index(_current_name)
    name = keys[(idx + 1) % len(keys)]
    set_theme(name)
    return name
