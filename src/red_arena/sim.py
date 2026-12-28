"""Pure-logic tank simulation for Red Arena (independent of SDL2 and rendering FPS)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from LiquidRed.collision import AABB, Circle, collide, resolve

FIXED_DT = 1.0 / 60.0
DRIVE_ACCEL = 28.0
REVERSE_ACCEL = 18.0
MAX_SPEED = 12.0
FRICTION = 5.0
HULL_TURN_RATE = 2.0
TURRET_TURN_RATE = 2.4
MOUSE_SENSITIVITY = 0.004


def wrap_angle(angle: float) -> float:
    """Wrap an angle in radians to ``[-pi, pi)``."""
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def forward_xz(yaw: float) -> tuple[float, float]:
    """Return unit ``(fx, fz)`` forward vector matching LiquidRed's ``rotation_y`` convention."""
    return math.sin(yaw), math.cos(yaw)


@dataclass
class Controls:
    """Snapshot of player movement and aiming inputs for one simulation step."""

    forward: bool = False
    backward: bool = False
    left: bool = False
    right: bool = False
    turret_left: bool = False
    turret_right: bool = False
    mouse_dx: float = 0.0
    fire: bool = False


@dataclass
class TankState:
    """Physical state of a tank on the XZ ground plane."""

    x: float = 0.0
    z: float = 0.0
    yaw: float = 0.0
    turret_offset: float = 0.0
    vx: float = 0.0
    vz: float = 0.0
    radius: float = 1.2
    hp: int = 100
    max_hp: int = 100
    fire_cooldown: float = 0.0

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vz)

    @property
    def turret_yaw(self) -> float:
        return wrap_angle(self.yaw + self.turret_offset)


def step_tank(tank: TankState, controls: Controls, dt: float) -> None:
    """Advance ``tank`` by ``dt`` seconds with acceleration, steering, and exponential friction."""
    if dt < 0.0:
        raise ValueError("dt must be non-negative")
    if dt == 0.0:
        return

    # Hull turning (A = left / counter-clockwise from above -> decreasing yaw; D = right -> increasing yaw)
    turn_input = float(controls.right) - float(controls.left)
    if turn_input != 0.0:
        tank.yaw = wrap_angle(tank.yaw + turn_input * HULL_TURN_RATE * dt)

    # Turret relative rotation (arrow keys + optional mouse X delta)
    turret_input = float(controls.turret_right) - float(controls.turret_left)
    if turret_input != 0.0 or controls.mouse_dx != 0.0:
        tank.turret_offset = wrap_angle(
            tank.turret_offset + turret_input * TURRET_TURN_RATE * dt + controls.mouse_dx * MOUSE_SENSITIVITY
        )

    # Forward / reverse acceleration along hull facing direction
    fx, fz = forward_xz(tank.yaw)
    if controls.forward:
        tank.vx += fx * DRIVE_ACCEL * dt
        tank.vz += fz * DRIVE_ACCEL * dt
    if controls.backward:
        tank.vx -= fx * REVERSE_ACCEL * dt
        tank.vz -= fz * REVERSE_ACCEL * dt

    # Frame-rate-independent exponential friction decay
    drag = math.exp(-FRICTION * dt)
    tank.vx *= drag
    tank.vz *= drag

    # Clamp max horizontal speed
    spd = math.hypot(tank.vx, tank.vz)
    if spd > MAX_SPEED:
        scale = MAX_SPEED / spd
        tank.vx *= scale
        tank.vz *= scale
    elif spd < 1e-4 and not controls.forward and not controls.backward:
        tank.vx = 0.0
        tank.vz = 0.0

    # Integrate position
    tank.x += tank.vx * dt
    tank.z += tank.vz * dt


def resolve_tank_collisions(tank: TankState, colliders: list[AABB], passes: int = 3) -> int:
    """Resolve ``tank`` circle against static ``AABB`` walls/obstacles with smooth sliding.

    Returns the total number of collision hits resolved across iterations.
    """
    hits = 0
    for _ in range(passes):
        circle = Circle(tank.x, tank.z, tank.radius)
        moved = False
        for box in colliders:
            hit = collide(circle, box)
            if hit is None:
                continue
            hits += 1
            moved = True
            circle, _ = resolve(circle, box, hit, mass_a=1.0, mass_b=math.inf)
            nx, nz = hit.normal
            # In LiquidRed.collision, normal points from circle toward box.
            # Removing only the positive projection cancels inward motion while preserving slide.
            vn = tank.vx * nx + tank.vz * nz
            if vn > 0.0:
                tank.vx -= vn * nx
                tank.vz -= vn * nz
        tank.x = circle.x
        tank.z = circle.z
        if not moved:
            break
    return hits


def resolve_tank_pair(a: object, b: object) -> bool:
    """Push two overlapping tanks apart equally using native ``Circle`` collision."""
    ca = Circle(a.x, a.z, a.radius)
    cb = Circle(b.x, b.z, b.radius)
    hit = collide(ca, cb)
    if hit is None:
        return False
    na, nb = resolve(ca, cb, hit, mass_a=1.0, mass_b=1.0)
    a.x, a.z = na.x, na.z
    b.x, b.z = nb.x, nb.z
    return True
