"""OpenGL ES 2.0 3D scene renderer using Kivy Fbo(with_depthbuffer=True)."""

import math
import random

from kivy.graphics import BindTexture, Callback, Color, Fbo, InstructionGroup, Rectangle
from kivy.graphics.opengl import (
    GL_BLEND,
    GL_COLOR_BUFFER_BIT,
    GL_DEPTH_BUFFER_BIT,
    GL_DEPTH_TEST,
    GL_LESS,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_SRC_ALPHA,
    glBlendFunc,
    glClear,
    glClearColor,
    glColorMask,
    glDepthFunc,
    glDepthMask,
    glDisable,
    glEnable,
)
from kivy.graphics.shader import Shader
from kivy.graphics.transformation import Matrix
from kivy.uix.widget import Widget

from engine.math3d import (
    clamp,
    lerp,
    mat4_identity,
    mat4_look_at,
    mat4_mul,
    mat4_perspective,
    to_kivy_matrix,
)
from engine.mesh import MeshBatch
from engine.shaders import WORLD_FRAGMENT_SHADER, WORLD_VERTEX_SHADER
from engine.textures import (
    TILE_ASPHALT,
    TILE_BLOOD,
    TILE_DIRT,
    TILE_FOLIAGE,
    TILE_GLOW,
    TILE_GRASS,
    TILE_METAL,
    TILE_ROOF,
    TILE_SHADOW,
    TILE_SIDEWALK,
    TILE_SOLID,
    TILE_WOOD,
    create_kivy_atlas_texture,
)
from game.constants import WALL_HEIGHT, WALL_THICK, WEAPONS, WORLD_HALF


