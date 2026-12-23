package org.bonblon.deadblock3d.game

import android.content.Context
import android.graphics.Color
import org.bonblon.deadblock3d.engine.Math3d
import org.bonblon.deadblock3d.engine.SoundManager
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

/** Complete survival simulation for Dead Block 3D (1:1 port of simulation.py). */
class GameSimulation(
    private val context: Context? = null,
    private val sound: SoundManager? = null,
    private val onVibrate: ((Long) -> Unit)? = null
) {
    private val rng = Random.Default
    private val posTmp = FloatArray(2)

    @Volatile var mode: String = "title" // title, playing, paused, gameover
    var world: TownWorld = TownWorld(2026)
    var player: Player = Player()
    val zombies = ArrayList<Zombie>()
    val tracers = ArrayList<Tracer>()
    val particles = ArrayList<Particle>()
    val bloodDecals = ArrayList<BloodDecal>()
    val toasts = ArrayList<Toast>()

    var bestKills = 0
    var bestDays = 1
    var day = 1
    var timeOfDay = 0.28f
    var kills = 0
    var lootedCount = 0
    var elapsed = 0f
    private var spawnTimer = 14f
    private var hordeAnnouncedDay = 0
    var screenShake = 0f

    var interactTarget: InteractTarget? = null

    // Input state
    @Volatile var moveX = 0f
    @Volatile var moveZ = 0f
    @Volatile var sprintHold = false
    @Volatile var attackHold = false

    private var nextZid = 1

    init {
        loadBest()
        resetWorld("title")
    }

    private fun loadBest() {
        val prefs = context?.getSharedPreferences("deadblock_stats", Context.MODE_PRIVATE) ?: return
        bestKills = prefs.getInt("best_kills", 0)
        bestDays = prefs.getInt("best_days", 1)
    }

    private fun saveBest() {
        val prefs = context?.getSharedPreferences("deadblock_stats", Context.MODE_PRIVATE) ?: return
        prefs.edit().putInt("best_kills", bestKills).putInt("best_days", bestDays).apply()
    }

    private fun sfx(name: String, vol: Float = 0.75f, cooldown: Float = 0.06f) {
        sound?.play(name, vol, cooldown)
    }

    private fun vib(ms: Long) {
        onVibrate?.invoke(ms)
    }

    fun toast(text: String, colorArgb: Int = Color.rgb(242, 224, 184), ttl: Float = 2.6f) {
        toasts.add(Toast(text, ttl, colorArgb))
        if (toasts.size > 4) toasts.removeAt(0)
    }

    fun resetWorld(newMode: String = "playing") {
        mode = newMode
        world = TownWorld(2026)
        player = Player(x = -1.0f, z = 6.2f, yaw = 0f)
        zombies.clear()
        tracers.clear()
        particles.clear()
        bloodDecals.clear()
        bloodDecals.addAll(world.initialBlood)
        day = 1
        timeOfDay = 0.28f
        kills = 0
        lootedCount = 0
        elapsed = 0f
        spawnTimer = 14f
        hordeAnnouncedDay = 0
        screenShake = 0f
        interactTarget = null
        toasts.clear()
        nextZid = 1

        spawnInitialZombies()
        if (newMode == "playing") {
            toast("Обыщите здания, найдите припасы и выживите!", Color.rgb(242, 199, 92), 3.6f)
        }
    }

    fun startGame() = resetWorld("playing")

    fun togglePause() {
        mode = when (mode) {
            "playing" -> "paused"
            "paused" -> "playing"
            else -> mode
        }
    }

    private fun spawnZombie(x: Float, z: Float, ztype: String = "walker"): Zombie {
        val spec = Constants.ZOMBIE_TYPES[ztype]!!
        val scaleHp = 1f + (day - 1) * 0.14f
        val hp = spec.hp * scaleHp
        val zm = Zombie(
            zid = nextZid++, ztype = ztype, x = x, z = z,
            yaw = (rng.nextFloat() * 2f - 1f) * PI.toFloat(),
            hp = hp, maxHp = hp,
            speed = spec.speed * (0.92f + rng.nextFloat() * 0.16f),
            damage = spec.damage, attackCdMax = spec.attackCd,
            scale = spec.scale, skin = spec.skin,
            shirt = spec.shirts[rng.nextInt(spec.shirts.size)],
            pants = spec.pants, vision = spec.vision, xp = spec.xp,
            walkPhase = rng.nextFloat() * 6.28f,
            groanTimer = 2.5f + rng.nextFloat() * 6.5f
        )
        zombies.add(zm)
        return zm
    }

    private fun spawnInitialZombies() {
        val spots = listOf(
            Triple(-11.0f, 1.0f, "walker"), Triple(9.5f, -1.5f, "walker"), Triple(15.0f, 2.5f, "walker"),
            Triple(1.5f, -10.5f, "walker"), Triple(-1.5f, -24.0f, "walker"), Triple(1.0f, 25.0f, "walker"),
            Triple(-16.0f, -7.8f, "walker"), Triple(16.5f, -7.8f, "walker"), Triple(-16.0f, 7.8f, "walker"),
            Triple(16.0f, 7.8f, "runner"), Triple(-27.0f, -14.0f, "walker"), Triple(28.0f, -18.0f, "brute"),
            Triple(-26.0f, 15.0f, "walker"), Triple(29.0f, 16.0f, "walker"), Triple(-19.0f, -28.0f, "runner"),
            Triple(17.0f, -27.0f, "walker"), Triple(-18.0f, 28.0f, "brute"), Triple(20.0f, 29.0f, "walker"),
            Triple(-15.5f, -14.5f, "walker"), Triple(15.5f, 13.5f, "walker"),
            Triple(-15.5f, 14.0f, "walker"), Triple(15.5f, -14.0f, "walker")
        )
        for ((x, z, zt) in spots) {
            world.resolveCircleCollision(x, z, Constants.ZOMBIE_RADIUS, posTmp)
            spawnZombie(posTmp[0], posTmp[1], zt)
        }
    }

    private fun spawnWaveZombie(count: Int = 1, forceAlert: Boolean = false) {
        val edgePts = listOf(
            -35f to (rng.nextFloat() * 6f - 3f),
            35f to (rng.nextFloat() * 6f - 3f),
            (rng.nextFloat() * 6f - 3f) to -35f,
            (rng.nextFloat() * 6f - 3f) to 35f
        )
        repeat(count) {
            if (zombies.count { it.alive } >= 42) return
            val ep = edgePts[rng.nextInt(edgePts.size)]
            val ex = ep.first + (rng.nextFloat() * 3f - 1.5f)
            val ez = ep.second + (rng.nextFloat() * 3f - 1.5f)
            if (hypot(ex - player.x, ez - player.z) < 12f) return@repeat
            val r = rng.nextFloat()
            val zt = when {
                day >= 2 && r < 0.16f -> "brute"
                r < 0.42f -> "runner"
                else -> "walker"
            }
            val z = spawnZombie(ex, ez, zt)
            if (forceAlert) {
                z.state = "investigate"
                z.targetX = player.x + (rng.nextFloat() * 8f - 4f)
                z.targetZ = player.z + (rng.nextFloat() * 8f - 4f)
            }
        }
    }

    fun clockString(): String {
        val hours = (timeOfDay * 24f).toInt() % 24
        val mins = (timeOfDay * 24f * 60f).toInt() % 60
        return String.format("%02d:%02d", hours, mins)
    }

    fun nightFactor(): Float {
        val sunElev = -cos(timeOfDay * 2f * PI.toFloat())
        return Math3d.clamp((0.28f - sunElev) / 0.72f, 0f, 1f)
    }

    private fun emitNoise(x: Float, z: Float, radius: Float) {
        for (zmb in zombies) {
            if (!zmb.alive) continue
            if (hypot(zmb.x - x, zmb.z - z) <= radius) {
                if (zmb.state == "idle" || zmb.state == "investigate") {
                    zmb.state = "investigate"
                    zmb.targetX = x + (rng.nextFloat() * 3.6f - 1.8f)
                    zmb.targetZ = z + (rng.nextFloat() * 3.6f - 1.8f)
                }
            }
        }
    }

    private fun spawnBlood(x: Float, y: Float, z: Float, dirX: Float, dirZ: Float, count: Int = 9) {
        val baseAng = atan2(dirZ, dirX)
        repeat(count) {
            val spd = 1.6f + rng.nextFloat() * 3.6f
            val ang = baseAng + (rng.nextFloat() * 1.7f - 0.85f)
            particles.add(
                Particle(
                    x, y, z, cos(ang) * spd, 1.4f + rng.nextFloat() * 2.8f, sin(ang) * spd,
                    0.08f + rng.nextFloat() * 0.09f, 0.68f + rng.nextFloat() * 0.18f, 0.06f, 0.06f,
                    0.28f + rng.nextFloat() * 0.27f, 0.55f, 13f
                )
            )
        }
        if (bloodDecals.size > 70) bloodDecals.removeAt(0)
        val off = 0.15f + rng.nextFloat() * 0.40f
        bloodDecals.add(BloodDecal(x + dirX * off, z + dirZ * off, 0.75f + rng.nextFloat() * 0.60f, rng.nextFloat() * 6.28f, 0.84f))
    }

    private fun spawnSparks(x: Float, y: Float, z: Float, r: Float, g: Float, b: Float, count: Int = 6) {
        repeat(count) {
            val ang = rng.nextFloat() * 6.28f
            val spd = 1.8f + rng.nextFloat() * 2.8f
            particles.add(
                Particle(
                    x, y, z, cos(ang) * spd, 1.0f + rng.nextFloat() * 2.2f, sin(ang) * spd,
                    0.06f + rng.nextFloat() * 0.06f, r, g, b,
                    0.16f + rng.nextFloat() * 0.16f, 0.32f, 9f
                )
            )
        }
    }

    // --- Player actions ---

    fun switchWeapon(weaponId: String? = null) {
        val p = player
        if (!p.alive) return
        if (weaponId != null) {
            if (weaponId in p.ownedWeapons) {
                p.equipped = weaponId
                p.reloadTimer = 0f
                toast("Оружие: ${Constants.WEAPONS[weaponId]!!.name}", Color.rgb(235, 220, 184), 1.4f)
            }
            return
        }
        val owned = Constants.WEAPON_ORDER.filter { it in p.ownedWeapons }
        if (owned.isEmpty()) return
        val idx = (owned.indexOf(p.equipped) + 1) % owned.size
        p.equipped = owned[idx]
        p.reloadTimer = 0f
        toast("Оружие: ${Constants.WEAPONS[p.equipped]!!.name}", Color.rgb(235, 220, 184), 1.4f)
    }

    fun toggleFlashlight() {
        player.flashlight = !player.flashlight
        toast(if (player.flashlight) "Фонарь ВКЛ" else "Фонарь ВЫКЛ", Color.rgb(240, 214, 142), 1.2f)
    }

    fun toggleSneak() {
        player.sneaking = !player.sneaking
        toast(if (player.sneaking) "Скрытный шаг" else "Обычный шаг", Color.rgb(194, 224, 210), 1.2f)
    }

    fun reloadWeapon() {
        val p = player
        val w = Constants.WEAPONS[p.equipped]!!
        if (w.kind != "ranged" || p.reloadTimer > 0f) return
        val cur = p.mag[p.equipped] ?: 0
        if (cur >= w.magSize) return
        if ((p.inventory[w.ammoType] ?: 0) <= 0) {
            sfx("empty", 0.7f)
            toast("Нет патронов!", Color.rgb(242, 108, 90), 1.6f)
            return
        }
        p.reloadTimer = w.reloadTime
        sfx("reload", 0.75f)
        toast("Перезарядка...", Color.rgb(230, 214, 140), 1.2f)
    }

    fun useItem(itemId: String): Boolean {
        val p = player
        if (!p.alive) return false
        val count = p.inventory[itemId] ?: 0
        if (count <= 0) {
            toast("Нет в рюкзаке", Color.rgb(216, 128, 108), 1.2f)
            return false
        }
        val spec = Constants.ITEMS[itemId] ?: return false
        if (spec.kind != "consumable") return false
        p.inventory[itemId] = count - 1
        if (spec.hp > 0f) p.hp = min(p.maxHp, p.hp + spec.hp)
        if (spec.hunger > 0f) p.hunger = min(100f, p.hunger + spec.hunger)
        if (spec.thirst > 0f) p.thirst = min(100f, p.thirst + spec.thirst)
        if (spec.stamina > 0f) p.stamina = min(p.maxStamina, p.stamina + spec.stamina)
        if (spec.cureBleed && p.bleeding > 0f) {
            p.bleeding = 0f
            toast("${spec.name}: кровь остановлена!", Color.rgb(115, 235, 142), 2.0f)
        } else {
            toast("Использовано: ${spec.name}", Color.rgb(148, 230, 158), 1.6f)
        }
        sfx("use_item", 0.75f)
        return true
    }

    fun quickHeal() {
        val p = player
        when {
            (p.inventory["bandage"] ?: 0) > 0 -> useItem("bandage")
            (p.inventory["medkit"] ?: 0) > 0 -> useItem("medkit")
            else -> toast("Нет бинтов и аптечек!", Color.rgb(240, 118, 92), 1.4f)
        }
    }

    private fun findAutoAimTarget(maxRange: Float): Zombie? {
        val p = player
        var best: Zombie? = null
        var bestScore = 999f
        val fx = sin(p.yaw); val fz = cos(p.yaw)
        for (zmb in zombies) {
            if (!zmb.alive) continue
            val dx = zmb.x - p.x; val dz = zmb.z - p.z
            val d = hypot(dx, dz)
            if (d > maxRange || d < 0.01f) continue
            if (world.segmentBlocked(p.x, p.z, zmb.x, zmb.z, true)) continue
            val dot = (dx * fx + dz * fz) / d
            val score = d - dot * 2.2f
            if (score < bestScore) {
                bestScore = score
                best = zmb
            }
        }
        return best
    }

    fun triggerAttack() {
        val p = player
        if (mode != "playing" || !p.alive) return
        if (p.attackCd > 0f || p.reloadTimer > 0f) return
        p.searchingSpot = null
        p.searchProgress = 0f

        val w = Constants.WEAPONS[p.equipped]!!
        if (w.kind == "melee") {
            if (p.stamina < w.stamina * 0.45f) {
                toast("Нет выносливости!", Color.rgb(240, 174, 76), 1.2f)
                return
            }
            p.stamina = max(0f, p.stamina - w.stamina)
            p.attackCd = w.cooldown
            p.swingDuration = min(0.32f, w.cooldown * 0.78f)
            p.swingTimer = p.swingDuration

            findAutoAimTarget(w.range + 0.9f)?.let { p.yaw = atan2(it.x - p.x, it.z - p.z) }
            val fx = sin(p.yaw); val fz = cos(p.yaw)
            var hitAny = false
            for (zmb in zombies) {
                if (!zmb.alive) continue
                val dx = zmb.x - p.x; val dz = zmb.z - p.z
                val d = hypot(dx, dz)
                if (d > w.range + Constants.ZOMBIE_RADIUS) continue
                if (d > 0.01f) {
                    val ang = atan2(dx, dz)
                    if (abs(Math3d.normalizeAngle(ang - p.yaw)) > w.arc * 0.5f && d > 1.1f) continue
                }
                hitAny = true
                damageZombie(zmb, w.damage, fx, fz, w.knockback)
            }
            if (hitAny) {
                sfx(if (p.equipped == "axe") "hit_axe" else "hit_bat", 0.85f, 0.04f)
                screenShake = max(screenShake, if (p.equipped == "axe") 0.22f else 0.14f)
                vib(if (p.equipped == "axe") 45L else 28L)
            } else {
                sfx("swing", 0.65f, 0.05f)
            }
            emitNoise(p.x, p.z, w.noise)
        } else {
            val mag = p.mag[p.equipped] ?: 0
            if (mag <= 0) {
                reloadWeapon()
                return
            }
            p.mag[p.equipped] = mag - 1
            p.attackCd = w.cooldown
            p.swingDuration = 0.14f
            p.swingTimer = 0.14f

            findAutoAimTarget(w.range)?.let { p.yaw = atan2(it.x - p.x, it.z - p.z) }
            val baseYaw = p.yaw
            val mx = p.x + sin(baseYaw) * 0.85f
            val mz = p.z + cos(baseYaw) * 0.85f
            p.muzzleX = mx; p.muzzleY = 1.25f; p.muzzleZ = mz
            p.muzzleTimer = 0.09f

            sfx(if (p.equipped == "shotgun") "gun_shotgun" else "gun_pistol", 0.9f, 0.03f)
            screenShake = max(screenShake, if (p.equipped == "shotgun") 0.36f else 0.18f)
            vib(if (p.equipped == "shotgun") 60L else 32L)
            emitNoise(p.x, p.z, w.noise)

            repeat(w.pellets) {
                val ang = baseYaw + (rng.nextFloat() * 2f - 1f) * w.spread
                val dx = sin(ang); val dz = cos(ang)
                val step = 0.45f
                val steps = (w.range / step).toInt()
                var endX = mx + dx * w.range
                var endZ = mz + dz * w.range
                var hitZmb: Zombie? = null
                for (i in 1..steps) {
                    val dist = i * step
                    val rx = mx + dx * dist
                    val rz = mz + dz * dist
                    var blocked = false
                    for (rc in world.colliders) {
                        if ((rc.kind == "wall" || rc.kind == "car") && rx in rc.x0..rc.x1 && rz in rc.z0..rc.z1) {
                            blocked = true; endX = rx; endZ = rz
                            spawnSparks(rx, 1.15f, rz, 1.0f, 0.82f, 0.35f, 4)
                            break
                        }
                    }
                    if (blocked) break
                    for (zmb in zombies) {
                        if (!zmb.alive) continue
                        if (hypot(zmb.x - rx, zmb.z - rz) <= Constants.ZOMBIE_RADIUS * zmb.scale + 0.30f) {
                            hitZmb = zmb; endX = rx; endZ = rz
                            break
                        }
                    }
                    if (hitZmb != null) break
                }
                hitZmb?.let { damageZombie(it, w.damage, dx, dz, w.knockback) }
                tracers.add(Tracer(mx, 1.22f, mz, endX, 1.15f, endZ, 1.0f, 0.88f, 0.45f, 0.08f, 0.08f))
            }
            if ((p.mag[p.equipped] ?: 0) == 0 && (p.inventory[w.ammoType] ?: 0) > 0) {
                reloadWeapon()
            }
        }
    }

    private fun damageZombie(zmb: Zombie, dmg: Float, dirX: Float, dirZ: Float, knockback: Float) {
        zmb.hp -= dmg
        zmb.hitFlash = 0.16f
        zmb.vx += dirX * knockback
        zmb.vz += dirZ * knockback
        zmb.state = "chase"
        spawnBlood(zmb.x, 1.15f * zmb.scale, zmb.z, dirX, dirZ, 8)
        if (zmb.hp <= 0f) {
            zmb.hp = 0f; zmb.alive = false; zmb.state = "dead"; zmb.deathTimer = 0f
            kills++
            sfx("zombie_die", 0.72f, 0.05f)
            spawnBlood(zmb.x, 0.8f, zmb.z, dirX, dirZ, 14)
            if (kills > bestKills) {
                bestKills = kills
                saveBest()
            }
        }
    }

    fun triggerInteract() {
        if (mode != "playing" || !player.alive) return
        val tgt = interactTarget ?: return
        val p = player
        when (tgt.kind) {
            "loot" -> {
                val spot = tgt.obj as LootSpot
                if (spot.looted) return
                p.searchingSpot = spot
                p.searchProgress = 0f
                p.yaw = atan2(spot.x - p.x, spot.z - p.z)
            }
            "door" -> {
                val d = tgt.obj as Door
                if (d.broken) return
                if (d.barricadeHp > 0) {
                    toast("Дверь забаррикадирована", Color.rgb(230, 199, 115), 1.6f)
                    return
                }
                d.isOpen = !d.isOpen
                sfx("door", 0.75f)
                emitNoise(d.cx, d.cz, 7.0f)
                toast(if (d.isOpen) "Дверь открыта" else "Дверь закрыта", Color.rgb(220, 220, 204), 1.2f)
            }
            "barricade" -> {
                val d = tgt.obj as Door
                val planks = p.inventory["planks"] ?: 0
                if (planks <= 0) {
                    toast("Нужны доски!", Color.rgb(235, 115, 92), 1.5f)
                    return
                }
                p.inventory["planks"] = planks - 1
                d.isOpen = false; d.broken = false
                d.barricadeHp = min(d.maxBarricade, d.barricadeHp + 60)
                sfx("barricade", 0.82f)
                emitNoise(d.cx, d.cz, 11.0f)
                spawnSparks(d.cx, 1.2f, d.cz, 0.76f, 0.56f, 0.30f, 8)
                toast("Дверь укреплена досками!", Color.rgb(240, 199, 108), 1.8f)
            }
        }
    }

    private fun finishLoot(spot: LootSpot) {
        val p = player
        spot.looted = true
        lootedCount++
        sfx("loot", 0.85f)
        vib(25L)
        val gains = ArrayList<String>()
        for ((itemId, qty) in spot.items) {
            if (qty > 0) {
                p.inventory[itemId] = (p.inventory[itemId] ?: 0) + qty
                gains.add("+$qty ${Constants.ITEMS[itemId]?.name ?: itemId}")
            }
        }
        for (wid in spot.weapons) {
            val w = Constants.WEAPONS[wid]!!
            if (wid !in p.ownedWeapons) {
                p.ownedWeapons.add(wid)
                p.mag[wid] = w.magSize
                p.equipped = wid
                gains.add("НОВОЕ: ${w.name}!")
            } else if (w.kind == "ranged") {
                p.inventory[w.ammoType] = (p.inventory[w.ammoType] ?: 0) + 6
                gains.add("+6 ${Constants.ITEMS[w.ammoType]?.name ?: w.ammoType}")
            }
        }
        if (gains.isNotEmpty()) {
            toast(gains.take(3).joinToString(", "), Color.rgb(148, 240, 158), 2.8f)
        } else {
            toast("Пусто...", Color.rgb(199, 199, 188), 1.5f)
        }
    }

    private fun updateInteractionTarget() {
        val p = player
        var best: InteractTarget? = null
        var bestDist = 2.65f
        for (spot in world.lootSpots) {
            if (spot.looted) continue
            val d = hypot(spot.x - p.x, spot.z - p.z)
            if (d < bestDist) {
                bestDist = d
                best = InteractTarget("loot", spot, "ОБЫСКАТЬ: ${spot.label}")
            }
        }
        for (door in world.doors) {
            if (door.broken && (p.inventory["planks"] ?: 0) <= 0) continue
            val d = hypot(door.cx - p.x, door.cz - p.z)
            if (d < 2.25f && d < bestDist) {
                bestDist = d
                best = when {
                    door.broken -> InteractTarget("barricade", door, "ЗАБИТЬ ДОСКАМИ")
                    !door.isOpen && door.barricadeHp < door.maxBarricade && (p.inventory["planks"] ?: 0) > 0 && p.sneaking ->
                        InteractTarget("barricade", door, "БАРРИКАДА (+доска)")
                    else -> InteractTarget("door", door, if (door.isOpen) "ЗАКРЫТЬ ДВЕРЬ" else "ОТКРЫТЬ ДВЕРЬ")
                }
            }
        }
        interactTarget = best
    }

    fun step(rawDt: Float) {
        val dt = min(rawDt, 0.05f)
        elapsed += dt

        screenShake = max(0f, screenShake - dt * 2.1f)
        val tit = toasts.iterator()
        while (tit.hasNext()) {
            val t = tit.next()
            t.ttl -= dt
            if (t.ttl <= 0f) tit.remove()
        }

        if (mode == "title") {
            timeOfDay = 0.72f + sin(elapsed * 0.04f) * 0.14f
            updateZombies(dt, false)
            updateVfx(dt)
            return
        }
        if (mode != "playing") return

        val p = player
        if (!p.alive) {
            updateVfx(dt)
            return
        }

        // Day/night cycle
        timeOfDay += dt / Constants.DAY_DURATION_SEC
        if (timeOfDay >= 1f) {
            timeOfDay -= 1f
            day++
            if (day > bestDays) {
                bestDays = day
                saveBest()
            }
            toast("НАСТУПИЛ ДЕНЬ $day!", Color.rgb(250, 210, 92), 3.4f)
            spawnWaveZombie(4 + day, false)
        }
        if (timeOfDay > 0.78f && hordeAnnouncedDay != day) {
            hordeAnnouncedDay = day
            toast("НОЧЬ БЛИЗКО! Зомби активизируются!", Color.rgb(245, 108, 82), 3.5f)
            spawnWaveZombie(3 + day, true)
        }
        spawnTimer -= dt
        if (spawnTimer <= 0f) {
            val nightMul = if (nightFactor() > 0.5f) 0.65f else 1.0f
            spawnTimer = max(8f, (19f - day * 1.5f) * nightMul)
            spawnWaveZombie(if (nightFactor() > 0.5f) 2 else 1, false)
        }

        // Survival needs
        p.hunger = max(0f, p.hunger - dt * 0.28f)
        p.thirst = max(0f, p.thirst - dt * 0.40f)
        if (p.hunger <= 0f || p.thirst <= 0f) p.hp -= dt * 1.6f
        if (p.bleeding > 0f) {
            p.bleeding = max(0f, p.bleeding - dt)
            p.hp -= dt * 2.2f
            if (rng.nextFloat() < dt * 1.4f) {
                bloodDecals.add(BloodDecal(p.x, p.z, 0.55f, rng.nextFloat() * 6.28f, 0.7f))
            }
        }

        // Player movement
        val mag = hypot(moveX, moveZ)
        if (mag > 0.06f) {
            val mx = moveX / max(1f, mag)
            val mz = moveZ / max(1f, mag)
            p.searchingSpot = null
            p.searchProgress = 0f
            val wantSprint = (sprintHold || mag > 0.90f) && !p.sneaking && p.stamina > 6f
            p.sprinting = wantSprint
            val spd = when {
                p.sneaking -> 2.65f
                wantSprint -> {
                    p.stamina = max(0f, p.stamina - dt * 17f)
                    if (rng.nextFloat() < dt * 2.2f) emitNoise(p.x, p.z, 10.5f)
                    6.25f
                }
                else -> {
                    p.stamina = min(p.maxStamina, p.stamina + dt * 13f)
                    4.35f
                }
            }
            world.resolveCircleCollision(p.x + mx * spd * dt, p.z + mz * spd * dt, Constants.PLAYER_RADIUS, posTmp)
            p.x = posTmp[0]; p.z = posTmp[1]
            if (p.swingTimer <= 0f) {
                p.yaw = Math3d.lerpAngle(p.yaw, atan2(mx, mz), min(1f, dt * 14f))
            }
            p.walkPhase += dt * spd * 2.35f
        } else {
            p.sprinting = false
            p.stamina = min(p.maxStamina, p.stamina + dt * 19f)
        }

        // Building interior detection & roof fade
        val curB = world.buildingAt(p.x, p.z)
        p.insideBuilding = curB?.bid ?: -1
        for (b in world.buildings) {
            val ta = if (curB != null && curB.bid == b.bid) 0.06f else 1.0f
            b.roofAlpha = Math3d.lerp(b.roofAlpha, ta, min(1f, dt * 7.5f))
        }

        // Doors smooth swing
        for (d in world.doors) {
            d.openAmount = Math3d.lerp(d.openAmount, if (d.isOpen) 1f else 0f, min(1f, dt * 9f))
        }

        // Timers
        p.attackCd = max(0f, p.attackCd - dt)
        p.swingTimer = max(0f, p.swingTimer - dt)
        p.hitFlash = max(0f, p.hitFlash - dt)
        p.muzzleTimer = max(0f, p.muzzleTimer - dt)

        if (p.reloadTimer > 0f) {
            p.reloadTimer -= dt
            if (p.reloadTimer <= 0f) {
                p.reloadTimer = 0f
                val w = Constants.WEAPONS[p.equipped]!!
                if (w.kind == "ranged") {
                    val curMag = p.mag[p.equipped] ?: 0
                    val avail = p.inventory[w.ammoType] ?: 0
                    val take = min(w.magSize - curMag, avail)
                    p.mag[p.equipped] = curMag + take
                    p.inventory[w.ammoType] = avail - take
                    toast("Обойма полна", Color.rgb(194, 235, 184), 1.2f)
                }
            }
        }

        if (attackHold && p.attackCd <= 0f && p.reloadTimer <= 0f) triggerAttack()

        p.searchingSpot?.let { spot ->
            if (spot.looted || hypot(spot.x - p.x, spot.z - p.z) > 2.9f) {
                p.searchingSpot = null; p.searchProgress = 0f
            } else {
                p.searchProgress += dt / max(0.25f, spot.searchTime)
                if (p.searchProgress >= 1f) {
                    p.searchingSpot = null; p.searchProgress = 0f
                    finishLoot(spot)
                }
            }
        }

        updateInteractionTarget()
        updateZombies(dt, true)
        updateVfx(dt)

        if (p.hp <= 0f) {
            p.hp = 0f; p.alive = false; mode = "gameover"
            if (kills > bestKills) bestKills = kills
            if (day > bestDays) bestDays = day
            saveBest()
            vib(180L)
        }
    }

    private fun updateZombies(dt: Float, chasePlayer: Boolean) {
        val p = player
        val nf = nightFactor()
        for (zmb in zombies) {
            zmb.hitFlash = max(0f, zmb.hitFlash - dt)
            zmb.swingTimer = max(0f, zmb.swingTimer - dt)
            zmb.attackCd = max(0f, zmb.attackCd - dt)

            if (!zmb.alive) {
                zmb.deathTimer += dt
                continue
            }

            if (abs(zmb.vx) > 0.05f || abs(zmb.vz) > 0.05f) {
                world.resolveCircleCollision(zmb.x + zmb.vx * dt, zmb.z + zmb.vz * dt, Constants.ZOMBIE_RADIUS * zmb.scale, posTmp)
                zmb.x = posTmp[0]; zmb.z = posTmp[1]
                val damp = exp(-dt * 8.5f)
                zmb.vx *= damp; zmb.vz *= damp
            }

            val dxP = p.x - zmb.x; val dzP = p.z - zmb.z
            val distP = hypot(dxP, dzP)

            if (chasePlayer && p.alive) {
                var sightRange = zmb.vision * (if (p.sneaking) 0.68f else 1.0f)
                if (nf > 0.45f) sightRange *= if (p.flashlight) 1.18f else 0.72f
                if (distP < sightRange) {
                    if (!world.segmentBlocked(zmb.x, zmb.z, p.x, p.z, false)) {
                        zmb.state = "chase"; zmb.targetX = p.x; zmb.targetZ = p.z
                    }
                } else if (distP > sightRange * 1.9f && zmb.state == "chase") {
                    zmb.state = "investigate"
                }

                zmb.groanTimer -= dt
                if (zmb.groanTimer <= 0f) {
                    zmb.groanTimer = 5.5f + rng.nextFloat() * 7.5f
                    if (distP < 14f && rng.nextFloat() < 0.45f) {
                        sfx("zombie_groan", 0.35f * (1f - distP / 16f), 1.4f)
                    }
                }
            }

            var moveTx = 0f; var moveTz = 0f; var hasMove = false
            var spd = zmb.speed

            if (zmb.state == "chase" && chasePlayer && p.alive) {
                if (distP <= 1.25f * zmb.scale + 0.12f) {
                    zmb.yaw = Math3d.lerpAngle(zmb.yaw, atan2(dxP, dzP), min(1f, dt * 10f))
                    if (zmb.attackCd <= 0f) {
                        zmb.attackCd = zmb.attackCdMax; zmb.swingTimer = 0.35f
                        p.hp -= zmb.damage; p.hitFlash = 0.24f
                        screenShake = max(screenShake, 0.25f)
                        sfx("player_hurt", 0.85f, 0.15f)
                        vib(55L)
                        spawnBlood(p.x, 1.1f, p.z, dxP / max(distP, 0.1f), dzP / max(distP, 0.1f), 6)
                        if (rng.nextFloat() < 0.22f) {
                            p.bleeding = max(p.bleeding, 18f)
                            toast("КРОВОТЕЧЕНИЕ! Нужен бинт!", Color.rgb(245, 72, 66), 2.5f)
                        }
                    }
                } else {
                    moveTx = p.x; moveTz = p.z; hasMove = true
                }
            } else if (zmb.state == "investigate") {
                if (hypot(zmb.targetX - zmb.x, zmb.targetZ - zmb.z) < 1.2f) {
                    zmb.state = "idle"; zmb.wanderTimer = 1.0f + rng.nextFloat() * 1.8f
                } else {
                    moveTx = zmb.targetX; moveTz = zmb.targetZ; hasMove = true; spd *= 0.78f
                }
            } else {
                zmb.wanderTimer -= dt
                if (zmb.wanderTimer <= 0f) {
                    zmb.wanderTimer = 2.0f + rng.nextFloat() * 3.0f
                    val ang = rng.nextFloat() * 6.28f
                    val r = 2.5f + rng.nextFloat() * 4.0f
                    val wh = Constants.WORLD_HALF
                    zmb.targetX = Math3d.clamp(zmb.x + cos(ang) * r, -wh + 3f, wh - 3f)
                    zmb.targetZ = Math3d.clamp(zmb.z + sin(ang) * r, -wh + 3f, wh - 3f)
                }
                if (hypot(zmb.targetX - zmb.x, zmb.targetZ - zmb.z) > 0.6f) {
                    moveTx = zmb.targetX; moveTz = zmb.targetZ; hasMove = true; spd *= 0.36f
                }
            }

            if (hasMove) {
                val dx = moveTx - zmb.x; val dz = moveTz - zmb.z
                val dl = hypot(dx, dz).let { if (it == 0f) 1f else it }
                val nx = dx / dl; val nz = dz / dl

                if (zmb.state == "chase") {
                    var banged = false
                    for (d in world.doors) {
                        if (!d.broken && (!d.isOpen || d.barricadeHp > 0)) {
                            if (hypot(d.cx - zmb.x, d.cz - zmb.z) < 1.35f) {
                                banged = true
                                if (zmb.attackCd <= 0f) {
                                    zmb.attackCd = zmb.attackCdMax; zmb.swingTimer = 0.32f
                                    if (d.barricadeHp > 0) {
                                        d.barricadeHp = max(0, d.barricadeHp - (zmb.damage * 0.9f).toInt())
                                        sfx("barricade", 0.55f, 0.4f)
                                    } else {
                                        d.hp -= (zmb.damage * 0.85f).toInt()
                                        sfx("hit_bat", 0.45f, 0.45f)
                                        if (d.hp <= 0) {
                                            d.broken = true; d.isOpen = true
                                            toast("Зомби выломали дверь!", Color.rgb(242, 98, 72), 2.4f)
                                        }
                                    }
                                }
                                break
                            }
                        }
                    }
                    if (banged) continue
                }

                world.resolveCircleCollision(zmb.x + nx * spd * dt, zmb.z + nz * spd * dt, Constants.ZOMBIE_RADIUS * zmb.scale, posTmp)
                zmb.x = posTmp[0]; zmb.z = posTmp[1]
                zmb.yaw = Math3d.lerpAngle(zmb.yaw, atan2(nx, nz), min(1f, dt * 8f))
                zmb.walkPhase += dt * spd * 2.5f
            }
        }

        // Soft zombie separation
        val aliveZ = zombies.filter { it.alive }
        for (i in aliveZ.indices) {
            val a = aliveZ[i]
            for (j in i + 1 until aliveZ.size) {
                val b = aliveZ[j]
                val dx = b.x - a.x; val dz = b.z - a.z
                val d2 = dx * dx + dz * dz
                val minD = Constants.ZOMBIE_RADIUS * (a.scale + b.scale) * 0.92f
                if (d2 > 1e-4f && d2 < minD * minD) {
                    val d = sqrt(d2)
                    val push = (minD - d) * 0.35f
                    val px = (dx / d) * push; val pz = (dz / d) * push
                    a.x -= px; a.z -= pz; b.x += px; b.z += pz
                }
            }
        }

        zombies.removeAll { !it.alive && it.deathTimer >= 22f }
    }

    private fun updateVfx(dt: Float) {
        val trIt = tracers.iterator()
        while (trIt.hasNext()) {
            val tr = trIt.next()
            tr.life -= dt
            if (tr.life <= 0f) trIt.remove()
        }
        val ptIt = particles.iterator()
        while (ptIt.hasNext()) {
            val pt = ptIt.next()
            pt.life -= dt
            pt.vy -= pt.gravity * dt
            pt.x += pt.vx * dt; pt.y += pt.vy * dt; pt.z += pt.vz * dt
            if (pt.y < 0.05f) {
                pt.y = 0.05f; pt.vy *= -0.2f; pt.vx *= 0.65f; pt.vz *= 0.65f
            }
            if (pt.life <= 0f) ptIt.remove()
        }
    }
}
