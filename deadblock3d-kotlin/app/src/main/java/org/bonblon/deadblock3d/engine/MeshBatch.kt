package org.bonblon.deadblock3d.engine

import android.opengl.GLES20
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import java.nio.ShortBuffer
import kotlin.math.PI
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

/** Fast batched 3D mesh builder compatible with OpenGL ES 2.0 (16-bit indices, low GC). */
class MeshBatch {
    companion object {
        const val FLOATS_PER_VERT = 12 // pos(3) + normal(3) + color(4) + uv(2)
        const val BYTES_PER_VERT = FLOATS_PER_VERT * 4
        const val MAX_VERTS_PER_BATCH = 48000
    }

    class BatchChunk {
        var verts = FloatArray(1024 * FLOATS_PER_VERT)
        var inds = ShortArray(1536)
        var vCount = 0
        var iCount = 0

        var vBuf: FloatBuffer? = null
        var iBuf: ShortBuffer? = null

        fun reset() {
            vCount = 0
            iCount = 0
        }

        fun ensureVertSpace(extraVerts: Int) {
            val needed = (vCount + extraVerts) * FLOATS_PER_VERT
            if (needed > verts.size) {
                var newSize = verts.size * 2
                while (newSize < needed) newSize *= 2
                verts = verts.copyOf(newSize)
            }
        }

        fun ensureIndSpace(extraInds: Int) {
            val needed = iCount + extraInds
            if (needed > inds.size) {
                var newSize = inds.size * 2
                while (newSize < needed) newSize *= 2
                inds = inds.copyOf(newSize)
            }
        }

        fun uploadBuffers() {
            val vLen = vCount * FLOATS_PER_VERT
            val iLen = iCount
            var vb = vBuf
            if (vb == null || vb.capacity() < vLen) {
                vb = ByteBuffer.allocateDirect(max(vLen, 4096) * 4)
                    .order(ByteOrder.nativeOrder())
                    .asFloatBuffer()
                vBuf = vb
            }
            vb.clear()
            vb.put(verts, 0, vLen)
            vb.position(0)

            var ib = iBuf
            if (ib == null || ib.capacity() < iLen) {
                ib = ByteBuffer.allocateDirect(max(iLen, 2048) * 2)
                    .order(ByteOrder.nativeOrder())
                    .asShortBuffer()
                iBuf = ib
            }
            ib.clear()
            ib.put(inds, 0, iLen)
            ib.position(0)
        }
    }

    val chunks = ArrayList<BatchChunk>()
    private var cur: BatchChunk
    private var activeCount = 1
    private val uvTmp = FloatArray(4)

    init {
        cur = BatchChunk()
        chunks.add(cur)
    }

    fun clear() {
        activeCount = 1
        cur = chunks[0]
        cur.reset()
    }

    private fun ensureSpace(neededVerts: Int) {
        if (cur.vCount + neededVerts > MAX_VERTS_PER_BATCH) {
            if (activeCount < chunks.size) {
                cur = chunks[activeCount]
                cur.reset()
            } else {
                cur = BatchChunk()
                chunks.add(cur)
            }
            activeCount++
        }
    }

    fun uploadAll() {
        for (i in 0 until activeCount) {
            if (chunks[i].iCount > 0) chunks[i].uploadBuffers()
        }
    }

