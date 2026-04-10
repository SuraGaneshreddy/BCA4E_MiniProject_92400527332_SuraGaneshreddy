"""
renderer.py
===========
Frontend Module 1 — Pygame Renderer
Draws the maze, player, HUD, particles, and all game screens.
Compatible with Python 3.10.11
"""

from __future__ import annotations

import math
import random
from typing import Optional

import pygame

from backend.game_state  import GameState, GameStatus, DifficultyProfile, DIFFICULTIES
from backend.pathfinder  import Pathfinder
from frontend.theme      import Theme, get_theme


# ======================================================================
# Particle Effect
# ======================================================================

class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size")

    def __init__(self, x: float, y: float, color: tuple[int,int,int]) -> None:
        self.x = x
        self.y = y
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(1, 4)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.max_life = random.randint(20, 50)
        self.life = self.max_life
        self.color = color
        self.size = random.randint(2, 6)

    def update(self) -> None:
        self.x  += self.vx
        self.y  += self.vy
        self.vy += 0.15   # gravity
        self.life -= 1

    @property
    def alive(self) -> bool:
        return self.life > 0

    def draw(self, surface: pygame.Surface) -> None:
        alpha = int(255 * self.life / self.max_life)
        r, g, b = self.color
        color = (min(255, r), min(255, g), min(255, b), alpha)
        s = pygame.Surface((self.size * 2, self.size * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, color, (self.size, self.size), self.size)
        surface.blit(s, (int(self.x) - self.size, int(self.y) - self.size))


# ======================================================================
# Renderer
# ======================================================================

class Renderer:
    """
    Stateless-ish renderer: receives the GameState and draws the current frame.
    """

    HUD_HEIGHT  = 60
    MIN_CELL    = 8
    MAX_CELL    = 40

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen  = screen
        self.theme   = get_theme()
        self._font_l = pygame.font.SysFont("consolas", 32, bold=True)
        self._font_m = pygame.font.SysFont("consolas", 22)
        self._font_s = pygame.font.SysFont("consolas", 16)
        self._particles: list[Particle] = []
        self._pathfinder: Optional[Pathfinder] = None
        self._hint_path:  Optional[list[tuple[int,int]]] = None
        self._show_solution: bool = False
        self._player_anim_t: float = 0.0
        self._cell_px: int = 20
        self._maze_surf: Optional[pygame.Surface] = None
        self._maze_dirty: bool = True

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def set_state(self, state: GameState) -> None:
        """Call when the maze changes so the cached surface is rebuilt."""
        self._pathfinder = Pathfinder(state.maze) if state.maze else None
        self._maze_dirty = True
        self._hint_path  = None
        self._particles.clear()

    def request_hint(self, state: GameState) -> None:
        if state.maze and self._pathfinder:
            self._hint_path = self._pathfinder.solve(
                state.player.position(), state.maze.end
            )

    def toggle_solution(self) -> None:
        self._show_solution = not self._show_solution

    def spawn_particles(
        self,
        x: float, y: float,
        color: tuple[int,int,int],
        count: int = 20,
    ) -> None:
        for _ in range(count):
            self._particles.append(Particle(x, y, color))

    def update(self) -> None:
        self._player_anim_t += 0.07
        self._particles = [p for p in self._particles if p.alive]
        for p in self._particles:
            p.update()

    def render(self, state: GameState, show_hint: bool = False, show_solution: bool = False) -> None:
        self.screen.fill(self.theme.bg)

        match state.status:
            case GameStatus.MENU:
                self._draw_menu(state)
            case GameStatus.PLAYING | GameStatus.PAUSED:
                self._draw_game(state, show_hint, show_solution)
                if state.status == GameStatus.PAUSED:
                    self._draw_pause_overlay()
            case GameStatus.LEVEL_CLEAR:
                self._draw_game(state, False, False)
                self._draw_level_clear(state)
            case GameStatus.GAME_OVER:
                self._draw_game(state, False, False)
                self._draw_game_over(state)
            case GameStatus.WIN:
                self._draw_win(state)

        pygame.display.flip()

    # ------------------------------------------------------------------
    # Menu
    # ------------------------------------------------------------------

    def _draw_menu(self, state: GameState) -> None:
        t = self.theme
        W, H = self.screen.get_size()

        # Animated background grid
        self._draw_bg_grid(W, H)

        # Title
        self._draw_centered_text("🧩 MAZE RUNNER", self._font_l, t.accent, W // 2, 120)
        self._draw_centered_text("PROFESSIONAL EDITION", self._font_s, t.wall, W // 2, 160)

        # High score
        self._draw_centered_text(
            f"HIGH SCORE: {state.high_score}",
            self._font_m, t.gold, W // 2, 210,
        )

        # Difficulty buttons
        y = 280
        for key, prof in DIFFICULTIES.items():
            rect = pygame.Rect(W // 2 - 130, y, 260, 44)
            colour = t.accent if key == self._selected_difficulty(state) else t.wall
            pygame.draw.rect(self.screen, colour, rect, border_radius=8)
            pygame.draw.rect(self.screen, t.outline, rect, 2, border_radius=8)
            label = f"{prof.name}  {prof.maze_rows}×{prof.maze_cols}"
            self._draw_centered_text(label, self._font_m, t.text, W // 2, y + 22)
            y += 56

        # Start hint
        self._draw_centered_text(
            "Click a difficulty to start  |  H = hint  |  F1 = solution  |  ESC = pause",
            self._font_s, t.dim, W // 2, H - 40,
        )

    def _selected_difficulty(self, state: GameState) -> str:
        for k, v in DIFFICULTIES.items():
            if v == state.difficulty:
                return k
        return "easy"

    # ------------------------------------------------------------------
    # Game
    # ------------------------------------------------------------------

    def _draw_game(
        self,
        state:         GameState,
        show_hint:     bool,
        show_solution: bool,
    ) -> None:
        if state.maze is None:
            return

        W, H = self.screen.get_size()
        maze = state.maze
        t    = self.theme

        # Compute cell pixel size
        available_h = H - self.HUD_HEIGHT
        cell_px = min(
            available_h // maze.rows,
            W // maze.cols,
            self.MAX_CELL,
        )
        cell_px = max(cell_px, self.MIN_CELL)
        self._cell_px = cell_px

        maze_w = maze.cols * cell_px
        maze_h = maze.rows * cell_px
        off_x  = (W - maze_w) // 2
        off_y  = self.HUD_HEIGHT + (available_h - maze_h) // 2

        # Rebuild cached maze surface if needed
        if self._maze_dirty or self._maze_surf is None:
            self._maze_surf = self._build_maze_surface(maze, cell_px, t)
            self._maze_dirty = False

        self.screen.blit(self._maze_surf, (off_x, off_y))

        # Hint / solution overlay
        path_to_draw: Optional[list[tuple[int,int]]] = None
        if show_solution and self._pathfinder:
            path_to_draw = self._pathfinder.solution_path()
        elif show_hint and self._hint_path:
            path_to_draw = self._hint_path

        if path_to_draw:
            self._draw_path_overlay(path_to_draw, cell_px, off_x, off_y, t)

        # End marker
        er, ec = maze.end
        ex = off_x + ec * cell_px + cell_px // 2
        ey = off_y + er * cell_px + cell_px // 2
        pygame.draw.circle(self.screen, t.gold, (ex, ey), max(4, cell_px // 3))

        # Player
        pr, pc = state.player.position()
        px = off_x + pc * cell_px + cell_px // 2
        py = off_y + pr * cell_px + cell_px // 2
        bob = int(math.sin(self._player_anim_t) * 2)
        radius = max(4, cell_px // 3)
        pygame.draw.circle(self.screen, t.player, (px, py + bob), radius)
        pygame.draw.circle(self.screen, t.player_outline, (px, py + bob), radius, 2)

        # Particles
        for p in self._particles:
            p.draw(self.screen)

        # HUD
        self._draw_hud(state, t, W)

    def _build_maze_surface(
        self, maze: "MazeGrid", cell_px: int, t: "Theme"
    ) -> pygame.Surface:
        from backend.maze_generator import Wall
        rows, cols = maze.rows, maze.cols
        surf = pygame.Surface((cols * cell_px, rows * cell_px))
        surf.fill(t.floor)

        wall_color = t.wall
        lw = max(1, cell_px // 8)   # line width

        for row in maze._grid:
            for cell in row:
                r, c = cell.row, cell.col
                x0 = c * cell_px
                y0 = r * cell_px
                x1 = x0 + cell_px
                y1 = y0 + cell_px

                if cell.has_wall(Wall.NORTH):
                    pygame.draw.line(surf, wall_color, (x0, y0), (x1, y0), lw)
                if cell.has_wall(Wall.SOUTH):
                    pygame.draw.line(surf, wall_color, (x0, y1), (x1, y1), lw)
                if cell.has_wall(Wall.WEST):
                    pygame.draw.line(surf, wall_color, (x0, y0), (x0, y1), lw)
                if cell.has_wall(Wall.EAST):
                    pygame.draw.line(surf, wall_color, (x1, y0), (x1, y1), lw)

        # Start marker
        sr, sc = maze.start
        pygame.draw.rect(surf, t.start_color,
                         (sc * cell_px + 2, sr * cell_px + 2, cell_px - 4, cell_px - 4),
                         border_radius=2)

        return surf

    def _draw_path_overlay(
        self,
        path:    list[tuple[int,int]],
        cell_px: int,
        off_x:   int,
        off_y:   int,
        t:       "Theme",
    ) -> None:
        for i, (r, c) in enumerate(path):
            alpha = 180 if i > 0 else 255
            rect  = pygame.Rect(
                off_x + c * cell_px + cell_px // 4,
                off_y + r * cell_px + cell_px // 4,
                cell_px // 2,
                cell_px // 2,
            )
            s = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
            s.fill((*t.hint_color, alpha))
            self.screen.blit(s, rect.topleft)

    # ------------------------------------------------------------------
    # HUD
    # ------------------------------------------------------------------

    def _draw_hud(self, state: GameState, t: "Theme", W: int) -> None:
        # Background bar
        pygame.draw.rect(self.screen, t.hud_bg, (0, 0, W, self.HUD_HEIGHT))
        pygame.draw.line(self.screen, t.outline, (0, self.HUD_HEIGHT), (W, self.HUD_HEIGHT), 2)

        margin = 12
        y_mid  = self.HUD_HEIGHT // 2

        # Level
        self._draw_text(f"LVL {state.level}", self._font_m, t.accent, margin, y_mid - 10)

        # Score
        self._draw_text(f"SCORE: {state.score}", self._font_m, t.text, margin + 90, y_mid - 10)

        # Timer
        remaining = state.time_remaining()
        if remaining == float("inf"):
            timer_str = "∞"
            timer_color = t.text
        else:
            secs = int(remaining)
            timer_str = f"{secs // 60:02d}:{secs % 60:02d}"
            timer_color = t.danger if remaining < 15 else t.text

        tw = self._font_m.size(timer_str)[0]
        self._draw_text(timer_str, self._font_m, timer_color, W // 2 - tw // 2, y_mid - 10)

        # Steps
        self._draw_text(f"STEPS: {state.player.steps}", self._font_m, t.dim, W - 160, y_mid - 10)

        # Difficulty
        diff_name = state.difficulty.name
        dw = self._font_s.size(diff_name)[0]
        self._draw_text(diff_name, self._font_s, t.wall, W - dw - margin, y_mid + 10)

    # ------------------------------------------------------------------
    # Overlay screens
    # ------------------------------------------------------------------

    def _draw_pause_overlay(self) -> None:
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        self.screen.blit(overlay, (0, 0))
        W, H = self.screen.get_size()
        self._draw_centered_text("PAUSED", self._font_l, self.theme.accent, W//2, H//2 - 30)
        self._draw_centered_text("P / ESC  to resume   R  to restart", self._font_s, self.theme.text, W//2, H//2 + 20)

    def _draw_level_clear(self, state: GameState) -> None:
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))
        W, H = self.screen.get_size()
        t = self.theme
        self._draw_centered_text(f"LEVEL {state.level} CLEAR!", self._font_l, t.gold, W//2, H//2 - 50)
        self._draw_centered_text(f"Score: {state.score}", self._font_m, t.text, W//2, H//2)
        self._draw_centered_text("Press ENTER or SPACE to continue", self._font_s, t.dim, W//2, H//2 + 45)

    def _draw_game_over(self, state: GameState) -> None:
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))
        W, H = self.screen.get_size()
        t = self.theme
        self._draw_centered_text("TIME'S UP!", self._font_l, t.danger, W//2, H//2 - 60)
        self._draw_centered_text(f"Score: {state.score}", self._font_m, t.text, W//2, H//2 - 10)
        self._draw_centered_text(f"High Score: {state.high_score}", self._font_m, t.gold, W//2, H//2 + 30)
        self._draw_centered_text("ENTER = menu   R = retry", self._font_s, t.dim, W//2, H//2 + 70)

    def _draw_win(self, state: GameState) -> None:
        W, H = self.screen.get_size()
        self._draw_bg_grid(W, H)
        t = self.theme
        self._draw_centered_text("🏆 YOU WIN! 🏆", self._font_l, t.gold, W//2, H//2 - 80)
        self._draw_centered_text(f"Final Score: {state.score}", self._font_m, t.text, W//2, H//2 - 20)
        self._draw_centered_text(f"High Score: {state.high_score}", self._font_m, t.gold, W//2, H//2 + 25)
        self._draw_centered_text("Press ENTER for menu", self._font_s, t.dim, W//2, H//2 + 70)

    # ------------------------------------------------------------------
    # Background grid decoration
    # ------------------------------------------------------------------

    def _draw_bg_grid(self, W: int, H: int) -> None:
        step = 32
        t = self.theme
        for x in range(0, W, step):
            pygame.draw.line(self.screen, t.grid_line, (x, 0), (x, H))
        for y in range(0, H, step):
            pygame.draw.line(self.screen, t.grid_line, (0, y), (W, y))

    # ------------------------------------------------------------------
    # Text helpers
    # ------------------------------------------------------------------

    def _draw_text(
        self,
        text:   str,
        font:   pygame.font.Font,
        color:  tuple[int,int,int],
        x:      int,
        y:      int,
    ) -> None:
        surf = font.render(text, True, color)
        self.screen.blit(surf, (x, y))

    def _draw_centered_text(
        self,
        text:   str,
        font:   pygame.font.Font,
        color:  tuple[int,int,int],
        cx:     int,
        cy:     int,
    ) -> None:
        surf = font.render(text, True, color)
        rect = surf.get_rect(center=(cx, cy))
        self.screen.blit(surf, rect)
