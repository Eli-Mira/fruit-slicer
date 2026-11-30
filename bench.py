"""Headless frame-time benchmark for game.py.

Runs the real update/draw code against SDL's dummy video driver (software
rendering, no window) with the engine seam faked to a deterministic sweeping
cursor and permanent swipe — worst-case slicing load. Absolute numbers differ
from a GPU-composited desktop window; relative comparisons and scaling trends
carry over.

Usage:
    python bench.py [frames_per_scene]
"""

from __future__ import annotations

import math
import os
import random
import statistics as stats
import sys
import time

median = stats.median

os.environ.setdefault("SDL_VIDEODUMMY", "1")

import pygame  # noqa: E402  (after dummy driver env)

import game as G  # noqa: E402

FRAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 150
SCENES = [  # (name, target_enemies, particle_cap)
    ("typical  (6 enemies / 80 particles)", 6, 80),
    ("heavy   (24 enemies / 300 particles)", 24, 300),
    ("stress  (60 enemies / 800 particles)", 60, 800),
]

SPELL_LABELS = list(G.SPELLS.keys())


def make_enemy(state: G.GameState) -> G.Enemy:
    side = random.randint(0, 3)
    if side == 0:
        x, y = random.uniform(20, G.WIDTH - 20), -30
    elif side == 1:
        x, y = random.uniform(20, G.WIDTH - 20), G.HEIGHT + 30
    elif side == 2:
        x, y = -30, random.uniform(20, G.HEIGHT - 20)
    else:
        x, y = G.WIDTH + 30, random.uniform(20, G.HEIGHT - 20)

    golden = random.random() < G.GOLDEN_CHANCE
    r = random.uniform(12, 26)
    speed = min(G.ENEMY_BASE_SPEED + state.elapsed * G.ENEMY_SPEED_RAMP, 380.0)
    speed *= 1.25 if golden else 1.0
    dx = (state.cursor[0] if state.cursor else G.WIDTH / 2) - x
    dy = (state.cursor[1] if state.cursor else G.HEIGHT / 2) - y
    mag = math.hypot(dx, dy) or 1.0
    color = (255, 215, 0) if golden else random.choice([
        (231, 76, 60), (230, 126, 34), (241, 196, 15),
        (46, 204, 113), (52, 152, 219), (155, 89, 182),
    ])
    kind = "fast" if random.random() < 0.25 else "normal"
    return G.Enemy(
        x=x, y=y, r=r,
        vx=dx / mag * speed,
        vy=dy / mag * speed,
        color=color,
        kind=kind,
        angle=random.uniform(0.0, math.tau),
        angular_vel=random.uniform(-3.0, 3.0),
    )


def main() -> None:
    random.seed(1234)
    pygame.init()
    screen = pygame.display.set_mode((G.WIDTH, G.HEIGHT))
    font = pygame.font.SysFont(None, 32)
    big_font = pygame.font.SysFont(None, 72)
    hud_font = pygame.font.SysFont(None, G.SCORE_FONT_SIZE)

    # --- fake the seam: deterministic sweeping blade, always swiping -------
    t0 = time.perf_counter()
    G.camera_alive = lambda: True
    G.read_gesture = lambda: random.choice(SPELL_LABELS)

    def fake_cursor():
        t = time.perf_counter() - t0
        return (400 + 370 * math.sin(t * 0.9), 300 + 260 * math.sin(t * 1.37 + 1.0))

    G.read_cursor_px = fake_cursor

    # --- per-section timers -------------------------------------------------
    acc: dict[str, list[float]] = {}
    names = ["poll_input", "step_spawns", "step_fruits", "try_slice",
             "update_particles", "update_popups", "update_ambient",
             "draw_world", "flip"]
    for name in names:
        acc[name] = []

    def timed(name, fn):
        def wrapper(*a, **k):
            start = time.perf_counter()
            result = fn(*a, **k)
            acc[name].append(time.perf_counter() - start)
            return result
        return wrapper

    for name in names:
        fn = getattr(G, name, None)
        if fn is not None:
            setattr(G, name, timed(name, fn))

    print(f"{'scene':<38}{'busy ms':>9}{'  (work only)':>7}")
    overall_summary = []

    # --- warmup: pay all lazy-init costs (fonts, caches) outside measurements --
    warm = G.new_game_state()
    warm.lives = 500
    warm.enemies = [make_enemy(warm) for _ in range(24)]
    dt = 1.0 / G.FPS
    for _ in range(60):
        G.update_state(warm, dt, None)
        G.draw_world(screen, warm, font, big_font, hud_font)
    pygame.display.flip()

    for scene_name, target_enemies, particle_cap in SCENES:
        state = G.new_game_state()
        state.lives = 500                        # effectively endless; HUD capped
        state.enemies = [make_enemy(state) for _ in range(target_enemies)]
        # clear section buffers between scenes
        for lst in acc.values():
            lst.clear()

        frames_done = 0
        # No clock.tick pacing: run back-to-back with fixed dt so we measure
        # pure processing (busy) time rather than the deliberate 30fps idle.
        dt = 1.0 / G.FPS
        while frames_done < FRAMES:
            frame_start = time.perf_counter()
            G.update_state(state, dt, None)
            # hold object counts at scenario targets regardless of slicing
            if len(state.enemies) < target_enemies:
                state.enemies.append(make_enemy(state))
            elif len(state.enemies) > target_enemies:
                del state.enemies[target_enemies:]
            while len(state.particles) > particle_cap:
                state.particles.sprites().pop().kill()
            G.draw_world(screen, state, font, big_font, hud_font)
            flip_start = time.perf_counter()
            pygame.display.flip()
            acc["flip"].append(time.perf_counter() - flip_start)
            acc.setdefault("frame_total", []).append(
                time.perf_counter() - frame_start)
            frames_done += 1

        total_ms = median(acc["frame_total"][-FRAMES:]) * 1000
        overall_summary.append((scene_name, total_ms))
        row = {n: median(v[-FRAMES:]) * 1000 for n, v in acc.items()
               if len(v[-FRAMES:]) > 0}
        print(f"{scene_name:<38}{total_ms:>9.3f}{'busy':>7}")
        detail = ", ".join(f"{n}={row[n]:.3f}" for n in names
                          if acc[n] and n != "flip")
        print(f"    breakdown ms/call (median): {detail}")

    print("\nsummary (avg ms/frame):")
    for scene_name, total_ms in overall_summary:
        print(f"    {scene_name}: {total_ms:.2f}")


if __name__ == "__main__":
    main()
