"""
maze_generator.py
=================
Backend Module 1 — Procedural Maze Generation
Generates perfect mazes using Recursive Backtracking (DFS) and Prim's algorithm.
Compatible with Python 3.10.11
"""

from __future__ import annotations
import random
from enum import IntFlag, auto
from typing import Optional


class Wall(IntFlag):
    NONE  = 0
    NORTH = auto()   # 1
    SOUTH = auto()   # 2
    EAST  = auto()   # 4
    WEST  = auto()   # 8
    ALL   = NORTH | SOUTH | EAST | WEST


# Opposite directions helper
OPPOSITE: dict[Wall, Wall] = {
    Wall.NORTH: Wall.SOUTH,
    Wall.SOUTH: Wall.NORTH,
    Wall.EAST:  Wall.WEST,
    Wall.WEST:  Wall.EAST,
}

# Direction → (row_delta, col_delta)
DELTA: dict[Wall, tuple[int, int]] = {
    Wall.NORTH: (-1,  0),
    Wall.SOUTH: ( 1,  0),
    Wall.EAST:  ( 0,  1),
    Wall.WEST:  ( 0, -1),
}


class MazeCell:
    """Represents a single cell in the maze grid."""

    __slots__ = ("row", "col", "walls", "visited")

    def __init__(self, row: int, col: int) -> None:
        self.row: int    = row
        self.col: int    = col
        self.walls: Wall = Wall.ALL      # start with every wall intact
        self.visited: bool = False

    def has_wall(self, direction: Wall) -> bool:
        return bool(self.walls & direction)

    def remove_wall(self, direction: Wall) -> None:
        self.walls &= ~direction

    def __repr__(self) -> str:
        return f"MazeCell(row={self.row}, col={self.col}, walls={self.walls!r})"


class MazeGrid:
    """
    A 2-D grid of MazeCells with utility methods used by generators
    and the game engine.
    """

    def __init__(self, rows: int, cols: int) -> None:
        if rows < 3 or cols < 3:
            raise ValueError("Maze must be at least 3×3")
        self.rows = rows
        self.cols = cols
        self._grid: list[list[MazeCell]] = [
            [MazeCell(r, c) for c in range(cols)] for r in range(rows)
        ]
        # Entry / exit positions (row, col)
        self.start: tuple[int, int] = (0, 0)
        self.end:   tuple[int, int] = (rows - 1, cols - 1)

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------
    def cell(self, row: int, col: int) -> MazeCell:
        return self._grid[row][col]

    def neighbours(self, row: int, col: int) -> list[tuple[Wall, MazeCell]]:
        """Return (direction, neighbour_cell) pairs for valid neighbours."""
        result: list[tuple[Wall, MazeCell]] = []
        for direction, (dr, dc) in DELTA.items():
            nr, nc = row + dr, col + dc
            if 0 <= nr < self.rows and 0 <= nc < self.cols:
                result.append((direction, self._grid[nr][nc]))
        return result

    def unvisited_neighbours(self, row: int, col: int) -> list[tuple[Wall, MazeCell]]:
        return [(d, nb) for d, nb in self.neighbours(row, col) if not nb.visited]

    def carve(self, cell: MazeCell, direction: Wall, neighbour: MazeCell) -> None:
        """Remove the shared wall between cell and neighbour."""
        cell.remove_wall(direction)
        neighbour.remove_wall(OPPOSITE[direction])

    def reset_visited(self) -> None:
        for row in self._grid:
            for cell in row:
                cell.visited = False

    def all_cells(self) -> list[MazeCell]:
        return [cell for row in self._grid for cell in row]

    # ------------------------------------------------------------------
    # Serialisation helpers (used by game_state)
    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "rows":  self.rows,
            "cols":  self.cols,
            "start": list(self.start),
            "end":   list(self.end),
            "cells": [
                {"row": c.row, "col": c.col, "walls": int(c.walls)}
                for row in self._grid for c in row
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MazeGrid":
        grid = cls(data["rows"], data["cols"])
        grid.start = tuple(data["start"])   # type: ignore[assignment]
        grid.end   = tuple(data["end"])     # type: ignore[assignment]
        for cell_data in data["cells"]:
            c = grid.cell(cell_data["row"], cell_data["col"])
            c.walls = Wall(cell_data["walls"])
        return grid


# ======================================================================
# Generation Algorithms
# ======================================================================

class RecursiveBacktracker:
    """
    Generates a perfect maze via iterative DFS with a stack
    (avoids Python recursion limit on large mazes).
    """

    @staticmethod
    def generate(grid: MazeGrid, seed: Optional[int] = None) -> MazeGrid:
        rng = random.Random(seed)
        grid.reset_visited()

        start_r, start_c = grid.start
        stack: list[MazeCell] = [grid.cell(start_r, start_c)]
        stack[0].visited = True

        while stack:
            current = stack[-1]
            unvisited = grid.unvisited_neighbours(current.row, current.col)
            if unvisited:
                direction, neighbour = rng.choice(unvisited)
                grid.carve(current, direction, neighbour)
                neighbour.visited = True
                stack.append(neighbour)
            else:
                stack.pop()

        grid.reset_visited()
        return grid


class PrimsAlgorithm:
    """
    Generates a maze using a randomised version of Prim's algorithm,
    producing a more uniform spanning tree than DFS.
    """

    @staticmethod
    def generate(grid: MazeGrid, seed: Optional[int] = None) -> MazeGrid:
        rng = random.Random(seed)
        grid.reset_visited()

        start_r, start_c = grid.start
        start_cell = grid.cell(start_r, start_c)
        start_cell.visited = True

        # frontier: list of (from_cell, direction, to_cell)
        frontier: list[tuple[MazeCell, Wall, MazeCell]] = []

        def add_frontier(cell: MazeCell) -> None:
            for direction, nb in grid.neighbours(cell.row, cell.col):
                if not nb.visited:
                    frontier.append((cell, direction, nb))

        add_frontier(start_cell)

        while frontier:
            idx = rng.randrange(len(frontier))
            from_cell, direction, to_cell = frontier.pop(idx)
            if to_cell.visited:
                continue
            grid.carve(from_cell, direction, to_cell)
            to_cell.visited = True
            add_frontier(to_cell)

        grid.reset_visited()
        return grid


# ======================================================================
# Public Factory
# ======================================================================

def create_maze(
    rows: int,
    cols: int,
    algorithm: str = "dfs",
    seed: Optional[int] = None,
) -> MazeGrid:
    """
    Factory function — the only public entry point used by the game engine.

    Parameters
    ----------
    rows / cols : dimensions of the maze (odd values produce neater mazes)
    algorithm   : "dfs" (default) | "prims"
    seed        : optional int for reproducible mazes
    """
    grid = MazeGrid(rows, cols)

    if algorithm == "prims":
        PrimsAlgorithm.generate(grid, seed)
    else:
        RecursiveBacktracker.generate(grid, seed)

    # open entry and exit borders
    grid.cell(*grid.start).remove_wall(Wall.NORTH)
    grid.cell(*grid.end).remove_wall(Wall.SOUTH)

    return grid
