"""Headless smoke test verifying LiquidRed v2.0.3 works inside red-arena/.venv."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"

import numpy as np

import LiquidRed
from LiquidRed import Camera, Light, Mesh, Renderer, Transform
from LiquidRed.gui import Window


def test_engine_imports_from_isolated_venv():
    assert "red-arena/.venv" in LiquidRed.__file__, f"Unexpected engine path: {LiquidRed.__file__}"


def test_headless_window_and_draw_mesh_smoke():
    cam = Camera(position=(0.0, -2.0, -6.0), fov=75.0)
    renderer = Renderer(cam, Light(np.array([0.4, -0.7, -0.6])), 192, 108)
    box = Mesh.box(1.0, 1.0, 1.0)
    colored = Mesh(box.vertices, box.faces, colors=np.array([200, 60, 60], dtype=np.uint8))
    win = Window(renderer, title="smoke", fps=60)
    try:
        win.poll()
        renderer.clear_grid((10, 10, 18))
        renderer.draw_mesh(colored, transform=Transform(position=(0.0, 0.0, 2.0)))
        win.present()
        assert (renderer.color != np.array([10, 10, 18], dtype=np.uint8)).any()
    finally:
        win.close()
