"""Fast batched 3D mesh builder compatible with OpenGL ES 2.0 (16-bit indices)."""

import math
from engine.textures import TILE_SOLID, tile_uv

VERTEX_FORMAT = [
    (b"v_pos", 3, "float"),
    (b"v_normal", 3, "float"),
    (b"v_color", 4, "float"),
    (b"v_uv", 2, "float"),
]

STRIDE = 12  # 3 + 3 + 4 + 2 floats
MAX_VERTS_PER_BATCH = 52000


class MeshBatch:
    """Builds one or more Kivy Mesh-compatible (vertices, indices) batches."""

    def __init__(self):
        self.batches = []  # list of [verts, indices]
        self._cur_v = []
        self._cur_i = []
        self._vcount = 0
        self.batches.append((self._cur_v, self._cur_i))

    def clear(self):
        self.batches = []
        self._cur_v = []
        self._cur_i = []
        self._vcount = 0
        self.batches.append((self._cur_v, self._cur_i))

    def _ensure_space(self, needed_verts):
        if self._vcount + needed_verts > MAX_VERTS_PER_BATCH:
            self._cur_v = []
            self._cur_i = []
            self._vcount = 0
            self.batches.append((self._cur_v, self._cur_i))

    def add_quad(self, p0, p1, p2, p3, normal, color, tile_id=TILE_SOLID, u0=0.0, v0=0.0, u1=1.0, v1=1.0):
        """Add a CCW quad facing `normal`."""
        self._ensure_space(4)
        tu0, tv0, tu1, tv1 = tile_uv(tile_id, u0, v0, u1, v1)
        nx, ny, nz = normal
        r, g, b, a = color
        v = self._cur_v
        base = self._vcount
        v.extend((
            p0[0], p0[1], p0[2], nx, ny, nz, r, g, b, a, tu0, tv0,
            p1[0], p1[1], p1[2], nx, ny, nz, r, g, b, a, tu1, tv0,
            p2[0], p2[1], p2[2], nx, ny, nz, r, g, b, a, tu1, tv1,
            p3[0], p3[1], p3[2], nx, ny, nz, r, g, b, a, tu0, tv1,
        ))
        self._cur_i.extend((base, base + 1, base + 2, base, base + 2, base + 3))
        self._vcount += 4

    def add_flat_quad(self, cx, y, cz, hx, hz, color, tile_id=TILE_SOLID, repeat_x=1.0, repeat_z=1.0, yaw=0.0):
        """Add an upward-facing horizontal quad centered at (cx, y, cz)."""
        if yaw == 0.0:
            p0 = (cx - hx, y, cz + hz)
            p1 = (cx + hx, y, cz + hz)
            p2 = (cx + hx, y, cz - hz)
            p3 = (cx - hx, y, cz - hz)
        else:
            c = math.cos(yaw)
            s = math.sin(yaw)
            def rot(dx, dz):
                return (cx + dx * c + dz * s, y, cz - dx * s + dz * c)
            p0 = rot(-hx, hz)
            p1 = rot(hx, hz)
            p2 = rot(hx, -hz)
            p3 = rot(-hx, -hz)
        # Tile cleanly (clamp inside tile if >1, else keep crisp 0..1)
        u1 = min(1.0, repeat_x) if repeat_x <= 1.0 else 1.0
        v1 = min(1.0, repeat_z) if repeat_z <= 1.0 else 1.0
        self.add_quad(p0, p1, p2, p3, (0.0, 1.0, 0.0), color, tile_id, 0.0, 0.0, u1, v1)

    def add_tiled_floor(self, x0, z0, x1, z1, y, color, tile_id, tile_world_size=2.0):
        """Subdivide a rectangular ground area into UV-tiled quads for sharp repeating textures."""
        dx = x1 - x0
        dz = z1 - z0
        nx = max(1, int(round(abs(dx) / tile_world_size)))
        nz = max(1, int(round(abs(dz) / tile_world_size)))
        sx = dx / nx
        sz = dz / nz
        for iz in range(nz):
            za = z0 + iz * sz
            zb = za + sz
            for ix in range(nx):
                xa = x0 + ix * sx
                xb = xa + sx
                self.add_quad(
                    (xa, y, zb), (xb, y, zb), (xb, y, za), (xa, y, za),
                    (0.0, 1.0, 0.0), color, tile_id, 0.0, 0.0, 1.0, 1.0,
                )

    def add_box(self, cx, cy, cz, sx, sy, sz, color, tile_id=TILE_SOLID, yaw=0.0,
                top_color=None, bottom=False, tile_sides=True, pitch=0.0):
        """Add an oriented box centered at (cx, cy, cz) with FULL dimensions (sx, sy, sz)."""
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        tc = top_color if top_color is not None else color
        # Darken sides slightly for crisp low-poly separation
        sc_x = (color[0] * 0.90, color[1] * 0.90, color[2] * 0.92, color[3])
        sc_z = (color[0] * 0.97, color[1] * 0.97, color[2] * 0.97, color[3])

        cyaw, syaw = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)

        def xform(x, y, z):
            # Pitch around local X
            if pitch != 0.0:
                ny = y * cp - z * sp
                nz = y * sp + z * cp
                y, z = ny, nz
            # Yaw around Y
            if yaw != 0.0:
                nx = x * cyaw + z * syaw
                nz = -x * syaw + z * cyaw
                x, z = nx, nz
            return (cx + x, cy + y, cz + z)

        def xnorm(nx, ny, nz):
            if pitch != 0.0:
                ry = ny * cp - nz * sp
                rz = ny * sp + nz * cp
                ny, nz = ry, rz
            if yaw != 0.0:
                rx = nx * cyaw + nz * syaw
                rz = -nx * syaw + nz * cyaw
                nx, nz = rx, rz
            return (nx, ny, nz)

        # 8 corners
        c000 = xform(-hx, -hy, -hz)
        c100 = xform(hx, -hy, -hz)
        c110 = xform(hx, hy, -hz)
        c010 = xform(-hx, hy, -hz)
        c001 = xform(-hx, -hy, hz)
        c101 = xform(hx, -hy, hz)
        c111 = xform(hx, hy, hz)
        c011 = xform(-hx, hy, hz)

        # Front (+Z)
        self.add_quad(c001, c101, c111, c011, xnorm(0, 0, 1), sc_z, tile_id)
        # Back (-Z)
        self.add_quad(c100, c000, c010, c110, xnorm(0, 0, -1), sc_z, tile_id)
        # Right (+X)
        self.add_quad(c101, c100, c110, c111, xnorm(1, 0, 0), sc_x, tile_id)
        # Left (-X)
        self.add_quad(c000, c001, c011, c010, xnorm(-1, 0, 0), sc_x, tile_id)
        # Top (+Y)
        self.add_quad(c011, c111, c110, c010, xnorm(0, 1, 0), tc, tile_id)
        if bottom:
            self.add_quad(c000, c100, c101, c001, xnorm(0, -1, 0), sc_x, tile_id)

    def add_pyramid(self, cx, y_base, cz, sx, height, sz, color, tile_id=TILE_SOLID, yaw=0.0):
        """Add a 4-sided hip/pyramid roof centered at (cx, y_base, cz)."""
        hx, hz = sx * 0.5, sz * 0.5
        c0 = (cx - hx, y_base, cz + hz)
        c1 = (cx + hx, y_base, cz + hz)
        c2 = (cx + hx, y_base, cz - hz)
        c3 = (cx - hx, y_base, cz - hz)
        apex = (cx, y_base + height, cz)

        def tri_quad(a, b, tip, col):
            # Degenerate quad (a, b, tip, tip)
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = tip[0] - a[0], tip[1] - a[1], tip[2] - a[2]
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            self.add_quad(a, b, tip, tip, (nx / ln, ny / ln, nz / ln), col, tile_id)

        tri_quad(c0, c1, apex, color)
        tri_quad(c1, c2, apex, (color[0] * 0.88, color[1] * 0.88, color[2] * 0.90, color[3]))
        tri_quad(c2, c3, apex, (color[0] * 0.82, color[1] * 0.82, color[2] * 0.85, color[3]))
        tri_quad(c3, c0, apex, (color[0] * 0.92, color[1] * 0.92, color[2] * 0.94, color[3]))

    def add_cylinder(self, cx, y0, cz, radius, height, color, segments=6, tile_id=TILE_SOLID, cap_top=True, top_radius=None):
        """Low-poly cylinder or tapered cone-frustum along Y."""
        r0 = radius
        r1 = radius if top_radius is None else top_radius
        y1 = y0 + height
        step = (2.0 * math.pi) / segments
        for i in range(segments):
            a0 = i * step
            a1 = (i + 1) * step
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            am = (a0 + a1) * 0.5
            nx, nz = math.cos(am), math.sin(am)
            shade = 0.88 + 0.14 * nx
            col = (color[0] * shade, color[1] * shade, color[2] * shade, color[3])
            p0 = (cx + c0 * r0, y0, cz + s0 * r0)
            p1 = (cx + c1 * r0, y0, cz + s1 * r0)
            p2 = (cx + c1 * r1, y1, cz + s1 * r1)
            p3 = (cx + c0 * r1, y1, cz + s0 * r1)
            self.add_quad(p1, p0, p3, p2, (nx, 0.25 if r1 < r0 else 0.0, nz), col, tile_id)
            if cap_top and r1 > 0.01:
                self.add_quad(
                    (cx, y1, cz), p3, p2, (cx, y1, cz),
                    (0.0, 1.0, 0.0), color, tile_id,
                )

    def add_wall_segment(self, x0, z0, x1, z1, y0, height, thickness, color, tile_id):
        """Axis-aligned or angled thick wall segment from (x0,z0) to (x1,z1)."""
        dx = x1 - x0
        dz = z1 - z0
        length = math.sqrt(dx * dx + dz * dz)
        if length < 0.01:
            return
        cx = (x0 + x1) * 0.5
        cz = (z0 + z1) * 0.5
        yaw = math.atan2(-dz, dx)
        # Subdivide long walls for cleaner texture tiling
        segs = max(1, int(round(length / 2.6)))
        seg_len = length / segs
        ux, uz = dx / length, dz / length
        for i in range(segs):
            sx = x0 + ux * (i + 0.5) * seg_len
            sz = z0 + uz * (i + 0.5) * seg_len
            self.add_box(sx, y0 + height * 0.5, sz, seg_len + 0.01, height, thickness, color, tile_id, yaw=yaw)

    def build_kivy_meshes(self, canvas, texture=None):
        """Instantiate Kivy Mesh instructions into the given canvas/group and return them."""
        from kivy.graphics import Mesh
        meshes = []
        for verts, inds in self.batches:
            if not inds:
                continue
            kwargs = dict(vertices=verts, indices=inds, fmt=VERTEX_FORMAT, mode="triangles")
            if texture is not None:
                kwargs["texture"] = texture
            m = Mesh(**kwargs)
            canvas.add(m)
            meshes.append(m)
        return meshes

    def update_kivy_meshes(self, meshes, canvas, texture=None):
        """Update existing Mesh objects in-place (reusing GL buffers cleanly when batch count matches)."""
        non_empty = [(v, i) for v, i in self.batches if i]
        while len(meshes) > len(non_empty):
            m = meshes.pop()
            canvas.remove(m)
        for idx, (verts, inds) in enumerate(non_empty):
            if idx < len(meshes):
                meshes[idx].vertices = verts
                meshes[idx].indices = inds
                if texture is not None:
                    meshes[idx].texture = texture
            else:
                from kivy.graphics import Mesh
                kwargs = dict(vertices=verts, indices=inds, fmt=VERTEX_FORMAT, mode="triangles")
                if texture is not None:
                    kwargs["texture"] = texture
                m = Mesh(**kwargs)
                canvas.add(m)
                meshes.append(m)
