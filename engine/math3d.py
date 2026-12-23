"""Fast pure-Python 3D math utilities (column-major 4x4 matrices for GLSL)."""

import math


def mat4_identity():
    return [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def mat4_mul(a, b):
    """Multiply two column-major 4x4 matrices: a * b."""
    res = [0.0] * 16
    for col in range(4):
        c4 = col * 4
        b0, b1, b2, b3 = b[c4], b[c4 + 1], b[c4 + 2], b[c4 + 3]
        res[c4] = a[0] * b0 + a[4] * b1 + a[8] * b2 + a[12] * b3
        res[c4 + 1] = a[1] * b0 + a[5] * b1 + a[9] * b2 + a[13] * b3
        res[c4 + 2] = a[2] * b0 + a[6] * b1 + a[10] * b2 + a[14] * b3
        res[c4 + 3] = a[3] * b0 + a[7] * b1 + a[11] * b2 + a[15] * b3
    return res


def mat4_perspective(fovy_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fovy_deg) * 0.5)
    nf = 1.0 / (near - far)
    return [
        f / max(aspect, 0.01), 0.0, 0.0, 0.0,
        0.0, f, 0.0, 0.0,
        0.0, 0.0, (far + near) * nf, -1.0,
        0.0, 0.0, (2.0 * far * near) * nf, 0.0,
    ]


def mat4_look_at(eye, target, up=(0.0, 1.0, 0.0)):
    fx = target[0] - eye[0]
    fy = target[1] - eye[1]
    fz = target[2] - eye[2]
    fl = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
    fx /= fl
    fy /= fl
    fz /= fl

    # s = f x up
    sx = fy * up[2] - fz * up[1]
    sy = fz * up[0] - fx * up[2]
    sz = fx * up[1] - fy * up[0]
    sl = math.sqrt(sx * sx + sy * sy + sz * sz) or 1.0
    sx /= sl
    sy /= sl
    sz /= sl

    # u = s x f
    ux = sy * fz - sz * fy
    uy = sz * fx - sx * fz
    uz = sx * fy - sy * fx

    return [
        sx, ux, -fx, 0.0,
        sy, uy, -fy, 0.0,
        sz, uz, -fz, 0.0,
        -(sx * eye[0] + sy * eye[1] + sz * eye[2]),
        -(ux * eye[0] + uy * eye[1] + uz * eye[2]),
        (fx * eye[0] + fy * eye[1] + fz * eye[2]),
        1.0,
    ]


def to_kivy_matrix(m):
    """Convert column-major flat 16-float list into a kivy.graphics.transformation.Matrix."""
    from kivy.graphics.transformation import Matrix
    km = Matrix()
    km.set(array=[m[0:4], m[4:8], m[8:12], m[12:16]])
    return km


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def lerp(a, b, t):
    return a + (b - a) * t


def normalize_angle(a):
    while a > math.pi:
        a -= 2.0 * math.pi
    while a < -math.pi:
        a += 2.0 * math.pi
    return a


def lerp_angle(a, b, t):
    diff = normalize_angle(b - a)
    return a + diff * t
