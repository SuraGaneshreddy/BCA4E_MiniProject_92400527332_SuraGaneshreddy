"""
score_manager.py
================
Backend Module 5 — Score & Leaderboard Management
Tracks per-difficulty high-scores, time records, and maintains
a top-10 leaderboard persisted to JSON.
Compatible with Python 3.10.11
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict, field
from datetime import datetime
from typing import Optional


LEADERBOARD_FILE = os.path.join(
    os.path.dirname(__file__), "..", "assets", "leaderboard.json"
)
MAX_ENTRIES_PER_DIFFICULTY = 10


# ======================================================================
# Data Classes
# ======================================================================

@dataclass(order=True)
class LeaderboardEntry:
    score:      int
    player:     str
    difficulty: str
    level:      int
    steps:      int
    time_sec:   float
    date:       str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "LeaderboardEntry":
        return cls(**d)


# ======================================================================
# ScoreManager
# ======================================================================

class ScoreManager:
    """
    Manages per-game scoring and a persistent leaderboard.

    Scoring Formula
    ---------------
    base  = difficulty_bonus + (steps_taken × step_score)
    time  = max(0, time_limit - elapsed) × 10
    level = (level_reached - 1) × 200
    total = base + time + level
    """

    STEP_DEDUCTION   = 1   # per move penalty (applied live in game_state)
    TIME_BONUS_RATE  = 10  # points per remaining second

    # Difficulty multiplier for final score display
    DIFFICULTY_MULTIPLIER: dict[str, float] = {
        "easy":   1.0,
        "medium": 1.5,
        "hard":   2.0,
        "insane": 3.0,
    }

    def __init__(self) -> None:
        self._board: dict[str, list[LeaderboardEntry]] = {
            d: [] for d in ("easy", "medium", "hard", "insane")
        }
        self._load()

    # ------------------------------------------------------------------
    # Score calculation
    # ------------------------------------------------------------------

    def calculate_score(
        self,
        difficulty:   str,
        level:        int,
        steps:        int,
        elapsed_sec:  float,
        time_limit:   int,
        base_bonus:   int,
    ) -> int:
        remaining  = max(0.0, time_limit - elapsed_sec) if time_limit else 0.0
        time_bonus = int(remaining * self.TIME_BONUS_RATE)
        level_bonus = (level - 1) * 200
        raw = base_bonus + time_bonus + level_bonus
        multiplier = self.DIFFICULTY_MULTIPLIER.get(difficulty, 1.0)
        return max(0, int(raw * multiplier))

    # ------------------------------------------------------------------
    # Leaderboard management
    # ------------------------------------------------------------------

    def add_entry(self, entry: LeaderboardEntry) -> int:
        """
        Add an entry to the leaderboard.
        Returns the rank (1-based) achieved, or -1 if not in top-10.
        """
        diff = entry.difficulty
        board = self._board.get(diff, [])
        board.append(entry)
        board.sort(key=lambda e: e.score, reverse=True)
        board = board[:MAX_ENTRIES_PER_DIFFICULTY]
        self._board[diff] = board
        self._save()

        try:
            return board.index(entry) + 1
        except ValueError:
            return -1

    def top_scores(self, difficulty: str, n: int = 5) -> list[LeaderboardEntry]:
        return self._board.get(difficulty, [])[:n]

    def global_high_score(self) -> int:
        best = 0
        for entries in self._board.values():
            if entries:
                best = max(best, entries[0].score)
        return best

    def personal_best(self, difficulty: str) -> Optional[LeaderboardEntry]:
        board = self._board.get(difficulty, [])
        return board[0] if board else None

    def rank_of_score(self, difficulty: str, score: int) -> int:
        """Returns the 1-based rank this score would achieve (up to MAX+1)."""
        board = self._board.get(difficulty, [])
        for i, entry in enumerate(board):
            if score >= entry.score:
                return i + 1
        return len(board) + 1

    def clear_leaderboard(self, difficulty: Optional[str] = None) -> None:
        if difficulty:
            self._board[difficulty] = []
        else:
            for k in self._board:
                self._board[k] = []
        self._save()

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def _save(self) -> None:
        os.makedirs(os.path.dirname(LEADERBOARD_FILE), exist_ok=True)
        data = {
            diff: [e.to_dict() for e in entries]
            for diff, entries in self._board.items()
        }
        with open(LEADERBOARD_FILE, "w") as fh:
            json.dump(data, fh, indent=2)

    def _load(self) -> None:
        if not os.path.exists(LEADERBOARD_FILE):
            return
        try:
            with open(LEADERBOARD_FILE) as fh:
                data = json.load(fh)
            for diff, entries in data.items():
                if diff in self._board:
                    self._board[diff] = [
                        LeaderboardEntry.from_dict(e) for e in entries
                    ]
        except Exception:
            pass   # corrupt file → start fresh


# ======================================================================
# Singleton accessor
# ======================================================================

_instance: Optional[ScoreManager] = None

def get_score_manager() -> ScoreManager:
    global _instance
    if _instance is None:
        _instance = ScoreManager()
    return _instance
