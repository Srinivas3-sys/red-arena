# LiquidRed `v2.0.3` Benchmark Results

- **Date:** 28 Dec 2026
- **Power state:** **On battery (NOT plugged in)** — `ADP1/online=0`, `BAT0/status=Discharging`
- **Video driver (`--real`):** `x11`
- **Engine:** `LiquidRed==2.0.3` (`fbcf91a`) with `numba==0.68.1` (`njit(cache=True)` at `grid.py:243-246`)

## Cold-Start / First-Frame Time
- First-ever run (before Numba disk cache, observed during `tests/test_smoke.py` incl. pytest startup): **`~6.75 s`**
- Fresh process with warm Numba disk cache (`tools/bench.py --cold-only`): **`152.7–177.3 ms`** (`~0.16 s`)
- *Game decision:* Render a `"LOADING..."` frame on startup before entering gameplay.

## Steady-State Performance — Separate `draw_mesh` Per Box (`tools/bench.py`, `cull="back"`, `Transform`)

| Canvas | Target (Actual Tris) | Headless (`dummy`) | Real Window (`x11`) | Verdict |
|---|---:|---:|---:|---|
| `192×108` | `250` (`252`, `21` calls) | `20.44 ms (48.9 FPS)` | `20.35 ms (49.1 FPS)` | comfortable |
| `192×108` | `500` (`504`, `42` calls) | `78.27 ms (12.8 FPS)` | `51.68 ms (19.3 FPS)` | tight/too slow |
| `192×108` | `1000` (`996`, `83` calls) | `119.89 ms (8.3 FPS)` | `80.65 ms (12.4 FPS)` | too slow |
| `192×108` | `2000` (`2004`, `167` calls) | `172.04 ms (5.8 FPS)` | `196.41 ms (5.1 FPS)` | too slow |
| `320×180` | `250` (`252`, `21` calls) | `26.90 ms (37.2 FPS)` | `29.62 ms (33.8 FPS)` | comfortable |
| `320×180` | `500` (`504`, `42` calls) | `47.48 ms (21.1 FPS)` | `60.81 ms (16.4 FPS)` | tight |
| `320×180` | `1000` (`996`, `83` calls) | `84.84 ms (11.8 FPS)` | `105.72 ms (9.5 FPS)` | too slow |
| `320×180` | `2000` (`2004`, `167` calls) | `155.43 ms (6.4 FPS)` | `212.04 ms (4.7 FPS)` | too slow |

## Steady-State Performance — Merged Static `Mesh` (`1` `draw_mesh` call, `dummy`, `cull="back"`)

| Canvas | Actual Tris (`1` call) | Median `ms/frame` | FPS |
|---|---:|---:|---:|
| `192×108` | `252` | `2.22 ms` | `450.1 FPS` |
| `192×108` | `504` | `2.66 ms` | `376.3 FPS` |
| `192×108` | `996` | `3.57 ms` | `280.4 FPS` |
| `192×108` | `2004` | `4.44 ms` | `225.0 FPS` |
| `320×180` | `252` | `2.57 ms` | `389.1 FPS` |
| `320×180` | `504` | `3.20 ms` | `312.7 FPS` |
| `320×180` | `996` | `2.86 ms` | `350.1 FPS` |
| `320×180` | `2004` | `4.71 ms` | `212.1 FPS` |

## New Measured Budget & Cap (Replacing Old `270`-Tri Cap)
- **Bottleneck on `v2.0.3` is `draw_mesh` call count**, not raw triangle count!
- **Cap:** **`TRI_CAP = 1000` triangles** (enforced by live debug HUD counter), with static arena geometry (ground + walls + obstacles) merged into **1 `Mesh`** so dynamic `draw_mesh` calls stay low (`<= 20`) and frame rate stays well above `30 FPS` on battery at **`320×180`**.
