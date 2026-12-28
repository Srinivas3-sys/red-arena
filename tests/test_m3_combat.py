"""Pure-logic tests for Milestone M3: enemy AI, swept-circle shells, damage, respawn, and draw budget."""

import math

from LiquidRed.collision import AABB, Circle, collide

from red_arena.app import DRAW_CALL_CAP, TRI_CAP, TankRenderer, build_enemy_mesh, build_shells_mesh
from red_arena.arena import ARENA_HALF, build_arena_layout, build_static_arena_mesh
from red_arena.combat import (
    ENEMY_DAMAGE,
    ENEMY_FIRE_COOLDOWN,
    ENEMY_PREFERRED_RANGE,
    ENEMY_RESPAWN_DELAY,
    KILL_SCORE,
    PLAYER_DAMAGE,
    EnemyTank,
    Shell,
    create_combat_world,
    pick_farthest_spawn,
    step_enemy,
    step_shells,
    step_world,
)
from red_arena.sim import Controls, TankState, wrap_angle


def test_enemy_ai_turns_toward_player_shortest_path_across_pi():
    player = TankState(x=-0.5, z=-10.0)
    enemy = EnemyTank(enemy_id=0, x=0.0, z=0.0, yaw=math.pi - 0.1, fire_cooldown=5.0)
    before_err = abs(wrap_angle(math.atan2(player.x - enemy.x, player.z - enemy.z) - enemy.yaw))
    step_enemy(enemy, player, [], dt=0.1)
    after_err = abs(wrap_angle(math.atan2(player.x - enemy.x, player.z - enemy.z) - enemy.yaw))
    assert after_err < before_err
    assert enemy.yaw < 0.0  # wrapped smoothly across +pi to negative yaw


def test_enemy_ai_advances_when_far_and_stops_within_range():
    player = TankState(x=0.0, z=20.0)
    far_enemy = EnemyTank(enemy_id=0, x=0.0, z=0.0, yaw=0.0, fire_cooldown=5.0)
    for _ in range(60):
        step_enemy(far_enemy, player, [], dt=1.0 / 60.0)
    assert far_enemy.z > 2.0

    close_enemy = EnemyTank(enemy_id=1, x=0.0, z=20.0 - (ENEMY_PREFERRED_RANGE - 1.0), yaw=0.0, fire_cooldown=5.0)
    start_z = close_enemy.z
    for _ in range(30):
        step_enemy(close_enemy, player, [], dt=1.0 / 60.0)
    assert abs(close_enemy.z - start_z) < 1e-6


def test_enemy_ai_fires_only_when_aimed_and_cooldown_ready():
    player = TankState(x=0.0, z=15.0)
    # Misaligned enemy must not fire even when cooldown is zero.
    misaligned = EnemyTank(enemy_id=0, x=0.0, z=0.0, yaw=math.pi, fire_cooldown=0.0)
    assert step_enemy(misaligned, player, [], dt=1.0 / 60.0) is None

    # Aligned enemy fires once and resets cooldown.
    aligned = EnemyTank(enemy_id=1, x=0.0, z=0.0, yaw=0.0, fire_cooldown=0.0)
    shot = step_enemy(aligned, player, [], dt=1.0 / 60.0)
    assert shot is not None and shot.owner == "enemy:1"
    assert math.isclose(aligned.fire_cooldown, ENEMY_FIRE_COOLDOWN, abs_tol=1e-9)
    # Cannot fire again immediately during cooldown.
    assert step_enemy(aligned, player, [], dt=0.5) is None


def test_enemy_collides_with_obstacle_and_wall():
    obstacle = AABB(-3.0, 3.0, 4.0, 6.0)
    player = TankState(x=0.0, z=16.0)
    enemy = EnemyTank(enemy_id=0, x=0.0, z=0.0, yaw=0.0, fire_cooldown=10.0)
    for _ in range(120):
        step_enemy(enemy, player, [obstacle], dt=1.0 / 60.0)
    assert enemy.z <= 4.0 - enemy.radius + 1e-6
    assert collide(Circle(enemy.x, enemy.z, enemy.radius), obstacle) is None


