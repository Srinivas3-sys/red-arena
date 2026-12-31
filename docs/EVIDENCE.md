# Evidence Log — Red Arena

Every claim that something works, passes, runs at `N` FPS, or stays under a triangle/draw-call cap must reference an entry below with the exact command, `date`, commit hash, power state, and verbatim raw output.

> **Playtest status:** `NONE YET` — no user playtest notes received for M2 or M3 as of 31 Dec 2026. Headless runs below prove logic only, not game feel or real-window FPS.

---

## E001 — Stage 0 / Stage 1 (M3) State Check, Ruff, Pytest, & Headless Run

- **Date:** `Thu Dec 31 05:47:21 PM IST 2026`
- **Commit:** `12f8ad1` (`Milestone M3: enemy tank AI, swept-circle shells, damage, respawn, 7/12 call budget`)
- **Power state:** Plugged in (`ADP1/online: 1`, `BAT0/status: Charging`)
- **Run type:** **HEADLESS** (`SDL_VIDEODRIVER=dummy`) — proves logic and budget only, not feel or real-window FPS.
- **Command:**
  ```bash
  date && head -n 3 /home/srinivas/projects/liquid-red-notes/AUTOMATION.md && for f in /sys/class/power_supply/*/{type,online,status}; do [ -r "$f" ] && echo "$f: $(cat "$f")"; done && cd /home/srinivas/projects/red-arena && echo "=== GIT STATUS ===" && git status --short && echo "=== GIT LOG ===" && git log --format='%h %ci %s' && echo "=== RUFF ===" && .venv/bin/ruff check . && echo "=== PYTEST ===" && SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest -v && echo "=== HEADLESS RUN ===" && SDL_VIDEODRIVER=dummy .venv/bin/python -m red_arena --headless --frames 20
  ```
- **Raw output (verbatim):**
  ```text
  Thu Dec 31 05:47:21 PM IST 2026
  MODE: PAUSED
  # paused by user 14 Dec: re-planning

  /sys/class/power_supply/ADP1/type: Mains
  /sys/class/power_supply/BAT0/type: Battery
  /sys/class/power_supply/ucsi-source-psy-USBC000:001/type: USB
  /sys/class/power_supply/ADP1/online: 1
  /sys/class/power_supply/ucsi-source-psy-USBC000:001/online: 0
  /sys/class/power_supply/BAT0/status: Charging
  /sys/class/power_supply/ucsi-source-psy-USBC000:001/status: Not charging
  === GIT STATUS ===
  === GIT LOG ===
  12f8ad1 2026-12-28 14:22:32 +0530 Milestone M3: enemy tank AI, swept-circle shells, damage, respawn, 7/12 call budget
  31c2fbe 2026-12-28 14:15:20 +0530 Milestone M2: boundary walls, obstacle blocks, Circle-vs-AABB sliding collision
  37e0551 2026-12-28 14:13:56 +0530 Milestone M1: floor mesh, 3-box Transform tank, WASD physics, FollowCamera
  d3c625b 2026-12-28 14:12:47 +0530 Add LiquidRed v2.0.3 benchmark script and battery results
  6e456de 2026-12-28 14:11:31 +0530 Add verified LiquidRed v2.0.3 API cheat sheet
  0676a52 2026-12-28 14:09:36 +0530 Initial scaffold for Red Arena on LiquidRed v2.0.3
  === RUFF ===
  All checks passed!
  === PYTEST ===
  ============================= test session starts ==============================
  platform linux -- Python 3.12.16, pytest-9.2.0, pluggy-1.7.0 -- /home/srinivas/projects/red-arena/.venv/bin/python
  cachedir: .pytest_cache
  rootdir: /home/srinivas/projects/red-arena
  configfile: pyproject.toml
  collecting ... collected 19 items

  tests/test_m1_movement.py::test_forward_and_reverse_drive_along_heading PASSED [  5%]
  tests/test_m1_movement.py::test_friction_decays_velocity_to_zero PASSED  [ 10%]
  tests/test_m1_movement.py::test_hull_steering_changes_movement_direction PASSED [ 15%]
  tests/test_m1_movement.py::test_turret_aims_independently_with_arrows_and_mouse PASSED [ 21%]
  tests/test_m1_movement.py::test_movement_is_fps_independent PASSED       [ 26%]
  tests/test_m2_collision.py::test_head_on_wall_stops_inward_velocity_and_prevents_overlap PASSED [ 31%]
  tests/test_m2_collision.py::test_angled_hit_slides_tangentially_along_wall PASSED [ 36%]
  tests/test_m2_collision.py::test_corner_two_walls_never_penetrates_either PASSED [ 42%]
  tests/test_m2_collision.py::test_boundary_walls_keep_tank_inside_arena_all_four_sides PASSED [ 47%]
  tests/test_m2_collision.py::test_spawn_is_clear_of_all_obstacles_and_walls PASSED [ 52%]
  tests/test_m3_combat.py::test_enemy_ai_turns_toward_player_shortest_path_across_pi PASSED [ 57%]
  tests/test_m3_combat.py::test_enemy_ai_advances_when_far_and_stops_within_range PASSED [ 63%]
  tests/test_m3_combat.py::test_enemy_ai_fires_only_when_aimed_and_cooldown_ready PASSED [ 68%]
  tests/test_m3_combat.py::test_enemy_collides_with_obstacle_and_wall PASSED [ 73%]
  tests/test_m3_combat.py::test_fast_shell_cannot_tunnel_through_thin_wall_or_tank PASSED [ 78%]
  tests/test_m3_combat.py::test_hits_kills_score_respawn_and_player_damage PASSED [ 84%]
  tests/test_m3_combat.py::test_draw_call_and_triangle_budget PASSED       [ 89%]
  tests/test_smoke.py::test_engine_imports_from_isolated_venv PASSED       [ 94%]
  tests/test_smoke.py::test_headless_window_and_draw_mesh_smoke PASSED     [100%]

  =============================== warnings summary ===============================
  .venv/lib/python3.12/site-packages/sdl2/_internal.py:24
    /home/srinivas/projects/red-arena/.venv/lib/python3.12/site-packages/sdl2/_internal.py:24: UserWarning: Using SDL2 binaries from pysdl2-dll 2.32.10
      warnings.warn(msg, warntype)

  -- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
  ======================== 19 passed, 1 warning in 0.49s =========================
  === HEADLESS RUN ===
  UserWarning: Using SDL2 binaries from pysdl2-dll 2.32.10
  Headless OK: 20 frames | 416/1000 tris | 6/12 draw calls
  ```

---

## Prior Records (Not Re-Run in This Session)

- **`docs/BENCHMARK.md` (`28 Dec 2026`, `d3c625b`):** Recorded on **battery** (`ADP1/online=0`, `BAT0/status=Discharging`), `x11` real window and `dummy` headless. **Plugged-in real-window FPS on M3/M4 is `NOT RUN` yet.**
