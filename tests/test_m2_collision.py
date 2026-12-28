"""Pure-logic tests for Milestone M2: Circle-vs-AABB collision, sliding, corners, boundary clamping."""

import math

from LiquidRed.collision import AABB, Circle, collide

from red_arena.arena import ARENA_HALF, build_arena_layout
from red_arena.sim import Controls, TankState, resolve_tank_collisions, step_tank


def test_head_on_wall_stops_inward_velocity_and_prevents_overlap():
    wall = AABB(-5.0, 5.0, 4.0, 6.0)
    tank = TankState(x=0.0, z=3.2, vx=0.0, vz=8.0, radius=1.2)
    hits = resolve_tank_collisions(tank, [wall])
    assert hits >= 1
    assert tank.z <= 4.0 - tank.radius + 1e-9
    assert tank.vz == 0.0
    assert collide(Circle(tank.x, tank.z, tank.radius), wall) is None


def test_angled_hit_slides_tangentially_along_wall():
    wall = AABB(-10.0, 10.0, 4.0, 6.0)
    tank = TankState(x=0.0, z=3.2, vx=6.0, vz=6.0, radius=1.2)
    hits = resolve_tank_collisions(tank, [wall])
    assert hits >= 1
    assert abs(tank.vz) < 1e-9
    assert math.isclose(tank.vx, 6.0, abs_tol=1e-9)
    assert tank.z <= 4.0 - tank.radius + 1e-9


def test_corner_two_walls_never_penetrates_either():
    walls = [
        AABB(2.0, 4.0, -10.0, 10.0),
        AABB(-10.0, 10.0, 2.0, 4.0),
    ]
    tank = TankState(x=1.4, z=1.4, vx=5.0, vz=5.0, radius=1.2)
    hits = resolve_tank_collisions(tank, walls)
    assert hits >= 2
    assert tank.x <= 2.0 - tank.radius + 1e-9
    assert tank.z <= 2.0 - tank.radius + 1e-9
    for w in walls:
        assert collide(Circle(tank.x, tank.z, tank.radius), w) is None


def test_boundary_walls_keep_tank_inside_arena_all_four_sides():
    colliders = [obs.aabb for obs in build_arena_layout(ARENA_HALF)]
    for yaw in (0.0, math.pi / 2.0, math.pi, -math.pi / 2.0):
        tank = TankState(x=0.0, z=0.0, yaw=yaw)
        # Skip interior obstacles by testing starting near each wall facing outward.
        if yaw == 0.0:
            tank.z = 21.0
        elif yaw == math.pi:
            tank.z = -21.0
        elif yaw > 0:
            tank.x = 21.0
        else:
            tank.x = -21.0
        for _ in range(180):
            step_tank(tank, Controls(forward=True), 1.0 / 60.0)
            resolve_tank_collisions(tank, colliders)
        assert abs(tank.x) <= ARENA_HALF - tank.radius + 1e-6
        assert abs(tank.z) <= ARENA_HALF - tank.radius + 1e-6


def test_spawn_is_clear_of_all_obstacles_and_walls():
    colliders = [obs.aabb for obs in build_arena_layout(ARENA_HALF)]
    spawn = Circle(0.0, 0.0, TankState().radius)
    assert all(collide(spawn, box) is None for box in colliders)