def _lerp_rgb(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


class WorldRenderer3D(Widget):
    """Renders the 3D Project Zomboid world into a depth-buffered FBO drawn fullscreen."""

    def __init__(self, sim, **kwargs):
        super().__init__(**kwargs)
        self.sim = sim
        self.zoom_level = 1.0  # 0.78 close, 1.0 normal, 1.32 far
        self.cam_target_x = 0.0
        self.cam_target_z = 6.0
        self.cam_pos = (0.0, 18.0, 22.0)

        self._fbo = None
        self._fbo_size = (0, 0)
        self._atlas = None
        self._screen_rect = None
        self._shader_built = False

        self._static_group = None
        self._static_meshes = []
        self._roof_groups = []   # list of (building, InstructionGroup, meshes)
        self._dyn_group = None
        self._dyn_meshes = []
        self._fx_group = None
        self._fx_meshes = []
        self._fog_color = (0.28, 0.31, 0.29)

        self._dyn_batch = MeshBatch()
        self._fx_batch = MeshBatch()

        self.bind(size=self._on_resize, pos=self._on_resize)

    def cycle_zoom(self):
        if self.zoom_level < 0.9:
            self.zoom_level = 1.0
        elif self.zoom_level < 1.15:
            self.zoom_level = 1.32
        else:
            self.zoom_level = 0.78

    def screen_to_world_dir(self, sx, sy):
        """Convert 2D screen joystick vector (sx right, sy up) into camera-aligned world (dx, dz)."""
        # Camera sits at (+0.68, +1.18, +0.82) relative to target -> forward on XZ is (-0.68, -0.82)
        fx, fz = -0.68, -0.82
        fl = math.hypot(fx, fz)
        fx /= fl
        fz /= fl
        # Right vector = forward x up = (-fz, fx)
        rx, rz = -fz, fx
        wx = rx * sx + fx * sy
        wz = rz * sx + fz * sy
        return wx, wz

    def _on_resize(self, *_):
        if self.width < 16 or self.height < 16:
            return
        # Slight resolution scale on very high-DPI phones for rock-solid FPS
        scale = 1.0
        if max(self.width, self.height) > 1900:
            scale = 0.78
        fw = max(64, int(self.width * scale))
        fh = max(64, int(self.height * scale))
        if (fw, fh) != self._fbo_size:
            self._init_fbo(fw, fh)
        if self._screen_rect is not None:
            self._screen_rect.pos = self.pos
            self._screen_rect.size = self.size

    def _init_fbo(self, fw, fh):
        self._fbo_size = (fw, fh)
        self._atlas = create_kivy_atlas_texture()

        self.canvas.clear()
        self._fbo = Fbo(
            size=(fw, fh),
            with_depthbuffer=True,
            vs=WORLD_VERTEX_SHADER,
            fs=WORLD_FRAGMENT_SHADER,
        )

        with self._fbo:
            Callback(self._begin_3d)
            BindTexture(texture=self._atlas, index=0)
            self._static_group = InstructionGroup()
            self._dyn_group = InstructionGroup()
            Callback(self._begin_transparent)
            self._fx_group = InstructionGroup()
            Callback(self._end_3d)

        with self.canvas:
            self.canvas.add(self._fbo)
            Color(1, 1, 1, 1)
            self._screen_rect = Rectangle(texture=self._fbo.texture, pos=self.pos, size=self.size)

        self._static_meshes = []
        self._roof_groups = []
        self._dyn_meshes = []
        self._fx_meshes = []
        self._shader_built = True
        self._rebuild_static_world()

    def _begin_3d(self, instr):
        r, g, b = self._fog_color
        glClearColor(r, g, b, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LESS)
        glDepthMask(True)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    def _begin_transparent(self, instr):
        # Keep depth testing on, disable depth write & alpha write so shadows/blood/glows stay opaque inside the FBO!
        glDepthMask(False)
        glColorMask(True, True, True, False)

    def _end_3d(self, instr):
        glColorMask(True, True, True, True)
        glDepthMask(True)
        glDisable(GL_DEPTH_TEST)

    def _rebuild_static_world(self):
        if not self._shader_built or self.sim.world is None:
            return
        w = self.sim.world
        batch = MeshBatch()

        # 1. Base terrain grass
        batch.add_tiled_floor(
            -WORLD_HALF - 10, -WORLD_HALF - 10, WORLD_HALF + 10, WORLD_HALF + 10,
            0.0, (0.36, 0.42, 0.27, 1.0), TILE_GRASS, tile_world_size=4.0,
        )

        # 2. Asphalt roads (slightly raised to avoid z-fighting)
        for x0, z0, x1, z1 in w.road_rects:
            batch.add_tiled_floor(x0, z0, x1, z1, 0.025, (0.24, 0.25, 0.26, 1.0), TILE_ASPHALT, tile_world_size=3.0)

        # Faded yellow road centerlines & white crosswalks
        lane_col = (0.76, 0.64, 0.26, 1.0)
        for rx in range(-36, 37, 4):
            if abs(rx) > 5:
                batch.add_flat_quad(rx, 0.04, 0.0, 1.15, 0.13, lane_col, TILE_SOLID)
        for rz in range(-36, 37, 4):
            if abs(rz) > 5:
                batch.add_flat_quad(0.0, 0.04, rz, 0.13, 1.15, lane_col, TILE_SOLID)
        cw_col = (0.78, 0.78, 0.74, 1.0)
        for i in range(-3, 4):
            off = i * 1.15
            batch.add_flat_quad(off, 0.042, -5.2, 0.34, 0.75, cw_col, TILE_SOLID)
            batch.add_flat_quad(off, 0.042, 5.2, 0.34, 0.75, cw_col, TILE_SOLID)
            batch.add_flat_quad(-5.2, 0.042, off, 0.75, 0.34, cw_col, TILE_SOLID)
            batch.add_flat_quad(5.2, 0.042, off, 0.75, 0.34, cw_col, TILE_SOLID)

        # 3. Concrete sidewalks
        for x0, z0, x1, z1 in w.sidewalk_rects:
            batch.add_tiled_floor(x0, z0, x1, z1, 0.055, (0.58, 0.56, 0.52, 1.0), TILE_SIDEWALK, tile_world_size=2.6)

        # 4. Buildings (interior floor, walls with real door gaps, windows, storefront signs, interior furniture)
        self._roof_groups = []
        ht = WALL_THICK * 0.5
        door_w = 1.6

        for b in w.buildings:
            # Interior floor
            batch.add_tiled_floor(
                b.x0, b.z0, b.x1, b.z1, 0.075,
                (0.68, 0.62, 0.54, 1.0), b.floor_tile, tile_world_size=2.0,
            )

            # Walls matching exact door gaps
            sides = [
                ("N", b.z0, b.x0, b.x1, True),
                ("S", b.z1, b.x0, b.x1, True),
                ("W", b.x0, b.z0, b.z1, False),
                ("E", b.x1, b.z0, b.z1, False),
            ]
            for side, fixed, p0, p1, horiz in sides:
                gaps = []
                for d in b.doors:
                    if horiz and d.horizontal and abs(d.cz - fixed) < 0.25:
                        gaps.append(d.cx)
                    elif (not horiz) and (not d.horizontal) and abs(d.cx - fixed) < 0.25:
                        gaps.append(d.cz)
                gaps.sort()
                cur = p0
                for g in gaps:
                    g0 = max(p0, g - door_w * 0.5)
                    g1 = min(p1, g + door_w * 0.5)
                    if g0 - cur > 0.1:
                        if horiz:
                            batch.add_wall_segment(cur, fixed, g0, fixed, 0.06, WALL_HEIGHT, WALL_THICK, b.wall_color, b.wall_tile)
                        else:
                            batch.add_wall_segment(fixed, cur, fixed, g0, 0.06, WALL_HEIGHT, WALL_THICK, b.wall_color, b.wall_tile)
                    # Header lintel above doorway
                    if horiz:
                        batch.add_box((g0 + g1) * 0.5, 2.75, fixed, g1 - g0 + 0.08, 1.0, WALL_THICK, b.wall_color, b.wall_tile)
                    else:
                        batch.add_box(fixed, 2.75, (g0 + g1) * 0.5, WALL_THICK, 1.0, g1 - g0 + 0.08, b.wall_color, b.wall_tile)
                    cur = g1
                if p1 - cur > 0.1:
                    if horiz:
                        batch.add_wall_segment(cur, fixed, p1, fixed, 0.06, WALL_HEIGHT, WALL_THICK, b.wall_color, b.wall_tile)
                    else:
                        batch.add_wall_segment(fixed, cur, fixed, p1, 0.06, WALL_HEIGHT, WALL_THICK, b.wall_color, b.wall_tile)

            # Dark baseboard trim & colored storefront awning/stripe
            cx = (b.x0 + b.x1) * 0.5
            cz = (b.z0 + b.z1) * 0.5
            bw = b.x1 - b.x0
            bd = b.z1 - b.z0
            batch.add_box(cx, WALL_HEIGHT + 0.08, b.z1 + 0.12, bw + 0.35, 0.24, 0.32, b.sign_color, TILE_SOLID)
            batch.add_box(cx, WALL_HEIGHT + 0.08, b.z0 - 0.12, bw + 0.35, 0.24, 0.32, b.sign_color, TILE_SOLID)

            # Windows (reflective moody glass pane with dark frame)
            win_glass = (0.24, 0.36, 0.44, 1.0)
            win_frame = (0.18, 0.16, 0.14, 1.0)
            for wx, wz, ww, is_x in b.windows:
                if is_x:
                    batch.add_box(wx, 1.55, wz, ww + 0.18, 1.25, WALL_THICK + 0.08, win_frame, TILE_SOLID)
                    batch.add_box(wx, 1.55, wz, ww, 1.02, WALL_THICK + 0.12, win_glass, TILE_SOLID)
                else:
                    batch.add_box(wx, 1.55, wz, WALL_THICK + 0.08, 1.25, ww + 0.18, win_frame, TILE_SOLID)
                    batch.add_box(wx, 1.55, wz, WALL_THICK + 0.12, 1.02, ww, win_glass, TILE_SOLID)

            # Interior furniture
            for fx, fz, sx, sy, sz, fcol, ftile in b.interior_boxes:
                batch.add_box(fx, 0.075 + sy * 0.5, fz, sx, sy, sz, fcol, ftile)

        # 5. Abandoned Cars
        for car in w.cars:
            self._add_car_mesh(batch, car)

        # 6. Crates & Dumpsters
        for cx, cz, s, col in w.crates:
            batch.add_box(cx, s * 0.5, cz, s, s, s, col, TILE_WOOD)
        for dx, dz, dyaw, col in w.dumpsters:
            batch.add_box(dx, 0.65, dz, 1.9, 1.3, 1.15, col, TILE_METAL, yaw=dyaw)
            batch.add_box(dx, 1.36, dz, 1.96, 0.14, 1.22, (0.14, 0.16, 0.16, 1.0), TILE_SOLID, yaw=dyaw)

        # 7. Wooden Fences
        fence_col = (0.48, 0.36, 0.24, 1.0)
        for x0, z0, x1, z1 in w.fences:
            dx, dz = x1 - x0, z1 - z0
            length = math.hypot(dx, dz)
            if length < 0.2:
                continue
            yaw = math.atan2(-dz, dx)
            cx, cz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
            # Rails
            batch.add_box(cx, 0.55, cz, length, 0.16, 0.10, fence_col, TILE_WOOD, yaw=yaw)
            batch.add_box(cx, 1.05, cz, length, 0.16, 0.10, fence_col, TILE_WOOD, yaw=yaw)
            # Posts every 2.2m
            posts = max(2, int(round(length / 2.2)) + 1)
            for i in range(posts):
                t = i / (posts - 1)
                px = x0 + dx * t
                pz = z0 + dz * t
                batch.add_box(px, 0.66, pz, 0.18, 1.32, 0.18, (0.38, 0.28, 0.18, 1.0), TILE_WOOD)

        # 8. Trees (trunk + layered stylized foliage)
        for tr in w.trees:
            batch.add_cylinder(tr.x, 0.0, tr.z, tr.radius * 0.65, tr.height * 0.48, (0.34, 0.24, 0.16, 1.0), segments=6, tile_id=TILE_WOOD)
            if tr.kind == "pine":
                batch.add_cylinder(tr.x, tr.height * 0.28, tr.z, 1.75, 1.65, tr.color, segments=6, tile_id=TILE_FOLIAGE, top_radius=0.55)
                batch.add_cylinder(tr.x, tr.height * 0.52, tr.z, 1.35, 1.55, tr.color, segments=6, tile_id=TILE_FOLIAGE, top_radius=0.35)
                batch.add_cylinder(tr.x, tr.height * 0.74, tr.z, 0.85, 1.35, tr.color, segments=6, tile_id=TILE_FOLIAGE, top_radius=0.05)
            else:
                batch.add_box(tr.x, tr.height * 0.62, tr.z, 2.75, 1.85, 2.75, tr.color, TILE_FOLIAGE, yaw=0.45)
                top_c = (tr.color[0] * 1.12, tr.color[1] * 1.12, tr.color[2] * 1.05, 1.0)
                batch.add_box(tr.x + 0.15, tr.height * 0.82, tr.z - 0.1, 1.85, 1.25, 1.85, top_c, TILE_FOLIAGE, yaw=1.05)

        # 9. Streetlamps (pole + arm + housing)
        for lm in w.lamps:
            batch.add_cylinder(lm.x, 0.0, lm.z, 0.10, 4.9, (0.20, 0.22, 0.24, 1.0), segments=6, tile_id=TILE_METAL)
            ax = lm.x + math.sin(lm.yaw) * 0.65
            az = lm.z + math.cos(lm.yaw) * 0.65
            batch.add_box(ax, 4.88, az, 0.24, 0.12, 1.35, (0.22, 0.24, 0.26, 1.0), TILE_METAL, yaw=lm.yaw)
            hx = lm.x + math.sin(lm.yaw) * 1.15
            hz = lm.z + math.cos(lm.yaw) * 1.15
            batch.add_box(hx, 4.78, hz, 0.42, 0.16, 0.34, (0.98, 0.88, 0.56, 1.0), TILE_SOLID, yaw=lm.yaw)

        self._static_group.clear()
        self._static_meshes = batch.build_kivy_meshes(self._static_group, texture=self._atlas)

    def _add_car_mesh(self, batch, car):
        c, s = math.cos(car.yaw), math.sin(car.yaw)
        def loc(lx, lz):
            return (car.x + lx * c + lz * s, car.z - lx * s + lz * c)

        if car.kind == "van":
            L, W, bh = 4.7, 2.05, 1.05
            batch.add_box(car.x, 0.72, car.z, L, bh, W, car.color, TILE_METAL, yaw=car.yaw)
            rx, rz = loc(-0.35, 0.0)
            batch.add_box(rx, 1.56, rz, 3.6, 0.92, W - 0.12, car.color, TILE_METAL, yaw=car.yaw)
            gx, gz = loc(1.48, 0.0)
            batch.add_box(gx, 1.52, gz, 0.14, 0.68, W - 0.32, (0.16, 0.24, 0.30, 1.0), TILE_SOLID, yaw=car.yaw)
        else:
            L, W = 4.2, 1.88
            batch.add_box(car.x, 0.62, car.z, L, 0.68, W, car.color, TILE_METAL, yaw=car.yaw)
            cab_col = (0.86, 0.86, 0.84, 1.0) if car.kind == "police" else car.color
            rx, rz = loc(-0.15, 0.0)
            batch.add_box(rx, 1.24, rz, 2.15, 0.66, W - 0.22, cab_col, TILE_METAL, yaw=car.yaw)
            # Windshield + rear glass
            fx, fz = loc(0.92, 0.0)
            batch.add_box(fx, 1.22, fz, 0.14, 0.50, W - 0.36, (0.16, 0.24, 0.30, 1.0), TILE_SOLID, yaw=car.yaw)
            bx, bz = loc(-1.22, 0.0)
            batch.add_box(bx, 1.22, bz, 0.14, 0.50, W - 0.36, (0.16, 0.24, 0.30, 1.0), TILE_SOLID, yaw=car.yaw)
            if car.kind == "police":
                batch.add_box(rx, 1.62, rz, 0.30, 0.14, 0.96, (0.86, 0.18, 0.18, 1.0), TILE_SOLID, yaw=car.yaw)

        # 4 wheels
        w_col = (0.10, 0.10, 0.11, 1.0)
        for wx_l in (-1.35, 1.35):
            for wz_l in (-W * 0.48, W * 0.48):
                wx, wz = loc(wx_l, wz_l)
                batch.add_box(wx, 0.32, wz, 0.62, 0.58, 0.28, w_col, TILE_SOLID, yaw=car.yaw)

    def _add_character(self, batch, x, z, yaw, scale, skin, shirt, pants, walk_phase,
                       swing_t=0.0, hit_flash=0.0, weapon_id=None, backpack=False,
                       zombie_arms=False, dead_timer=-1.0):
        """Articulated low-poly survivor or zombie."""
        if hit_flash > 0.0:
            shirt = (0.95, 0.26, 0.22, 1.0)
            skin = (0.98, 0.58, 0.50, 1.0)
            pants = (0.72, 0.22, 0.20, 1.0)

        c, s = math.cos(yaw), math.sin(yaw)

        def loc(lx, ly, lz):
            return (x + (lx * c + lz * s) * scale, ly * scale, z + (-lx * s + lz * c) * scale)

        if dead_timer >= 0.0:
            # Fallen corpse lying flat on the ground
            alpha = clamp(1.0 - max(0.0, dead_timer - 15.0) / 7.0, 0.0, 1.0)
            sc = (shirt[0] * 0.72, shirt[1] * 0.72, shirt[2] * 0.72, alpha)
            sk = (skin[0] * 0.72, skin[1] * 0.72, skin[2] * 0.72, alpha)
            pt = (pants[0] * 0.72, pants[1] * 0.72, pants[2] * 0.72, alpha)
            batch.add_box(x, 0.14 * scale, z, 0.55 * scale, 0.24 * scale, 0.78 * scale, sc, TILE_SOLID, yaw=yaw)
            hx, hy, hz = loc(0.0, 0.18, 0.55)
            batch.add_box(hx, hy, hz, 0.34 * scale, 0.28 * scale, 0.34 * scale, sk, TILE_SOLID, yaw=yaw)
            lx, ly, lz = loc(0.0, 0.12, -0.62)
            batch.add_box(lx, ly, lz, 0.44 * scale, 0.20 * scale, 0.62 * scale, pt, TILE_SOLID, yaw=yaw)
            return

        bob = abs(math.sin(walk_phase)) * 0.06
        leg_swing = math.sin(walk_phase) * 0.45

        # Legs
        for side_x, ph in ((-0.15, leg_swing), (0.15, -leg_swing)):
            lx, ly, lz = loc(side_x, 0.42, math.sin(ph) * 0.14)
            batch.add_box(lx, ly, lz, 0.22 * scale, 0.78 * scale, 0.24 * scale, pants, TILE_SOLID, yaw=yaw, pitch=ph)

        # Torso
        tx, ty, tz = loc(0.0, 1.12 + bob, 0.0)
        batch.add_box(tx, ty, tz, 0.54 * scale, 0.68 * scale, 0.32 * scale, shirt, TILE_SOLID, yaw=yaw)

        # Survivor backpack
        if backpack:
            bx, by, bz = loc(0.0, 1.15 + bob, -0.24)
            batch.add_box(bx, by, bz, 0.42 * scale, 0.48 * scale, 0.22 * scale, (0.38, 0.34, 0.22, 1.0), TILE_WOOD, yaw=yaw)

        # Head + cap/hair
        hx, hy, hz = loc(0.0, 1.66 + bob, 0.02)
        batch.add_box(hx, hy, hz, 0.36 * scale, 0.36 * scale, 0.36 * scale, skin, TILE_SOLID, yaw=yaw)
        if not zombie_arms:
            cx, cy, cz = loc(0.0, 1.84 + bob, 0.04)
            batch.add_box(cx, cy, cz, 0.38 * scale, 0.14 * scale, 0.42 * scale, (0.20, 0.24, 0.22, 1.0), TILE_SOLID, yaw=yaw)
        else:
            cx, cy, cz = loc(0.0, 1.82 + bob, 0.0)
            batch.add_box(cx, cy, cz, 0.36 * scale, 0.10 * scale, 0.36 * scale, (0.14, 0.14, 0.12, 1.0), TILE_SOLID, yaw=yaw)

        # Arms
        if zombie_arms:
            pitch_a = 1.35 + math.sin(walk_phase * 0.8) * 0.18 + swing_t * 0.9
            for sx in (-0.36, 0.36):
                ax, ay, az = loc(sx, 1.24 + bob, 0.28)
                batch.add_box(ax, ay, az, 0.17 * scale, 0.56 * scale, 0.18 * scale, skin, TILE_SOLID, yaw=yaw, pitch=pitch_a)
        else:
            # Left arm
            ax, ay, az = loc(-0.35, 1.12 + bob, math.sin(-leg_swing) * 0.10)
            batch.add_box(ax, ay, az, 0.17 * scale, 0.56 * scale, 0.17 * scale, shirt, TILE_SOLID, yaw=yaw, pitch=-leg_swing * 0.6)
            # Right arm holding equipped weapon
            sw_yaw = yaw + (swing_t * 1.65 - 0.55 if swing_t > 0 else 0.0)
            rx, ry, rz = loc(0.36, 1.14 + bob, 0.18)
            batch.add_box(rx, ry, rz, 0.17 * scale, 0.52 * scale, 0.17 * scale, shirt, TILE_SOLID, yaw=sw_yaw, pitch=1.18)

            if weapon_id:
                w = WEAPONS[weapon_id]
                wx, wy, wz = loc(0.42, 1.18 + bob, 0.58)
                if weapon_id == "bat":
                    batch.add_box(wx, wy, wz, 0.09, 0.09, 0.92, w["color"], TILE_WOOD, yaw=sw_yaw)
                elif weapon_id == "axe":
                    batch.add_box(wx, wy, wz, 0.08, 0.08, 0.96, (0.58, 0.40, 0.22, 1.0), TILE_WOOD, yaw=sw_yaw)
                    axh, axy, axz = loc(0.42 + math.sin(sw_yaw - yaw) * 0.18, 1.20 + bob, 0.96)
                    batch.add_box(axh, axy, axz, 0.30, 0.10, 0.24, w["color"], TILE_METAL, yaw=sw_yaw)
                elif weapon_id == "knife":
                    batch.add_box(wx, wy, wz, 0.06, 0.06, 0.48, w["color"], TILE_METAL, yaw=sw_yaw)
                elif weapon_id == "pistol":
                    batch.add_box(wx, wy, wz, 0.10, 0.14, 0.42, w["color"], TILE_METAL, yaw=sw_yaw)
                elif weapon_id == "shotgun":
                    batch.add_box(wx, wy, wz, 0.12, 0.14, 0.92, w["color"], TILE_METAL, yaw=sw_yaw)

    def render(self):
        if not self._shader_built or self.sim.world is None:
            return
        sim = self.sim
        p = sim.player
        w = sim.world

        # --- Update Camera (Project Zomboid elevated isometric angled 3/4 view) ---
        if sim.mode == "title":
            ang = sim.elapsed * 0.14 + 0.65
            radius = 25.0
            cx = math.cos(ang) * 4.5
            cz = math.sin(ang) * 4.5
            cam_x = cx + math.cos(ang) * radius
            cam_y = 17.5
            cam_z = cz + math.sin(ang) * radius
            self.cam_pos = (cam_x, cam_y, cam_z)
            target = (cx, 1.0, cz)
        else:
            self.cam_target_x = lerp(self.cam_target_x, p.x, 0.14)
            self.cam_target_z = lerp(self.cam_target_z, p.z, 0.14)
            sx = sy = 0.0
            if sim.screen_shake > 0.01:
                amt = sim.screen_shake * 0.55
                sx = math.sin(sim.elapsed * 58.0) * amt
                sy = math.cos(sim.elapsed * 47.0) * amt * 0.6
            dist = 15.5 * self.zoom_level
            # Isometric 45° diagonal angle gives awesome Zomboid depth!
            cam_x = self.cam_target_x + dist * 0.68 + sx
            cam_y = dist * 1.18 + sy
            cam_z = self.cam_target_z + dist * 0.82
            self.cam_pos = (cam_x, cam_y, cam_z)
            target = (self.cam_target_x + sx * 0.3, 0.8, self.cam_target_z)

        aspect = self._fbo_size[0] / max(1, self._fbo_size[1])
        proj = mat4_perspective(42.0, aspect, 1.0, 95.0)
        view = mat4_look_at(self.cam_pos, target, (0.0, 1.0, 0.0))
        mvp = mat4_mul(proj, view)
        model = mat4_identity()

        # --- Day / Night Atmosphere ---
        nf = sim.night_factor()
        # Dawn/Dusk warm orange blend
        dusk_t = max(0.0, 1.0 - abs(nf - 0.48) * 3.0)

        sun_day = (0.96, 0.90, 0.78)
        sun_dusk = (0.98, 0.56, 0.30)
        sun_night = (0.24, 0.30, 0.48)
        sun_col = _lerp_rgb(sun_day, sun_night, nf)
        sun_col = _lerp_rgb(sun_col, sun_dusk, dusk_t * 0.52)

        sky_col = _lerp_rgb((0.46, 0.50, 0.52), (0.12, 0.16, 0.24), nf)
        gnd_col = _lerp_rgb((0.26, 0.25, 0.20), (0.07, 0.09, 0.12), nf)
        fog_col = _lerp_rgb((0.36, 0.40, 0.38), (0.06, 0.08, 0.11), nf)
        fog_col = _lerp_rgb(fog_col, (0.40, 0.26, 0.20), dusk_t * 0.45)
        self._fog_color = fog_col

        sun_angle = sim.time_of_day * 2.0 * math.pi
        sun_dir = (0.52, max(0.28, -math.cos(sun_angle) * 0.75 + 0.5), 0.42)

        flash_i = (1.15 if nf > 0.35 else 0.32) if (p.flashlight and sim.mode != "title") else 0.0
        flash_dir = (math.sin(p.yaw), -0.18, math.cos(p.yaw))
        flash_pos = (p.x, 1.35, p.z)

        muzzle_i = clamp(p.muzzle_timer / 0.09, 0.0, 1.0) * 2.1

        # Upload uniforms to FBO shader
        fbo = self._fbo
        fbo["texture0"] = 0
        fbo["u_mvp"] = to_kivy_matrix(mvp)
        fbo["u_model"] = to_kivy_matrix(model)
        fbo["u_cam_pos"] = tuple(float(v) for v in self.cam_pos)
        fbo["u_sun_dir"] = sun_dir
        fbo["u_sun_color"] = sun_col
        fbo["u_ambient_sky"] = sky_col
        fbo["u_ambient_ground"] = gnd_col
        fbo["u_fog_color"] = fog_col
        fbo["u_fog_start"] = 24.0 * self.zoom_level
        fbo["u_fog_end"] = 58.0 * self.zoom_level
        fbo["u_alpha"] = 1.0
        fbo["u_flash_pos"] = flash_pos
        fbo["u_flash_dir"] = flash_dir
        fbo["u_flash_intensity"] = float(flash_i)
        fbo["u_muzzle_pos"] = tuple(float(v) for v in p.muzzle_pos)
        fbo["u_muzzle_intensity"] = float(muzzle_i)
        fbo["u_night_factor"] = float(nf)

        # --- Rebuild Dynamic Opaque Mesh (Doors, Barricades, Player, Zombies, Loot Boxes) ---
        db = self._dyn_batch
        db.clear()

        # Hinged doors & wooden plank barricades
        for d in w.doors:
            if not d.broken:
                ang = d.open_amount * 1.45
                door_col = (0.48, 0.32, 0.19, 1.0)
                if d.horizontal:
                    # Hinge at left edge
                    hx = d.cx - d.width * 0.5
                    hz = d.cz
                    mid_x = hx + math.cos(ang) * d.width * 0.5
                    mid_z = hz + math.sin(ang) * d.width * 0.5
                    db.add_box(mid_x, 1.12, mid_z, d.width, 2.24, 0.14, door_col, TILE_WOOD, yaw=-ang)
                else:
                    hx = d.cx
                    hz = d.cz - d.width * 0.5
                    mid_x = hx + math.sin(ang) * d.width * 0.5
                    mid_z = hz + math.cos(ang) * d.width * 0.5
                    db.add_box(mid_x, 1.12, mid_z, 0.14, 2.24, d.width, door_col, TILE_WOOD, yaw=ang)
            if d.barricade_hp > 0:
                planks = 2 if d.barricade_hp > 60 else 1
                pcol = (0.68, 0.52, 0.28, 1.0)
                for pi in range(planks):
                    py = 0.72 + pi * 0.75
                    if d.horizontal:
                        db.add_box(d.cx, py, d.cz, d.width + 0.15, 0.22, 0.42, pcol, TILE_WOOD, yaw=0.06 * (pi - 0.5))
                    else:
                        db.add_box(d.cx, py, d.cz, 0.42, 0.22, d.width + 0.15, pcol, TILE_WOOD, yaw=0.06 * (pi - 0.5))

        # Loot spot crates/markers
        pulse = 0.5 + 0.5 * math.sin(sim.elapsed * 3.8)
        for spot in w.loot_spots:
            if spot.looted:
                continue
            if spot.kind == "medical":
                scol = (0.90, 0.28, 0.26, 1.0)
            elif spot.kind == "weapon" or spot.kind == "ammo":
                scol = (0.92, 0.72, 0.24, 1.0)
            elif spot.kind == "food":
                scol = (0.34, 0.80, 0.44, 1.0)
            else:
                scol = (0.76, 0.62, 0.36, 1.0)
            if spot.kind != "trunk":
                db.add_box(spot.x, 0.32, spot.z, 0.68, 0.56, 0.54, scol, TILE_WOOD)
            # Subtle floating diamond icon above unlooted spot
            db.add_box(spot.x, 1.05 + pulse * 0.18, spot.z, 0.24, 0.24, 0.24, scol, TILE_SOLID, yaw=sim.elapsed * 1.9, pitch=0.78)

        # Zombies
        for zmb in sim.zombies:
            dt_dead = -1.0 if zmb.alive else zmb.death_timer
            self._add_character(
                db, zmb.x, zmb.z, zmb.yaw, zmb.scale,
                zmb.skin, zmb.shirt, zmb.pants,
                zmb.walk_phase,
                swing_t=zmb.swing_timer / 0.35 if zmb.swing_timer > 0 else 0.0,
                hit_flash=zmb.hit_flash,
                zombie_arms=True,
                dead_timer=dt_dead,
            )

        # Player survivor
        if sim.mode != "title":
            sw_t = (p.swing_timer / max(0.05, p.swing_duration)) if p.swing_timer > 0 else 0.0
            self._add_character(
                db, p.x, p.z, p.yaw, 1.0,
                (0.86, 0.70, 0.56, 1.0),
                (0.28, 0.44, 0.54, 1.0),   # classic survivor blue-slate jacket
                (0.20, 0.22, 0.26, 1.0),
                p.walk_phase,
                swing_t=sw_t,
                hit_flash=p.hit_flash,
                weapon_id=p.equipped,
                backpack=True,
                zombie_arms=False,
            )

        # Bullet tracers & dynamic particles
        for tr in sim.tracers:
            a = clamp(tr.life / max(0.01, tr.max_life), 0.0, 1.0)
            mx = (tr.x0 + tr.x1) * 0.5
            mz = (tr.z0 + tr.z1) * 0.5
            length = math.hypot(tr.x1 - tr.x0, tr.z1 - tr.z0)
            yaw = math.atan2(tr.x1 - tr.x0, tr.z1 - tr.z0)
            db.add_box(mx, 1.18, mz, 0.06, 0.06, length, (tr.color[0], tr.color[1], tr.color[2], a), TILE_SOLID, yaw=yaw)

        for pt in sim.particles:
            a = clamp(pt.life / max(0.01, pt.max_life), 0.0, 1.0)
            db.add_box(pt.x, pt.y, pt.z, pt.size, pt.size, pt.size, (pt.color[0], pt.color[1], pt.color[2], a), TILE_SOLID)

        # --- Transparent Ground FX + Fading Roofs ---
        fb = self._fx_batch
        fb.clear()

        # Contact shadows under characters & trees
        for zmb in sim.zombies:
            if zmb.alive:
                fb.add_flat_quad(zmb.x, 0.085, zmb.z, 0.56 * zmb.scale, 0.56 * zmb.scale, (0, 0, 0, 0.55), TILE_SHADOW)
        if sim.mode != "title":
            fb.add_flat_quad(p.x, 0.086, p.z, 0.58, 0.58, (0, 0, 0, 0.62), TILE_SHADOW)
            # Subtle glowing player ring so you never lose yourself in a dark horde
            fb.add_flat_quad(p.x, 0.09, p.z, 0.72, 0.72, (0.95, 0.78, 0.34, 0.24), TILE_GLOW)

        # Soft loot marker rings on ground
        for spot in w.loot_spots:
            if spot.looted:
                continue
            r = 0.62 + pulse * 0.14
            if spot.kind == "medical":
                gc = (0.92, 0.28, 0.26, 0.42)
            elif spot.kind in ("weapon", "ammo"):
                gc = (0.96, 0.76, 0.24, 0.42)
            elif spot.kind == "food":
                gc = (0.36, 0.84, 0.46, 0.40)
            else:
                gc = (0.86, 0.72, 0.38, 0.34)
            fb.add_flat_quad(spot.x, 0.092, spot.z, r, r, gc, TILE_GLOW)

        # Warm streetlamp ground pools at dusk/night
        if nf > 0.25:
            glow_a = clamp((nf - 0.25) / 0.55, 0.0, 0.52)
            for lm in w.lamps:
                gx = lm.x + math.sin(lm.yaw) * 1.15
                gz = lm.z + math.cos(lm.yaw) * 1.15
                fb.add_flat_quad(gx, 0.068, gz, 4.6, 4.6, (2.4, 1.75, 0.72, glow_a), TILE_GLOW)

        # Blood splatters
        for bd in sim.blood_decals:
            fb.add_flat_quad(bd.x, 0.088, bd.z, bd.size, bd.size, (1.0, 1.0, 1.0, bd.alpha), TILE_BLOOD, yaw=bd.yaw)

        # Fading building roofs drawn in transparent pass (for clean interior view!)
        # We draw roofs inside _fx_group? Wait: roofs need depth write when opaque!
        # Draw roofs cleanly via simple depth-tested solid boxes into _dyn_group if alpha > 0.9,
        # OR draw roofs directly inside _fx_group only when fading. That keeps roof sorting spotless!
        # Even simpler: keep roofs inside _dyn_group? We can simply add each roof's box/pyramid
        # with alpha = b.roof_alpha directly to _fx_batch? Wait - we already prebuilt roof meshes!
        # Let's draw a clean roof instruction if visible via roof_alpha!
        # Fading building roofs using LIVE world.buildings so roof fade works after start/restart!
        for b in w.buildings:
            if b.roof_alpha <= 0.08:
                continue
            rcx = (b.x0 + b.x1) * 0.5
            rcz = (b.z0 + b.z1) * 0.5
            rbw = b.x1 - b.x0
            rbd = b.z1 - b.z0
            rc = (b.roof_color[0], b.roof_color[1], b.roof_color[2], b.roof_alpha)
            if b.roof_alpha > 0.92:
                if b.roof_style == "hip":
                    db.add_box(rcx, WALL_HEIGHT + 0.14, rcz, rbw + 0.9, 0.22, rbd + 0.9, rc, TILE_ROOF)
                    db.add_pyramid(rcx, WALL_HEIGHT + 0.24, rcz, rbw + 0.85, b.roof_height, rbd + 0.85, rc, TILE_ROOF)
                else:
                    db.add_box(rcx, WALL_HEIGHT + 0.18, rcz, rbw + 0.65, 0.36, rbd + 0.65, rc, TILE_ROOF)
                    trim = (b.roof_color[0] * 0.72, b.roof_color[1] * 0.72, b.roof_color[2] * 0.74, 1.0)
                    db.add_box(rcx, WALL_HEIGHT + 0.44, b.z0, rbw + 0.65, 0.26, 0.32, trim, TILE_METAL)
                    db.add_box(rcx, WALL_HEIGHT + 0.44, b.z1, rbw + 0.65, 0.26, 0.32, trim, TILE_METAL)
                    db.add_box(b.x0, WALL_HEIGHT + 0.44, rcz, 0.32, 0.26, rbd + 0.65, trim, TILE_METAL)
                    db.add_box(b.x1, WALL_HEIGHT + 0.44, rcz, 0.32, 0.26, rbd + 0.65, trim, TILE_METAL)
                    db.add_box(rcx - 1.2, WALL_HEIGHT + 0.68, rcz + 0.4, 1.35, 0.68, 1.15, (0.50, 0.52, 0.50, 1.0), TILE_METAL)
            elif b.roof_alpha > 0.12:
                fb.add_box(rcx, WALL_HEIGHT + 0.18, rcz, rbw + 0.65, 0.32, rbd + 0.65, rc, TILE_ROOF)

        # Re-upload dyn_meshes so opaque roofs are included cleanly
        db.update_kivy_meshes(self._dyn_meshes, self._dyn_group, texture=self._atlas)
        fb.update_kivy_meshes(self._fx_meshes, self._fx_group, texture=self._atlas)

        # Ask Kivy to redraw FBO this frame
        self._fbo.ask_update()
