"""Red Arena SDL2 application entry point (Milestone M1: ground, 3-box tank, WASD, FollowCamera)."""

from __future__ import annotations

import argparse
import os
import time

import numpy as np
from LiquidRed import Camera, FollowCamera, Light, Mesh, Renderer, Transform
from LiquidRed.gui import GameLoop, Window

from red_arena.sim import FIXED_DT, Controls, TankState, step_tank

CANVAS_W = 320
CANVAS_H = 180
TRI_CAP = 1000
ARENA_HALF = 24.0
SKY_COLOR = (18, 14, 28)


def _colored_box(w: float, h: float, d: float, rgb: tuple[int, int, int]) -> Mesh:
    raw = Mesh.box(w, h, d)
    return Mesh(raw.vertices, raw.faces, colors=np.array(rgb, dtype=np.uint8))


def build_floor_mesh(half_size: float = ARENA_HALF, tiles: int = 8) -> Mesh:
    """Build a single merged checkerboard floor mesh at ``y = 0`` facing ``-Y`` (up)."""
    step = (2.0 * half_size) / tiles
    tile_colors = (
        np.array([46, 52, 46], dtype=np.uint8),
        np.array([34, 38, 36], dtype=np.uint8),
    )
    verts, faces, colors = [], [], []
    base = 0
    for iz in range(tiles):
        z0 = -half_size + iz * step
        z1 = z0 + step
        for ix in range(tiles):
            x0 = -half_size + ix * step
            x1 = x0 + step
            verts.extend([(x0, 0.0, z0), (x1, 0.0, z0), (x1, 0.0, z1), (x0, 0.0, z1)])
            # Winding chosen so normal points up (-Y) in LiquidRed coordinates.
            faces.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
            col = tile_colors[(ix + iz) % 2]
            colors.extend([col, col])
            base += 4
    return Mesh(np.array(verts, dtype=float), np.array(faces, dtype=int), colors=np.array(colors, dtype=np.uint8))


class TankRenderer:
    """Holds reusable 3-box tank meshes and builds parented ``Transform`` chains."""

    def __init__(self) -> None:
        self.hull_mesh = _colored_box(1.6, 0.65, 2.3, (205, 58, 48))
        self.turret_mesh = _colored_box(1.0, 0.45, 1.1, (235, 92, 62))
        self.barrel_mesh = _colored_box(0.24, 0.22, 1.45, (190, 190, 200))

    def draw(self, renderer: Renderer, tank: TankState) -> tuple[int, int]:
        """Draw tank via parented Transforms and return ``(tris_drawn, draw_calls)``."""
        hull_t = Transform(position=(tank.x, -0.325, tank.z), rotation=(tank.yaw, 0.0, 0.0))
        turret_t = Transform(position=(0.0, -0.52, -0.05), rotation=(tank.turret_offset, 0.0, 0.0), parent=hull_t)
        barrel_t = Transform(position=(0.0, -0.02, 0.95), parent=turret_t)
        renderer.draw_mesh(self.hull_mesh, transform=hull_t, cull="back")
        renderer.draw_mesh(self.turret_mesh, transform=turret_t, cull="back")
        renderer.draw_mesh(self.barrel_mesh, transform=barrel_t, cull="back")
        tris = len(self.hull_mesh.faces) + len(self.turret_mesh.faces) + len(self.barrel_mesh.faces)
        return tris, 3


def read_controls(win: Window) -> Controls:
    return Controls(
        forward=win.held("w"),
        backward=win.held("s"),
        left=win.held("a"),
        right=win.held("d"),
        turret_left=win.held("left"),
        turret_right=win.held("right"),
        mouse_dx=float(win.mouse.delta[0]),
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
    win = Window(renderer, title="Red Arena - M1", fps=60)
    show_loading_frame(renderer, win)

    floor_mesh = build_floor_mesh(ARENA_HALF, tiles=8)
    tank = TankState(x=0.0, z=0.0, yaw=0.0)
    tank_gfx = TankRenderer()
    follow = FollowCamera(cam, distance=7.5, height=-3.2, lag=8.0)
    follow.update((tank.x, -0.6, tank.z), tank.yaw, 1.0)

    frames = 0
    last_t = time.perf_counter()
    fps_smooth = 0.0
    last_tris = 0
    last_calls = 0

    try:
        for updates, dt, _alpha in GameLoop(win, step=FIXED_DT, max_frame_time=0.1):
            controls = read_controls(win)
            for _ in range(updates):
                step_tank(tank, controls, dt)
                follow.update((tank.x, -0.6, tank.z), tank.yaw, dt)

            renderer.clear_grid(SKY_COLOR)
            renderer.draw_mesh(floor_mesh, position=(0.0, 0.0, 0.0), cull="back")
            tris, calls = len(floor_mesh.faces), 1
            t_tris, t_calls = tank_gfx.draw(renderer, tank)
            last_tris = tris + t_tris
            last_calls = calls + t_calls

            now = time.perf_counter()
            frame_dt = max(now - last_t, 1e-6)
            last_t = now
            inst_fps = 1.0 / frame_dt
            fps_smooth = inst_fps if fps_smooth == 0.0 else 0.85 * fps_smooth + 0.15 * inst_fps

            tri_col = (255, 220, 120) if last_tris <= TRI_CAP else (255, 60, 60)
            renderer.draw_text(4, 4, f"TRIS: {last_tris}/{TRI_CAP}", color=tri_col, scale=1)
            renderer.draw_text(
                4, 12, f"CALLS: {last_calls}  FPS: {int(round(fps_smooth))}", color=(210, 230, 240), scale=1
            )
            renderer.draw_text(
                4, CANVAS_H - 10, f"POS: {tank.x:.1f} {tank.z:.1f}", color=(180, 190, 200), scale=1
            )
            win.present()

            frames += 1
            if max_frames is not None and frames >= max_frames:
                break
    finally:
        win.close()

    return {"frames": float(frames), "tris": float(last_tris), "calls": float(last_calls), "fps": fps_smooth}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Red Arena.")
    parser.add_argument("--headless", action="store_true", help="Run with SDL_VIDEODRIVER=dummy.")
    parser.add_argument("--frames", type=int, default=None, help="Stop after N rendered frames.")
    args = parser.parse_args()
    stats = run_app(headless=args.headless, max_frames=args.frames)
    if args.headless:
        print(
            f"Headless OK: {int(stats['frames'])} frames | "
            f"{int(stats['tris'])}/{TRI_CAP} tris | {int(stats['calls'])} draw calls"
        )


if __name__ == "__main__":
    main()
