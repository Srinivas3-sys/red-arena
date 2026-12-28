# LiquidRed `v2.0.3` API Cheat Sheet (Verified)

All signatures and line numbers verified directly from the installed `LiquidRed==2.0.3` (`fbcf91abc4440a507f855e7003304140318b2b4e`) package in `red-arena/.venv`.

> **Coordinate convention:** `+Y` is **DOWN**, `-Y` is **UP**, `+Z` is forward (`yaw = 0` looks along `(0, 0, 1)`). `rotation_y(yaw)` maps `(0, 0, 1)` → `(sin(yaw), 0, cos(yaw))`.

---

## 1. `Window` (`gui.py:118-358`)
- `Window(renderer, title="LiquidRed", scale=0, palette="red", fps=60)` (`gui.py:155`)
- `poll() -> bool` (`gui.py:204`): updates `pressed`, `just_pressed_keys`, `just_released_keys`, and `mouse`; returns `False` on `Esc` or window close.
- `tick() -> float` (`gui.py:335`): sleeps to cap at `fps`, returns elapsed frame time `dt` in seconds.
- `present() -> None` (`gui.py:325`), `held(key)` (`gui.py:271`), `just_pressed(key)` (`gui.py:276`), `just_released(key)` (`gui.py:281`), `bind(keycode, name)` (`gui.py:286`), `unbind(keycode)` (`gui.py:291`), `set_relative_mouse(enabled)` (`gui.py:200`), `close()` (`gui.py:350`).
```python
win = Window(renderer, title="Red Arena", fps=60)
while win.poll():
    dt = win.tick()
    win.present()
```

## 2. `GameLoop` (`gui.py:360-425`)
- `GameLoop(window, step=1/60, max_frame_time=0.1)` (`gui.py:395`): iterator calling `window.poll()` and `window.tick()`, yielding `(updates, step, alpha)`.
```python
for updates, dt, alpha in GameLoop(win, step=1 / 60):
    for _ in range(updates):
        world.update(dt)
    world.render(alpha)
```

## 3. `FlyController` (`camera.py:499-596`)
- `FlyController(camera, speed=6.0, turn_rate=1.8, fine_turn_rate=0.12)` (`camera.py:527`)
- `update(keys, dt)` (`camera.py:536`)
```python
ctrl = FlyController(camera, speed=8.0)
ctrl.update(win.pressed, dt)
```

## 4. `FollowCamera` (`camera.py:598-680`)
- `FollowCamera(camera, distance=6, height=2.5, lag=7)` (`camera.py:614`)
- `update(target_position, target_heading, dt) -> Camera` (`camera.py:628`): exponential smoothing `1 - exp(-lag * dt)` with wrapped shortest-path heading.
- **Note:** Because `+Y` is down, pass **negative `height`** (e.g. `height=-2.8`) so the camera floats above the ground!
```python
follow = FollowCamera(camera, distance=7.0, height=-3.0, lag=8.0)
follow.update((tank.x, tank.y, tank.z), tank.yaw, dt)
```

## 5. `Transform` (`transform.py:158-271`)
- `Transform(position=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0), scale=1.0, parent=None)` (`transform.py:176`)
- `rotation` is `(yaw, pitch, roll)` in radians. Supports parent chains (`world_matrix()`, `to_world(pts)`, `to_local(pts)`).
```python
hull_t = Transform(position=(x, -0.45, z), rotation=(hull_yaw, 0.0, 0.0))
turret_t = Transform(position=(0.0, -0.55, 0.0), rotation=(turret_rel_yaw, 0.0, 0.0), parent=hull_t)
barrel_t = Transform(position=(0.0, 0.0, 0.9), parent=turret_t)
```

## 6. `Mesh.box` & `Mesh.from_obj` (`mesh.py:214-600+`)
- `Mesh.box(w, h, d)` (`mesh.py:355`): 8 vertices, 12 outward-wound triangles centered at origin.
- `Mesh.plane(w, d)` (`mesh.py:406`), `Mesh.cylinder(r, h, seg)` (`mesh.py:437`), `Mesh.cone(r, h, seg)` (`mesh.py:481`), `Mesh.sphere(r, seg)` (`mesh.py:516`).
- `Mesh.from_obj(path_or_file, scale=1.0, flip_y=True, mtl=None)` (`mesh.py:565`): loads OBJ with optional MTL/texture face colors.
```python
raw = Mesh.box(1.8, 0.7, 2.4)
hull_mesh = Mesh(raw.vertices, raw.faces, colors=np.array([200, 60, 50], dtype=np.uint8))
prop = Mesh.from_obj("assets/models/crate.obj", scale=1.0)
```

## 7. `draw_mesh` & `draw_triangles` (`grid.py:1587, 1826`)
- `Renderer.draw_mesh(mesh, position=None, color=None, shading="flat", cull="none", transform=None)` (`grid.py:1826`):
  - `cull`: `"none"` or `"back"` (back-face culling skips ~half of closed meshes!).
  - Do **not** pass both `position` and `transform`.
  - Uses Numba-accelerated `_rasterize_batch` when `colors` are RGB (flat Lambert shading).
- `Renderer.draw_triangles(verts, colors, depth_test=True)` (`grid.py:1587`): batched draw for `(M, 3, 3)` world triangles.
```python
renderer.draw_mesh(hull_mesh, transform=hull_t, cull="back")
renderer.draw_mesh(wall_mesh, position=(0, -1, 24), color=(140, 60, 60), cull="back")
```

