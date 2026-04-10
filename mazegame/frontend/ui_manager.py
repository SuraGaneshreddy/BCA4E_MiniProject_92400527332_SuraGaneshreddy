"""
ui_manager.py
=============
Frontend Module 3 — UI Component & Menu Manager
Handles menu navigation, difficulty selection, leaderboard overlay,
and mouse-click event dispatch.
Compatible with Python 3.10.11
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Callable

import pygame

from backend.game_state  import GameState, GameStatus, DIFFICULTIES
from backend.score_manager import get_score_manager
from frontend.theme      import get_theme, next_theme, current_theme_name


# ======================================================================
# Button widget
# ======================================================================

@dataclass
class Button:
    rect:     pygame.Rect
    label:    str
    action:   str
    tag:      str = ""   # optional metadata (e.g. difficulty key)

    def draw(self, surface: pygame.Surface, hovered: bool = False) -> None:
        t = get_theme()
        color  = t.accent if hovered else t.wall
        border = t.outline
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, 2, border_radius=8)
        font = pygame.font.SysFont("consolas", 20, bold=hovered)
        text = font.render(self.label, True, t.text)
        tr   = text.get_rect(center=self.rect.center)
        surface.blit(text, tr)

    def is_hovered(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)


# ======================================================================
# UIManager
# ======================================================================

class UIManager:
    """
    Manages all interactive UI elements.
    Call `handle_event` with mouse events; register callbacks with
    `on_action`.
    """

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen  = screen
        self._buttons: list[Button] = []
        self._mouse_pos: tuple[int,int] = (0, 0)
        self._callbacks: dict[str, Callable[[str], None]] = {}
        self._show_leaderboard: bool = False
        self._font_m = pygame.font.SysFont("consolas", 20)
        self._font_s = pygame.font.SysFont("consolas", 15)
        self._font_l = pygame.font.SysFont("consolas", 28, bold=True)

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def on_action(self, action: str, fn: Callable[[str], None]) -> None:
        self._callbacks[action] = fn

    def rebuild_menu(self, state: GameState) -> None:
        """Re-create buttons to match current screen resolution."""
        self._buttons.clear()
        W, H = self.screen.get_size()

        if state.status == GameStatus.MENU:
            self._build_main_menu(W, H)

    def handle_event(self, event: pygame.event.Event, state: GameState) -> bool:
        """
        Process a single event.
        Returns True if the event was consumed.
        """
        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            return False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self._handle_click(event.pos, state)

        if event.type == pygame.KEYDOWN:
            return self._handle_key(event.key, state)

        return False

    def draw_ui_overlay(self, state: GameState) -> None:
        """Draw buttons and overlays on top of the game frame."""
        W, H = self.screen.get_size()

        if state.status == GameStatus.MENU:
            self._draw_buttons()
            self._draw_theme_button(W, H)
            self._draw_controls_help(W, H)

        if self._show_leaderboard:
            self._draw_leaderboard_overlay(W, H, state)

    # ------------------------------------------------------------------
    # Private — button building
    # ------------------------------------------------------------------

    def _build_main_menu(self, W: int, H: int) -> None:
        y = 280
        for key, prof in DIFFICULTIES.items():
            rect = pygame.Rect(W // 2 - 140, y, 280, 44)
            label = f"{prof.name}  ({prof.maze_rows}×{prof.maze_cols})"
            self._buttons.append(Button(rect, label, "start_game", tag=key))
            y += 56

        # Theme toggle
        self._buttons.append(Button(
            pygame.Rect(W - 160, H - 50, 150, 34),
            f"Theme: {current_theme_name().title()}", "toggle_theme"
        ))

        # Leaderboard
        self._buttons.append(Button(
            pygame.Rect(10, H - 50, 150, 34),
            "🏆 Scores", "show_leaderboard"
        ))

    # ------------------------------------------------------------------
    # Private — click handling
    # ------------------------------------------------------------------

    def _handle_click(self, pos: tuple[int,int], state: GameState) -> bool:
        for btn in self._buttons:
            if btn.is_hovered(pos):
                self._fire(btn.action, btn.tag or btn.label, state)
                return True
        return False

    def _handle_key(self, key: int, state: GameState) -> bool:
        if key == pygame.K_t and state.status == GameStatus.MENU:
            self._fire("toggle_theme", "", state)
            return True
        if key == pygame.K_l:
            self._show_leaderboard = not self._show_leaderboard
            return True
        return False

    def _fire(self, action: str, tag: str, state: GameState) -> None:
        if action == "start_game":
            state.new_game(tag)
            self._buttons.clear()
            if action in self._callbacks:
                self._callbacks[action](tag)
        elif action == "toggle_theme":
            new_name = next_theme()
            # Rebuild theme button label
            for btn in self._buttons:
                if btn.action == "toggle_theme":
                    # Replace button with updated label
                    idx = self._buttons.index(btn)
                    self._buttons[idx] = Button(
                        btn.rect,
                        f"Theme: {new_name.title()}",
                        "toggle_theme",
                    )
                    break
        elif action == "show_leaderboard":
            self._show_leaderboard = not self._show_leaderboard

        if action in self._callbacks:
            self._callbacks[action](tag)

    # ------------------------------------------------------------------
    # Private — drawing
    # ------------------------------------------------------------------

    def _draw_buttons(self) -> None:
        for btn in self._buttons:
            btn.draw(self.screen, hovered=btn.is_hovered(self._mouse_pos))

    def _draw_theme_button(self, W: int, H: int) -> None:
        pass   # drawn via _draw_buttons

    def _draw_controls_help(self, W: int, H: int) -> None:
        t = get_theme()
        lines = [
            "Arrow keys / WASD = move",
            "P / ESC = pause   H = hint   F1 = solution",
            "T = theme   L = leaderboard   R = restart",
        ]
        y = H - 120
        for line in lines:
            surf = self._font_s.render(line, True, t.dim)
            rect = surf.get_rect(centerx=W // 2, y=y)
            self.screen.blit(surf, rect)
            y += 20

    def _draw_leaderboard_overlay(self, W: int, H: int, state: GameState) -> None:
        t  = get_theme()
        sm = get_score_manager()

        # Semi-transparent panel
        panel_w, panel_h = min(W - 40, 500), min(H - 60, 420)
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((10, 12, 30, 220))
        self.screen.blit(panel, ((W - panel_w) // 2, (H - panel_h) // 2))

        px = (W - panel_w) // 2 + 20
        py = (H - panel_h) // 2 + 15

        # Title
        title = self._font_l.render("🏆 LEADERBOARD", True, t.gold)
        self.screen.blit(title, (px, py));  py += 40

        for diff_key in ("easy", "medium", "hard", "insane"):
            entries = sm.top_scores(diff_key, 3)
            if not entries:
                continue
            head = self._font_m.render(f"── {diff_key.upper()} ──", True, t.accent)
            self.screen.blit(head, (px, py));  py += 26
            for i, e in enumerate(entries):
                line = f"  {i+1}. {e.score:>6}  {e.player[:8]:<8}  L{e.level}  {e.date[:10]}"
                s = self._font_s.render(line, True, t.text)
                self.screen.blit(s, (px, py));  py += 20
            py += 6
            if py > (H - panel_h) // 2 + panel_h - 40:
                break

        close = self._font_s.render("Press L to close", True, t.dim)
        self.screen.blit(close, (px, (H - panel_h) // 2 + panel_h - 25))
