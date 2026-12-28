"""Pure-logic tests for Milestone M1: tank driving, friction, steering, turret aim, FPS independence."""

import math

from red_arena.sim import MAX_SPEED, Controls, TankState, step_tank


def _simulate(controls: Controls, duration: float, hz: int) -> TankState:
    tank = TankState()
    dt = 1.0 / hz
    steps = round(duration * hz)
    for _ in range(steps):
        step_tank(tank, controls, dt)
    return tank


def test_forward_and_reverse_drive_along_heading():
    fwd = _simulate(Controls(forward=True), duration=0.8, hz=60)
    assert fwd.z > 2.0
    assert abs(fwd.x) < 1e-9
    assert fwd.speed <= MAX_SPEED + 1e-9

    rev = _simulate(Controls(backward=True), duration=0.8, hz=60)
    assert rev.z < -1.0
    assert abs(rev.x) < 1e-9


def test_friction_decays_velocity_to_zero():
    tank = _simulate(Controls(forward=True), duration=0.6, hz=60)
    initial_speed = tank.speed
    assert initial_speed > 1.0
    for _ in range(180):
        step_tank(tank, Controls(), 1.0 / 60.0)
    assert tank.speed == 0.0


def test_hull_steering_changes_movement_direction():
    tank = _simulate(Controls(forward=True, right=True), duration=0.7, hz=60)
    assert tank.yaw > 0.5
    assert tank.x > 0.5
    assert tank.z > 0.5


def test_turret_aims_independently_with_arrows_and_mouse():
    tank = TankState(yaw=0.2)
    step_tank(tank, Controls(turret_right=True), dt=0.5)
    assert tank.yaw == 0.2
    assert tank.turret_offset > 1.0
    before = tank.turret_offset
    step_tank(tank, Controls(mouse_dx=50.0), dt=1.0 / 60.0)
    assert tank.turret_offset > before
    assert math.isclose(tank.turret_yaw, tank.yaw + tank.turret_offset, abs_tol=1e-9)


def test_movement_is_fps_independent():
    ctrl = Controls(forward=True)
    t30 = _simulate(ctrl, duration=1.0, hz=30)
    t60 = _simulate(ctrl, duration=1.0, hz=60)
    t120 = _simulate(ctrl, duration=1.0, hz=120)
    assert abs(t30.z - t60.z) < 0.25
    assert abs(t60.z - t120.z) < 0.15
