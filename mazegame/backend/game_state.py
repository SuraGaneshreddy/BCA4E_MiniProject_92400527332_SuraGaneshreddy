"""
game_state.py
=============
Backend Module 2 — Game State Machine
Manages player position, scoring, timer, level progression, and persistence.
Compatible with Python 3.10.11
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field, asdict
from enum import Enum, auto
from typing import Optional

from backend.maze_generator import MazeGrid, Wall, create_maze


# ======================================================================
# Enumerations
# ======================================================================

class GameStatus(Enum):
    MENU        = auto()
    PLAYING     = auto()
    PAUSED      = auto()
    LEVEL_CLEAR = auto()
    GAME_OVER   = auto()
    WIN         = auto()


class Direction(Enum):
    UP    = "up"
    DOWN  = "down"
    LEFT  = "left"
    RIGHT = "right"


# ======================================================================
# Difficulty profiles
# ======================================================================

@dataclass(frozen=True)
class DifficultyProfile:
    name:          str
    maze_rows:     int
    maze_cols:     int
    time_limit:    int   # seconds; 0 = no limit
    score_per_step: int
    score_bonus:   int
    algorithm:     str


DIFFICULTIES: dict[str, DifficultyProfile] = {
    "easy": DifficultyProfile(
        name="Easy", maze_rows=9,  maze_cols=9,
        time_limit=120, score_per_step=1, score_bonus=500, algorithm="dfs"
    ),
    "medium": DifficultyProfile(
        name="Medium", maze_rows=15, maze_cols=15,
        time_limit=90, score_per_step=2, score_bonus=1000, algorithm="dfs"
    ),
    "hard": DifficultyProfile(
        name="Hard", maze_rows=21, maze_cols=21,
        time_limit=60, score_per_step=3, score_bonus=2000, algorithm="prims"
    ),
    "insane": DifficultyProfile(
        name="Insane", maze_rows=31, maze_cols=31,
        time_limit=45, score_per_step=5, score_bonus=5000, algorithm="prims"
    ),
}

MAX_LEVELS = 5


# ======================================================================
# Player data
# ======================================================================

@dataclass
class Player:
    row:   int = 0
    col:   int = 0
    steps: int = 0

    def move(self, dr: int, dc: int) -> None:
        self.row += dr
        self.col += dc
        self.steps += 1

    def position(self) -> tuple[int, int]:
        return (self.row, self.col)

    def reset(self, row: int, col: int) -> None:
        self.row   = row
        self.col   = col
        self.steps = 0


# ======================================================================
# GameState — the central state object consumed by the frontend
# ======================================================================

class GameState:
    """
    Central game state managed by the backend.
    The frontend reads attributes; it calls public methods to mutate state.
    """

    SAVE_FILE = os.path.join(os.path.dirname(__file__), "..", "assets", "savegame.json")

    def __init__(self) -> None:
        self.status:     GameStatus       = GameStatus.MENU
        self.difficulty: DifficultyProfile = DIFFICULTIES["easy"]
        self.level:      int              = 1
        self.score:      int              = 0
        self.high_score: int              = 0
        self.maze:       Optional[MazeGrid] = None
        self.player:     Player           = Player()

        self._start_time: float = 0.0
        self._pause_time: float = 0.0
        self._elapsed:    float = 0.0   # cumulative elapsed seconds while playing

        self._load_high_score()

    # ------------------------------------------------------------------
    # Public control API (called by event handler / frontend)
    # ------------------------------------------------------------------

    def new_game(self, difficulty: str = "easy", seed: Optional[int] = None) -> None:
        """Start a brand-new game from level 1."""
        self.difficulty = DIFFICULTIES[difficulty]
        self.level      = 1
        self.score      = 0
        self._build_level(seed)
        self.status = GameStatus.PLAYING

    def next_level(self) -> None:
        """Called when the player reaches the exit."""
        # Bonus for remaining time
        remaining = max(0, self.time_remaining())
        self.score += self.difficulty.score_bonus + remaining * 10

        if self.level >= MAX_LEVELS:
            self.status = GameStatus.WIN
            self._update_high_score()
        else:
            self.level += 1
            self._build_level()
            self.status = GameStatus.PLAYING

    def move_player(self, direction: Direction) -> bool:
        """
        Attempt to move the player one cell in the given direction.
        Returns True if the move succeeded.
        """
        if self.status != GameStatus.PLAYING:
            return False

        dir_map: dict[Direction, tuple[Wall, int, int]] = {
            Direction.UP:    (Wall.NORTH, -1,  0),
            Direction.DOWN:  (Wall.SOUTH,  1,  0),
            Direction.LEFT:  (Wall.WEST,   0, -1),
            Direction.RIGHT: (Wall.EAST,   0,  1),
        }
        wall, dr, dc = dir_map[direction]
        cell = self.maze.cell(self.player.row, self.player.col)  # type: ignore[union-attr]

        if cell.has_wall(wall):
            return False   # blocked

        self.player.move(dr, dc)
        self.score = max(0, self.score - self.difficulty.score_per_step)

        if self.player.position() == self.maze.end:  # type: ignore[union-attr]
            self.status = GameStatus.LEVEL_CLEAR
            self._update_high_score()

        return True

    def toggle_pause(self) -> None:
        if self.status == GameStatus.PLAYING:
            self._pause_time = time.monotonic()
            self.status = GameStatus.PAUSED
        elif self.status == GameStatus.PAUSED:
            paused_duration = time.monotonic() - self._pause_time
            self._start_time += paused_duration   # shift start forward
            self.status = GameStatus.PLAYING

    def restart_level(self) -> None:
        self._build_level()
        self.status = GameStatus.PLAYING

    def back_to_menu(self) -> None:
        self.status = GameStatus.MENU

    # ------------------------------------------------------------------
    # Time helpers
    # ------------------------------------------------------------------

    def elapsed_seconds(self) -> float:
        if self.status in (GameStatus.PLAYING,):
            return time.monotonic() - self._start_time
        return self._elapsed

    def time_remaining(self) -> float:
        if self.difficulty.time_limit == 0:
            return float("inf")
        remaining = self.difficulty.time_limit - self.elapsed_seconds()
        return max(0.0, remaining)

    def is_time_up(self) -> bool:
        if self.difficulty.time_limit == 0:
            return False
        return self.elapsed_seconds() >= self.difficulty.time_limit

    def update(self) -> None:
        """Called every frame to perform tick-based checks."""
        if self.status == GameStatus.PLAYING and self.is_time_up():
            self._elapsed = self.elapsed_seconds()
            self.status   = GameStatus.GAME_OVER
            self._update_high_score()

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.SAVE_FILE), exist_ok=True)
        data = {
            "high_score": self.high_score,
            "difficulty": next(
                k for k, v in DIFFICULTIES.items() if v == self.difficulty
            ),
            "level":  self.level,
            "score":  self.score,
            "player": asdict(self.player),
            "maze":   self.maze.to_dict() if self.maze else None,
            "elapsed": self.elapsed_seconds(),
        }
        with open(self.SAVE_FILE, "w") as fh:
            json.dump(data, fh, indent=2)

    def load(self) -> bool:
        if not os.path.exists(self.SAVE_FILE):
            return False
        try:
            with open(self.SAVE_FILE) as fh:
                data = json.load(fh)
            self.high_score = data.get("high_score", 0)
            self.difficulty = DIFFICULTIES[data.get("difficulty", "easy")]
            self.level      = data.get("level", 1)
            self.score      = data.get("score", 0)
            p               = data.get("player", {})
            self.player     = Player(p.get("row", 0), p.get("col", 0), p.get("steps", 0))
            maze_data       = data.get("maze")
            self.maze       = MazeGrid.from_dict(maze_data) if maze_data else None
            self._elapsed   = data.get("elapsed", 0.0)
            self._start_time = time.monotonic() - self._elapsed
            self.status     = GameStatus.PLAYING
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_level(self, seed: Optional[int] = None) -> None:
        prof = self.difficulty
        # Grow the maze slightly each level
        extra = (self.level - 1) * 2
        rows = prof.maze_rows + extra
        cols = prof.maze_cols + extra
        # Keep odd dimensions for nice maze aesthetics
        if rows % 2 == 0: rows += 1
        if cols % 2 == 0: cols += 1

        level_seed = seed if seed is not None else (self.level * 997 + hash(prof.name)) % (2**31)
        self.maze = create_maze(rows, cols, algorithm=prof.algorithm, seed=level_seed)
        self.player.reset(*self.maze.start)
        self._start_time = time.monotonic()
        self._pause_time = 0.0
        self._elapsed    = 0.0

    def _update_high_score(self) -> None:
        if self.score > self.high_score:
            self.high_score = self.score
            self.save()

    def _load_high_score(self) -> None:
        if os.path.exists(self.SAVE_FILE):
            try:
                with open(self.SAVE_FILE) as fh:
                    data = json.load(fh)
                self.high_score = data.get("high_score", 0)
            except Exception:
                self.high_score = 0
