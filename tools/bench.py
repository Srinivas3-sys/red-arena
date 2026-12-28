"""Performance benchmark for LiquidRed v2.0.3 using draw_mesh + Transform + Numba."""

import argparse
import os
import statistics
import subprocess
import sys
import time


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark LiquidRed v2.0.3 draw_mesh performance.")
    parser.add_argument("--real", action="store_true", help="Open a real SDL2 window (exits if driver is 'dummy').")
    parser.add_argument("--frames", type=int, default=20, help="Steady-state frames per scenario (default: 20).")
    parser.add_argument("--cold-only", action="store_true", help="Internal: measure cold first-frame Numba time only.")
    return parser.parse_args()


_ARGS = _parse_args()
if not _ARGS.real:
    os.environ["SDL_VIDEODRIVER"] = "dummy"

import numpy as np  # noqa: E402
import sdl2  # noqa: E402

from LiquidRed import Camera, Light, Mesh, Renderer, Transform  # noqa: E402
from LiquidRed.gui import Window  # noqa: E402


def _make_colored_box(rgb: tuple[int, int, int]) -> Mesh:
    raw = Mesh.box(1.4, 1.4, 1.4)
    return Mesh(raw.vertices, raw.faces, colors=np.array(rgb, dtype=np.uint8))


def _build_scene(n_tris: int) -> list[tuple[Mesh, Transform]]:
    """Build a scene of boxes using Transform whose total faces ~= n_tris (exact multiple of 12 + plane)."""
    palette = [(180, 60, 50), (80, 140, 190), (90, 160, 80), (190, 150, 60)]
    meshes = [_make_colored_box(c) for c in palette]
    n_boxes = max(1, round(n_tris / 12))
    items = []
    cols = max(1, int(np.ceil(np.sqrt(n_boxes))))
    for i in range(n_boxes):
        row = i // cols
        col = i % cols
        x = (col - (cols - 1) / 2.0) * 2.4
        z = 5.0 + row * 2.6
        t = Transform(position=(x, -0.5, z), rotation=(0.2 * i, 0.0, 0.0))
        items.append((meshes[i % len(meshes)], t))
    return items


def measure_cold_start_ms() -> float:
    """Measure cold first-frame render time including Numba JIT compilation."""
    cam = Camera(position=(0.0, -3.5, -2.0), pitch=0.22, fov=75.0)
    renderer = Renderer(cam, Light(np.array([0.4, -0.7, -0.6])), 192, 108)
    box = _make_colored_box((200, 60, 60))
    t0 = time.perf_counter()
    renderer.clear_grid((12, 10, 18))
    renderer.draw_mesh(box, transform=Transform(position=(0.0, 0.0, 6.0)), cull="back")
    return (time.perf_counter() - t0) * 1000.0


def measure_case(width: int, height: int, n_tris: int, frames: int, check_real: bool) -> tuple[int, float, float]:
    cam = Camera(position=(0.0, -4.5, -3.0), pitch=0.28, fov=75.0)
    renderer = Renderer(cam, Light(np.array([0.4, -0.7, -0.6])), width, height)
    win = Window(renderer, title=f"LiquidRed v2.0.3 Bench ({width}x{height}, ~{n_tris} tris)", fps=1000)
    if check_real:
        raw = sdl2.SDL_GetCurrentVideoDriver()
        driver = raw.decode() if raw else "unknown"
        print(f"SDL_GetCurrentVideoDriver(): {driver}")
        if driver == "dummy":
            win.close()
            print("Error: --real requires a real display driver, got 'dummy'.", file=sys.stderr)
            sys.exit(1)

    items = _build_scene(n_tris)
    actual_tris = sum(len(m.faces) for m, _ in items)
    times = []
    try:
        # Warm-up frames (excluded from steady-state median)
        for i in range(frames + 3):
            if not win.poll():
                break
            t0 = time.perf_counter()
            renderer.clear_grid((12, 10, 18))
            for idx, (mesh, tr) in enumerate(items):
                tr.rotation = (0.04 * i + 0.2 * idx, 0.0, 0.0)
                renderer.draw_mesh(mesh, transform=tr, cull="back")
            win.present()
            elapsed = (time.perf_counter() - t0) * 1000.0
            if i >= 3:
                times.append(elapsed)
    finally:
        win.close()
    med_ms = statistics.median(times) if times else float("nan")
    return actual_tris, med_ms, 1000.0 / med_ms if med_ms > 0 else 0.0


def main() -> None:
    if _ARGS.cold_only:
        print(f"{measure_cold_start_ms():.2f}")
        return

    # Measure true cold-start Numba compile time in a fresh subprocess.
    cold = subprocess.check_output(
        [sys.executable, __file__, "--cold-only"],
        text=True,
    ).strip()
    cold_ms = float(cold.splitlines()[-1])
    print(f"Cold-start first frame (incl. Numba JIT): {cold_ms:.1f} ms ({cold_ms / 1000.0:.2f} s)")

    canvases = [(192, 108), (320, 180)]
    tri_targets = [250, 500, 1000, 2000]
    mode = "REAL WINDOW" if _ARGS.real else "HEADLESS (dummy)"
    print(f"=== {mode} ({_ARGS.frames} steady-state frames, cull='back', Transform) ===")
    checked_driver = False
    for w, h in canvases:
        print(f"--- Canvas {w}x{h} ---")
        for n in tri_targets:
            actual, ms, fps = measure_case(w, h, n, _ARGS.frames, check_real=(_ARGS.real and not checked_driver))
            checked_driver = True
            verdict = "comfortable" if fps >= 30.0 else ("tight" if fps >= 15.0 else "too slow")
            print(f"  target {n:4d} (actual {actual:4d} tris): {ms:6.2f} ms/frame | {fps:6.1f} FPS | {verdict}")


if __name__ == "__main__":
    main()
