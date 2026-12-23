package org.bonblon.deadblock3d.engine

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool
import android.os.SystemClock

/** Native Android SoundPool audio manager loading bundled WAVs from assets/sounds/. */
class SoundManager(private val context: Context) {
    var muted: Boolean = false

    private val soundIds = HashMap<String, Int>()
    private val lastPlayMs = HashMap<String, Long>()
    private var pool: SoundPool? = null
    private var loaded = false

    private val soundNames = listOf(
        "hit_bat", "hit_axe", "swing", "gun_pistol", "gun_shotgun",
        "reload", "empty", "zombie_groan", "zombie_die", "player_hurt",
        "loot", "door", "barricade", "use_item"
    )

    fun load() {
        if (loaded) return
        loaded = true
        val attrs = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_GAME)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build()
        val sp = SoundPool.Builder()
            .setMaxStreams(8)
            .setAudioAttributes(attrs)
            .build()
        pool = sp
        val assets = context.assets
        for (name in soundNames) {
            try {
                val afd = assets.openFd("sounds/$name.wav")
                soundIds[name] = sp.load(afd, 1)
                afd.close()
            } catch (_: Exception) {
                // Safe skip if optional sound asset is not copied yet
            }
        }
    }

    fun play(name: String, volume: Float = 0.75f, cooldownSec: Float = 0.06f) {
        if (muted) return
        val now = SystemClock.uptimeMillis()
        val last = lastPlayMs[name] ?: 0L
        if (now - last < (cooldownSec * 1000f).toLong()) return
        lastPlayMs[name] = now
        val id = soundIds[name] ?: return
        val v = volume.coerceIn(0f, 1f)
        try {
            pool?.play(id, v, v, 1, 0, 1f)
        } catch (_: Exception) {
        }
    }

    fun release() {
        try {
            pool?.release()
        } catch (_: Exception) {
        }
        pool = null
        soundIds.clear()
        loaded = false
    }
}
