package org.bonblon.deadblock3d.engine

import android.opengl.GLES20
import java.nio.ByteBuffer
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

/** Procedural 4x4 RGBA pixel-art texture atlas (GL_NEAREST for crisp retro look). */
object Textures {
    const val ATLAS_GRID = 4
    const val TILE_SIZE = 32   // Crisp chunky pixel-art texels (128x128 total atlas)
    const val ATLAS_SIZE = ATLAS_GRID * TILE_SIZE

    const val TILE_SOLID = 0
    const val TILE_GRASS = 1
    const val TILE_ASPHALT = 2
    const val TILE_SIDEWALK = 3
    const val TILE_WOOD = 4
    const val TILE_BRICK = 5
    const val TILE_PLASTER = 6
    const val TILE_ROOF = 7
    const val TILE_FLOOR_WOOD = 8
    const val TILE_FLOOR_TILE = 9
    const val TILE_METAL = 10
    const val TILE_FOLIAGE = 11
    const val TILE_DIRT = 12
    const val TILE_SHADOW = 13
    const val TILE_BLOOD = 14
    const val TILE_GLOW = 15

    fun tileUv(
        tileId: Int,
        u0: Float = 0f,
        v0: Float = 0f,
        u1: Float = 1f,
        v1: Float = 1f,
        out: FloatArray
    ) {
        val col = tileId % ATLAS_GRID
        val row = tileId / ATLAS_GRID
        val step = 1f / ATLAS_GRID
        val pad = 0.008f
        val inner = step - 2f * pad
        out[0] = col * step + pad + inner * u0
        out[1] = row * step + pad + inner * v0
        out[2] = col * step + pad + inner * u1
        out[3] = row * step + pad + inner * v1
    }

    private fun put(buf: ByteArray, x: Int, y: Int, r: Int, g: Int, b: Int, a: Int = 255) {
        val idx = (y * ATLAS_SIZE + x) * 4
        buf[idx] = r.coerceIn(0, 255).toByte()
        buf[idx + 1] = g.coerceIn(0, 255).toByte()
        buf[idx + 2] = b.coerceIn(0, 255).toByte()
        buf[idx + 3] = a.coerceIn(0, 255).toByte()
    }

