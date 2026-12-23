package org.bonblon.deadblock3d

import android.app.Activity
import android.content.Context
import android.opengl.GLSurfaceView
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.view.KeyEvent
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.widget.FrameLayout
import org.bonblon.deadblock3d.engine.SoundManager
import org.bonblon.deadblock3d.engine.WorldRenderer3D
import org.bonblon.deadblock3d.game.Constants
import org.bonblon.deadblock3d.game.GameSimulation
import org.bonblon.deadblock3d.ui.GameHudView

/** Main entry Activity hosting pixel-art OpenGL ES 2.0 3D world and multitouch HUD. */
class MainActivity : Activity() {
    private lateinit var glView: GLSurfaceView
    private lateinit var sound: SoundManager
    private lateinit var sim: GameSimulation
    private lateinit var renderer: WorldRenderer3D
    private lateinit var hud: GameHudView
    private val keysHeld = HashSet<Int>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        hideSystemBars()

        sound = SoundManager(this)
        sound.load()

        sim = GameSimulation(
            context = this,
            sound = sound,
            onVibrate = { ms -> vibrate(ms) }
        )

        renderer = WorldRenderer3D(sim) {
            // Sync input & redraw HUD each frame
            var kx = 0f; var ky = 0f
            if (KeyEvent.KEYCODE_A in keysHeld || KeyEvent.KEYCODE_DPAD_LEFT in keysHeld) kx -= 1f
            if (KeyEvent.KEYCODE_D in keysHeld || KeyEvent.KEYCODE_DPAD_RIGHT in keysHeld) kx += 1f
            if (KeyEvent.KEYCODE_W in keysHeld || KeyEvent.KEYCODE_DPAD_UP in keysHeld) ky += 1f
            if (KeyEvent.KEYCODE_S in keysHeld || KeyEvent.KEYCODE_DPAD_DOWN in keysHeld) ky -= 1f
            sim.sprintHold = KeyEvent.KEYCODE_SHIFT_LEFT in keysHeld || KeyEvent.KEYCODE_SHIFT_RIGHT in keysHeld
            hud.applyInputToSim(kx, ky)
            runOnUiThread { hud.invalidate() }
        }

        glView = GLSurfaceView(this).apply {
            setEGLContextClientVersion(2)
            preserveEGLContextOnPause = true
            setRenderer(renderer)
            renderMode = GLSurfaceView.RENDERMODE_CONTINUOUSLY
        }

        hud = GameHudView(this, sim, renderer)

        val root = FrameLayout(this)
        root.addView(glView, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT
        ))
        root.addView(hud, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT
        ))
        setContentView(root)
    }

    @Suppress("DEPRECATION")
    private fun hideSystemBars() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.insetsController?.let { ctrl ->
                ctrl.hide(WindowInsets.Type.statusBars() or WindowInsets.Type.navigationBars())
                ctrl.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            }
        } else {
            window.decorView.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
                    View.SYSTEM_UI_FLAG_FULLSCREEN or
                    View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                    View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
                    View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or
                    View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                )
        }
    }

    @Suppress("DEPRECATION")
    private fun vibrate(ms: Long) {
        try {
            val vib = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                (getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager).defaultVibrator
            } else {
                getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                vib.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE))
            } else {
                vib.vibrate(ms)
            }
        } catch (_: Exception) {
        }
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        keysHeld.add(keyCode)
        when (keyCode) {
            KeyEvent.KEYCODE_ESCAPE, KeyEvent.KEYCODE_P -> {
                if (hud.isInventoryOpen()) hud.toggleInventory() else sim.togglePause()
            }
            KeyEvent.KEYCODE_SPACE -> {
                if (sim.mode == "title") sim.startGame()
                else { sim.attackHold = true; sim.triggerAttack() }
            }
            KeyEvent.KEYCODE_E -> sim.triggerInteract()
            KeyEvent.KEYCODE_F -> sim.toggleFlashlight()
            KeyEvent.KEYCODE_C -> sim.toggleSneak()
            KeyEvent.KEYCODE_R -> sim.reloadWeapon()
            KeyEvent.KEYCODE_I -> hud.toggleInventory()
            KeyEvent.KEYCODE_Q -> sim.switchWeapon()
            KeyEvent.KEYCODE_H -> sim.quickHeal()
            KeyEvent.KEYCODE_1 -> sim.switchWeapon(Constants.WEAPON_ORDER[0])
            KeyEvent.KEYCODE_2 -> sim.switchWeapon(Constants.WEAPON_ORDER[1])
            KeyEvent.KEYCODE_3 -> sim.switchWeapon(Constants.WEAPON_ORDER[2])
            KeyEvent.KEYCODE_4 -> sim.switchWeapon(Constants.WEAPON_ORDER[3])
            KeyEvent.KEYCODE_5 -> sim.switchWeapon(Constants.WEAPON_ORDER[4])
        }
        return true
    }

    override fun onKeyUp(keyCode: Int, event: KeyEvent?): Boolean {
        keysHeld.remove(keyCode)
        if (keyCode == KeyEvent.KEYCODE_SPACE) sim.attackHold = false
        return true
    }

    override fun onResume() {
        super.onResume()
        hideSystemBars()
        glView.onResume()
    }

    override fun onPause() {
        if (sim.mode == "playing") sim.mode = "paused"
        glView.onPause()
        super.onPause()
    }

    override fun onDestroy() {
        sound.release()
        super.onDestroy()
    }
}
