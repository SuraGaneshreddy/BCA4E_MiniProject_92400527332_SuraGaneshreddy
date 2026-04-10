"""
event_handler.py
================
Backend Module 4 — Input & Event Processing
Translates raw pygame events into game-logic actions,
decoupling the frontend from the game state machine.
Compatible with Python 3.10.11
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional
import pygame

from backend.game_state import GameState, GameStatus, Direction


# ======================================================================
# Action Types
# ======================================================================

@dataclass(frozen=True)
class MoveAction:
    direction: Direction

@dataclass(frozen=True)
class MenuAction:
    action: str   # "new_game", "resume", "quit", "difficulty_easy", …

@dataclass(frozen=True)
class HintAction:
    pass

@dataclass(frozen=True)
class QuitAction:
    pass

@dataclass(frozen=True)
class RestartAction:
    pass

@dataclass(frozen=True)
class PauseAction:
    pass

@dataclass(frozen=True)
class NextLevelAction:
    pass

Action = MoveAction | MenuAction | HintAction | QuitAction | RestartAction | PauseAction | NextLevelAction


# ======================================================================
# Key Mapping
# ======================================================================

_KEY_DIRECTION: dict[int, Direction] = {
    pygame.K_UP:    Direction.UP,
    pygame.K_w:     Direction.UP,
    pygame.K_DOWN:  Direction.DOWN,
    pygame.K_s:     Direction.DOWN,
    pygame.K_LEFT:  Direction.LEFT,
    pygame.K_a:     Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT,
    pygame.K_d:     Direction.RIGHT,
}


# ======================================================================
# EventHandler
# ======================================================================

class EventHandler:
    """
    Processes a list of pygame.Event objects and translates them into
    high-level Action objects that are then dispatched to the GameState.

    Usage
    -----
    handler = EventHandler(game_state)
    # inside game loop:
    actions = handler.process(pygame.event.get())
    """

    def __init__(self, state: GameState) -> None:
        self.state = state
        self._hint_requested: bool = False
        self._show_solution: bool  = False
        self._listeners: list[Callable[[Action], None]] = []

        # Key-repeat for smooth movement
        pygame.key.set_repeat(200, 60)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_listener(self, fn: Callable[[Action], None]) -> None:
        """Register a callback invoked for every dispatched action."""
        self._listeners.append(fn)

    def process(self, events: list[pygame.event.Event]) -> list[Action]:
        """
        Convert pygame events → Actions, apply them to game state,
        and return the full list of actions generated this frame.
        """
        actions: list[Action] = []

        for event in events:
            action = self._translate(event)
            if action is not None:
                actions.append(action)

        # Apply actions
        for action in actions:
            self._dispatch(action)
            for listener in self._listeners:
                listener(action)

        return actions

    @property
    def hint_requested(self) -> bool:
        return self._hint_requested

    @property
    def show_solution(self) -> bool:
        return self._show_solution

    def consume_hint(self) -> bool:
        """Returns True and clears the flag if a hint was requested this frame."""
        v = self._hint_requested
        self._hint_requested = False
        return v

    # ------------------------------------------------------------------
    # Translation
    # ------------------------------------------------------------------

    def _translate(self, event: pygame.event.Event) -> Optional[Action]:
        if event.type == pygame.QUIT:
            return QuitAction()

        if event.type == pygame.KEYDOWN:
            return self._translate_keydown(event.key)

        return None

    def _translate_keydown(self, key: int) -> Optional[Action]:
        status = self.state.status

        # Quit
        if key in (pygame.K_ESCAPE,):
            if status in (GameStatus.PLAYING, GameStatus.PAUSED):
                return PauseAction()
            return MenuAction("quit")

        # Movement
        if key in _KEY_DIRECTION and status == GameStatus.PLAYING:
            return MoveAction(_KEY_DIRECTION[key])

        # Pause
        if key == pygame.K_p and status in (GameStatus.PLAYING, GameStatus.PAUSED):
            return PauseAction()

        # Restart
        if key == pygame.K_r and status in (GameStatus.PLAYING, GameStatus.PAUSED, GameStatus.GAME_OVER):
            return RestartAction()

        # Hint toggle
        if key == pygame.K_h and status == GameStatus.PLAYING:
            return HintAction()

        # Solution toggle
        if key == pygame.K_F1 and status == GameStatus.PLAYING:
            self._show_solution = not self._show_solution
            return HintAction()

        # Advance from level-clear / win screen
        if key in (pygame.K_RETURN, pygame.K_SPACE):
            if status == GameStatus.LEVEL_CLEAR:
                return NextLevelAction()
            if status in (GameStatus.WIN, GameStatus.GAME_OVER):
                return MenuAction("main_menu")

        return None

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def _dispatch(self, action: Action) -> None:
        state = self.state

        match action:
            case MoveAction(direction=d):
                state.move_player(d)

            case PauseAction():
                state.toggle_pause()

            case RestartAction():
                state.restart_level()

            case HintAction():
                self._hint_requested = True

            case NextLevelAction():
                state.next_level()

            case MenuAction(action=a):
                if a == "main_menu":
                    state.back_to_menu()
                elif a.startswith("difficulty_"):
                    diff = a.split("_", 1)[1]
                    state.new_game(diff)
                elif a == "quit":
                    # Frontend handles actual quit
                    pass

            case QuitAction():
                pass   # frontend handles sys.exit()