    private fun buildAtlasBytes(): ByteArray {
        val buf = ByteArray(ATLAS_SIZE * ATLAS_SIZE * 4)
        val rng = Random(1337)
        val half = (TILE_SIZE - 1) * 0.5f

        for (tid in 0 until 16) {
            val ox = (tid % ATLAS_GRID) * TILE_SIZE
            val oy = (tid / ATLAS_GRID) * TILE_SIZE
            for (ly in 0 until TILE_SIZE) {
                for (lx in 0 until TILE_SIZE) {
                    val x = ox + lx
                    val y = oy + ly
                    when (tid) {
                        TILE_SOLID -> put(buf, x, y, 255, 255, 255, 255)

                        TILE_GRASS -> {
                            val n = rng.nextInt(-22, 23)
                            val blade = if ((lx * 7 + ly * 3) % 11 == 0) 20 else 0
                            val tuft = if ((lx * 5 + ly * 9) % 13 == 0) -18 else 0
                            val v = 210 + n + blade + tuft
                            put(buf, x, y, v - 10, v + 8, v - 26)
                        }

                        TILE_ASPHALT -> {
                            val n = rng.nextInt(-18, 19)
                            val speck = if (rng.nextFloat() < 0.06f) 24 else 0
                            val crack = if (abs(((lx - ly * 0.7f) % 19f) - 9f) < 0.7f && rng.nextFloat() < 0.6f) -44 else 0
                            val v = 196 + n + speck + crack
                            put(buf, x, y, v, v, v + 6)
                        }

                        TILE_SIDEWALK -> {
                            val seam = if (lx == 0 || lx == 15 || lx == 16 || lx == 31 || ly == 0 || ly == 15 || ly == 16 || ly == 31) -48 else 0
                            val bevel = if (lx == 1 || lx == 17 || ly == 1 || ly == 17) 18 else 0
                            val n = rng.nextInt(-10, 11)
                            val v = 224 + seam + bevel + n
                            put(buf, x, y, v, v - 2, v - 6)
                        }

                        TILE_WOOD -> {
                            val plank = (ly % 8 == 0)
                            val grain = ((lx * 3 + (ly / 8) * 7) % 5 - 2) * 5
                            val shade = if (plank) -62 else (grain + rng.nextInt(-8, 9))
                            val nail = if (ly % 8 == 4 && (lx == 3 || lx == 28)) -54 else 0
                            val v = 216 + shade + nail
                            put(buf, x, y, v + 10, v - 2, v - 20)
                        }

                        TILE_BRICK -> {
                            val row = ly / 6
                            val off = (row % 2) * 8
                            val mortar = (ly % 6 == 0 || (lx + off) % 16 == 0)
                            if (mortar) {
                                val v = 168 + rng.nextInt(-8, 9)
                                put(buf, x, y, v, v - 4, v - 10)
                            } else {
                                val bv = ((row * 13 + (lx + off) / 16 * 29) % 28) - 14
                                val v = 216 + bv + rng.nextInt(-12, 13)
                                put(buf, x, y, v + 14, v - 10, v - 16)
                            }
                        }

                        TILE_PLASTER -> {
                            val n = rng.nextInt(-10, 11)
                            val stain = if (ly < 5 || ly > 27) -22 else 0
                            val v = 228 + n + stain
                            put(buf, x, y, v, v - 4, v - 10)
                        }

                        TILE_ROOF -> {
                            val row = ly / 4
                            val off = (row % 2) * 4
                            val edge = if (ly % 4 == 0) -48 else 0
                            val gap = if ((lx + off) % 8 == 0) -24 else 0
                            val v = 212 + edge + gap + rng.nextInt(-10, 11)
                            put(buf, x, y, v, v, v + 6)
                        }

                        TILE_FLOOR_WOOD -> {
                            val strip = (lx % 5 == 0)
                            val joint = ((ly + (lx / 5) * 11) % 16 == 0)
                            val shade = if (strip || joint) -48 else (((lx / 5) * 17) % 18 - 9)
                            val v = 214 + shade + rng.nextInt(-6, 7)
                            put(buf, x, y, v + 10, v - 2, v - 18)
                        }

                        TILE_FLOOR_TILE -> {
                            val chk = ((lx / 8) + (ly / 8)) % 2
                            val grout = (lx % 8 == 0 || ly % 8 == 0)
                            val v = (if (grout) 152 else if (chk == 0) 240 else 194) + rng.nextInt(-6, 7)
                            put(buf, x, y, v, v, v - 2)
                        }

                        TILE_METAL -> {
                            val rib = if (lx % 4 < 2) 16 else -16
                            val rivet = if ((ly == 2 || ly == 29) && lx % 8 == 4) -42 else 0
                            val v = 218 + rib + rivet + rng.nextInt(-6, 7)
                            put(buf, x, y, v, v + 2, v + 8)
                        }

                        TILE_FOLIAGE -> {
                            val d = ((lx * 13 + ly * 7) % 11) - 5
                            val hi = if ((lx + ly * 3) % 13 == 0) 26 else 0
                            val v = 204 + d * 4 + rng.nextInt(-16, 17) + hi
                            put(buf, x, y, v - 16, v + 16, v - 20)
                        }

                        TILE_DIRT -> {
                            val n = rng.nextInt(-20, 21)
                            val peb = if (rng.nextFloat() < 0.05f) 28 else if (rng.nextFloat() < 0.05f) -26 else 0
                            val v = 202 + n + peb
                            put(buf, x, y, v + 12, v - 4, v - 24)
                        }

                        TILE_SHADOW -> {
                            val dx = (lx - half) / (half * 0.94f)
                            val dy = (ly - half) / (half * 0.94f)
                            val r2 = dx * dx + dy * dy
                            // Stepped retro pixel shadow ring
                            val a = when {
                                r2 < 0.35f -> 180
                                r2 < 0.68f -> 125
                                r2 < 0.96f -> 60
                                else -> 0
                            }
                            put(buf, x, y, 0, 0, 0, a)
                        }

                        TILE_BLOOD -> {
                            val dx = (lx - half) / (half * 0.80f)
                            val dy = (ly - half) / (half * 0.80f)
                            val dist = sqrt(dx * dx + dy * dy)
                            val ang = atan2(dy.toDouble(), dx.toDouble()).toFloat()
                            val wobble = 0.66f + 0.20f * sin(ang * 3f + 0.7f) + 0.14f * cos(ang * 5f - 0.4f)
                            when {
                                dist < wobble -> {
                                    val core = (1f - dist / wobble).coerceAtLeast(0f)
                                    put(buf, x, y, 128 + (48 * core).toInt(), 10, 10, 240)
                                }
                                dist < wobble + 0.18f && (lx * 11 + ly * 17) % 11 < 2 -> {
                                    put(buf, x, y, 105, 8, 8, 220)
                                }
                                else -> put(buf, x, y, 105, 8, 8, 0)
                            }
                        }

                        TILE_GLOW -> {
                            val dx = (lx - half) / half
                            val dy = (ly - half) / half
                            val r = sqrt(dx * dx + dy * dy)
                            val raw = (1f - r).coerceAtLeast(0f)
                            // Pixel-quantized soft glow
                            val a = ((raw * raw * 5f).toInt() / 5f * 205f).toInt()
                            put(buf, x, y, 255, 255, 255, a)
                        }
                    }
                }
            }
        }
        return buf
    }

    fun uploadAtlasTexture(): Int {
        val ids = IntArray(1)
        GLES20.glGenTextures(1, ids, 0)
        val texId = ids[0]
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, texId)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_NEAREST)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_NEAREST)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE)

        val bytes = buildAtlasBytes()
        val bb = ByteBuffer.allocateDirect(bytes.size)
        bb.put(bytes).position(0)
        GLES20.glTexImage2D(
            GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA,
            ATLAS_SIZE, ATLAS_SIZE, 0,
            GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, bb
        )
        return texId
    }
}
