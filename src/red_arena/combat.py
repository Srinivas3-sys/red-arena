"""Pure-logic enemy AI, swept-circle shell combat, damage, scoring, and respawn for Red Arena."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from LiquidRed.collision import AABB, Circle, sweep_circle

from red_arena.sim import (
    FRICTION,
    Controls,
    TankState,
    forward_xz,
    resolve_tank_collisions,
    resolve_tank_pair,
    step_tank,
    wrap_angle,
)

SHELL_SPEED = 34.0
SHELL_RADIUS = 0.25
SHELL_TTL = 3.0
PLAYER_FIRE_COOLDOWN = 0.35
PLAYER_DAMAGE = 50
ENEMY_FIRE_COOLDOWN = 2.2
ENEMY_DAMAGE = 20
ENEMY_TURN_RATE = 1.6
ENEMY_ACCEL = 16.0
ENEMY_MAX_SPEED = 6.5
ENEMY_PREFERRED_RANGE = 10.0
ENEMY_FIRE_RANGE = 32.0
ENEMY_AIM_TOLERANCE = 0.22
ENEMY_RESPAWN_DELAY = 3.0
KILL_SCORE = 100
ENEMY_SPAWNS: tuple[tuple[float, float], ...] = (
    (-19.0, 19.0),
    (19.0, 19.0),
    (19.0, -19.0),
    (-19.0, -19.0),
)


@dataclass
class EnemyTank:
    """State for an AI-controlled enemy tank."""

    enemy_id: int
    x: float
    z: float
    yaw: float = 0.0
    vx: float = 0.0
    vz: float = 0.0
    radius: float = 1.2
    hp: int = 100
    max_hp: int = 100
    alive: bool = True
    fire_cooldown: float = 1.5
    respawn_timer: float = 0.0
    preferred_range: float = ENEMY_PREFERRED_RANGE


@dataclass
class Shell:
    """Fast-moving projectile simulated via swept circle collision."""

    x: float
    z: float
    vx: float
    vz: float
    owner: str
    damage: int
    radius: float = SHELL_RADIUS
    ttl: float = SHELL_TTL
    alive: bool = True


@dataclass
class CombatWorld:
    """Container for Milestone M3 combat state (player, 3 enemies, shells, colliders)."""

    player: TankState
    enemies: list[EnemyTank]
    colliders: list[AABB]
    shells: list[Shell] = field(default_factory=list)
    score: int = 0
    kills: int = 0


def create_combat_world(colliders: list[AABB]) -> CombatWorld:
    """Spawn player at center and 3 staggered enemy tanks at arena corners."""
    player = TankState(x=0.0, z=0.0, yaw=0.0)
    enemies = [
        EnemyTank(
            enemy_id=i,
            x=ENEMY_SPAWNS[i][0],
            z=ENEMY_SPAWNS[i][1],
            yaw=math.atan2(-ENEMY_SPAWNS[i][0], -ENEMY_SPAWNS[i][1]),
            fire_cooldown=1.2 + 0.6 * i,
        )
        for i in range(3)
    ]
    return CombatWorld(player=player, enemies=enemies, colliders=colliders)


def pick_farthest_spawn(
    player_x: float,
    player_z: float,
    spawns: tuple[tuple[float, float], ...] = ENEMY_SPAWNS,
) -> tuple[float, float]:
    """Return the spawn coordinate farthest from ``(player_x, player_z)``."""
    return max(spawns, key=lambda pt: (pt[0] - player_x) ** 2 + (pt[1] - player_z) ** 2)


def spawn_shell(
    x: float,
    z: float,
    yaw: float,
    owner: str,
    damage: int,
    muzzle_offset: float = 1.7,
) -> Shell:
    """Create a shell moving along ``yaw`` starting ``muzzle_offset`` ahead of ``(x, z)``."""
    fx, fz = forward_xz(yaw)
    return Shell(
        x=x + fx * muzzle_offset,
        z=z + fz * muzzle_offset,
        vx=fx * SHELL_SPEED,
        vz=fz * SHELL_SPEED,
        owner=owner,
        damage=damage,
    )


def _try_spawn_shell_safe(
    x: float,
    z: float,
    yaw: float,
    owner: str,
    damage: int,
    colliders: list[AABB],
    muzzle_offset: float = 1.7,
) -> Shell | None:
    """Spawn a shell unless the barrel tip already pokes into a wall/obstacle."""
    fx, fz = forward_xz(yaw)
    probe = Circle(x, z, SHELL_RADIUS)
    for box in colliders:
        if sweep_circle(probe, fx * muzzle_offset, fz * muzzle_offset, box) is not None:
            return None
    return spawn_shell(x, z, yaw, owner, damage, muzzle_offset=muzzle_offset)


def step_enemy(
    enemy: EnemyTank,
    player: TankState,
    colliders: list[AABB],
    dt: float,
) -> Shell | None:
    """Advance one enemy tank AI and return a newly fired ``Shell`` if it shoots."""
    if dt <= 0.0:
        return None

    if not enemy.alive:
        enemy.respawn_timer -= dt
        if enemy.respawn_timer <= 0.0:
            sx, sz = pick_farthest_spawn(player.x, player.z)
            enemy.x = sx
            enemy.z = sz
            enemy.vx = 0.0
            enemy.vz = 0.0
            enemy.hp = enemy.max_hp
            enemy.alive = True
            enemy.respawn_timer = 0.0
            enemy.fire_cooldown = ENEMY_FIRE_COOLDOWN
            enemy.yaw = math.atan2(player.x - sx, player.z - sz)
        return None

    dx = player.x - enemy.x
    dz = player.z - enemy.z
    dist = math.hypot(dx, dz)
    desired_yaw = math.atan2(dx, dz) if dist > 1e-6 else enemy.yaw
    err = wrap_angle(desired_yaw - enemy.yaw)
    max_turn = ENEMY_TURN_RATE * dt
    if abs(err) <= max_turn:
        enemy.yaw = desired_yaw
    else:
        enemy.yaw = wrap_angle(enemy.yaw + math.copysign(max_turn, err))

    # Advance when farther than preferred range; coast to a stop once inside range.
    if dist > enemy.preferred_range:
        fx, fz = forward_xz(enemy.yaw)
        enemy.vx += fx * ENEMY_ACCEL * dt
        enemy.vz += fz * ENEMY_ACCEL * dt

    drag = math.exp(-FRICTION * dt)
    enemy.vx *= drag
    enemy.vz *= drag
    spd = math.hypot(enemy.vx, enemy.vz)
    if spd > ENEMY_MAX_SPEED:
        scale = ENEMY_MAX_SPEED / spd
        enemy.vx *= scale
        enemy.vz *= scale
    elif spd < 1e-4:
        enemy.vx = 0.0
        enemy.vz = 0.0

    enemy.x += enemy.vx * dt
    enemy.z += enemy.vz * dt
    resolve_tank_collisions(enemy, colliders)

    enemy.fire_cooldown = max(0.0, enemy.fire_cooldown - dt)
    if enemy.fire_cooldown <= 0.0 and abs(err) <= ENEMY_AIM_TOLERANCE and dist <= ENEMY_FIRE_RANGE:
        enemy.fire_cooldown = ENEMY_FIRE_COOLDOWN
        return _try_spawn_shell_safe(enemy.x, enemy.z, enemy.yaw, f"enemy:{enemy.enemy_id}", ENEMY_DAMAGE, colliders)
    return None


def step_shells(
    shells: list[Shell],
    player: TankState,
    enemies: list[EnemyTank],
    colliders: list[AABB],
    dt: float,
) -> dict[str, int]:
    """Move shells using swept circle checks against walls and opposing tanks."""
    events = {"player_hits": 0, "enemy_hits": 0, "enemy_kills": 0, "wall_hits": 0}
    if dt <= 0.0:
        return events

    for shell in shells:
        if not shell.alive:
            continue
        dx = shell.vx * dt
        dz = shell.vz * dt
        circle = Circle(shell.x, shell.z, shell.radius)

        best_time: float | None = None
        best_kind = ""
        best_enemy: EnemyTank | None = None

        for box in colliders:
            hit = sweep_circle(circle, dx, dz, box)
            if hit is not None and (best_time is None or hit.time < best_time):
                best_time = hit.time
                best_kind = "wall"
                best_enemy = None

        if shell.owner == "player":
            for enemy in enemies:
                if not enemy.alive:
                    continue
                hit = sweep_circle(circle, dx, dz, Circle(enemy.x, enemy.z, enemy.radius))
                if hit is not None and (best_time is None or hit.time < best_time):
                    best_time = hit.time
                    best_kind = "enemy"
                    best_enemy = enemy
        elif player.hp > 0:
            hit = sweep_circle(circle, dx, dz, Circle(player.x, player.z, player.radius))
            if hit is not None and (best_time is None or hit.time < best_time):
                best_time = hit.time
                best_kind = "player"
                best_enemy = None

        if best_time is not None:
            shell.alive = False
            if best_kind == "wall":
                events["wall_hits"] += 1
            elif best_kind == "enemy" and best_enemy is not None:
                events["enemy_hits"] += 1
                best_enemy.hp = max(0, best_enemy.hp - shell.damage)
                if best_enemy.hp == 0:
                    best_enemy.alive = False
                    best_enemy.respawn_timer = ENEMY_RESPAWN_DELAY
                    events["enemy_kills"] += 1
            elif best_kind == "player":
                events["player_hits"] += 1
                player.hp = max(0, player.hp - shell.damage)
        else:
            shell.x += dx
            shell.z += dz
            shell.ttl -= dt
            if shell.ttl <= 0.0:
                shell.alive = False

    return events


def step_world(world: CombatWorld, controls: Controls, dt: float) -> dict[str, int]:
    """Step the complete M3 world (player, enemies, tank separation, shells, scoring)."""
    step_tank(world.player, controls, dt)
    resolve_tank_collisions(world.player, world.colliders)

    world.player.fire_cooldown = max(0.0, world.player.fire_cooldown - dt)
    if controls.fire and world.player.fire_cooldown <= 0.0:
        world.player.fire_cooldown = PLAYER_FIRE_COOLDOWN
        shell = _try_spawn_shell_safe(
            world.player.x,
            world.player.z,
            world.player.turret_yaw,
            "player",
            PLAYER_DAMAGE,
            world.colliders,
        )
        if shell is not None:
            world.shells.append(shell)

    for enemy in world.enemies:
        enemy_shell = step_enemy(enemy, world.player, world.colliders, dt)
        if enemy_shell is not None:
            world.shells.append(enemy_shell)

    # Separate overlapping tanks and re-clamp against static walls.
    alive_enemies = [e for e in world.enemies if e.alive]
    for enemy in alive_enemies:
        resolve_tank_pair(world.player, enemy)
    for i in range(len(alive_enemies)):
        for j in range(i + 1, len(alive_enemies)):
            resolve_tank_pair(alive_enemies[i], alive_enemies[j])
    resolve_tank_collisions(world.player, world.colliders)
    for enemy in alive_enemies:
        resolve_tank_collisions(enemy, world.colliders)

    events = step_shells(world.shells, world.player, world.enemies, world.colliders, dt)
    if events["enemy_kills"]:
        world.kills += events["enemy_kills"]
        world.score += events["enemy_kills"] * KILL_SCORE
    world.shells = [s for s in world.shells if s.alive]
    return events
