"""Arena layout (boundary walls + obstacles) merged into a single static LiquidRed Mesh."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from LiquidRed import Mesh
from LiquidRed.collision import AABB

ARENA_HALF = 24.0
WALL_THICKNESS = 1.5
WALL_HEIGHT = 3.0


@dataclass(frozen=True)
class BoxObstacle:
    """Axis-aligned box obstacle or boundary wall resting on the ``y = 0`` ground plane."""

    min_x: float
    max_x: float
    min_z: float
    max_z: float
    height: float
    color: tuple[int, int, int]

    @property
    def aabb(self) -> AABB:
        return AABB(self.min_x, self.max_x, self.min_z, self.max_z)

    @property
    def center_x(self) -> float:
        return 0.5 * (self.min_x + self.max_x)

    @property
    def center_z(self) -> float:
        return 0.5 * (self.min_z + self.max_z)

    @property
    def width(self) -> float:
        return self.max_x - self.min_x

    @property
    def depth(self) -> float:
        return self.max_z - self.min_z


def _rect_obstacle(cx: float, cz: float, w: float, d: float, h: float, color: tuple[int, int, int]) -> BoxObstacle:
    return BoxObstacle(cx - w / 2.0, cx + w / 2.0, cz - d / 2.0, cz + d / 2.0, h, color)


def build_arena_layout(half_size: float = ARENA_HALF) -> list[BoxObstacle]:
    """Return 4 boundary walls plus 8 interior obstacle blocks well clear of ``(0, 0)`` spawn."""
    t = WALL_THICKNESS
    wall_col = (128, 48, 44)
    pillar_col = (88, 102, 122)
    bunker_col = (156, 118, 66)

    walls = [
        # North (+Z) and South (-Z) walls span full width including corners.
        BoxObstacle(-half_size - t, half_size + t, half_size, half_size + t, WALL_HEIGHT, wall_col),
        BoxObstacle(-half_size - t, half_size + t, -half_size - t, -half_size, WALL_HEIGHT, wall_col),
        # East (+X) and West (-X) walls.
        BoxObstacle(half_size, half_size + t, -half_size, half_size, WALL_HEIGHT, wall_col),
        BoxObstacle(-half_size - t, -half_size, -half_size, half_size, WALL_HEIGHT, wall_col),
    ]
    obstacles = [
        _rect_obstacle(-8.5, -8.5, 3.0, 3.0, 2.5, pillar_col),
        _rect_obstacle(8.5, -8.5, 3.0, 3.0, 2.5, pillar_col),
        _rect_obstacle(-8.5, 8.5, 3.0, 3.0, 2.5, pillar_col),
        _rect_obstacle(8.5, 8.5, 3.0, 3.0, 2.5, pillar_col),
        _rect_obstacle(0.0, -14.5, 6.0, 2.0, 2.0, bunker_col),
        _rect_obstacle(0.0, 14.5, 6.0, 2.0, 2.0, bunker_col),
        _rect_obstacle(-15.0, 0.0, 2.0, 6.0, 2.0, bunker_col),
        _rect_obstacle(15.0, 0.0, 2.0, 6.0, 2.0, bunker_col),
    ]
    return walls + obstacles


def build_static_arena_mesh(
    half_size: float = ARENA_HALF,
    obstacles: list[BoxObstacle] | None = None,
    tiles: int = 8,
) -> Mesh:
    """Merge checkerboard floor, boundary walls, and obstacles into ONE static ``Mesh``."""
    if obstacles is None:
        obstacles = build_arena_layout(half_size)

    verts: list[np.ndarray] = []
    faces: list[np.ndarray] = []
    colors: list[np.ndarray] = []
    vertex_offset = 0

    # Checkerboard floor at y = 0 facing up (-Y).
    step = (2.0 * half_size) / tiles
    tile_cols = (np.array([46, 52, 46], dtype=np.uint8), np.array([34, 38, 36], dtype=np.uint8))
    floor_v = []
    floor_f = []
    floor_c = []
    for iz in range(tiles):
        z0 = -half_size + iz * step
        z1 = z0 + step
        for ix in range(tiles):
            x0 = -half_size + ix * step
            x1 = x0 + step
            floor_v.extend([(x0, 0.0, z0), (x1, 0.0, z0), (x1, 0.0, z1), (x0, 0.0, z1)])
            floor_f.extend([
                (vertex_offset, vertex_offset + 1, vertex_offset + 2),
                (vertex_offset, vertex_offset + 2, vertex_offset + 3),
            ])
            col = tile_cols[(ix + iz) % 2]
            floor_c.extend([col, col])
            vertex_offset += 4
    verts.append(np.array(floor_v, dtype=float))
    faces.append(np.array(floor_f, dtype=int))
    colors.append(np.array(floor_c, dtype=np.uint8))

    # Static walls and obstacle boxes sitting on y = 0 (extending upward into -Y).
    for obs in obstacles:
        box = Mesh.box(obs.width, obs.height, obs.depth)
        offset = np.array([obs.center_x, -obs.height / 2.0, obs.center_z], dtype=float)
        verts.append(box.vertices + offset)
        faces.append(box.faces + vertex_offset)
        colors.append(np.tile(np.array(obs.color, dtype=np.uint8), (len(box.faces), 1)))
        vertex_offset += len(box.vertices)

    return Mesh(np.vstack(verts), np.vstack(faces), colors=np.vstack(colors))
