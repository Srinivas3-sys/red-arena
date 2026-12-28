# Red Arena

Retro Battlezone-style 3D tank arena built on **LiquidRed `v2.0.3`** (MIT License).

## Run

```bash
# Real window (Milestone M3: 3 enemy tanks, swept-circle shells, HP, score)
/home/srinivas/projects/red-arena/.venv/bin/python -m red_arena

# Headless demo smoke run
SDL_VIDEODRIVER=dummy /home/srinivas/projects/red-arena/.venv/bin/python -m red_arena --headless --frames 20

# Pure-logic & smoke tests
SDL_VIDEODRIVER=dummy /home/srinivas/projects/red-arena/.venv/bin/python -m pytest -q
```

## Controls (M1–M3)
- `W` / `S`: Drive forward / reverse
- `A` / `D`: Steer tank hull left / right
- `Left` / `Right` arrows (or mouse X): Rotate turret
- `Space` / `J` / `Left Click`: Fire shell
- `Esc` / close window: Quit

## Engine Pin
- Built on **LiquidRed `v2.0.3`** (`fbcf91abc4440a507f855e7003304140318b2b4e`) installed into `red-arena/.venv` (no `compat/` copies).
- Includes PR #51 (Issue #18 near-plane triangle clipping) plus classmates' collision, `FollowCamera`, `Transform`, `draw_mesh`, mouse input, `GameLoop`, bitmap text, and minimap.

## Asset Credits
Currently uses procedural `Mesh.box` geometry only (zero downloaded assets). Optional CC0 low-poly `.obj` props (place manually in `assets/models/`):
- [Kenney Car Kit](https://kenney.nl/assets/car-kit) — CC0 1.0 Universal
- [Kenney Blaster Kit](https://kenney.nl/assets/blaster-kit) — CC0 1.0 Universal
