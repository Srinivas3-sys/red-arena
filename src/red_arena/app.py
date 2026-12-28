"""Red Arena SDL2 application entry point (Milestone M3: enemy tanks, swept shells, health)."""

from __future__ import annotations

import argparse
import os
import time

import numpy as np
from LiquidRed import Camera, FollowCamera, Light, Mesh, Renderer, Transform
from LiquidRed.gui import GameLoop, Window

from red_arena.arena import ARENA_HALF, build_arena_layout, build_static_arena_mesh
from red_arena.combat import Shell, create_combat_world, step_world
from red_arena.sim import FIXED_DT, Controls, TankState

CANVAS_W = 320
CANVAS_H = 180
TRI_CAP = 1000
DRAW_CALL_CAP = 12
SKY_COLOR = (18, 14, 28)


def _merge_boxes(parts: list[tuple[float, float, float, tuple[float, float, float], tuple[int, int, int]]]) -> Mesh:
    """Merge ``(w, h, d, offset, rgb)`` boxes into a single colored ``Mesh``."""
    verts, faces, colors = [], [], []
    offset_v = 0
    for w, h, d, pos, rgb in parts:
        box = Mesh.box(w, h, d)
        verts.append(box.vertices + np.array(pos, dtype=float))
        faces.append(box.faces + offset_v)
        colors.append(np.tile(np.array(rgb, dtype=np.uint8), (len(box.faces), 1)))
        offset_v += len(box.vertices)
    return Mesh(np.vstack(verts), np.vstack(faces), colors=np.vstack(colors))


def build_enemy_mesh() -> Mesh:
    """Bake enemy tank hull, turret, and barrel into ONE mesh (1 draw call per enemy)."""
    return _merge_boxes([
        (1.6, 0.65, 2.3, (0.0, -0.325, 0.0), (52, 138, 168)),
        (1.0, 0.45, 1.1, (0.0, -0.845, -0.05), (84, 185, 212)),
        (0.24, 0.22, 1.45, (0.0, -0.865, 0.90), (220, 225, 232)),
    ])


def build_shells_mesh(shells: list[Shell]) -> Mesh | None:
    """Rebuild ONE batched mesh containing all live shells (1 draw call total)."""
    alive = [s for s in shells if s.alive]
    if not alive:
        return None
    template = Mesh.box(0.45, 0.35, 0.55)
    base_v = template.vertices
    base_f = template.faces
    n_v = len(base_v)
    n_f = len(base_f)
    verts, faces, colors = [], [], []
    for i, s in enumerate(alive):
        col = (255, 235, 90) if s.owner == "player" else (255, 90, 195)
        verts.append(base_v + np.array([s.x, -0.85, s.z], dtype=float))
        faces.append(base_f + i * n_v)
        colors.append(np.tile(np.array(col, dtype=np.uint8), (n_f, 1)))
    return Mesh(np.vstack(verts), np.vstack(faces), colors=np.vstack(colors))


class TankRenderer:
    """Player tank meshes baked to 2 draw calls: hull + (turret & barrel)."""

    def __init__(self) -> None:
        self.hull_mesh = _merge_boxes([(1.6, 0.65, 2.3, (0.0, 0.0, 0.0), (205, 58, 48))])
        self.turret_barrel_mesh = _merge_boxes([
            (1.0, 0.45, 1.1, (0.0, 0.0, 0.0), (235, 92, 62)),
            (0.24, 0.22, 1.45, (0.0, -0.02, 0.95), (195, 195, 205)),
        ])

    def draw(self, renderer: Renderer, tank: TankState) -> tuple[int, int]:
        """Draw player tank via parented Transforms and return ``(tris, calls)``."""
        hull_t = Transform(position=(tank.x, -0.325, tank.z), rotation=(tank.yaw, 0.0, 0.0))
        turret_t = Transform(position=(0.0, -0.52, -0.05), rotation=(tank.turret_offset, 0.0, 0.0), parent=hull_t)
        renderer.draw_mesh(self.hull_mesh, transform=hull_t, cull="back")
        renderer.draw_mesh(self.turret_barrel_mesh, transform=turret_t, cull="back")
        return len(self.hull_mesh.faces) + len(self.turret_barrel_mesh.faces), 2


def read_controls(win: Window) -> Controls:
    return Controls(
        forward=win.held("w"),
        backward=win.held("s"),
        left=win.held("a"),
        right=win.held("d"),
        turret_left=win.held("left"),
        turret_right=win.held("right"),
        mouse_dx=float(win.mouse.delta[0]),
        fire=win.held("j") or win.mouse.held("left") or win.mouse.just_pressed("left"),
    )


