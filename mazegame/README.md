# 🧩 Professional Maze Runner

A fully-featured, modular maze game built with **Python 3.10.11** and **pygame**.

---

## 📁 Project Structure

```
mazegame/
├── main.py                     ← Entry point
├── requirements.txt
├── assets/                     ← Save files & leaderboard (auto-created)
│
├── backend/                    ── BACKEND MODULES ──
│   ├── __init__.py
│   ├── maze_generator.py       ← Module 1: Procedural maze generation (DFS + Prim's)
│   ├── game_state.py           ← Module 2: State machine (player, score, timer, levels)
│   ├── pathfinder.py           ← Module 3: BFS solver & hint system
│   ├── event_handler.py        ← Module 4: Input → Action translation
│   └── score_manager.py        ← Module 5: Leaderboard & scoring
│
└── frontend/                   ── FRONTEND MODULES ──
    ├── __init__.py
    ├── renderer.py             ← Module 6: Pygame renderer (maze, HUD, particles)
    ├── theme.py                ← Module 7: Colour theme system (4 themes)
    ├── ui_manager.py           ← Module 8: Buttons, menus, leaderboard overlay
    └── audio_manager.py        ← Module 9: Procedural SFX (no audio files needed)
```

---

## ⚙️ Setup

### Requirements
- **Python 3.10.11** (exact version required)
- pip

### Install dependencies
```bash
pip install -r requirements.txt
```

### Run the game
```bash
python main.py
```

---

## 🎮 Controls

| Key | Action |
|-----|--------|
| Arrow Keys / WASD | Move player |
| P / ESC | Pause / Resume |
| H | Toggle hint path |
| F1 | Toggle full solution |
| R | Restart level |
| T | Cycle theme |
| L | Show leaderboard |
| ENTER / SPACE | Confirm / Next level |

---

## 🕹️ Gameplay

- Navigate from the **green start cell** (top-left) to the **gold exit** (bottom-right).
- Complete all **5 levels** to win.
- Each level the maze grows larger.
- Beat the **time limit** to avoid Game Over.
- Score is based on: time remaining + level bonus − steps taken.

---

## 🎨 Themes

Four built-in colour themes:
- **Dark** (default)
- **Neon**
- **Forest**
- **Ice**

Press `T` on the menu to cycle themes.

---

## 🏗️ Architecture

### Backend → Frontend separation

| Layer | Responsibility |
|-------|---------------|
| **Backend** | Game logic, maze generation, state, pathfinding, input parsing, scoring |
| **Frontend** | Rendering, themes, UI widgets, audio, particle effects |

The frontend never mutates game state directly — it reads from `GameState` and calls methods on it via `EventHandler`. This clean separation means the backend can be tested without any pygame dependency.

---

## 🧩 Maze Algorithms

| Algorithm | Description | Used For |
|-----------|-------------|----------|
| **Recursive Backtracker (DFS)** | Long winding corridors, few dead ends | Easy / Medium |
| **Prim's Algorithm** | More uniform, many dead ends | Hard / Insane |

---

## 📊 Difficulty

| Mode | Size | Time | Score Mult |
|------|------|------|-----------|
| Easy | 9×9 | 120s | ×1.0 |
| Medium | 15×15 | 90s | ×1.5 |
| Hard | 21×21 | 60s | ×2.0 |
| Insane | 31×31 | 45s | ×3.0 |

Maze grows by 2 rows/cols per level within each difficulty.

---

## 💾 Save System

- Progress auto-saves on high score and level completion.
- Saved to `assets/savegame.json`.
- Leaderboard saved to `assets/leaderboard.json`.