def test_fast_shell_cannot_tunnel_through_thin_wall_or_tank():
    # Shell travels 500 * (1/60) = 8.33 units in one tick across a 0.4-thick wall.
    thin_wall = AABB(-5.0, 5.0, 5.0, 5.4)
    player = TankState(x=0.0, z=-10.0)
    shell = Shell(x=0.0, z=0.0, vx=0.0, vz=500.0, owner="player", damage=50)
    events = step_shells([shell], player, [], [thin_wall], dt=1.0 / 60.0)
    assert not shell.alive
    assert events["wall_hits"] == 1

    # Same anti-tunneling check against an enemy tank.
    enemy = EnemyTank(enemy_id=0, x=0.0, z=5.0, hp=100)
    shell2 = Shell(x=0.0, z=0.0, vx=0.0, vz=500.0, owner="player", damage=50)
    events2 = step_shells([shell2], player, [enemy], [], dt=1.0 / 60.0)
    assert not shell2.alive
    assert events2["enemy_hits"] == 1
    assert enemy.hp == 50


def test_hits_kills_score_respawn_and_player_damage():
    colliders = [obs.aabb for obs in build_arena_layout(ARENA_HALF)]
    world = create_combat_world(colliders)
    enemy = world.enemies[0]
    enemy.x, enemy.z, enemy.hp = 0.0, 10.0, 100
    world.player.x, world.player.z, world.player.yaw = 0.0, 0.0, 0.0

    # Two player shots destroy the enemy (+100 score, kill count = 1).
    for _ in range(2):
        world.player.fire_cooldown = 0.0
        step_world(world, Controls(fire=True), dt=1.0 / 60.0)
        for _ in range(40):
            step_world(world, Controls(), dt=1.0 / 60.0)

    assert not enemy.alive
    assert world.kills == 1
    assert world.score == KILL_SCORE

    # Wait out respawn delay: enemy respawns at farthest spawn corner with full HP.
    expected_spawn = pick_farthest_spawn(world.player.x, world.player.z)
    elapsed = 0.0
    while not enemy.alive and elapsed < ENEMY_RESPAWN_DELAY + 1.0:
        step_enemy(enemy, world.player, colliders, dt=0.1)
        elapsed += 0.1
    assert enemy.alive
    assert enemy.hp == enemy.max_hp
    assert (enemy.x, enemy.z) == expected_spawn

    # Enemy shell damages player.
    start_hp = world.player.hp
    incoming = Shell(x=world.player.x, z=world.player.z + 2.0, vx=0.0, vz=-30.0, owner="enemy:0", damage=ENEMY_DAMAGE)
    ev = step_shells([incoming], world.player, world.enemies, [], dt=0.1)
    assert ev["player_hits"] == 1
    assert world.player.hp == start_hp - ENEMY_DAMAGE
    assert PLAYER_DAMAGE == 50


def test_draw_call_and_triangle_budget():
    arena = build_static_arena_mesh(ARENA_HALF)
    player_gfx = TankRenderer()
    enemy_mesh = build_enemy_mesh()
    shells_mesh = build_shells_mesh([
        Shell(x=0.0, z=2.0, vx=0.0, vz=10.0, owner="player", damage=50),
        Shell(x=2.0, z=4.0, vx=0.0, vz=-10.0, owner="enemy:0", damage=20),
    ])
    assert shells_mesh is not None
    # 1 arena + 2 player + 3 enemies + 1 shells batch = 7 calls max
    max_calls = 1 + 2 + 3 + 1
    max_tris = (
        len(arena.faces)
        + len(player_gfx.hull_mesh.faces)
        + len(player_gfx.turret_barrel_mesh.faces)
        + 3 * len(enemy_mesh.faces)
        + len(shells_mesh.faces)
    )
    assert max_calls <= DRAW_CALL_CAP
    assert max_tris <= TRI_CAP
