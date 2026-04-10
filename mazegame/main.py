"""
main.py
=======
Entry Point — Professional Maze Game
Wires backend and frontend together in the main game loop.
Run with:  python main.py
Requires:  Python 3.10.11  |  pygame >= 2.1
"""

from __future__ import annotations

import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(__file__))

import pygame

from backend.game_state   import GameState, GameStatus, DIFFICULTIES
from backend.event_handler import EventHandler, QuitAction, MoveAction, NextLevelAction
from backend.pathfinder    import Pathfinder
from backend.score_manager import get_score_manager, LeaderboardEntry

from frontend.renderer     import Renderer
from frontend.ui_manager   import UIManager
from frontend.audio_manager import AudioManager
from frontend.theme        import set_theme


# ======================================================================
# Constants
# ======================================================================

WINDOW_TITLE  = "🧩 Professional Maze Runner"
WINDOW_W      = 960
WINDOW_H      = 720
TARGET_FPS    = 60

DEFAULT_DIFFICULTY = "easy"
DEFAULT_THEME      = "dark"


# ======================================================================
# MazeGame — top-level controller
# ======================================================================

class MazeGame:
    """
    Top-level game controller.
    Owns the pygame window, the game loop, and all subsystems.
    """

    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(WINDOW_TITLE)

        self.screen  = pygame.display.set_mode(
            (WINDOW_W, WINDOW_H), pygame.RESIZABLE
        )
        self.clock   = pygame.time.Clock()

        # Apply default theme
        set_theme(DEFAULT_THEME)

        # Subsystem instantiation
        self.state         = GameState()
        self.event_handler = EventHandler(self.state)
        self.renderer      = Renderer(self.screen)
        self.ui            = UIManager(self.screen)
        self.audio         = AudioManager()
        self.score_manager = get_score_manager()

        # Event-handler listener for audio/particle feedback
        self.event_handler.add_listener(self._on_action)

        # Build initial menu
        self.ui.rebuild_menu(self.state)

        # State tracking
        self._prev_status    = self.state.status
        self._show_hint      = False
        self._show_solution  = False
        self._player_name    = "Player"

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(TARGET_FPS)

            # 1. Collect events
            events = pygame.event.get()

            # 2. Check for hard quit
            for event in events:
                if event.type == pygame.QUIT:
                    running = False
                    break
                # Window resize
                if event.type == pygame.VIDEORESIZE:
                    self.screen = pygame.display.set_mode(
                        event.size, pygame.RESIZABLE
                    )
                    self.renderer.screen = self.screen
                    self.ui.screen = self.screen
                    self.ui.rebuild_menu(self.state)

            # 3. UI mouse handling (menus, buttons)
            for event in events:
                if self.ui.handle_event(event, self.state):
                    if self.state.status == GameStatus.PLAYING and self._prev_status == GameStatus.MENU:
                        self._on_game_start()

            # 4. Keyboard / game input
            actions = self.event_handler.process(events)

            # Check for quit action
            for action in actions:
                if isinstance(action, QuitAction):
                    if self.state.status == GameStatus.MENU:
                        running = False

            # Check hint toggle
            if self.event_handler.consume_hint():
                self._show_hint = not self._show_hint
                if self._show_hint:
                    self.renderer.request_hint(self.state)
                    self.audio.play("hint")

            self._show_solution = self.event_handler.show_solution

            # 5. Backend tick (timer, status transitions)
            self.state.update()

            # 6. Detect status changes
            self._check_status_transition()

            # 7. Renderer tick (particles, animations)
            self.renderer.update()

            # 8. Draw
            self.renderer.render(
                self.state,
                show_hint     = self._show_hint,
                show_solution = self._show_solution,
            )
            self.ui.draw_ui_overlay(self.state)
            pygame.display.flip()

        self._shutdown()

    # ------------------------------------------------------------------
    # Callbacks
    # ------------------------------------------------------------------

    def _on_action(self, action) -> None:
        """React to backend actions with audio/visual effects."""
        match action:
            case MoveAction():
                # Check if the move actually succeeded by comparing player pos
                self.audio.play("step", volume=0.3)
                self._show_hint = False   # invalidate hint on every move

            case NextLevelAction():
                self.audio.play("clear")
                W, H = self.screen.get_size()
                self.renderer.spawn_particles(W // 2, H // 2, (255, 215, 0), count=40)

    def _on_game_start(self) -> None:
        """Called the frame the game transitions from MENU → PLAYING."""
        self.renderer.set_state(self.state)
        self._show_hint     = False
        self._show_solution = False
        self.audio.play("step", volume=0.2)

    def _check_status_transition(self) -> None:
        current = self.state.status
        prev    = self._prev_status

        if current != prev:
            match current:
                case GameStatus.PLAYING:
                    if prev == GameStatus.MENU:
                        self._on_game_start()
                    elif prev in (GameStatus.LEVEL_CLEAR,):
                        # New level built
                        self.renderer.set_state(self.state)

                case GameStatus.LEVEL_CLEAR:
                    self.audio.play("clear")
                    W, H = self.screen.get_size()
                    self.renderer.spawn_particles(W // 2, H // 2, (255, 215, 0), count=50)
                    self._record_score()

                case GameStatus.WIN:
                    self.audio.play("win")
                    W, H = self.screen.get_size()
                    for _ in range(5):
                        import random
                        self.renderer.spawn_particles(
                            random.randint(100, W - 100),
                            random.randint(100, H - 100),
                            (255, 215, 0), count=20,
                        )
                    self._record_score()

                case GameStatus.GAME_OVER:
                    self.audio.play("over")

                case GameStatus.MENU:
                    self.ui.rebuild_menu(self.state)
                    self._show_hint     = False
                    self._show_solution = False

            self._prev_status = current

    def _record_score(self) -> None:
        s = self.state
        diff_key = next(
            (k for k, v in DIFFICULTIES.items() if v == s.difficulty), "easy"
        )
        entry = LeaderboardEntry(
            score      = s.score,
            player     = self._player_name,
            difficulty = diff_key,
            level      = s.level,
            steps      = s.player.steps,
            time_sec   = s.elapsed_seconds(),
        )
        rank = self.score_manager.add_entry(entry)
        if rank > 0:
            print(f"[ScoreManager] Rank #{rank} achieved on {diff_key}!")

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------

    def _shutdown(self) -> None:
        self.state.save()
        pygame.quit()
        sys.exit(0)


# ======================================================================
# Entry point
# ======================================================================

def main() -> None:
    game = MazeGame()
    game.run()


if __name__ == "__main__":
    main()
