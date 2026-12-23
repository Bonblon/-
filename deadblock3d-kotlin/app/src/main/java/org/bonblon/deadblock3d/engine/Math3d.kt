package org.bonblon.deadblock3d.engine

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sqrt
import kotlin.math.tan

/** Fast pure-Kotlin 3D math utilities (column-major 4x4 matrices for OpenGL ES 2.0 GLSL). */
object Math3d {
    fun mat4Identity(): FloatArray = floatArrayOf(
        1f, 0f, 0f, 0f,
        0f, 1f, 0f, 0f,
        0f, 0f, 1f, 0f,
        0f, 0f, 0f, 1f
    )

    fun mat4Mul(a: FloatArray, b: FloatArray, out: FloatArray = FloatArray(16)): FloatArray {
        for (col in 0 until 4) {
            val c4 = col * 4
            val b0 = b[c4]
            val b1 = b[c4 + 1]
            val b2 = b[c4 + 2]
            val b3 = b[c4 + 3]
            out[c4] = a[0] * b0 + a[4] * b1 + a[8] * b2 + a[12] * b3
            out[c4 + 1] = a[1] * b0 + a[5] * b1 + a[9] * b2 + a[13] * b3
            out[c4 + 2] = a[2] * b0 + a[6] * b1 + a[10] * b2 + a[14] * b3
            out[c4 + 3] = a[3] * b0 + a[7] * b1 + a[11] * b2 + a[15] * b3
        }
        return out
    }

    fun mat4Perspective(fovyDeg: Float, aspect: Float, near: Float, far: Float): FloatArray {
        val f = 1f / tan((fovyDeg * PI.toFloat() / 180f) * 0.5f)
        val nf = 1f / (near - far)
        return floatArrayOf(
            f / max(aspect, 0.01f), 0f, 0f, 0f,
            0f, f, 0f, 0f,
            0f, 0f, (far + near) * nf, -1f,
            0f, 0f, (2f * far * near) * nf, 0f
        )
    }

    fun mat4LookAt(
        ex: Float, ey: Float, ez: Float,
        tx: Float, ty: Float, tz: Float,
        ux: Float = 0f, uy: Float = 1f, uz: Float = 0f
    ): FloatArray {
        var fx = tx - ex
        var fy = ty - ey
        var fz = tz - ez
        val fl = sqrt(fx * fx + fy * fy + fz * fz).let { if (it == 0f) 1f else it }
        fx /= fl; fy /= fl; fz /= fl

        var sx = fy * uz - fz * uy
        var sy = fz * ux - fx * uz
        var sz = fx * uy - fy * ux
        val sl = sqrt(sx * sx + sy * sy + sz * sz).let { if (it == 0f) 1f else it }
        sx /= sl; sy /= sl; sz /= sl

        val rx = sy * fz - sz * fy
        val ry = sz * fx - sx * fz
        val rz = sx * fy - sy * fx

        return floatArrayOf(
            sx, rx, -fx, 0f,
            sy, ry, -fy, 0f,
            sz, rz, -fz, 0f,
            -(sx * ex + sy * ey + sz * ez),
            -(rx * ex + ry * ey + rz * ez),
            (fx * ex + fy * ey + fz * ez),
            1f
        )
    }

    fun clamp(v: Float, lo: Float, hi: Float): Float =
        if (v < lo) lo else if (v > hi) hi else v

    fun lerp(a: Float, b: Float, t: Float): Float = a + (b - a) * t

    fun normalizeAngle(a: Float): Float {
        var r = a
        val twoPi = (2.0 * PI).toFloat()
        val pi = PI.toFloat()
        while (r > pi) r -= twoPi
        while (r < -pi) r += twoPi
        return r
    }

    fun lerpAngle(a: Float, b: Float, t: Float): Float = a + normalizeAngle(b - a) * t

    fun hypot(x: Float, y: Float): Float = sqrt(x * x + y * y)
}