def show_loading_frame(renderer: Renderer, win: Window) -> None:
    renderer.clear_grid(SKY_COLOR)
    renderer.draw_text(CANVAS_W // 2, CANVAS_H // 2 - 6, "LOADING...", color=(255, 220, 120), scale=2, anchor="center")
    win.present()


def run_app(headless: bool = False, max_frames: int | None = None) -> dict[str, float]:
    if headless:
        os.environ["SDL_VIDEODRIVER"] = "dummy"

    cam = Camera(position=(0.0, -3.2, -7.5), pitch=0.35, fov=75.0)
    light = Light(np.array([0.45, -0.75, -0.5]), ambient=0.35)
    renderer = Renderer(cam, light, CANVAS_W, CANVAS_H)
    win = Window(renderer, title="Red Arena - M3", fps=60)
    show_loading_frame(renderer, win)

    obstacles = build_arena_layout(ARENA_HALF)
    colliders = [obs.aabb for obs in obstacles]
    arena_mesh = build_static_arena_mesh(ARENA_HALF, obstacles, tiles=8)
    world = create_combat_world(colliders)
    player_gfx = TankRenderer()
    enemy_mesh = build_enemy_mesh()
    follow = FollowCamera(cam, distance=7.5, height=-3.2, lag=8.0)
    follow.update((world.player.x, -0.6, world.player.z), world.player.yaw, 1.0)

    frames = 0
    last_t = time.perf_counter()
    fps_smooth = 0.0
    last_tris = 0
    last_calls = 0

    try:
        for updates, dt, _alpha in GameLoop(win, step=FIXED_DT, max_frame_time=0.1):
            controls = read_controls(win)
            for _ in range(updates):
                step_world(world, controls, dt)
                follow.update((world.player.x, -0.6, world.player.z), world.player.yaw, dt)

            renderer.clear_grid(SKY_COLOR)
            renderer.draw_mesh(arena_mesh, position=(0.0, 0.0, 0.0), cull="back")
            tris, calls = len(arena_mesh.faces), 1

            p_tris, p_calls = player_gfx.draw(renderer, world.player)
            tris += p_tris
            calls += p_calls

            for enemy in world.enemies:
                if enemy.alive:
                    et = Transform(position=(enemy.x, 0.0, enemy.z), rotation=(enemy.yaw, 0.0, 0.0))
                    renderer.draw_mesh(enemy_mesh, transform=et, cull="back")
                    tris += len(enemy_mesh.faces)
                    calls += 1

            shells_mesh = build_shells_mesh(world.shells)
            if shells_mesh is not None:
                renderer.draw_mesh(shells_mesh, position=(0.0, 0.0, 0.0), cull="back")
                tris += len(shells_mesh.faces)
                calls += 1

            last_tris, last_calls = tris, calls
            now = time.perf_counter()
            frame_dt = max(now - last_t, 1e-6)
            last_t = now
            inst_fps = 1.0 / frame_dt
            fps_smooth = inst_fps if fps_smooth == 0.0 else 0.85 * fps_smooth + 0.15 * inst_fps

            budget_ok = last_tris <= TRI_CAP and last_calls <= DRAW_CALL_CAP
            stat_col = (255, 220, 120) if budget_ok else (255, 60, 60)
            renderer.draw_text(
                4,
                4,
                f"TRIS: {last_tris}/{TRI_CAP}  CALLS: {last_calls}/{DRAW_CALL_CAP}",
                color=stat_col,
                scale=1,
            )
            renderer.draw_text(
                4,
                12,
                f"FPS: {int(round(fps_smooth))}  SCORE: {world.score}  KILLS: {world.kills}",
                color=(210, 230, 240),
                scale=1,
            )
            hp_ratio = world.player.hp / world.player.max_hp
            renderer.draw_bar(4, 21, 64, 5, hp_ratio, (220, 52, 48), (62, 22, 24))
            renderer.draw_text(
                72,
                21,
                f"HP: {world.player.hp}",
                color=(240, 220, 220),
                scale=1,
            )
            win.present()

            frames += 1
            if max_frames is not None and frames >= max_frames:
                break
    finally:
        win.close()

    return {
        "frames": float(frames),
        "tris": float(last_tris),
        "calls": float(last_calls),
        "fps": fps_smooth,
        "kills": float(world.kills),
        "score": float(world.score),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Red Arena.")
    parser.add_argument("--headless", action="store_true", help="Run with SDL_VIDEODRIVER=dummy.")
    parser.add_argument("--frames", type=int, default=None, help="Stop after N rendered frames.")
    args = parser.parse_args()
    stats = run_app(headless=args.headless, max_frames=args.frames)
    if args.headless:
        print(
            f"Headless OK: {int(stats['frames'])} frames | "
            f"{int(stats['tris'])}/{TRI_CAP} tris | "
            f"{int(stats['calls'])}/{DRAW_CALL_CAP} draw calls"
        )


if __name__ == "__main__":
    main()
