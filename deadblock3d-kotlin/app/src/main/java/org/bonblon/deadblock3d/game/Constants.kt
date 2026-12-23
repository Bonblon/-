package org.bonblon.deadblock3d.game

/** Game constants, weapon definitions, items, and zombie archetypes (1:1 port of constants.py). */
object Constants {
    const val WORLD_HALF = 38.0f
    const val WALL_HEIGHT = 3.2f
    const val WALL_THICK = 0.34f
    const val PLAYER_RADIUS = 0.36f
    const val ZOMBIE_RADIUS = 0.36f
    const val DAY_DURATION_SEC = 180.0f

    data class WeaponSpec(
        val id: String,
        val name: String,
        val shortName: String,
        val kind: String, // "melee" or "ranged"
        val damage: Float,
        val range: Float,
        val arc: Float = 0f,
        val cooldown: Float,
        val stamina: Float = 0f,
        val reloadTime: Float = 0f,
        val magSize: Int = 0,
        val ammoType: String = "",
        val pellets: Int = 1,
        val spread: Float = 0f,
        val knockback: Float,
        val noise: Float,
        val color: FloatArray
    )

    val WEAPONS: Map<String, WeaponSpec> = mapOf(
        "knife" to WeaponSpec(
            id = "knife", name = "Нож", shortName = "НОЖ", kind = "melee",
            damage = 24f, range = 1.85f, arc = 1.35f, cooldown = 0.36f, stamina = 6.0f,
            knockback = 2.4f, noise = 3.5f, color = floatArrayOf(0.78f, 0.80f, 0.84f, 1.0f)
        ),
        "bat" to WeaponSpec(
            id = "bat", name = "Бита", shortName = "БИТА", kind = "melee",
            damage = 36f, range = 2.35f, arc = 1.75f, cooldown = 0.56f, stamina = 11.0f,
            knockback = 5.8f, noise = 5.5f, color = floatArrayOf(0.76f, 0.55f, 0.30f, 1.0f)
        ),
        "axe" to WeaponSpec(
            id = "axe", name = "Топор", shortName = "ТОПОР", kind = "melee",
            damage = 62f, range = 2.45f, arc = 1.55f, cooldown = 0.78f, stamina = 16.0f,
            knockback = 6.5f, noise = 7.0f, color = floatArrayOf(0.76f, 0.22f, 0.18f, 1.0f)
        ),
        "pistol" to WeaponSpec(
            id = "pistol", name = "Пистолет", shortName = "9ММ", kind = "ranged",
            damage = 48f, range = 19.0f, cooldown = 0.34f, reloadTime = 1.4f, magSize = 10,
            ammoType = "ammo_9mm", pellets = 1, spread = 0.04f,
            knockback = 3.6f, noise = 24.0f, color = floatArrayOf(0.28f, 0.30f, 0.34f, 1.0f)
        ),
        "shotgun" to WeaponSpec(
            id = "shotgun", name = "Дробовик", shortName = "ДРОБЬ", kind = "ranged",
            damage = 28f, range = 13.0f, cooldown = 0.88f, reloadTime = 2.1f, magSize = 6,
            ammoType = "ammo_shells", pellets = 5, spread = 0.22f,
            knockback = 8.2f, noise = 36.0f, color = floatArrayOf(0.34f, 0.22f, 0.16f, 1.0f)
        )
    )

    val WEAPON_ORDER = listOf("knife", "bat", "axe", "pistol", "shotgun")

    data class ItemSpec(
        val id: String,
        val name: String,
        val kind: String, // "consumable", "material", "ammo"
        val hp: Float = 0f,
        val hunger: Float = 0f,
        val thirst: Float = 0f,
        val stamina: Float = 0f,
        val cureBleed: Boolean = false,
        val color: FloatArray
    )

    val ITEMS: Map<String, ItemSpec> = mapOf(
        "food" to ItemSpec("food", "Консервы", "consumable", hp = 6f, hunger = 38f, color = floatArrayOf(0.86f, 0.62f, 0.22f, 1f)),
        "water" to ItemSpec("water", "Вода", "consumable", thirst = 45f, stamina = 20f, color = floatArrayOf(0.28f, 0.66f, 0.90f, 1f)),
        "bandage" to ItemSpec("bandage", "Бинт", "consumable", hp = 22f, cureBleed = true, color = floatArrayOf(0.92f, 0.90f, 0.86f, 1f)),
        "medkit" to ItemSpec("medkit", "Аптечка", "consumable", hp = 58f, cureBleed = true, color = floatArrayOf(0.86f, 0.24f, 0.22f, 1f)),
        "planks" to ItemSpec("planks", "Доски", "material", color = floatArrayOf(0.68f, 0.48f, 0.26f, 1f)),
        "ammo_9mm" to ItemSpec("ammo_9mm", "Патроны 9мм", "ammo", color = floatArrayOf(0.84f, 0.72f, 0.30f, 1f)),
        "ammo_shells" to ItemSpec("ammo_shells", "Картечь", "ammo", color = floatArrayOf(0.78f, 0.24f, 0.22f, 1f))
    )

    val ITEM_ORDER = listOf("food", "water", "bandage", "medkit", "planks", "ammo_9mm", "ammo_shells")

    data class ZombieTypeSpec(
        val name: String,
        val hp: Float,
        val speed: Float,
        val damage: Float,
        val attackCd: Float,
        val scale: Float,
        val skin: FloatArray,
        val shirts: List<FloatArray>,
        val pants: FloatArray,
        val vision: Float,
        val xp: Int
    )

    val ZOMBIE_TYPES: Map<String, ZombieTypeSpec> = mapOf(
        "walker" to ZombieTypeSpec(
            name = "Ходячий", hp = 72f, speed = 2.05f, damage = 11f, attackCd = 1.15f, scale = 1.0f,
            skin = floatArrayOf(0.44f, 0.50f, 0.38f, 1f),
            shirts = listOf(
                floatArrayOf(0.32f, 0.38f, 0.34f, 1f),
                floatArrayOf(0.46f, 0.40f, 0.32f, 1f),
                floatArrayOf(0.30f, 0.34f, 0.44f, 1f),
                floatArrayOf(0.48f, 0.32f, 0.32f, 1f)
            ),
            pants = floatArrayOf(0.20f, 0.22f, 0.24f, 1f),
            vision = 11.5f, xp = 10
        ),
        "runner" to ZombieTypeSpec(
            name = "Бегун", hp = 48f, speed = 3.55f, damage = 9f, attackCd = 0.82f, scale = 0.94f,
            skin = floatArrayOf(0.48f, 0.46f, 0.38f, 1f),
            shirts = listOf(
                floatArrayOf(0.68f, 0.24f, 0.20f, 1f),
                floatArrayOf(0.72f, 0.42f, 0.18f, 1f)
            ),
            pants = floatArrayOf(0.16f, 0.16f, 0.18f, 1f),
            vision = 13.5f, xp = 18
        ),
        "brute" to ZombieTypeSpec(
            name = "Громила", hp = 165f, speed = 1.65f, damage = 22f, attackCd = 1.45f, scale = 1.24f,
            skin = floatArrayOf(0.36f, 0.43f, 0.32f, 1f),
            shirts = listOf(
                floatArrayOf(0.24f, 0.26f, 0.28f, 1f),
                floatArrayOf(0.30f, 0.28f, 0.22f, 1f)
            ),
            pants = floatArrayOf(0.14f, 0.16f, 0.18f, 1f),
            vision = 10.5f, xp = 30
        )
    )
}
