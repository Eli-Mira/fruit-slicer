# Fruit Slicer — Arcane Swipe

A gesture-controlled spell-casting game built with pygame. Swipe with your hand to cast elemental spells and slice enemies.

## Features

- Hand gesture control via webcam (MediaPipe HandLandmarker)
- Four elemental spells mapped to swipe directions
- Pinch gesture activates slow-motion mode
- Particle effects, screen shake, and combo scoring
- Local high-score persistence (JSON)
- Headless benchmark mode for performance testing

## Requirements

- Python 3.11+
- Webcam
- Windows / Linux / macOS

## Quickstart

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 2. Install dependencies (pygame, numpy, opencv, mediapipe)
pip install -r requirements.txt

# 3. Download the MediaPipe hand landmarker model (required)
# The game will show a download URL on first run if missing:
# https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
# Place hand_landmarker.task in the project root.

# 4. Run the game
python game.py
```

### Windows Launchers

```bat
run_game.bat          # Auto-detects a Python with pygame installed
run_game.ps1          # PowerShell version with same logic
```

### CLI Options

```bash
python game.py --mute        # Disable audio
python game.py --show-fps    # Show FPS counter
```

## Architecture

```mermaid
flowchart LR
    subgraph Game[game.py]
        Main[main loop] --> State[GameState]
        State --> Enemies[Enemy spawn/update]
        State --> Spells[Spell cast/update/collide]
        State --> Particles[Particle system]
        State --> HUD[HUD & overlays]
        Main --> Audio[Procedural audio]
        Main --> Render[pygame render]
    end

    subgraph Engine[gesture_engine.py]
        Thread[Daemon thread] --> Camera[OpenCV VideoCapture]
        Camera --> Landmarker[MediaPipe HandLandmarker]
        Landmarker --> Classify[Static pose classify]
        Landmarker --> Swipe[Swipe detection]
        Classify --> Shared[Shared state + Lock]
        Swipe --> Shared
    end

    Game -->|read_gesture / read_cursor_px| Engine
    Engine -.->|hand_landmarker.task| Model[(Model file)]
```

### Module Responsibilities

| Module | Role |
|--------|------|
| `game.py` | Main loop, spawning, combat, particles, rendering, audio |
| `gesture_engine.py` | Webcam capture, MediaPipe inference, gesture classification, swipe detection |
| `bench.py` | Headless frame-time benchmark (SDL dummy driver) |

### Data Flow

1. **gesture_engine** daemon thread runs MediaPipe at ~30 FPS, writes latest gesture label and normalized palm position to thread-safe shared state
2. **game.py** polls `read_gesture()` and `read_cursor_px()` each frame
3. Swipe gestures (`swipe_up/down/left/right`) trigger spell casts; `pinch` enables slow-mo
4. Spells travel along swipe vector, collide with enemies, spawn particles + popups
5. Enemies spawn from screen edges, seek cursor position, damage player on contact
6. All rendering via pygame software surfaces; procedural audio via numpy sine sweeps

## Controls & Gameplay

| Gesture | In-Game Action | Code Reference |
|---------|----------------|----------------|
| Swipe Up | Cast **Fire** spell (fast, medium particles) | `SPELLS["swipe_up"]` |
| Swipe Down | Cast **Ice** spell (slow, large, many particles) | `SPELLS["swipe_down"]` |
| Swipe Left | Cast **Lightning** spell (very fast, small) | `SPELLS["swipe_left"]` |
| Swipe Right | Cast **Arcane** spell (medium, large, many particles) | `SPELLS["swipe_right"]` |
| Pinch (thumb+index) | Slow-motion mode (0.45× speed, 2.5s) | `slow_mo_timer` in `GameState` |
| Escape / Close window | Quit / Pause | `handle_events()` |
| Any key (Game Over) | Restart | `handle_events()` |

### Scoring

- Normal enemy destroyed: **+1**
- Fast enemy (25% chance, cyan outline): **+5** (`GOLDEN_POINTS`)
- Combo: 2+ hits within 0.25s triggers screen shake (`SHAKE_COMBO_THRESHOLD`)

### Difficulty Scaling

- Enemy speed ramps: `ENEMY_BASE_SPEED + elapsed * ENEMY_SPEED_RAMP` (capped at 380)
- Spawn interval decreases: `max(SPAWN_MIN_INTERVAL, SPAWN_BASE_INTERVAL - elapsed * SPAWN_RAMP)`

## Run Tests / Benchmarks

```bash
# Import/syntax check
python -m py_compile game.py gesture_engine.py bench.py

# Headless benchmark (30 frames per scene)
python bench.py 30

# Custom frame count
python bench.py 100
```

Benchmark scenes:
- **typical**: 6 enemies, 80 particles
- **heavy**: 24 enemies, 300 particles
- **stress**: 60 enemies, 800 particles

Output shows per-section median ms/frame (poll_input, update_particles, draw_world, etc.) and a summary.

## Project Structure

```
fruit-slicer/
├── game.py              # Main game loop, rendering, combat, audio
├── gesture_engine.py    # Webcam + MediaPipe gesture detection
├── bench.py             # Headless performance benchmark
├── requirements.txt     # pygame-ce, numpy, opencv-python, mediapipe
├── run_game.bat         # Windows launcher (auto-detects pygame venv)
├── run_game.ps1         # PowerShell launcher
├── setup.bat            # Windows: create venv + install deps
├── setup.sh             # Linux/macOS: create venv + install deps
├── LICENSE              # MIT License
├── hand_landmarker.task # MediaPipe model (download separately)
└── .gitignore           # Ignores *.task, venv, __pycache__, etc.
```

## License

MIT License — see [LICENSE](LICENSE)

Copyright (c) 2026 Elijah (Eli | إلياس)
