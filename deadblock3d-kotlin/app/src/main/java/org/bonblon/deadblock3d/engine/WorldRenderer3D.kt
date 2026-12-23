package org.bonblon.deadblock3d.engine

import android.opengl.GLES20
import android.opengl.GLSurfaceView
import android.os.SystemClock
import org.bonblon.deadblock3d.game.CarProp
import org.bonblon.deadblock3d.game.Constants
import org.bonblon.deadblock3d.game.GameSimulation
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import javax.microedition.khronos.egl.EGLConfig
import javax.microedition.khronos.opengles.GL10
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * OpenGL ES 2.0 3D scene renderer with pixel-art low-resolution offscreen FBO
 * (renders at crisp retro scale and blits fullscreen with GL_NEAREST).
 */
class WorldRenderer3D(
    val sim: GameSimulation,
    private val onHudFrame: (() -> Unit)? = null
) : GLSurfaceView.Renderer {

    @Volatile var zoomLevel = 1.0f // 0.78 close, 1.0 normal, 1.32 far
    var camTargetX = 0f
    var camTargetZ = 6f
    private var camX = 0f; private var camY = 18f; private var camZ = 22f

    private var screenW = 1; private var screenH = 1
    private var fboW = 480; private var fboH = 270
    private var fboId = 0; private var fboColorTex = 0; private var fboDepthRb = 0

    private var worldProg = 0; private var blitProg = 0
    private var atlasTex = 0

    // World shader handles
    private var aPos = 0; private var aNorm = 0; private var aCol = 0; private var aUv = 0
    private var uMvp = 0; private var uModel = 0; private var uTex = 0
    private var uCamPos = 0; private var uSunDir = 0; private var uSunColor = 0
    private var uAmbSky = 0; private var uAmbGround = 0; private var uFogColor = 0
    private var uFogStart = 0; private var uFogEnd = 0; private var uAlpha = 0
    private var uFlashPos = 0; private var uFlashDir = 0; private var uFlashInt = 0
    private var uMuzzlePos = 0; private var uMuzzleInt = 0

    // Blit shader handles
    private var bPos = 0; private var bUv = 0; private var bTex = 0
    private val blitQuad: FloatBuffer = ByteBuffer.allocateDirect(16 * 4)
        .order(ByteOrder.nativeOrder()).asFloatBuffer().apply {
            put(floatArrayOf(
                -1f, -1f, 0f, 0f,
                 1f, -1f, 1f, 0f,
                -1f,  1f, 0f, 1f,
                 1f,  1f, 1f, 1f
            ))
            position(0)
        }

    private val staticBatch = MeshBatch()
    private val dynBatch = MeshBatch()
    private val fxBatch = MeshBatch()
    private val modelMat = Math3d.mat4Identity()
    private val mvpMat = FloatArray(16)
    private var lastFrameNs = 0L

    fun cycleZoom() {
        zoomLevel = when {
            zoomLevel < 0.9f -> 1.0f
            zoomLevel < 1.15f -> 1.32f
            else -> 0.78f
        }
    }

    /** Convert 2D screen joystick vector (sx right, sy up) into camera-aligned world (dx, dz). */
    fun screenToWorldDir(sx: Float, sy: Float, out: FloatArray) {
        var fx = -0.68f; var fz = -0.82f
        val fl = hypot(fx, fz)
        fx /= fl; fz /= fl
        val rx = -fz; val rz = fx
        out[0] = rx * sx + fx * sy
        out[1] = rz * sx + fz * sy
    }

    private fun compileShader(type: Int, src: String): Int {
        val sh = GLES20.glCreateShader(type)
        GLES20.glShaderSource(sh, src)
        GLES20.glCompileShader(sh)
        return sh
    }

    private fun linkProgram(vs: String, fs: String): Int {
        val prog = GLES20.glCreateProgram()
        val v = compileShader(GLES20.GL_VERTEX_SHADER, vs)
        val f = compileShader(GLES20.GL_FRAGMENT_SHADER, fs)
        GLES20.glAttachShader(prog, v)
        GLES20.glAttachShader(prog, f)
        GLES20.glLinkProgram(prog)
        GLES20.glDeleteShader(v)
        GLES20.glDeleteShader(f)
        return prog
    }

    override fun onSurfaceCreated(gl: GL10?, config: EGLConfig?) {
        worldProg = linkProgram(Shaders.WORLD_VERTEX_SHADER, Shaders.WORLD_FRAGMENT_SHADER)
        aPos = GLES20.glGetAttribLocation(worldProg, "v_pos")
        aNorm = GLES20.glGetAttribLocation(worldProg, "v_normal")
        aCol = GLES20.glGetAttribLocation(worldProg, "v_color")
        aUv = GLES20.glGetAttribLocation(worldProg, "v_uv")
        uMvp = GLES20.glGetUniformLocation(worldProg, "u_mvp")
        uModel = GLES20.glGetUniformLocation(worldProg, "u_model")
        uTex = GLES20.glGetUniformLocation(worldProg, "u_tex")
        uCamPos = GLES20.glGetUniformLocation(worldProg, "u_cam_pos")
        uSunDir = GLES20.glGetUniformLocation(worldProg, "u_sun_dir")
        uSunColor = GLES20.glGetUniformLocation(worldProg, "u_sun_color")
        uAmbSky = GLES20.glGetUniformLocation(worldProg, "u_ambient_sky")
        uAmbGround = GLES20.glGetUniformLocation(worldProg, "u_ambient_ground")
        uFogColor = GLES20.glGetUniformLocation(worldProg, "u_fog_color")
        uFogStart = GLES20.glGetUniformLocation(worldProg, "u_fog_start")
        uFogEnd = GLES20.glGetUniformLocation(worldProg, "u_fog_end")
        uAlpha = GLES20.glGetUniformLocation(worldProg, "u_alpha")
        uFlashPos = GLES20.glGetUniformLocation(worldProg, "u_flash_pos")
        uFlashDir = GLES20.glGetUniformLocation(worldProg, "u_flash_dir")
        uFlashInt = GLES20.glGetUniformLocation(worldProg, "u_flash_intensity")
        uMuzzlePos = GLES20.glGetUniformLocation(worldProg, "u_muzzle_pos")
        uMuzzleInt = GLES20.glGetUniformLocation(worldProg, "u_muzzle_intensity")

        blitProg = linkProgram(Shaders.BLIT_VERTEX_SHADER, Shaders.BLIT_FRAGMENT_SHADER)
        bPos = GLES20.glGetAttribLocation(blitProg, "a_pos")
        bUv = GLES20.glGetAttribLocation(blitProg, "a_uv")
        bTex = GLES20.glGetUniformLocation(blitProg, "u_tex")

        atlasTex = Textures.uploadAtlasTexture()
        rebuildStaticWorld()
        lastFrameNs = SystemClock.elapsedRealtimeNanos()
    }

    override fun onSurfaceChanged(gl: GL10?, width: Int, height: Int) {
        screenW = max(1, width)
        screenH = max(1, height)
        // Pixel-art low-res render target (target ~270px tall, crisp GL_NEAREST upscale!)
        val targetH = 270
        fboH = targetH.coerceAtMost(screenH)
        fboW = max(64, (fboH.toFloat() * screenW / screenH).roundToInt())
        createFbo(fboW, fboH)
    }

    private fun createFbo(w: Int, h: Int) {
        if (fboId != 0) {
            GLES20.glDeleteFramebuffers(1, intArrayOf(fboId), 0)
            GLES20.glDeleteTextures(1, intArrayOf(fboColorTex), 0)
            GLES20.glDeleteRenderbuffers(1, intArrayOf(fboDepthRb), 0)
        }
        val texIds = IntArray(1)
        GLES20.glGenTextures(1, texIds, 0)
        fboColorTex = texIds[0]
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, fboColorTex)
        GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, w, h, 0, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_NEAREST)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_NEAREST)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE)

        val rbIds = IntArray(1)
        GLES20.glGenRenderbuffers(1, rbIds, 0)
        fboDepthRb = rbIds[0]
        GLES20.glBindRenderbuffer(GLES20.GL_RENDERBUFFER, fboDepthRb)
        GLES20.glRenderbufferStorage(GLES20.GL_RENDERBUFFER, GLES20.GL_DEPTH_COMPONENT16, w, h)

        val fbIds = IntArray(1)
        GLES20.glGenFramebuffers(1, fbIds, 0)
        fboId = fbIds[0]
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, fboId)
        GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_TEXTURE_2D, fboColorTex, 0)
        GLES20.glFramebufferRenderbuffer(GLES20.GL_FRAMEBUFFER, GLES20.GL_DEPTH_ATTACHMENT, GLES20.GL_RENDERBUFFER, fboDepthRb)
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0)
    }

    private fun rebuildStaticWorld() {
        val w = sim.world
        val batch = staticBatch
        batch.clear()
        val wh = Constants.WORLD_HALF

        // Base terrain grass
        batch.addTiledFloor(-wh - 10f, -wh - 10f, wh + 10f, wh + 10f, 0f, 0.36f, 0.42f, 0.27f, 1f, Textures.TILE_GRASS, 4f)

        // Asphalt roads
        for (r in w.roadRects) {
            batch.addTiledFloor(r.x0, r.z0, r.x1, r.z1, 0.025f, 0.24f, 0.25f, 0.26f, 1f, Textures.TILE_ASPHALT, 3f)
        }
        for (rx in -36..36 step 4) {
            if (abs(rx) > 5) batch.addFlatQuad(rx.toFloat(), 0.04f, 0f, 1.15f, 0.13f, 0.76f, 0.64f, 0.26f, 1f)
        }
        for (rz in -36..36 step 4) {
            if (abs(rz) > 5) batch.addFlatQuad(0f, 0.04f, rz.toFloat(), 0.13f, 1.15f, 0.76f, 0.64f, 0.26f, 1f)
        }
        for (i in -3..3) {
            val off = i * 1.15f
            batch.addFlatQuad(off, 0.042f, -5.2f, 0.34f, 0.75f, 0.78f, 0.78f, 0.74f, 1f)
            batch.addFlatQuad(off, 0.042f, 5.2f, 0.34f, 0.75f, 0.78f, 0.78f, 0.74f, 1f)
            batch.addFlatQuad(-5.2f, 0.042f, off, 0.75f, 0.34f, 0.78f, 0.78f, 0.74f, 1f)
            batch.addFlatQuad(5.2f, 0.042f, off, 0.75f, 0.34f, 0.78f, 0.78f, 0.74f, 1f)
        }

        // Sidewalks
        for (r in w.sidewalkRects) {
            batch.addTiledFloor(r.x0, r.z0, r.x1, r.z1, 0.055f, 0.58f, 0.56f, 0.52f, 1f, Textures.TILE_SIDEWALK, 2.6f)
        }

        // Buildings (walls, lintels, signs, windows, interior furniture)
        val doorW = 1.6f
        for (b in w.buildings) {
            batch.addTiledFloor(b.x0, b.z0, b.x1, b.z1, 0.075f, 0.68f, 0.62f, 0.54f, 1f, b.floorTile, 2f)

            val sides = listOf(
                Triple(b.z0, b.x0 to b.x1, true),
                Triple(b.z1, b.x0 to b.x1, true),
                Triple(b.x0, b.z0 to b.z1, false),
                Triple(b.x1, b.z0 to b.z1, false)
            )
            for ((fixed, span, horiz) in sides) {
                val (p0, p1) = span
                val gaps = ArrayList<Float>()
                for (d in b.doors) {
                    if (horiz && d.horizontal && abs(d.cz - fixed) < 0.25f) gaps.add(d.cx)
                    else if (!horiz && !d.horizontal && abs(d.cx - fixed) < 0.25f) gaps.add(d.cz)
                }
                gaps.sort()
                var cur = p0
                for (g in gaps) {
                    val g0 = max(p0, g - doorW * 0.5f)
                    val g1 = min(p1, g + doorW * 0.5f)
                    if (g0 - cur > 0.1f) {
                        if (horiz) batch.addWallSegment(cur, fixed, g0, fixed, 0.06f, Constants.WALL_HEIGHT, Constants.WALL_THICK, b.wallColor, b.wallTile)
                        else batch.addWallSegment(fixed, cur, fixed, g0, 0.06f, Constants.WALL_HEIGHT, Constants.WALL_THICK, b.wallColor, b.wallTile)
                    }
                    if (horiz) batch.addBoxColor((g0 + g1) * 0.5f, 2.75f, fixed, g1 - g0 + 0.08f, 1f, Constants.WALL_THICK, b.wallColor, b.wallTile)
                    else batch.addBoxColor(fixed, 2.75f, (g0 + g1) * 0.5f, Constants.WALL_THICK, 1f, g1 - g0 + 0.08f, b.wallColor, b.wallTile)
                    cur = g1
                }
                if (p1 - cur > 0.1f) {
                    if (horiz) batch.addWallSegment(cur, fixed, p1, fixed, 0.06f, Constants.WALL_HEIGHT, Constants.WALL_THICK, b.wallColor, b.wallTile)
                    else batch.addWallSegment(fixed, cur, fixed, p1, 0.06f, Constants.WALL_HEIGHT, Constants.WALL_THICK, b.wallColor, b.wallTile)
                }
            }

            val cx = (b.x0 + b.x1) * 0.5f
            val bw = b.x1 - b.x0
            batch.addBoxColor(cx, Constants.WALL_HEIGHT + 0.08f, b.z1 + 0.12f, bw + 0.35f, 0.24f, 0.32f, b.signColor)
            batch.addBoxColor(cx, Constants.WALL_HEIGHT + 0.08f, b.z0 - 0.12f, bw + 0.35f, 0.24f, 0.32f, b.signColor)

            for (win in b.windows) {
                if (win.isXWall) {
                    batch.addBox(win.cx, 1.55f, win.cz, win.w + 0.18f, 1.25f, Constants.WALL_THICK + 0.08f, 0.18f, 0.16f, 0.14f, 1f)
                    batch.addBox(win.cx, 1.55f, win.cz, win.w, 1.02f, Constants.WALL_THICK + 0.12f, 0.24f, 0.36f, 0.44f, 1f)
                } else {
                    batch.addBox(win.cx, 1.55f, win.cz, Constants.WALL_THICK + 0.08f, 1.25f, win.w + 0.18f, 0.18f, 0.16f, 0.14f, 1f)
                    batch.addBox(win.cx, 1.55f, win.cz, Constants.WALL_THICK + 0.12f, 1.02f, win.w, 0.24f, 0.36f, 0.44f, 1f)
                }
            }
            for (ib in b.interiorBoxes) {
                batch.addBoxColor(ib.cx, 0.075f + ib.sy * 0.5f, ib.cz, ib.sx, ib.sy, ib.sz, ib.color, ib.tileId)
            }
        }

        // Cars
        for (car in w.cars) addCarMesh(batch, car)

        // Crates & dumpsters
        for (cr in w.crates) batch.addBoxColor(cr.x, cr.s * 0.5f, cr.z, cr.s, cr.s, cr.s, cr.color, Textures.TILE_WOOD)
        for (dm in w.dumpsters) {
            batch.addBoxColor(dm.x, 0.65f, dm.z, 1.9f, 1.3f, 1.15f, dm.color, Textures.TILE_METAL, dm.yaw)
            batch.addBox(dm.x, 1.36f, dm.z, 1.96f, 0.14f, 1.22f, 0.14f, 0.16f, 0.16f, 1f, Textures.TILE_SOLID, dm.yaw)
        }

        // Fences
        for (f in w.fences) {
            val dx = f.x1 - f.x0; val dz = f.z1 - f.z0
            val len = hypot(dx, dz)
            if (len < 0.2f) continue
            val yaw = kotlin.math.atan2(-dz, dx)
            val cx = (f.x0 + f.x1) * 0.5f; val cz = (f.z0 + f.z1) * 0.5f
            batch.addBox(cx, 0.55f, cz, len, 0.16f, 0.10f, 0.48f, 0.36f, 0.24f, 1f, Textures.TILE_WOOD, yaw)
            batch.addBox(cx, 1.05f, cz, len, 0.16f, 0.10f, 0.48f, 0.36f, 0.24f, 1f, Textures.TILE_WOOD, yaw)
            val posts = max(2, (len / 2.2f).roundToInt() + 1)
            for (i in 0 until posts) {
                val t = i.toFloat() / (posts - 1)
                batch.addBox(f.x0 + dx * t, 0.66f, f.z0 + dz * t, 0.18f, 1.32f, 0.18f, 0.38f, 0.28f, 0.18f, 1f, Textures.TILE_WOOD)
            }
        }

        // Trees
        for (tr in w.trees) {
            batch.addCylinder(tr.x, 0f, tr.z, tr.radius * 0.65f, tr.height * 0.48f, 0.34f, 0.24f, 0.16f, 1f, 6, Textures.TILE_WOOD)
            if (tr.kind == "pine") {
                batch.addCylinder(tr.x, tr.height * 0.28f, tr.z, 1.75f, 1.65f, tr.color[0], tr.color[1], tr.color[2], 1f, 6, Textures.TILE_FOLIAGE, true, 0.55f)
                batch.addCylinder(tr.x, tr.height * 0.52f, tr.z, 1.35f, 1.55f, tr.color[0], tr.color[1], tr.color[2], 1f, 6, Textures.TILE_FOLIAGE, true, 0.35f)
                batch.addCylinder(tr.x, tr.height * 0.74f, tr.z, 0.85f, 1.35f, tr.color[0], tr.color[1], tr.color[2], 1f, 6, Textures.TILE_FOLIAGE, true, 0.05f)
            } else {
                batch.addBoxColor(tr.x, tr.height * 0.62f, tr.z, 2.75f, 1.85f, 2.75f, tr.color, Textures.TILE_FOLIAGE, 0.45f)
                batch.addBox(tr.x + 0.15f, tr.height * 0.82f, tr.z - 0.1f, 1.85f, 1.25f, 1.85f,
                    tr.color[0] * 1.12f, tr.color[1] * 1.12f, tr.color[2] * 1.05f, 1f, Textures.TILE_FOLIAGE, 1.05f)
            }
        }

        // Streetlamps
        for (lm in w.lamps) {
            batch.addCylinder(lm.x, 0f, lm.z, 0.10f, 4.9f, 0.20f, 0.22f, 0.24f, 1f, 6, Textures.TILE_METAL)
            val ax = lm.x + sin(lm.yaw) * 0.65f; val az = lm.z + cos(lm.yaw) * 0.65f
            batch.addBox(ax, 4.88f, az, 0.24f, 0.12f, 1.35f, 0.22f, 0.24f, 0.26f, 1f, Textures.TILE_METAL, lm.yaw)
            val hx = lm.x + sin(lm.yaw) * 1.15f; val hz = lm.z + cos(lm.yaw) * 1.15f
            batch.addBox(hx, 4.78f, hz, 0.42f, 0.16f, 0.34f, 0.98f, 0.88f, 0.56f, 1f, Textures.TILE_SOLID, lm.yaw)
        }
        batch.uploadAll()
    }

    private fun addCarMesh(batch: MeshBatch, car: CarProp) {
        val c = cos(car.yaw); val s = sin(car.yaw)
        fun locX(lx: Float, lz: Float) = car.x + lx * c + lz * s
        fun locZ(lx: Float, lz: Float) = car.z - lx * s + lz * c

        val W: Float
        if (car.kind == "van") {
            W = 2.05f
            batch.addBoxColor(car.x, 0.72f, car.z, 4.7f, 1.05f, W, car.color, Textures.TILE_METAL, car.yaw)
            batch.addBoxColor(locX(-0.35f, 0f), 1.56f, locZ(-0.35f, 0f), 3.6f, 0.92f, W - 0.12f, car.color, Textures.TILE_METAL, car.yaw)
            batch.addBox(locX(1.48f, 0f), 1.52f, locZ(1.48f, 0f), 0.14f, 0.68f, W - 0.32f, 0.16f, 0.24f, 0.30f, 1f, Textures.TILE_SOLID, car.yaw)
        } else {
            W = 1.88f
            batch.addBoxColor(car.x, 0.62f, car.z, 4.2f, 0.68f, W, car.color, Textures.TILE_METAL, car.yaw)
            val cab = if (car.kind == "police") floatArrayOf(0.86f, 0.86f, 0.84f, 1f) else car.color
            val rx = locX(-0.15f, 0f); val rz = locZ(-0.15f, 0f)
            batch.addBoxColor(rx, 1.24f, rz, 2.15f, 0.66f, W - 0.22f, cab, Textures.TILE_METAL, car.yaw)
            batch.addBox(locX(0.92f, 0f), 1.22f, locZ(0.92f, 0f), 0.14f, 0.50f, W - 0.36f, 0.16f, 0.24f, 0.30f, 1f, Textures.TILE_SOLID, car.yaw)
            batch.addBox(locX(-1.22f, 0f), 1.22f, locZ(-1.22f, 0f), 0.14f, 0.50f, W - 0.36f, 0.16f, 0.24f, 0.30f, 1f, Textures.TILE_SOLID, car.yaw)
            if (car.kind == "police") {
                batch.addBox(rx, 1.62f, rz, 0.30f, 0.14f, 0.96f, 0.86f, 0.18f, 0.18f, 1f, Textures.TILE_SOLID, car.yaw)
            }
        }
        for (wl in floatArrayOf(-1.35f, 1.35f)) {
            for (ww in floatArrayOf(-W * 0.48f, W * 0.48f)) {
                batch.addBox(locX(wl, ww), 0.32f, locZ(wl, ww), 0.62f, 0.58f, 0.28f, 0.10f, 0.10f, 0.11f, 1f, Textures.TILE_SOLID, car.yaw)
            }
        }
    }

    private fun addCharacter(
        batch: MeshBatch, x: Float, z: Float, yaw: Float, scale: Float,
        skinIn: FloatArray, shirtIn: FloatArray, pantsIn: FloatArray,
        walkPhase: Float, swingT: Float = 0f, hitFlash: Float = 0f,
        weaponId: String? = null, backpack: Boolean = false,
        zombieArms: Boolean = false, deadTimer: Float = -1f
    ) {
        val shirt = if (hitFlash > 0f) floatArrayOf(0.95f, 0.26f, 0.22f, 1f) else shirtIn
        val skin = if (hitFlash > 0f) floatArrayOf(0.98f, 0.58f, 0.50f, 1f) else skinIn
        val pants = if (hitFlash > 0f) floatArrayOf(0.72f, 0.22f, 0.20f, 1f) else pantsIn
        val c = cos(yaw); val s = sin(yaw)

        fun locX(lx: Float, lz: Float) = x + (lx * c + lz * s) * scale
        fun locZ(lx: Float, lz: Float) = z + (-lx * s + lz * c) * scale

        if (deadTimer >= 0f) {
            val alpha = Math3d.clamp(1f - max(0f, deadTimer - 15f) / 7f, 0f, 1f)
            batch.addBox(x, 0.14f * scale, z, 0.55f * scale, 0.24f * scale, 0.78f * scale,
                shirt[0] * 0.72f, shirt[1] * 0.72f, shirt[2] * 0.72f, alpha, Textures.TILE_SOLID, yaw)
            batch.addBox(locX(0f, 0.55f), 0.18f * scale, locZ(0f, 0.55f), 0.34f * scale, 0.28f * scale, 0.34f * scale,
                skin[0] * 0.72f, skin[1] * 0.72f, skin[2] * 0.72f, alpha, Textures.TILE_SOLID, yaw)
            batch.addBox(locX(0f, -0.62f), 0.12f * scale, locZ(0f, -0.62f), 0.44f * scale, 0.20f * scale, 0.62f * scale,
                pants[0] * 0.72f, pants[1] * 0.72f, pants[2] * 0.72f, alpha, Textures.TILE_SOLID, yaw)
            return
        }

        val bob = abs(sin(walkPhase)) * 0.06f
        val legSwing = sin(walkPhase) * 0.45f

        for ((sx, ph) in listOf(-0.15f to legSwing, 0.15f to -legSwing)) {
            batch.addBoxColor(locX(sx, sin(ph) * 0.14f), 0.42f * scale, locZ(sx, sin(ph) * 0.14f),
                0.22f * scale, 0.78f * scale, 0.24f * scale, pants, Textures.TILE_SOLID, yaw, ph)
        }
        batch.addBoxColor(x, (1.12f + bob) * scale, z, 0.54f * scale, 0.68f * scale, 0.32f * scale, shirt, Textures.TILE_SOLID, yaw)

        if (backpack) {
            batch.addBox(locX(0f, -0.24f), (1.15f + bob) * scale, locZ(0f, -0.24f),
                0.42f * scale, 0.48f * scale, 0.22f * scale, 0.38f, 0.34f, 0.22f, 1f, Textures.TILE_WOOD, yaw)
        }

        batch.addBoxColor(locX(0f, 0.02f), (1.66f + bob) * scale, locZ(0f, 0.02f),
            0.36f * scale, 0.36f * scale, 0.36f * scale, skin, Textures.TILE_SOLID, yaw)
        if (!zombieArms) {
            batch.addBox(locX(0f, 0.04f), (1.84f + bob) * scale, locZ(0f, 0.04f),
                0.38f * scale, 0.14f * scale, 0.42f * scale, 0.20f, 0.24f, 0.22f, 1f, Textures.TILE_SOLID, yaw)
        } else {
            batch.addBox(locX(0f, 0f), (1.82f + bob) * scale, locZ(0f, 0f),
                0.36f * scale, 0.10f * scale, 0.36f * scale, 0.14f, 0.14f, 0.12f, 1f, Textures.TILE_SOLID, yaw)
        }

        if (zombieArms) {
            val pitchA = 1.35f + sin(walkPhase * 0.8f) * 0.18f + swingT * 0.9f
            for (sx in floatArrayOf(-0.36f, 0.36f)) {
                batch.addBoxColor(locX(sx, 0.28f), (1.24f + bob) * scale, locZ(sx, 0.28f),
                    0.17f * scale, 0.56f * scale, 0.18f * scale, skin, Textures.TILE_SOLID, yaw, pitchA)
            }
        } else {
            batch.addBoxColor(locX(-0.35f, sin(-legSwing) * 0.10f), (1.12f + bob) * scale, locZ(-0.35f, sin(-legSwing) * 0.10f),
                0.17f * scale, 0.56f * scale, 0.17f * scale, shirt, Textures.TILE_SOLID, yaw, -legSwing * 0.6f)
            val swYaw = yaw + if (swingT > 0f) swingT * 1.65f - 0.55f else 0f
            batch.addBoxColor(locX(0.36f, 0.18f), (1.14f + bob) * scale, locZ(0.36f, 0.18f),
                0.17f * scale, 0.52f * scale, 0.17f * scale, shirt, Textures.TILE_SOLID, swYaw, 1.18f)

            if (weaponId != null) {
                val w = Constants.WEAPONS[weaponId]!!
                val wx = locX(0.42f, 0.58f); val wy = (1.18f + bob) * scale; val wz = locZ(0.42f, 0.58f)
                when (weaponId) {
                    "bat" -> batch.addBoxColor(wx, wy, wz, 0.09f, 0.09f, 0.92f, w.color, Textures.TILE_WOOD, swYaw)
                    "axe" -> {
                        batch.addBox(wx, wy, wz, 0.08f, 0.08f, 0.96f, 0.58f, 0.40f, 0.22f, 1f, Textures.TILE_WOOD, swYaw)
                        batch.addBoxColor(locX(0.42f + sin(swYaw - yaw) * 0.18f, 0.96f), (1.20f + bob) * scale,
                            locZ(0.42f + sin(swYaw - yaw) * 0.18f, 0.96f), 0.30f, 0.10f, 0.24f, w.color, Textures.TILE_METAL, swYaw)
                    }
                    "knife" -> batch.addBoxColor(wx, wy, wz, 0.06f, 0.06f, 0.48f, w.color, Textures.TILE_METAL, swYaw)
                    "pistol" -> batch.addBoxColor(wx, wy, wz, 0.10f, 0.14f, 0.42f, w.color, Textures.TILE_METAL, swYaw)
                    "shotgun" -> batch.addBoxColor(wx, wy, wz, 0.12f, 0.14f, 0.92f, w.color, Textures.TILE_METAL, swYaw)
                }
            }
        }
    }

    override fun onDrawFrame(gl: GL10?) {
        val nowNs = SystemClock.elapsedRealtimeNanos()
        val dt = ((nowNs - lastFrameNs) * 1e-9f).coerceIn(0.001f, 0.05f)
        lastFrameNs = nowNs

        sim.step(dt)
        renderScene()
        onHudFrame?.invoke()
    }

    private fun renderScene() {
        val p = sim.player
        val w = sim.world

        val targetX: Float; val targetY: Float; val targetZ: Float
        if (sim.mode == "title") {
            val ang = sim.elapsed * 0.14f + 0.65f
            val cx = cos(ang) * 4.5f; val cz = sin(ang) * 4.5f
            camX = cx + cos(ang) * 25f; camY = 17.5f; camZ = cz + sin(ang) * 25f
            targetX = cx; targetY = 1f; targetZ = cz
        } else {
            camTargetX = Math3d.lerp(camTargetX, p.x, 0.14f)
            camTargetZ = Math3d.lerp(camTargetZ, p.z, 0.14f)
            var sx = 0f; var sy = 0f
            if (sim.screenShake > 0.01f) {
                val amt = sim.screenShake * 0.55f
                sx = sin(sim.elapsed * 58f) * amt
                sy = cos(sim.elapsed * 47f) * amt * 0.6f
            }
            val dist = 15.5f * zoomLevel
            camX = camTargetX + dist * 0.68f + sx
            camY = dist * 1.18f + sy
            camZ = camTargetZ + dist * 0.82f
            targetX = camTargetX + sx * 0.3f; targetY = 0.8f; targetZ = camTargetZ
        }

        val aspect = fboW.toFloat() / max(1, fboH)
        val proj = Math3d.mat4Perspective(42f, aspect, 1f, 95f)
        val view = Math3d.mat4LookAt(camX, camY, camZ, targetX, targetY, targetZ)
        Math3d.mat4Mul(proj, view, mvpMat)

        // Atmosphere
        val nf = sim.nightFactor()
        val duskT = max(0f, 1f - abs(nf - 0.48f) * 3f)
        val sunR = Math3d.lerp(Math3d.lerp(0.96f, 0.24f, nf), 0.98f, duskT * 0.52f)
        val sunG = Math3d.lerp(Math3d.lerp(0.90f, 0.30f, nf), 0.56f, duskT * 0.52f)
        val sunB = Math3d.lerp(Math3d.lerp(0.78f, 0.48f, nf), 0.30f, duskT * 0.52f)

        val skyR = Math3d.lerp(0.46f, 0.12f, nf); val skyG = Math3d.lerp(0.50f, 0.16f, nf); val skyB = Math3d.lerp(0.52f, 0.24f, nf)
        val gndR = Math3d.lerp(0.26f, 0.07f, nf); val gndG = Math3d.lerp(0.25f, 0.09f, nf); val gndB = Math3d.lerp(0.20f, 0.12f, nf)
        val fogR = Math3d.lerp(Math3d.lerp(0.36f, 0.06f, nf), 0.40f, duskT * 0.45f)
        val fogG = Math3d.lerp(Math3d.lerp(0.40f, 0.08f, nf), 0.26f, duskT * 0.45f)
        val fogB = Math3d.lerp(Math3d.lerp(0.38f, 0.11f, nf), 0.20f, duskT * 0.45f)

        val sunAngle = sim.timeOfDay * 2f * PI.toFloat()
        val sunDirY = max(0.28f, -cos(sunAngle) * 0.75f + 0.5f)
        val flashI = if (p.flashlight && sim.mode != "title") (if (nf > 0.35f) 1.15f else 0.32f) else 0f
        val muzzleI = Math3d.clamp(p.muzzleTimer / 0.09f, 0f, 1f) * 2.1f

        // Rebuild dynamic & FX batches
        val db = dynBatch; db.clear()
        val fb = fxBatch; fb.clear()

        for (d in w.doors) {
            if (!d.broken) {
                val ang = d.openAmount * 1.45f
                if (d.horizontal) {
                    val hx = d.cx - d.width * 0.5f
                    db.addBox(hx + cos(ang) * d.width * 0.5f, 1.12f, d.cz + sin(ang) * d.width * 0.5f,
                        d.width, 2.24f, 0.14f, 0.48f, 0.32f, 0.19f, 1f, Textures.TILE_WOOD, -ang)
                } else {
                    val hz = d.cz - d.width * 0.5f
                    db.addBox(d.cx + sin(ang) * d.width * 0.5f, 1.12f, hz + cos(ang) * d.width * 0.5f,
                        0.14f, 2.24f, d.width, 0.48f, 0.32f, 0.19f, 1f, Textures.TILE_WOOD, ang)
                }
            }
            if (d.barricadeHp > 0) {
                val planks = if (d.barricadeHp > 60) 2 else 1
                for (pi in 0 until planks) {
                    val py = 0.72f + pi * 0.75f
                    if (d.horizontal) db.addBox(d.cx, py, d.cz, d.width + 0.15f, 0.22f, 0.42f, 0.68f, 0.52f, 0.28f, 1f, Textures.TILE_WOOD, 0.06f * (pi - 0.5f))
                    else db.addBox(d.cx, py, d.cz, 0.42f, 0.22f, d.width + 0.15f, 0.68f, 0.52f, 0.28f, 1f, Textures.TILE_WOOD, 0.06f * (pi - 0.5f))
                }
            }
        }

        val pulse = 0.5f + 0.5f * sin(sim.elapsed * 3.8f)
        for (spot in w.lootSpots) {
            if (spot.looted) continue
            val (sr, sg, sb) = when (spot.kind) {
                "medical" -> Triple(0.90f, 0.28f, 0.26f)
                "weapon", "ammo" -> Triple(0.92f, 0.72f, 0.24f)
                "food" -> Triple(0.34f, 0.80f, 0.44f)
                else -> Triple(0.76f, 0.62f, 0.36f)
            }
            if (spot.kind != "trunk") db.addBox(spot.x, 0.32f, spot.z, 0.68f, 0.56f, 0.54f, sr, sg, sb, 1f, Textures.TILE_WOOD)
            db.addBox(spot.x, 1.05f + pulse * 0.18f, spot.z, 0.24f, 0.24f, 0.24f, sr, sg, sb, 1f, Textures.TILE_SOLID, sim.elapsed * 1.9f, 0.78f)
            fb.addFlatQuad(spot.x, 0.092f, spot.z, 0.62f + pulse * 0.14f, 0.62f + pulse * 0.14f, sr, sg, sb, 0.42f, Textures.TILE_GLOW)
        }

        for (zmb in sim.zombies) {
            addCharacter(db, zmb.x, zmb.z, zmb.yaw, zmb.scale, zmb.skin, zmb.shirt, zmb.pants, zmb.walkPhase,
                if (zmb.swingTimer > 0f) zmb.swingTimer / 0.35f else 0f, zmb.hitFlash, null, false, true,
                if (zmb.alive) -1f else zmb.deathTimer)
            if (zmb.alive) fb.addFlatQuad(zmb.x, 0.085f, zmb.z, 0.56f * zmb.scale, 0.56f * zmb.scale, 0f, 0f, 0f, 0.55f, Textures.TILE_SHADOW)
        }

        if (sim.mode != "title") {
            addCharacter(db, p.x, p.z, p.yaw, 1f,
                floatArrayOf(0.86f, 0.70f, 0.56f, 1f),
                floatArrayOf(0.28f, 0.44f, 0.54f, 1f),
                floatArrayOf(0.20f, 0.22f, 0.26f, 1f),
                p.walkPhase,
                if (p.swingTimer > 0f) p.swingTimer / max(0.05f, p.swingDuration) else 0f,
                p.hitFlash, p.equipped, true, false, -1f)
            fb.addFlatQuad(p.x, 0.086f, p.z, 0.58f, 0.58f, 0f, 0f, 0f, 0.62f, Textures.TILE_SHADOW)
            fb.addFlatQuad(p.x, 0.09f, p.z, 0.72f, 0.72f, 0.95f, 0.78f, 0.34f, 0.26f, Textures.TILE_GLOW)
        }

        for (tr in sim.tracers) {
            val a = Math3d.clamp(tr.life / max(0.01f, tr.maxLife), 0f, 1f)
            val mx = (tr.x0 + tr.x1) * 0.5f; val mz = (tr.z0 + tr.z1) * 0.5f
            val len = hypot(tr.x1 - tr.x0, tr.z1 - tr.z0)
            val yaw = kotlin.math.atan2(tr.x1 - tr.x0, tr.z1 - tr.z0)
            db.addBox(mx, 1.18f, mz, 0.06f, 0.06f, len, tr.r, tr.g, tr.b, a, Textures.TILE_SOLID, yaw)
        }
        for (pt in sim.particles) {
            val a = Math3d.clamp(pt.life / max(0.01f, pt.maxLife), 0f, 1f)
            db.addBox(pt.x, pt.y, pt.z, pt.size, pt.size, pt.size, pt.r, pt.g, pt.b, a)
        }

        if (nf > 0.25f) {
            val glowA = Math3d.clamp((nf - 0.25f) / 0.55f, 0f, 0.52f)
            for (lm in w.lamps) {
                fb.addFlatQuad(lm.x + sin(lm.yaw) * 1.15f, 0.068f, lm.z + cos(lm.yaw) * 1.15f, 4.6f, 4.6f, 2.4f, 1.75f, 0.72f, glowA, Textures.TILE_GLOW)
            }
        }
        for (bd in sim.bloodDecals) {
            fb.addFlatQuad(bd.x, 0.088f, bd.z, bd.size, bd.size, 1f, 1f, 1f, bd.alpha, Textures.TILE_BLOOD, bd.yaw)
        }

        // Building roofs (opaque into dynBatch, fading into fxBatch)
        for (b in w.buildings) {
            if (b.roofAlpha <= 0.08f) continue
            val rcx = (b.x0 + b.x1) * 0.5f; val rcz = (b.z0 + b.z1) * 0.5f
            val rbw = b.x1 - b.x0; val rbd = b.z1 - b.z0
            val cr = b.roofColor[0]; val cg = b.roofColor[1]; val cb = b.roofColor[2]
            if (b.roofAlpha > 0.92f) {
                if (b.roofStyle == "hip") {
                    db.addBox(rcx, Constants.WALL_HEIGHT + 0.14f, rcz, rbw + 0.9f, 0.22f, rbd + 0.9f, cr, cg, cb, 1f, Textures.TILE_ROOF)
                    db.addPyramid(rcx, Constants.WALL_HEIGHT + 0.24f, rcz, rbw + 0.85f, b.roofHeight, rbd + 0.85f, cr, cg, cb, 1f, Textures.TILE_ROOF)
                } else {
                    db.addBox(rcx, Constants.WALL_HEIGHT + 0.18f, rcz, rbw + 0.65f, 0.36f, rbd + 0.65f, cr, cg, cb, 1f, Textures.TILE_ROOF)
                    val tr = cr * 0.72f; val tg = cg * 0.72f; val tb = cb * 0.74f
                    db.addBox(rcx, Constants.WALL_HEIGHT + 0.44f, b.z0, rbw + 0.65f, 0.26f, 0.32f, tr, tg, tb, 1f, Textures.TILE_METAL)
                    db.addBox(rcx, Constants.WALL_HEIGHT + 0.44f, b.z1, rbw + 0.65f, 0.26f, 0.32f, tr, tg, tb, 1f, Textures.TILE_METAL)
                    db.addBox(b.x0, Constants.WALL_HEIGHT + 0.44f, rcz, 0.32f, 0.26f, rbd + 0.65f, tr, tg, tb, 1f, Textures.TILE_METAL)
                    db.addBox(b.x1, Constants.WALL_HEIGHT + 0.44f, rcz, 0.32f, 0.26f, rbd + 0.65f, tr, tg, tb, 1f, Textures.TILE_METAL)
                    db.addBox(rcx - 1.2f, Constants.WALL_HEIGHT + 0.68f, rcz + 0.4f, 1.35f, 0.68f, 1.15f, 0.50f, 0.52f, 0.50f, 1f, Textures.TILE_METAL)
                }
            } else if (b.roofAlpha > 0.12f) {
                fb.addBox(rcx, Constants.WALL_HEIGHT + 0.18f, rcz, rbw + 0.65f, 0.32f, rbd + 0.65f, cr, cg, cb, b.roofAlpha, Textures.TILE_ROOF)
            }
        }
        db.uploadAll()
        fb.uploadAll()

        // --- Pass 1: Render 3D scene into low-res pixel-art FBO ---
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, fboId)
        GLES20.glViewport(0, 0, fboW, fboH)
        GLES20.glClearColor(fogR, fogG, fogB, 1f)
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT or GLES20.GL_DEPTH_BUFFER_BIT)
        GLES20.glEnable(GLES20.GL_DEPTH_TEST)
        GLES20.glDepthFunc(GLES20.GL_LESS)
        GLES20.glDepthMask(true)
        GLES20.glEnable(GLES20.GL_BLEND)
        GLES20.glBlendFunc(GLES20.GL_SRC_ALPHA, GLES20.GL_ONE_MINUS_SRC_ALPHA)

        GLES20.glUseProgram(worldProg)
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0)
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, atlasTex)
        GLES20.glUniform1i(uTex, 0)
        GLES20.glUniformMatrix4fv(uMvp, 1, false, mvpMat, 0)
        GLES20.glUniformMatrix4fv(uModel, 1, false, modelMat, 0)
        GLES20.glUniform3f(uCamPos, camX, camY, camZ)
        GLES20.glUniform3f(uSunDir, 0.52f, sunDirY, 0.42f)
        GLES20.glUniform3f(uSunColor, sunR, sunG, sunB)
        GLES20.glUniform3f(uAmbSky, skyR, skyG, skyB)
        GLES20.glUniform3f(uAmbGround, gndR, gndG, gndB)
        GLES20.glUniform3f(uFogColor, fogR, fogG, fogB)
        GLES20.glUniform1f(uFogStart, 24f * zoomLevel)
        GLES20.glUniform1f(uFogEnd, 58f * zoomLevel)
        GLES20.glUniform1f(uAlpha, 1f)
        GLES20.glUniform3f(uFlashPos, p.x, 1.35f, p.z)
        GLES20.glUniform3f(uFlashDir, sin(p.yaw), -0.18f, cos(p.yaw))
        GLES20.glUniform1f(uFlashInt, flashI)
        GLES20.glUniform3f(uMuzzlePos, p.muzzleX, p.muzzleY, p.muzzleZ)
        GLES20.glUniform1f(uMuzzleInt, muzzleI)

        GLES20.glEnableVertexAttribArray(aPos)
        GLES20.glEnableVertexAttribArray(aNorm)
        GLES20.glEnableVertexAttribArray(aCol)
        GLES20.glEnableVertexAttribArray(aUv)

        staticBatch.drawAll(aPos, aNorm, aCol, aUv)
        db.drawAll(aPos, aNorm, aCol, aUv)

        // Transparent ground FX pass
        GLES20.glDepthMask(false)
        GLES20.glColorMask(true, true, true, false)
        fb.drawAll(aPos, aNorm, aCol, aUv)
        GLES20.glColorMask(true, true, true, true)
        GLES20.glDepthMask(true)
        GLES20.glDisable(GLES20.GL_DEPTH_TEST)

        GLES20.glDisableVertexAttribArray(aPos)
        GLES20.glDisableVertexAttribArray(aNorm)
        GLES20.glDisableVertexAttribArray(aCol)
        GLES20.glDisableVertexAttribArray(aUv)

        // --- Pass 2: Blit pixel-art FBO fullscreen with GL_NEAREST ---
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0)
        GLES20.glViewport(0, 0, screenW, screenH)
        GLES20.glDisable(GLES20.GL_BLEND)
        GLES20.glUseProgram(blitProg)
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0)
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, fboColorTex)
        GLES20.glUniform1i(bTex, 0)

        GLES20.glEnableVertexAttribArray(bPos)
        GLES20.glEnableVertexAttribArray(bUv)
        blitQuad.position(0)
        GLES20.glVertexAttribPointer(bPos, 2, GLES20.GL_FLOAT, false, 16, blitQuad)
        blitQuad.position(2)
        GLES20.glVertexAttribPointer(bUv, 2, GLES20.GL_FLOAT, false, 16, blitQuad)
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
        GLES20.glDisableVertexAttribArray(bPos)
        GLES20.glDisableVertexAttribArray(bUv)
    }
}