    fun drawAll(aPos: Int, aNorm: Int, aCol: Int, aUv: Int) {
        for (i in 0 until activeCount) {
            val ch = chunks[i]
            if (ch.iCount == 0) continue
            val vb = ch.vBuf ?: continue
            val ib = ch.iBuf ?: continue

            vb.position(0)
            GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, BYTES_PER_VERT, vb)
            vb.position(3)
            GLES20.glVertexAttribPointer(aNorm, 3, GLES20.GL_FLOAT, false, BYTES_PER_VERT, vb)
            vb.position(6)
            GLES20.glVertexAttribPointer(aCol, 4, GLES20.GL_FLOAT, false, BYTES_PER_VERT, vb)
            vb.position(10)
            GLES20.glVertexAttribPointer(aUv, 2, GLES20.GL_FLOAT, false, BYTES_PER_VERT, vb)

            ib.position(0)
            GLES20.glDrawElements(GLES20.GL_TRIANGLES, ch.iCount, GLES20.GL_UNSIGNED_SHORT, ib)
        }
    }

    fun addQuad(
        p0x: Float, p0y: Float, p0z: Float,
        p1x: Float, p1y: Float, p1z: Float,
        p2x: Float, p2y: Float, p2z: Float,
        p3x: Float, p3y: Float, p3z: Float,
        nx: Float, ny: Float, nz: Float,
        r: Float, g: Float, b: Float, a: Float,
        tileId: Int = Textures.TILE_SOLID,
        u0: Float = 0f, v0: Float = 0f, u1: Float = 1f, v1: Float = 1f
    ) {
        ensureSpace(4)
        Textures.tileUv(tileId, u0, v0, u1, v1, uvTmp)
        val tu0 = uvTmp[0]; val tv0 = uvTmp[1]; val tu1 = uvTmp[2]; val tv1 = uvTmp[3]
        cur.ensureVertSpace(4)
        cur.ensureIndSpace(6)

        val base = cur.vCount
        var o = base * FLOATS_PER_VERT
        val v = cur.verts

        v[o++] = p0x; v[o++] = p0y; v[o++] = p0z; v[o++] = nx; v[o++] = ny; v[o++] = nz
        v[o++] = r; v[o++] = g; v[o++] = b; v[o++] = a; v[o++] = tu0; v[o++] = tv0

        v[o++] = p1x; v[o++] = p1y; v[o++] = p1z; v[o++] = nx; v[o++] = ny; v[o++] = nz
        v[o++] = r; v[o++] = g; v[o++] = b; v[o++] = a; v[o++] = tu1; v[o++] = tv0

        v[o++] = p2x; v[o++] = p2y; v[o++] = p2z; v[o++] = nx; v[o++] = ny; v[o++] = nz
        v[o++] = r; v[o++] = g; v[o++] = b; v[o++] = a; v[o++] = tu1; v[o++] = tv1

        v[o++] = p3x; v[o++] = p3y; v[o++] = p3z; v[o++] = nx; v[o++] = ny; v[o++] = nz
        v[o++] = r; v[o++] = g; v[o++] = b; v[o++] = a; v[o++] = tu0; v[o] = tv1

        var io = cur.iCount
        val idx = cur.inds
        idx[io++] = base.toShort()
        idx[io++] = (base + 1).toShort()
        idx[io++] = (base + 2).toShort()
        idx[io++] = base.toShort()
        idx[io++] = (base + 2).toShort()
        idx[io++] = (base + 3).toShort()

        cur.vCount = base + 4
        cur.iCount = io
    }

    fun addFlatQuad(
        cx: Float, y: Float, cz: Float,
        hx: Float, hz: Float,
        r: Float, g: Float, b: Float, a: Float,
        tileId: Int = Textures.TILE_SOLID,
        yaw: Float = 0f
    ) {
        if (yaw == 0f) {
            addQuad(
                cx - hx, y, cz + hz,
                cx + hx, y, cz + hz,
                cx + hx, y, cz - hz,
                cx - hx, y, cz - hz,
                0f, 1f, 0f, r, g, b, a, tileId
            )
        } else {
            val c = cos(yaw); val s = sin(yaw)
            val p0x = cx - hx * c + hz * s; val p0z = cz + hx * s + hz * c
            val p1x = cx + hx * c + hz * s; val p1z = cz - hx * s + hz * c
            val p2x = cx + hx * c - hz * s; val p2z = cz - hx * s - hz * c
            val p3x = cx - hx * c - hz * s; val p3z = cz + hx * s - hz * c
            addQuad(
                p0x, y, p0z, p1x, y, p1z, p2x, y, p2z, p3x, y, p3z,
                0f, 1f, 0f, r, g, b, a, tileId
            )
        }
    }

    fun addTiledFloor(
        x0: Float, z0: Float, x1: Float, z1: Float,
        y: Float,
        r: Float, g: Float, b: Float, a: Float,
        tileId: Int,
        tileWorldSize: Float = 2f
    ) {
        val dx = x1 - x0
        val dz = z1 - z0
        val nx = max(1, (kotlin.math.abs(dx) / tileWorldSize).roundToInt())
        val nz = max(1, (kotlin.math.abs(dz) / tileWorldSize).roundToInt())
        val sx = dx / nx
        val sz = dz / nz
        for (iz in 0 until nz) {
            val za = z0 + iz * sz
            val zb = za + sz
            for (ix in 0 until nx) {
                val xa = x0 + ix * sx
                val xb = xa + sx
                addQuad(
                    xa, y, zb, xb, y, zb, xb, y, za, xa, y, za,
                    0f, 1f, 0f, r, g, b, a, tileId
                )
            }
        }
    }

    fun addBox(
        cx: Float, cy: Float, cz: Float,
        sx: Float, sy: Float, sz: Float,
        r: Float, g: Float, b: Float, a: Float = 1f,
        tileId: Int = Textures.TILE_SOLID,
        yaw: Float = 0f,
        pitch: Float = 0f,
        bottom: Boolean = false
    ) {
        val hx = sx * 0.5f; val hy = sy * 0.5f; val hz = sz * 0.5f
        val scXR = r * 0.90f; val scXG = g * 0.90f; val scXB = b * 0.92f
        val scZR = r * 0.97f; val scZG = g * 0.97f; val scZB = b * 0.97f

        val cyaw = cos(yaw); val syaw = sin(yaw)
        val cp = cos(pitch); val sp = sin(pitch)

        fun xfX(x: Float, y: Float, z: Float): Float {
            val nz = if (pitch != 0f) y * sp + z * cp else z
            val rx = if (yaw != 0f) x * cyaw + nz * syaw else x
            return cx + rx
        }
        fun xfY(x: Float, y: Float, z: Float): Float {
            val ny = if (pitch != 0f) y * cp - z * sp else y
            return cy + ny
        }
        fun xfZ(x: Float, y: Float, z: Float): Float {
            val nz = if (pitch != 0f) y * sp + z * cp else z
            val rz = if (yaw != 0f) -x * syaw + nz * cyaw else nz
            return cz + rz
        }
        fun xnX(nx: Float, ny: Float, nz: Float): Float {
            val rz = if (pitch != 0f) ny * sp + nz * cp else nz
            return if (yaw != 0f) nx * cyaw + rz * syaw else nx
        }
        fun xnY(nx: Float, ny: Float, nz: Float): Float {
            return if (pitch != 0f) ny * cp - nz * sp else ny
        }
        fun xnZ(nx: Float, ny: Float, nz: Float): Float {
            val rz = if (pitch != 0f) ny * sp + nz * cp else nz
            return if (yaw != 0f) -nx * syaw + rz * cyaw else rz
        }

        val x000 = xfX(-hx, -hy, -hz); val y000 = xfY(-hx, -hy, -hz); val z000 = xfZ(-hx, -hy, -hz)
        val x100 = xfX(hx, -hy, -hz);  val y100 = xfY(hx, -hy, -hz);  val z100 = xfZ(hx, -hy, -hz)
        val x110 = xfX(hx, hy, -hz);   val y110 = xfY(hx, hy, -hz);   val z110 = xfZ(hx, hy, -hz)
        val x010 = xfX(-hx, hy, -hz);  val y010 = xfY(-hx, hy, -hz);  val z010 = xfZ(-hx, hy, -hz)
        val x001 = xfX(-hx, -hy, hz);  val y001 = xfY(-hx, -hy, hz);  val z001 = xfZ(-hx, -hy, hz)
        val x101 = xfX(hx, -hy, hz);   val y101 = xfY(hx, -hy, hz);   val z101 = xfZ(hx, -hy, hz)
        val x111 = xfX(hx, hy, hz);    val y111 = xfY(hx, hy, hz);    val z111 = xfZ(hx, hy, hz)
        val x011 = xfX(-hx, hy, hz);   val y011 = xfY(-hx, hy, hz);   val z011 = xfZ(-hx, hy, hz)

        addQuad(x001, y001, z001, x101, y101, z101, x111, y111, z111, x011, y011, z011,
            xnX(0f, 0f, 1f), xnY(0f, 0f, 1f), xnZ(0f, 0f, 1f), scZR, scZG, scZB, a, tileId)
        addQuad(x100, y100, z100, x000, y000, z000, x010, y010, z010, x110, y110, z110,
            xnX(0f, 0f, -1f), xnY(0f, 0f, -1f), xnZ(0f, 0f, -1f), scZR, scZG, scZB, a, tileId)
        addQuad(x101, y101, z101, x100, y100, z100, x110, y110, z110, x111, y111, z111,
            xnX(1f, 0f, 0f), xnY(1f, 0f, 0f), xnZ(1f, 0f, 0f), scXR, scXG, scXB, a, tileId)
        addQuad(x000, y000, z000, x001, y001, z001, x011, y011, z011, x010, y010, z010,
            xnX(-1f, 0f, 0f), xnY(-1f, 0f, 0f), xnZ(-1f, 0f, 0f), scXR, scXG, scXB, a, tileId)
        addQuad(x011, y011, z011, x111, y111, z111, x110, y110, z110, x010, y010, z010,
            xnX(0f, 1f, 0f), xnY(0f, 1f, 0f), xnZ(0f, 1f, 0f), r, g, b, a, tileId)
        if (bottom) {
            addQuad(x000, y000, z000, x100, y100, z100, x101, y101, z101, x001, y001, z001,
                xnX(0f, -1f, 0f), xnY(0f, -1f, 0f), xnZ(0f, -1f, 0f), scXR, scXG, scXB, a, tileId)
        }
    }

    fun addBoxColor(
        cx: Float, cy: Float, cz: Float,
        sx: Float, sy: Float, sz: Float,
        col: FloatArray,
        tileId: Int = Textures.TILE_SOLID,
        yaw: Float = 0f,
        pitch: Float = 0f
    ) {
        addBox(cx, cy, cz, sx, sy, sz, col[0], col[1], col[2], col[3], tileId, yaw, pitch)
    }

    fun addPyramid(
        cx: Float, yBase: Float, cz: Float,
        sx: Float, height: Float, sz: Float,
        r: Float, g: Float, b: Float, a: Float,
        tileId: Int = Textures.TILE_SOLID
    ) {
        val hx = sx * 0.5f; val hz = sz * 0.5f
        val ay = yBase + height
        fun tri(ax: Float, az: Float, bx: Float, bz: Float, mulR: Float, mulG: Float, mulB: Float) {
            val ux = bx - ax; val uy = 0f; val uz = bz - az
            val vx = cx - ax; val vy = ay - yBase; val vz = cz - az
            var nx = uy * vz - uz * vy
            var ny = uz * vx - ux * vz
            var nz = ux * vy - uy * vx
            val ln = sqrt(nx * nx + ny * ny + nz * nz).let { if (it == 0f) 1f else it }
            nx /= ln; ny /= ln; nz /= ln
            addQuad(ax, yBase, az, bx, yBase, bz, cx, ay, cz, cx, ay, cz,
                nx, ny, nz, r * mulR, g * mulG, b * mulB, a, tileId)
        }
        tri(cx - hx, cz + hz, cx + hx, cz + hz, 1f, 1f, 1f)
        tri(cx + hx, cz + hz, cx + hx, cz - hz, 0.88f, 0.88f, 0.90f)
        tri(cx + hx, cz - hz, cx - hx, cz - hz, 0.82f, 0.82f, 0.85f)
        tri(cx - hx, cz - hz, cx - hx, cz + hz, 0.92f, 0.92f, 0.94f)
    }

    fun addCylinder(
        cx: Float, y0: Float, cz: Float,
        radius: Float, height: Float,
        r: Float, g: Float, b: Float, a: Float = 1f,
        segments: Int = 6,
        tileId: Int = Textures.TILE_SOLID,
        capTop: Boolean = true,
        topRadius: Float = radius
    ) {
        val y1 = y0 + height
        val step = (2.0 * PI / segments).toFloat()
        for (i in 0 until segments) {
            val a0 = i * step
            val a1 = (i + 1) * step
            val c0 = cos(a0); val s0 = sin(a0)
            val c1 = cos(a1); val s1 = sin(a1)
            val am = (a0 + a1) * 0.5f
            val nx = cos(am); val nz = sin(am)
            val shade = 0.88f + 0.14f * nx
            val ny = if (topRadius < radius) 0.25f else 0f
            addQuad(
                cx + c1 * radius, y0, cz + s1 * radius,
                cx + c0 * radius, y0, cz + s0 * radius,
                cx + c0 * topRadius, y1, cz + s0 * topRadius,
                cx + c1 * topRadius, y1, cz + s1 * topRadius,
                nx, ny, nz, r * shade, g * shade, b * shade, a, tileId
            )
            if (capTop && topRadius > 0.01f) {
                addQuad(
                    cx, y1, cz,
                    cx + c0 * topRadius, y1, cz + s0 * topRadius,
                    cx + c1 * topRadius, y1, cz + s1 * topRadius,
                    cx, y1, cz,
                    0f, 1f, 0f, r, g, b, a, tileId
                )
            }
        }
    }

    fun addWallSegment(
        x0: Float, z0: Float, x1: Float, z1: Float,
        y0: Float, height: Float, thickness: Float,
        col: FloatArray, tileId: Int
    ) {
        val dx = x1 - x0; val dz = z1 - z0
        val length = sqrt(dx * dx + dz * dz)
        if (length < 0.01f) return
        val yaw = atan2(-dz, dx)
        val segs = max(1, (length / 2.6f).roundToInt())
        val segLen = length / segs
        val ux = dx / length; val uz = dz / length
        for (i in 0 until segs) {
            val sx = x0 + ux * (i + 0.5f) * segLen
            val sz = z0 + uz * (i + 0.5f) * segLen
            addBox(sx, y0 + height * 0.5f, sz, segLen + 0.01f, height, thickness, col[0], col[1], col[2], col[3], tileId, yaw)
        }
    }
}
