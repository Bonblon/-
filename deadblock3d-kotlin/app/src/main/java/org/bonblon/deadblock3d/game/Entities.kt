package org.bonblon.deadblock3d.game

/** Data classes for player, zombies, world geometry, loot, and VFX (1:1 port of entities.py). */

data class Rect2D(
    val x0: Float,
    val z0: Float,
    val x1: Float,
    val z1: Float,
    val kind: String = "wall",
    val ref: Any? = null
)

data class Rect4F(val x0: Float, val z0: Float, val x1: Float, val z1: Float)
data class InteriorBox(val cx: Float, val cz: Float, val sx: Float, val sy: Float, val sz: Float, val color: FloatArray, val tileId: Int)
data class WindowSpec(val cx: Float, val cz: Float, val w: Float, val isXWall: Boolean)
data class CrateProp(val x: Float, val z: Float, val s: Float, val color: FloatArray)
data class DumpsterProp(val x: Float, val z: Float, val yaw: Float, val color: FloatArray)
data class FenceSeg(val x0: Float, val z0: Float, val x1: Float, val z1: Float)

class Building(
    val bid: Int,
    val name: String,
    val theme: String,
    val x0: Float,
    val z0: Float,
    val x1: Float,
    val z1: Float,
    val wallColor: FloatArray,
    val roofColor: FloatArray,
    val floorTile: Int,
    val wallTile: Int,
    val roofHeight: Float = 1.9f,
    val roofStyle: String = "hip",
    var roofAlpha: Float = 1.0f,
    val signColor: FloatArray = floatArrayOf(0.85f, 0.65f, 0.25f, 1f),
    val interiorBoxes: MutableList<InteriorBox> = ArrayList(),
    val windows: MutableList<WindowSpec> = ArrayList(),
    val doors: MutableList<Door> = ArrayList()
)

class Door(
    val did: Int,
    val cx: Float,
    val cz: Float,
    val width: Float,
    val horizontal: Boolean,
    var isOpen: Boolean = false,
    var openAmount: Float = 0f,
    var barricadeHp: Int = 0,
    val maxBarricade: Int = 120,
    var hp: Int = 120,
    var broken: Boolean = false,
    var collider: Rect2D = Rect2D(0f, 0f, 0f, 0f, "door")
)

class LootSpot(
    val lid: Int,
    val x: Float,
    val z: Float,
    val kind: String,
    val label: String,
    var looted: Boolean = false,
    val searchTime: Float = 0.85f,
    val items: Map<String, Int> = emptyMap(),
    val weapons: List<String> = emptyList(),
    val buildingId: Int = -1
)

class CarProp(
    val x: Float,
    val z: Float,
    val yaw: Float,
    val color: FloatArray,
    val kind: String = "sedan",
    var collider: Rect2D? = null
)

class TreeProp(
    val x: Float,
    val z: Float,
    val radius: Float,
    val height: Float,
    val kind: String = "oak",
    val color: FloatArray = floatArrayOf(0.24f, 0.36f, 0.20f, 1f)
)

data class StreetLamp(val x: Float, val z: Float, val yaw: Float)

class Player(
    var x: Float = -1.0f,
    var z: Float = 6.2f,
    var yaw: Float = 0f,
    var vx: Float = 0f,
    var vz: Float = 0f,

    var hp: Float = 100f,
    val maxHp: Float = 100f,
    var stamina: Float = 100f,
    val maxStamina: Float = 100f,
    var hunger: Float = 100f,
    var thirst: Float = 100f,
    var bleeding: Float = 0f,

    var sneaking: Boolean = false,
    var sprinting: Boolean = false,
    var flashlight: Boolean = true,

    val ownedWeapons: MutableList<String> = mutableListOf("knife", "bat", "pistol"),
    var equipped: String = "bat",
    val mag: MutableMap<String, Int> = mutableMapOf("pistol" to 8, "shotgun" to 4),
    val inventory: MutableMap<String, Int> = mutableMapOf(
        "food" to 1,
        "water" to 1,
        "bandage" to 2,
        "medkit" to 0,
        "planks" to 2,
        "ammo_9mm" to 16,
        "ammo_shells" to 0
    ),

    var attackCd: Float = 0f,
    var swingTimer: Float = 0f,
    var swingDuration: Float = 0.28f,
    var reloadTimer: Float = 0f,
    var hitFlash: Float = 0f,
    var walkPhase: Float = 0f,
    var muzzleTimer: Float = 0f,
    var muzzleX: Float = 0f,
    var muzzleY: Float = 1.2f,
    var muzzleZ: Float = 0f,
    var alive: Boolean = true,
    var insideBuilding: Int = -1,

    var searchingSpot: LootSpot? = null,
    var searchProgress: Float = 0f
)

class Zombie(
    val zid: Int,
    val ztype: String,
    var x: Float,
    var z: Float,
    var yaw: Float,
    var hp: Float,
    val maxHp: Float,
    val speed: Float,
    val damage: Float,
    val attackCdMax: Float,
    val scale: Float,
    val skin: FloatArray,
    val shirt: FloatArray,
    val pants: FloatArray,
    val vision: Float,
    val xp: Int,

    var vx: Float = 0f,
    var vz: Float = 0f,
    var state: String = "idle",
    var targetX: Float = 0f,
    var targetZ: Float = 0f,
    var attackCd: Float = 0f,
    var swingTimer: Float = 0f,
    var hitFlash: Float = 0f,
    var walkPhase: Float = 0f,
    var wanderTimer: Float = 1.5f,
    var groanTimer: Float = 4.0f,
    var deathTimer: Float = 0f,
    var alive: Boolean = true
)

class Tracer(
    val x0: Float, val y0: Float, val z0: Float,
    val x1: Float, val y1: Float, val z1: Float,
    val r: Float, val g: Float, val b: Float,
    var life: Float, val maxLife: Float
)

class Particle(
    var x: Float, var y: Float, var z: Float,
    var vx: Float, var vy: Float, var vz: Float,
    val size: Float,
    val r: Float, val g: Float, val b: Float,
    var life: Float, val maxLife: Float,
    val gravity: Float = 11f
)

data class BloodDecal(val x: Float, val z: Float, val size: Float, val yaw: Float, val alpha: Float = 0.85f)

data class InteractTarget(val kind: String, val obj: Any, val label: String)

class Toast(val text: String, var ttl: Float, val colorArgb: Int)
