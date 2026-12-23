package org.bonblon.deadblock3d.ui

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.view.MotionEvent
import android.view.View
import org.bonblon.deadblock3d.engine.WorldRenderer3D
import org.bonblon.deadblock3d.game.Constants
import org.bonblon.deadblock3d.game.GameSimulation
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.min
import kotlin.math.sin

/**
 * Pixel-art styled mobile HUD & true multitouch controls overlay:
 * Virtual isometric joystick, combat/action cluster, radar minimap,
 * title screen, inventory modal, pause & game over overlays.
 */
class GameHudView(
    context: Context,
    private val sim: GameSimulation,
    private val renderer: WorldRenderer3D
) : View(context) {

    private var invOpen = false
    private val density = resources.displayMetrics.density
    private fun dp(v: Float) = v * density

    // Joystick state
    private var joyPointerId = -1
    private var joyVecX = 0f
    private var joyVecY = 0f
    private var joyKnobX = 0f
    private var joyKnobY = 0f
    private var attackPointerId = -1
    private val dirTmp = FloatArray(2)

    // Reusable layout rects
    private val rJoy = RectF()
    private val rSneak = RectF()
    private val rLight = RectF()
    private val rAttack = RectF()
    private val rInteract = RectF()
    private val rWeapon = RectF()
    private val rReload = RectF()
    private val rHeal = RectF()
    private val rInvBtn = RectF()
    private val rZoomBtn = RectF()
    private val rPauseBtn = RectF()
    private val rPlayBtn = RectF()
    private val rResumeBtn = RectF()
    private val rRestartBtn = RectF()
    private val rRetryBtn = RectF()
    private val rInvClose = RectF()
    private val invItemRects = ArrayList<Pair<String, RectF>>()
    private val invWeapRects = ArrayList<Pair<String, RectF>>()

    private val pFill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val pStroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val pText = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)
    }
    private val pSub = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.create(Typeface.MONOSPACE, Typeface.NORMAL)
    }

    fun getJoystickDir(out: FloatArray) {
        out[0] = joyVecX
        out[1] = joyVecY
    }

    fun toggleInventory() {
        if (sim.mode != "playing" && !invOpen) return
        invOpen = !invOpen
        invalidate()
    }

    fun isInventoryOpen() = invOpen

    fun applyInputToSim(kbX: Float, kbY: Float) {
        val sx = if (kotlin.math.abs(joyVecX) > 0.04f) joyVecX else kbX
        val sy = if (kotlin.math.abs(joyVecY) > 0.04f) joyVecY else kbY
        renderer.screenToWorldDir(sx, sy, dirTmp)
        sim.moveX = dirTmp[0]
        sim.moveZ = dirTmp[1]
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        val fw = w.toFloat(); val fh = h.toFloat()
        val joyS = min(dp(148f), fh * 0.34f)
        rJoy.set(dp(20f), fh - dp(18f) - joyS, dp(20f) + joyS, fh - dp(18f))

        rSneak.set(dp(20f), rJoy.top - dp(40f), dp(92f), rJoy.top - dp(8f))
        rLight.set(dp(100f), rJoy.top - dp(40f), dp(172f), rJoy.top - dp(8f))

        val atkS = min(dp(112f), fh * 0.27f)
        rAttack.set(fw - dp(20f) - atkS, fh - dp(20f) - atkS, fw - dp(20f), fh - dp(20f))
        rInteract.set(rAttack.left - dp(138f), fh - dp(68f), rAttack.left - dp(12f), fh - dp(20f))
        rWeapon.set(rAttack.left - dp(92f), rInteract.top - dp(76f), rAttack.left - dp(12f), rInteract.top - dp(12f))
        rReload.set(fw - dp(84f), rAttack.top - dp(72f), fw - dp(22f), rAttack.top - dp(12f))
        rHeal.set(rAttack.left - dp(92f), rWeapon.top - dp(46f), rAttack.left - dp(22f), rWeapon.top - dp(10f))

        rPauseBtn.set(fw - dp(60f), dp(12f), fw - dp(14f), dp(52f))
        rZoomBtn.set(rPauseBtn.left - dp(52f), dp(12f), rPauseBtn.left - dp(6f), dp(52f))
        rInvBtn.set(rZoomBtn.left - dp(104f), dp(12f), rZoomBtn.left - dp(6f), dp(52f))

        rPlayBtn.set(fw * 0.5f - dp(125f), fh * 0.62f, fw * 0.5f + dp(125f), fh * 0.62f + dp(62f))
        rResumeBtn.set(fw * 0.5f - dp(115f), fh * 0.44f, fw * 0.5f + dp(115f), fh * 0.44f + dp(54f))
        rRestartBtn.set(fw * 0.5f - dp(115f), fh * 0.60f, fw * 0.5f + dp(115f), fh * 0.60f + dp(50f))
        rRetryBtn.set(fw * 0.5f - dp(125f), fh * 0.64f, fw * 0.5f + dp(125f), fh * 0.64f + dp(60f))

        // Inventory modal
        val pw = fw * 0.76f; val ph = fh * 0.80f
        val px = (fw - pw) * 0.5f; val py = (fh - ph) * 0.5f
        rInvClose.set(px + pw - dp(116f), py + dp(12f), px + pw - dp(14f), py + dp(46f))

        invItemRects.clear()
        val gx = px + dp(16f); val gy = py + dp(58f)
        val gw = pw * 0.58f; val gh = ph - dp(72f)
        val cw = (gw - dp(8f)) * 0.5f; val ch = (gh - dp(24f)) * 0.25f
        Constants.ITEM_ORDER.forEachIndexed { i, id ->
            val col = i % 2; val row = i / 2
            val x0 = gx + col * (cw + dp(8f))
            val y0 = gy + row * (ch + dp(8f))
            invItemRects.add(id to RectF(x0, y0, x0 + cw, y0 + ch))
        }

        invWeapRects.clear()
        val wx = px + pw * 0.66f; val ww = pw * 0.31f
        val wh = (gh - dp(32f)) / 5f
        Constants.WEAPON_ORDER.forEachIndexed { i, wid ->
            val y0 = gy + i * (wh + dp(8f))
            invWeapRects.add(wid to RectF(wx, y0, wx + ww, y0 + wh))
        }
    }

    private fun updateJoy(x: Float, y: Float) {
        val cx = rJoy.centerX(); val cy = rJoy.centerY()
        val maxR = min(rJoy.width(), rJoy.height()) * 0.42f
        var dx = x - cx; var dy = y - cy
        val d = hypot(dx, dy)
        if (d > maxR) {
            dx = dx / d * maxR
            dy = dy / d * maxR
        }
        joyKnobX = cx + dx
        joyKnobY = cy + dy
        joyVecX = dx / maxR
        joyVecY = -dy / maxR // screen Y down -> world up
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        val action = event.actionMasked
        val idx = event.actionIndex
        val pid = event.getPointerId(idx)
        val tx = event.getX(idx)
        val ty = event.getY(idx)

        when (action) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> handleDown(pid, tx, ty)
            MotionEvent.ACTION_MOVE -> {
                for (i in 0 until event.pointerCount) {
                    if (event.getPointerId(i) == joyPointerId) {
                        updateJoy(event.getX(i), event.getY(i))
                    }
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_POINTER_UP, MotionEvent.ACTION_CANCEL -> {
                if (pid == joyPointerId) {
                    joyPointerId = -1
                    joyVecX = 0f; joyVecY = 0f
                }
                if (pid == attackPointerId) {
                    attackPointerId = -1
                    sim.attackHold = false
                }
            }
        }
        invalidate()
        return true
    }

    private fun handleDown(pid: Int, x: Float, y: Float) {
        val m = sim.mode
        if (m == "title") {
            if (rPlayBtn.contains(x, y)) sim.startGame()
            return
        }
        if (m == "paused") {
            when {
                rResumeBtn.contains(x, y) -> sim.mode = "playing"
                rRestartBtn.contains(x, y) -> { invOpen = false; sim.startGame() }
            }
            return
        }
        if (m == "gameover") {
            if (rRetryBtn.contains(x, y)) { invOpen = false; sim.startGame() }
            return
        }
        if (invOpen) {
            if (rInvClose.contains(x, y)) { invOpen = false; return }
            for ((iid, rect) in invItemRects) {
                if (rect.contains(x, y)) {
                    sim.useItem(iid)
                    return
                }
            }
            for ((wid, rect) in invWeapRects) {
                if (rect.contains(x, y) && wid in sim.player.ownedWeapons) {
                    sim.switchWeapon(wid)
                    return
                }
            }
            return
        }

        // Playing controls
        when {
            rJoy.contains(x, y) && joyPointerId == -1 -> {
                joyPointerId = pid
                updateJoy(x, y)
            }
            rAttack.contains(x, y) -> {
                attackPointerId = pid
                sim.attackHold = true
                sim.triggerAttack()
            }
            rInteract.contains(x, y) -> sim.triggerInteract()
            rWeapon.contains(x, y) -> sim.switchWeapon()
            rReload.contains(x, y) -> sim.reloadWeapon()
            rHeal.contains(x, y) -> sim.quickHeal()
            rSneak.contains(x, y) -> sim.toggleSneak()
            rLight.contains(x, y) -> sim.toggleFlashlight()
            rInvBtn.contains(x, y) -> toggleInventory()
            rZoomBtn.contains(x, y) -> renderer.cycleZoom()
            rPauseBtn.contains(x, y) -> { invOpen = false; sim.togglePause() }
        }
    }

    // --- Pixel-art drawing helpers ---

    private fun drawPixelBox(c: Canvas, r: RectF, bg: Int, border: Int, strokeDp: Float = 2f) {
        pFill.color = bg
        c.drawRect(r, pFill)
        pStroke.color = border
        pStroke.strokeWidth = dp(strokeDp)
        c.drawRect(r, pStroke)
    }

    private fun drawPixelButton(c: Canvas, r: RectF, label: String, sub: String, bg: Int, border: Int, txtSizeSp: Float, subSizeSp: Float = 9f) {
        drawPixelBox(c, r, bg, border, 2f)
        pText.textAlign = Paint.Align.CENTER
        pText.textSize = dp(txtSizeSp)
        pText.color = Color.rgb(248, 238, 214)
        if (sub.isNotEmpty()) {
            c.drawText(label, r.centerX(), r.centerY() - dp(1f), pText)
            pSub.textAlign = Paint.Align.CENTER
            pSub.textSize = dp(subSizeSp)
            pSub.color = Color.rgb(224, 208, 174)
            c.drawText(sub, r.centerX(), r.centerY() + dp(subSizeSp + 2f), pSub)
        } else {
            val ty = r.centerY() - (pText.descent() + pText.ascent()) * 0.5f
            c.drawText(label, r.centerX(), ty, pText)
        }
    }

    private fun drawBar(c: Canvas, x: Float, y: Float, w: Float, h: Float, ratio: Float, fillCol: Int, label: String) {
        val r = RectF(x, y, x + w, y + h)
        drawPixelBox(c, r, Color.argb(200, 18, 22, 20), Color.argb(150, 120, 114, 98), 1.2f)
        val fw = (w - dp(4f)) * ratio.coerceIn(0f, 1f)
        if (fw > 1f) {
            pFill.color = fillCol
            c.drawRect(x + dp(2f), y + dp(2f), x + dp(2f) + fw, y + h - dp(2f), pFill)
        }
        pText.textAlign = Paint.Align.LEFT
        pText.textSize = dp(9f)
        pText.color = Color.rgb(245, 240, 225)
        c.drawText(label, x + dp(5f), y + h * 0.72f, pText)
    }

    private fun drawMinimap(c: Canvas, x: Float, y: Float, size: Float) {
        val w = sim.world
        val p = sim.player
        val outer = RectF(x, y, x + size, y + size)
        drawPixelBox(c, outer, Color.argb(200, 14, 18, 16), Color.argb(180, 210, 174, 96), 1.6f)
        val pad = dp(4f)
        val inner = size - pad * 2f
        val wh = Constants.WORLD_HALF
        fun mx(wx: Float) = x + pad + ((wx + wh) / (wh * 2f)) * inner
        fun my(wz: Float) = y + pad + ((wz + wh) / (wh * 2f)) * inner

        pFill.color = Color.rgb(62, 66, 68)
        for (rd in w.roadRects) c.drawRect(mx(rd.x0), my(rd.z0), mx(rd.x1), my(rd.z1), pFill)

        for (b in w.buildings) {
            pFill.color = if (b.bid == p.insideBuilding) Color.rgb(118, 144, 108) else Color.rgb(98, 86, 76)
            c.drawRect(mx(b.x0), my(b.z0), mx(b.x1), my(b.z1), pFill)
        }

        for (sp in w.lootSpots) {
            if (sp.looted) continue
            pFill.color = when (sp.kind) {
                "medical" -> Color.rgb(242, 76, 72)
                "weapon", "ammo" -> Color.rgb(245, 199, 62)
                else -> Color.rgb(108, 224, 122)
            }
            val lx = mx(sp.x); val ly = my(sp.z)
            c.drawRect(lx - dp(2f), ly - dp(2f), lx + dp(2f), ly + dp(2f), pFill)
        }

        pFill.color = Color.rgb(240, 56, 52)
        for (zmb in sim.zombies) {
            if (!zmb.alive) continue
            if (hypot(zmb.x - p.x, zmb.z - p.z) < 26f) {
                val zx = mx(zmb.x); val zy = my(zmb.z)
                c.drawRect(zx - dp(2f), zy - dp(2f), zx + dp(2f), zy + dp(2f), pFill)
            }
        }

        val px = mx(p.x); val py = my(p.z)
        pFill.color = Color.rgb(250, 240, 174)
        c.drawRect(px - dp(3f), py - dp(3f), px + dp(3f), py + dp(3f), pFill)
        pStroke.color = Color.rgb(250, 240, 174)
        pStroke.strokeWidth = dp(1.5f)
        c.drawLine(px, py, px + sin(p.yaw) * dp(8f), py + cos(p.yaw) * dp(8f), pStroke)
    }

    override fun onDraw(c: Canvas) {
        val fw = width.toFloat(); val fh = height.toFloat()
        when (sim.mode) {
            "title" -> drawTitle(c, fw, fh)
            "paused" -> drawPause(c, fw, fh)
            "gameover" -> drawGameOver(c, fw, fh)
            "playing" -> if (invOpen) drawInventory(c, fw, fh) else drawGameplayHud(c, fw, fh)
        }
    }

    private fun drawGameplayHud(c: Canvas, fw: Float, fh: Float) {
        val p = sim.player
        // Top-left bars + minimap
        val bw = dp(142f); val bh = dp(18f)
        drawBar(c, dp(12f), dp(12f), bw, bh, p.hp / p.maxHp, Color.rgb(210, 56, 52), "ЗДОРОВЬЕ")
        drawBar(c, dp(12f), dp(34f), bw, bh, p.stamina / p.maxStamina, Color.rgb(224, 174, 56), "ЭНЕРГИЯ")
        drawBar(c, dp(12f), dp(56f), bw, bh, p.hunger / 100f, Color.rgb(92, 184, 86), "ГОЛОД")
        drawBar(c, dp(12f), dp(78f), bw, bh, p.thirst / 100f, Color.rgb(62, 152, 220), "ЖАЖДА")
        if (p.bleeding > 0f) {
            pText.textAlign = Paint.Align.LEFT; pText.textSize = dp(11f)
            pText.color = Color.rgb(255, 72, 62)
            c.drawText("● КРОВОТЕЧЕНИЕ", dp(12f), dp(112f), pText)
        }
        drawMinimap(c, dp(162f), dp(12f), dp(96f))

        // Top-center clock banner
        val clkRect = RectF(fw * 0.5f - dp(104f), dp(12f), fw * 0.5f + dp(104f), dp(48f))
        drawPixelBox(c, clkRect, Color.argb(190, 14, 18, 16), Color.argb(160, 210, 168, 92), 1.5f)
        pText.textAlign = Paint.Align.CENTER; pText.textSize = dp(12f)
        pText.color = Color.rgb(242, 230, 199)
        c.drawText("ДЕНЬ ${sim.day} • ${sim.clockString()} | ☠ ${sim.kills}", clkRect.centerX(), clkRect.centerY() + dp(4f), pText)

        val loc = sim.world.buildingAt(p.x, p.z)?.name ?: if (sim.nightFactor() > 0.55f) "УЛИЦА • НОЧЬ" else "УЛИЦА"
        pText.textSize = dp(11f); pText.color = Color.rgb(235, 199, 112)
        c.drawText(loc, fw * 0.5f, dp(64f), pText)

        // Toasts
        var ty = dp(82f)
        for (t in sim.toasts.asReversed()) {
            pText.textSize = dp(11f); pText.color = t.colorArgb
            c.drawText(t.text, fw * 0.5f, ty, pText)
            ty += dp(16f)
        }

        // Top-right utility buttons
        drawPixelButton(c, rInvBtn, "РЮКЗАК", "", Color.argb(210, 40, 48, 40), Color.rgb(214, 174, 92), 11f)
        drawPixelButton(c, rZoomBtn, "±", "", Color.argb(200, 36, 40, 46), Color.rgb(168, 184, 194), 16f)
        drawPixelButton(c, rPauseBtn, "II", "", Color.argb(205, 46, 36, 36), Color.rgb(220, 148, 108), 13f)

        // Left joystick
        val jcx = rJoy.centerX(); val jcy = rJoy.centerY()
        val jR = min(rJoy.width(), rJoy.height()) * 0.42f
        val active = joyPointerId != -1
        pFill.color = Color.argb(if (active) 130 else 80, 20, 26, 24)
        c.drawRect(jcx - jR, jcy - jR, jcx + jR, jcy + jR, pFill)
        pStroke.color = Color.argb(if (active) 190 else 100, 210, 184, 122)
        pStroke.strokeWidth = dp(2f)
        c.drawRect(jcx - jR, jcy - jR, jcx + jR, jcy + jR, pStroke)

        val kx = if (active) joyKnobX else jcx
        val ky = if (active) joyKnobY else jcy
        val kR = jR * 0.40f
        pFill.color = Color.argb(if (active) 210 else 130, 235, 188, 86)
        c.drawRect(kx - kR, ky - kR, kx + kR, ky + kR, pFill)
        pStroke.color = Color.rgb(36, 30, 22); pStroke.strokeWidth = dp(2f)
        c.drawRect(kx - kR, ky - kR, kx + kR, ky + kR, pStroke)

        drawPixelButton(c, rSneak, "ТИХО", "",
            if (p.sneaking) Color.argb(230, 56, 112, 92) else Color.argb(185, 30, 40, 38),
            Color.rgb(132, 188, 174), 10f)
        drawPixelButton(c, rLight, "СВЕТ", "",
            if (p.flashlight) Color.argb(230, 142, 118, 36) else Color.argb(175, 36, 36, 36),
            Color.rgb(245, 208, 96), 10f)

        // Right combat buttons
        val w = Constants.WEAPONS[p.equipped]!!
        if (w.kind == "ranged") {
            val ammoS = "${p.mag[p.equipped] ?: 0}/${w.magSize} (+${p.inventory[w.ammoType] ?: 0})"
            drawPixelButton(c, rAttack, "ОГОНЬ", ammoS, Color.argb(220, 158, 40, 36), Color.rgb(250, 174, 112), 16f, 9f)
            drawPixelButton(c, rReload, "ПЕРЕЗ.", "", Color.argb(210, 52, 48, 40), Color.rgb(230, 194, 92), 10f)
        } else {
            drawPixelButton(c, rAttack, "УДАР", w.shortName, Color.argb(220, 158, 40, 36), Color.rgb(250, 174, 112), 16f, 10f)
            drawPixelButton(c, rReload, "ПЕРЕЗ.", "", Color.argb(75, 40, 38, 34), Color.argb(90, 160, 140, 80), 10f)
        }
        drawPixelButton(c, rWeapon, "ОРУЖИЕ", w.shortName, Color.argb(215, 46, 52, 62), Color.rgb(214, 184, 102), 10f, 9f)
        val medCnt = (p.inventory["bandage"] ?: 0) + (p.inventory["medkit"] ?: 0)
        drawPixelButton(c, rHeal, "БИНТ", "$medCnt", Color.argb(205, 72, 36, 36), Color.rgb(235, 108, 96), 10f, 9f)

        val tgt = sim.interactTarget
        if (tgt != null) {
            val (lbl, sub, bg) = when (tgt.kind) {
                "loot" -> Triple("ОБЫСКАТЬ", tgt.label.replace("ОБЫСКАТЬ: ", "").take(13), Color.argb(235, 46, 108, 56))
                "barricade" -> Triple("БАРРИКАДА", "+1 доска", Color.argb(235, 122, 86, 36))
                else -> Triple("ДВЕРЬ", tgt.label.replace(" ДВЕРЬ", ""), Color.argb(230, 56, 76, 112))
            }
            drawPixelButton(c, rInteract, lbl, sub, bg, Color.rgb(138, 235, 148), 11f, 8.5f)
        } else {
            drawPixelButton(c, rInteract, "ДЕЙСТВИЕ", "", Color.argb(150, 30, 36, 34), Color.argb(110, 120, 160, 120), 11f)
        }

        // Search progress bar
        p.searchingSpot?.let {
            drawBar(c, fw * 0.5f - dp(95f), fh - dp(72f), dp(190f), dp(22f), p.searchProgress, Color.rgb(240, 184, 62), "ОБЫСК...")
        }

        // Weapon pill bottom-center
        val pillTxt = if (w.kind == "ranged") "${w.name} • ${p.mag[p.equipped] ?: 0}/${w.magSize} (+${p.inventory[w.ammoType] ?: 0})"
        else "${w.name} • Доски: ${p.inventory["planks"] ?: 0}"
        pText.textAlign = Paint.Align.CENTER; pText.textSize = dp(11f); pText.color = Color.rgb(242, 220, 158)
        c.drawText(pillTxt, fw * 0.5f, fh - dp(12f), pText)
    }

    private fun drawTitle(c: Canvas, fw: Float, fh: Float) {
        pFill.color = Color.argb(120, 10, 14, 12)
        c.drawRect(0f, 0f, fw, fh, pFill)

        pText.textAlign = Paint.Align.CENTER
        pText.textSize = dp(38f); pText.color = Color.rgb(245, 232, 204)
        c.drawText("МЁРТВЫЙ КВАРТАЛ", fw * 0.5f, fh * 0.34f, pText)

        pText.textSize = dp(14f); pText.color = Color.rgb(235, 168, 76)
        c.drawText("PIXEL 3D ВЫЖИВАНИЕ В СТИЛЕ ZOMBOID", fw * 0.5f, fh * 0.44f, pText)

        pSub.textAlign = Paint.Align.CENTER; pSub.textSize = dp(12f); pSub.color = Color.rgb(210, 210, 194)
        c.drawText("РЕКОРД: ДЕНЬ ${sim.bestDays} • ${sim.bestKills} УБИЙСТВ", fw * 0.5f, fh * 0.53f, pSub)

        drawPixelButton(c, rPlayBtn, "ИГРАТЬ", "", Color.argb(235, 168, 46, 36), Color.rgb(250, 194, 108), 20f)

        pSub.textSize = dp(11f); pSub.color = Color.rgb(198, 204, 188)
        c.drawText("Левый стик — движение • Правые кнопки — удар, обыск, двери, фонарь", fw * 0.5f, fh - dp(18f), pSub)
    }

    private fun drawInventory(c: Canvas, fw: Float, fh: Float) {
        pFill.color = Color.argb(185, 8, 10, 10)
        c.drawRect(0f, 0f, fw, fh, pFill)

        val pw = fw * 0.76f; val ph = fh * 0.80f
        val px = (fw - pw) * 0.5f; val py = (fh - ph) * 0.5f
        drawPixelBox(c, RectF(px, py, px + pw, py + ph), Color.argb(245, 26, 30, 28), Color.rgb(214, 168, 86), 2.2f)

        pText.textAlign = Paint.Align.LEFT; pText.textSize = dp(16f); pText.color = Color.rgb(245, 220, 158)
        c.drawText("РЮКЗАК И СНАРЯЖЕНИЕ", px + dp(18f), py + dp(34f), pText)
        drawPixelButton(c, rInvClose, "ЗАКРЫТЬ", "", Color.argb(230, 118, 40, 36), Color.rgb(240, 164, 112), 11f)

        val p = sim.player
        for ((iid, rect) in invItemRects) {
            val spec = Constants.ITEMS[iid]!!
            val qty = p.inventory[iid] ?: 0
            val usable = spec.kind == "consumable" && qty > 0
            val sub = when {
                usable -> "Нажми: использовать"
                spec.kind == "material" -> "Материал"
                spec.kind == "ammo" -> "Патроны"
                else -> "Пусто"
            }
            drawPixelButton(c, rect, "${spec.name} ×$qty", sub,
                if (usable) Color.argb(230, 46, 72, 52) else Color.argb(185, 36, 38, 40),
                if (usable) Color.rgb(142, 224, 142) else Color.rgb(108, 108, 102), 11f, 9f)
        }
        for ((wid, rect) in invWeapRects) {
            if (wid !in p.ownedWeapons) continue
            val w = Constants.WEAPONS[wid]!!
            val eq = p.equipped == wid
            val sub = if (w.kind == "ranged") "${p.mag[wid] ?: 0}/${w.magSize} • запас ${p.inventory[w.ammoType] ?: 0}"
            else if (eq) "В РУКАХ" else "Выбрать"
            drawPixelButton(c, rect, w.name, sub,
                if (eq) Color.argb(240, 112, 62, 36) else Color.argb(215, 40, 46, 52),
                if (eq) Color.rgb(250, 194, 92) else Color.rgb(148, 142, 122), 12f, 9f)
        }
    }

    private fun drawPause(c: Canvas, fw: Float, fh: Float) {
        pFill.color = Color.argb(175, 8, 10, 10)
        c.drawRect(0f, 0f, fw, fh, pFill)
        pText.textAlign = Paint.Align.CENTER; pText.textSize = dp(32f); pText.color = Color.rgb(245, 230, 194)
        c.drawText("ПАУЗА", fw * 0.5f, fh * 0.34f, pText)
        drawPixelButton(c, rResumeBtn, "ПРОДОЛЖИТЬ", "", Color.argb(235, 46, 108, 62), Color.rgb(158, 235, 158), 15f)
        drawPixelButton(c, rRestartBtn, "ЗАНОВО", "", Color.argb(235, 108, 56, 36), Color.rgb(240, 168, 96), 14f)
    }

    private fun drawGameOver(c: Canvas, fw: Float, fh: Float) {
        pFill.color = Color.argb(195, 36, 8, 8)
        c.drawRect(0f, 0f, fw, fh, pFill)
        pText.textAlign = Paint.Align.CENTER; pText.textSize = dp(36f); pText.color = Color.rgb(245, 76, 66)
        c.drawText("ВЫ ПОГИБЛИ", fw * 0.5f, fh * 0.30f, pText)

        pSub.textAlign = Paint.Align.CENTER; pSub.textSize = dp(14f); pSub.color = Color.rgb(240, 224, 194)
        val sy = fh * 0.42f
        c.drawText("Дней прожито: ${sim.day}", fw * 0.5f, sy, pSub)
        c.drawText("Зомби уничтожено: ${sim.kills}", fw * 0.5f, sy + dp(20f), pSub)
        c.drawText("Обыскано точек: ${sim.lootedCount}", fw * 0.5f, sy + dp(40f), pSub)
        c.drawText("Рекорд: День ${sim.bestDays} • ${sim.bestKills} убийств", fw * 0.5f, sy + dp(62f), pSub)

        drawPixelButton(c, rRetryBtn, "СНОВА В БОЙ", "", Color.argb(240, 168, 46, 36), Color.rgb(250, 188, 102), 17f)
    }
}