## 8. Collision (`collision.py:8-418`)
- `Circle(x, z, radius)` (`collision.py:8`), `AABB(min_x, max_x, min_z, max_z)` (`collision.py:19`), `OBB(x, z, half_width, half_height, angle=0.0)` (`collision.py:31`).
- `Hit(normal, depth)` (`collision.py:44`): `normal` points from `a` toward `b`.
- `SweepHit(time, hit)` (`collision.py:50`).
- `collide(a, b) -> Hit | None` (`collision.py:358`)
- `resolve(a, b, hit, mass_a=1.0, mass_b=1.0) -> (new_a, new_b)` (`collision.py:398`): pass `mass_b=math.inf` for static walls/obstacles.
- `sweep_circle(circle, dx, dz, target) -> SweepHit | None` (`collision.py:210`): prevents shell tunneling.
```python
hit = collide(tank_circle, wall_aabb)
if hit is not None:
    tank_circle, _ = resolve(tank_circle, wall_aabb, hit, mass_a=1.0, mass_b=math.inf)
```

## 9. Raycast (`raycast.py:12-260`)
- `Ray(origin, direction)` (`raycast.py:12`), `Sphere(...)` (`raycast.py:40`), `Box(...)` (`raycast.py:55`), `RayHit` (`raycast.py:89`).
- `raycast(origin, direction, shapes) -> RayHit | None` (`raycast.py:233`).
- `Camera.screen_ray(sx, sy, canvas_width, canvas_height)` (`camera.py:343`).
```python
hit = raycast((ox, oy, oz), (dx, dy, dz), [aabb, sphere])
if hit is not None and hit.distance <= step_len:
    on_impact(hit)
```

## 10. Mouse State & Relative Mode (`gui.py:78-115, 200-258`)
- `win.mouse` (`Mouse` instance): `position` (`(x, y)` or `None`), `buttons` (`set[str]`: `"left"`, `"middle"`, `"right"`), `delta` (`(dx, dy)`), `wheel` (`(wx, wy)`), `held(button)`, `just_pressed(button)`, `just_released(button)`.
- `win.set_relative_mouse(True)` hides cursor and provides relative `mouse.delta` values.
```python
win.set_relative_mouse(True)
dx, _ = win.mouse.delta
if win.mouse.just_pressed("left"):
    fire_shell()
```

## 11. Bitmap Text (`grid.py:920-990`)
- `Renderer.text_width(text, scale=1) -> int` (`grid.py:920`)
- `Renderer.draw_text(x, y, text, color=(255, 255, 255), scale=1, shadow=None, anchor="left")` (`grid.py:939`)
- `3×5` pixel font (`4 * scale` advance). **Exact 42-char supported charset:** `'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:./-! '` (lowercased chars auto-uppercased; **no `_`, `(`, `)`, `,`, or `%`**!).
```python
renderer.draw_text(4, 4, f"TRIS: {tri_count}/{tri_cap}", color=(255, 230, 120), scale=1)
renderer.draw_text(w // 2, 10, "RED ARENA", anchor="center", scale=2, shadow=(40, 0, 0))
```

## 12. Minimap (`grid.py:817-894`)
- `Renderer.draw_minimap(points, x, y, w, h, markers=(), *, color=(210, 230, 255))` (`grid.py:817`)
- `points`: ordered `(x, z)` or `(x, y, z)` loop (repeat first point to close).
- `markers`: `(world_x, world_z, rgb)` or `(world_x, world_z, rgb, blink)`.
```python
bounds = [(-24, -24), (24, -24), (24, 24), (-24, 24), (-24, -24)]
renderer.draw_minimap(bounds, w - 34, 4, 30, 30, markers=[(tx, tz, (255, 255, 0))])
```

## 13. HUD Primitives (`grid.py:739-816`)
- `begin_overlay()` (`grid.py:739`): disables depth test/write until `clear_grid()`.
- `draw_rect(x, y, w, h, color)` (`grid.py:752`)
- `draw_bar(x, y, w, h, value, color, background)` (`grid.py:777`)
- `draw_panel(x, y, w, h, color, border=None)` (`grid.py:796`)
```python
renderer.draw_panel(2, 2, 60, 18, (20, 10, 10), border=(180, 50, 50))
renderer.draw_bar(6, 12, 52, 4, hp / 100.0, (220, 40, 40), (60, 20, 20))
```

---

## `v2.0.3` Examples & Headless Smoke Results (`red-arena/.venv`)
All examples in `v2.0.3`: `benchmark_draw_triangles.py`, `benchmark_frustum_culling.py`, `billboard_forest.py`, `bitmap_text.py`, `blob_shadows.py`, `follow_camera.py`, `gui_corridor.py`, `gui_hud.py`, `gui_mesh.py`, `gui_obj.py`, `headless.py`, `load_obj.py`, `mouse_look.py`, `particles.py`, `pick_cube.py`, `terminal_corridor.py`, plus games `cave_crawler.py`, `kart_dash.py`, `star_lane.py`, `target_range.py`.

Tested headlessly (`SDL_VIDEODRIVER=dummy`, bounded to 3 frames) in `red-arena/.venv`:
- `follow_camera.py`: **OK**
- `gui_mesh.py`: **OK**
- `bitmap_text.py`: **OK**
- `mouse_look.py`: **OK**
- `games/kart_dash.py`: **OK**
- `games/target_range.py`: **OK**
