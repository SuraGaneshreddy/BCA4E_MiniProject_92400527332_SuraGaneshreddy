"""
pathfinder.py
=============
Backend Module 3 — Pathfinding & Hint System
Implements BFS to find the shortest path from any cell to the exit.
Used for the in-game hint overlay and solution display.
Compatible with Python 3.10.11
"""

from __future__ import annotations

from collections import deque
from typing import Optional

from backend.maze_generator import MazeGrid, Wall, DELTA, OPPOSITE


PathType = list[tuple[int, int]]   # ordered list of (row, col) cells


class Pathfinder:
    """
    BFS-based solver for a MazeGrid.

    Usage
    -----
    pf = Pathfinder(maze_grid)
    path = pf.solve(start=(0, 0), end=(rows-1, cols-1))
    next_step = pf.hint(player_pos, end)
    """

    def __init__(self, grid: MazeGrid) -> None:
        self.grid = grid
        self._cache: dict[tuple[tuple[int,int], tuple[int,int]], Optional[PathType]] = {}

    def solve(
        self,
        start: tuple[int, int],
        end: tuple[int, int],
    ) -> Optional[PathType]:
        """
        Return the shortest path from *start* to *end* as a list of (row, col)
        tuples (inclusive of both endpoints), or None if no path exists.
        """
        cache_key = (start, end)
        if cache_key in self._cache:
            return self._cache[cache_key]

        # BFS
        visited: dict[tuple[int, int], Optional[tuple[int, int]]] = {start: None}
        queue: deque[tuple[int, int]] = deque([start])

        while queue:
            current = queue.popleft()
            if current == end:
                path = self._reconstruct(visited, end)
                self._cache[cache_key] = path
                return path

            r, c = current
            cell = self.grid.cell(r, c)
            for direction, (dr, dc) in DELTA.items():
                if cell.has_wall(direction):
                    continue
                nr, nc = r + dr, c + dc
                # bounds check — open border walls lead outside the grid
                if not (0 <= nr < self.grid.rows and 0 <= nc < self.grid.cols):
                    continue
                neighbour = (nr, nc)
                if neighbour not in visited:
                    visited[neighbour] = current
                    queue.append(neighbour)

        self._cache[cache_key] = None
        return None

    def hint(
        self,
        player_pos: tuple[int, int],
        end: tuple[int, int],
    ) -> Optional[tuple[int, int]]:
        """
        Return the *next* cell on the shortest path from player_pos to end,
        or None if already at end or no path exists.
        """
        if player_pos == end:
            return None
        path = self.solve(player_pos, end)
        if path and len(path) > 1:
            return path[1]
        return None

    def solution_path(self, grid: Optional[MazeGrid] = None) -> Optional[PathType]:
        """Convenience: full solution from maze start to maze end."""
        g = grid or self.grid
        return self.solve(g.start, g.end)

    def distance(
        self,
        start: tuple[int, int],
        end: tuple[int, int],
    ) -> int:
        """Return the number of steps on the shortest path (0 if same cell, -1 if none)."""
        path = self.solve(start, end)
        if path is None:
            return -1
        return len(path) - 1

    def invalidate_cache(self) -> None:
        """Call when the maze changes."""
        self._cache.clear()

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    @staticmethod
    def _reconstruct(
        came_from: dict[tuple[int, int], Optional[tuple[int, int]]],
        end: tuple[int, int],
    ) -> PathType:
        path: PathType = []
        current: Optional[tuple[int, int]] = end
        while current is not None:
            path.append(current)
            current = came_from[current]
        path.reverse()
        return path


# ======================================================================
# Flood-fill dead-end analysis (used to colour dead-end cells in UI)
# ======================================================================

def dead_end_cells(grid: MazeGrid) -> set[tuple[int, int]]:
    """
    Return the set of (row, col) cells that are dead-ends
    (only one open passage leading in/out).
    Excludes the start and end cells.
    """
    dead: set[tuple[int, int]] = set()
    for row in grid._grid:
        for cell in row:
            pos = (cell.row, cell.col)
            if pos in (grid.start, grid.end):
                continue
            open_passages = sum(
                1 for d in (Wall.NORTH, Wall.SOUTH, Wall.EAST, Wall.WEST)
                if not cell.has_wall(d)
            )
            if open_passages == 1:
                dead.add(pos)
    return dead
