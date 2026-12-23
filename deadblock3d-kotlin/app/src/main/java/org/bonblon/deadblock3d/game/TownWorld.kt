package org.bonblon.deadblock3d.game

import org.bonblon.deadblock3d.engine.Textures
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

/** Procedural Project Zomboid-style town block generator (1:1 port of world.py). */
class TownWorld(seed: Int = 2026) {
    private val rng = Random(seed)

    val buildings = ArrayList<Building>()
    val doors = ArrayList<Door>()
    val lootSpots = ArrayList<LootSpot>()
    val cars = ArrayList<CarProp>()
    val trees = ArrayList<TreeProp>()
    val lamps = ArrayList<StreetLamp>()
    val fences = ArrayList<FenceSeg>()
    val crates = ArrayList<CrateProp>()
    val dumpsters = ArrayList<DumpsterProp>()
    val colliders = ArrayList<Rect2D>()
    val roadRects = ArrayList<Rect4F>()
    val sidewalkRects = ArrayList<Rect4F>()
    val initialBlood = ArrayList<BloodDecal>()

    private var nextDoor = 1
    private var nextLoot = 1
    private var nextBldg = 1

    init {
        buildTown()
    }

    private fun addWallRect(x0: Float, z0: Float, x1: Float, z1: Float) {
        colliders.add(Rect2D(min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1), "wall"))
    }

    private fun addBuilding(
        name: String, theme: String,
        x0: Float, z0: Float, x1: Float, z1: Float,
        wallColor: FloatArray, roofColor: FloatArray,
        floorTile: Int, wallTile: Int,
        roofStyle: String = "hip", roofHeight: Float = 1.9f,
        signColor: FloatArray = floatArrayOf(0.85f, 0.65f, 0.25f, 1f),
        doorSpecs: List<Pair<String, Float>> = emptyList(),
        windowSpecs: List<Pair<String, Float>> = emptyList(),
        interiorBoxes: List<InteriorBox> = emptyList()
    ): Building {
        val b = Building(
            bid = nextBldg++, name = name, theme = theme,
            x0 = x0, z0 = z0, x1 = x1, z1 = z1,
            wallColor = wallColor, roofColor = roofColor,
            floorTile = floorTile, wallTile = wallTile,
            roofHeight = roofHeight, roofStyle = roofStyle,
            signColor = signColor,
            interiorBoxes = interiorBoxes.toMutableList()
        )
        val ht = Constants.WALL_THICK * 0.5f
        val doorW = 1.6f
        val sideDoors = mapOf(
            "N" to ArrayList<Float>(),
            "S" to ArrayList<Float>(),
            "E" to ArrayList<Float>(),
            "W" to ArrayList<Float>()
        )
        for ((side, ratio) in doorSpecs) {
            if (side == "N" || side == "S") {
                val cx = x0 + (x1 - x0) * ratio
                val cz = if (side == "N") z0 else z1
                val d = Door(nextDoor++, cx, cz, doorW, true, false)
                d.collider = Rect2D(cx - doorW * 0.5f, cz - ht, cx + doorW * 0.5f, cz + ht, "door", d)
                doors.add(d); b.doors.add(d); sideDoors[side]!!.add(cx)
            } else {
                val cz = z0 + (z1 - z0) * ratio
                val cx = if (side == "W") x0 else x1
                val d = Door(nextDoor++, cx, cz, doorW, false, false)
                d.collider = Rect2D(cx - ht, cz - doorW * 0.5f, cx + ht, cz + doorW * 0.5f, "door", d)
                doors.add(d); b.doors.add(d); sideDoors[side]!!.add(cz)
            }
        }
        for ((side, zval) in listOf("N" to z0, "S" to z1)) {
            val gaps = sideDoors[side]!!.sorted()
            var cursor = x0
            for (gx in gaps) {
                val g0 = max(x0, gx - doorW * 0.5f)
                val g1 = min(x1, gx + doorW * 0.5f)
                if (g0 - cursor > 0.15f) addWallRect(cursor, zval - ht, g0, zval + ht)
                cursor = g1
            }
            if (x1 - cursor > 0.15f) addWallRect(cursor, zval - ht, x1, zval + ht)
        }
        for ((side, xval) in listOf("W" to x0, "E" to x1)) {
            val gaps = sideDoors[side]!!.sorted()
            var cursor = z0
            for (gz in gaps) {
                val g0 = max(z0, gz - doorW * 0.5f)
                val g1 = min(z1, gz + doorW * 0.5f)
                if (g0 - cursor > 0.15f) addWallRect(xval - ht, cursor, xval + ht, g0)
                cursor = g1
            }
            if (z1 - cursor > 0.15f) addWallRect(xval - ht, cursor, xval + ht, z1)
        }
        for ((side, ratio) in windowSpecs) {
            if (side == "N" || side == "S") {
                val wx = x0 + (x1 - x0) * ratio
                val wz = if (side == "N") z0 else z1
                b.windows.add(WindowSpec(wx, wz, 1.5f, true))
            } else {
                val wz = z0 + (z1 - z0) * ratio
                val wx = if (side == "W") x0 else x1
                b.windows.add(WindowSpec(wx, wz, 1.5f, false))
            }
        }
        for (ib in interiorBoxes) {
            if (ib.sy >= 0.65f) {
                colliders.add(Rect2D(ib.cx - ib.sx * 0.5f, ib.cz - ib.sz * 0.5f, ib.cx + ib.sx * 0.5f, ib.cz + ib.sz * 0.5f, "prop"))
            }
        }
        buildings.add(b)
        return b
    }

    private fun addLoot(
        x: Float, z: Float, kind: String, label: String,
        items: Map<String, Int>, weapons: List<String> = emptyList(),
        buildingId: Int = -1, searchTime: Float = 0.85f
    ) {
        lootSpots.add(LootSpot(nextLoot++, x, z, kind, label, false, searchTime, items, weapons, buildingId))
    }

    private fun addCar(x: Float, z: Float, yaw: Float, color: FloatArray, kind: String = "sedan") {
        val car = CarProp(x, z, yaw, color, kind)
        val hl = if (kind == "van") 2.45f else 2.15f
        val hw = if (kind == "van") 1.08f else 0.96f
        val c = abs(cos(yaw)); val s = abs(sin(yaw))
        val hx = hl * c + hw * s; val hz = hl * s + hw * c
        val col = Rect2D(x - hx, z - hz, x + hx, z + hz, "car", car)
        car.collider = col
        colliders.add(col)
        cars.add(car)
    }

    private fun addTree(x: Float, z: Float, kind: String = "oak") {
        val rad: Float; val h: Float; val col: FloatArray
        if (kind == "pine") {
            rad = 0.32f + rng.nextFloat() * 0.10f
            h = 4.8f + rng.nextFloat() * 1.4f
            col = floatArrayOf(0.16f + rng.nextFloat() * 0.04f, 0.30f + rng.nextFloat() * 0.06f, 0.18f, 1f)
        } else {
            rad = 0.34f + rng.nextFloat() * 0.12f
            h = 4.0f + rng.nextFloat() * 1.2f
            val palette = listOf(
                floatArrayOf(0.24f, 0.37f, 0.19f, 1f),
                floatArrayOf(0.30f, 0.39f, 0.18f, 1f),
                floatArrayOf(0.46f, 0.36f, 0.17f, 1f),
                floatArrayOf(0.20f, 0.33f, 0.18f, 1f)
            )
            col = palette[rng.nextInt(palette.size)]
        }
        trees.add(TreeProp(x, z, rad, h, kind, col))
        colliders.add(Rect2D(x - rad, z - rad, x + rad, z + rad, "tree"))
    }

    private fun addFence(x0: Float, z0: Float, x1: Float, z1: Float) {
        fences.add(FenceSeg(x0, z0, x1, z1))
        val ht = 0.16f
        colliders.add(Rect2D(min(x0, x1) - ht, min(z0, z1) - ht, max(x0, x1) + ht, max(z0, z1) + ht, "fence"))
    }

    private fun addCrate(x: Float, z: Float, s: Float = 1.0f, col: FloatArray = floatArrayOf(0.56f, 0.40f, 0.24f, 1f)) {
        crates.add(CrateProp(x, z, s, col))
        val hs = s * 0.5f
        colliders.add(Rect2D(x - hs, z - hs, x + hs, z + hs, "prop"))
    }

    private fun addDumpster(x: Float, z: Float, yaw: Float = 0f, col: FloatArray = floatArrayOf(0.20f, 0.34f, 0.24f, 1f)) {
        dumpsters.add(DumpsterProp(x, z, yaw, col))
        val c = abs(cos(yaw)); val s = abs(sin(yaw))
        val hx = 0.95f * c + 0.58f * s; val hz = 0.95f * s + 0.58f * c
        colliders.add(Rect2D(x - hx, z - hz, x + hx, z + hz, "prop"))
    }

    private fun buildTown() {
        val wh = Constants.WORLD_HALF
        roadRects.add(Rect4F(-wh, -4.6f, wh, 4.6f))
        roadRects.add(Rect4F(-4.6f, -wh, 4.6f, wh))

        sidewalkRects.addAll(listOf(
            Rect4F(-wh, -7.2f, -4.6f, -4.6f), Rect4F(4.6f, -7.2f, wh, -4.6f),
            Rect4F(-wh, 4.6f, -4.6f, 7.2f), Rect4F(4.6f, 4.6f, wh, 7.2f),
            Rect4F(-7.2f, -wh, -4.6f, -7.2f), Rect4F(4.6f, -wh, 7.2f, -7.2f),
            Rect4F(-7.2f, 7.2f, -4.6f, wh), Rect4F(4.6f, 7.2f, 7.2f, wh)
        ))

        // NW: МИНИ-МАРКЕТ
        val market = addBuilding(
            "МИНИ-МАРКЕТ", "market", -23.0f, -20.5f, -10.0f, -9.5f,
            floatArrayOf(0.76f, 0.72f, 0.62f, 1f), floatArrayOf(0.30f, 0.34f, 0.36f, 1f),
            Textures.TILE_FLOOR_TILE, Textures.TILE_PLASTER, "flat", 0.55f,
            floatArrayOf(0.86f, 0.58f, 0.20f, 1f),
            doorSpecs = listOf("S" to 0.55f, "E" to 0.5f),
            windowSpecs = listOf("S" to 0.25f, "S" to 0.82f, "E" to 0.22f),
            interiorBoxes = listOf(
                InteriorBox(-20.2f, -16.8f, 1.1f, 1.35f, 3.8f, floatArrayOf(0.48f, 0.44f, 0.38f, 1f), Textures.TILE_METAL),
                InteriorBox(-16.5f, -16.8f, 1.1f, 1.35f, 3.8f, floatArrayOf(0.48f, 0.44f, 0.38f, 1f), Textures.TILE_METAL),
                InteriorBox(-12.2f, -18.5f, 2.8f, 0.95f, 0.9f, floatArrayOf(0.62f, 0.46f, 0.30f, 1f), Textures.TILE_WOOD)
            )
        )
        addLoot(-18.8f, -16.2f, "food", "Полка продуктов", mapOf("food" to 2, "water" to 2), buildingId = market.bid)
        addLoot(-15.0f, -16.2f, "food", "Ящик с едой", mapOf("food" to 2, "water" to 1), buildingId = market.bid)
        addLoot(-12.2f, -17.3f, "supply", "Касса", mapOf("bandage" to 1, "ammo_9mm" to 8), buildingId = market.bid)

        // NW: ДОМ 14
        val houseNw = addBuilding(
            "ДОМ 14", "house", -34.5f, -34.0f, -23.0f, -24.5f,
            floatArrayOf(0.66f, 0.56f, 0.44f, 1f), floatArrayOf(0.38f, 0.24f, 0.20f, 1f),
            Textures.TILE_FLOOR_WOOD, Textures.TILE_WOOD, "hip", 2.1f,
            floatArrayOf(0.74f, 0.62f, 0.44f, 1f),
            doorSpecs = listOf("S" to 0.45f, "E" to 0.55f),
            windowSpecs = listOf("S" to 0.75f, "W" to 0.5f, "N" to 0.5f),
            interiorBoxes = listOf(
                InteriorBox(-31.8f, -31.8f, 2.2f, 0.7f, 1.6f, floatArrayOf(0.44f, 0.32f, 0.28f, 1f), Textures.TILE_WOOD),
                InteriorBox(-25.8f, -31.5f, 2.4f, 0.9f, 1.2f, floatArrayOf(0.52f, 0.40f, 0.26f, 1f), Textures.TILE_WOOD)
            )
        )
        addLoot(-31.0f, -30.1f, "supply", "Шкаф", mapOf("bandage" to 1, "planks" to 2, "water" to 1), buildingId = houseNw.bid)
        addLoot(-25.8f, -29.8f, "food", "Кухонный стол", mapOf("food" to 1, "water" to 2), buildingId = houseNw.bid)

        // NE: АПТЕКА
        val pharm = addBuilding(
            "АПТЕКА", "pharmacy", 9.5f, -20.5f, 22.0f, -9.5f,
            floatArrayOf(0.72f, 0.78f, 0.76f, 1f), floatArrayOf(0.24f, 0.38f, 0.38f, 1f),
            Textures.TILE_FLOOR_TILE, Textures.TILE_PLASTER, "flat", 0.6f,
            floatArrayOf(0.20f, 0.74f, 0.66f, 1f),
            doorSpecs = listOf("S" to 0.45f, "W" to 0.5f),
            windowSpecs = listOf("S" to 0.78f, "W" to 0.22f, "N" to 0.5f),
            interiorBoxes = listOf(
                InteriorBox(14.5f, -17.8f, 4.5f, 0.95f, 0.95f, floatArrayOf(0.82f, 0.86f, 0.86f, 1f), Textures.TILE_PLASTER),
                InteriorBox(19.6f, -15.0f, 1.0f, 1.4f, 4.2f, floatArrayOf(0.74f, 0.82f, 0.80f, 1f), Textures.TILE_METAL)
            )
        )
        addLoot(14.5f, -16.4f, "medical", "Прилавок аптеки", mapOf("medkit" to 1, "bandage" to 3), buildingId = pharm.bid)
        addLoot(18.2f, -14.8f, "medical", "Мед. шкаф", mapOf("medkit" to 1, "bandage" to 2, "water" to 1), buildingId = pharm.bid)

        // NE: ПОЛИЦИЯ
        val police = addBuilding(
            "ПОЛИЦИЯ", "police", 25.5f, -34.0f, 35.0f, -23.0f,
            floatArrayOf(0.54f, 0.58f, 0.66f, 1f), floatArrayOf(0.22f, 0.25f, 0.32f, 1f),
            Textures.TILE_FLOOR_TILE, Textures.TILE_BRICK, "flat", 0.65f,
            floatArrayOf(0.30f, 0.52f, 0.88f, 1f),
            doorSpecs = listOf("S" to 0.5f, "W" to 0.6f),
            windowSpecs = listOf("S" to 0.22f, "S" to 0.8f, "N" to 0.5f),
            interiorBoxes = listOf(
                InteriorBox(30.2f, -31.8f, 3.8f, 0.95f, 0.95f, floatArrayOf(0.34f, 0.38f, 0.44f, 1f), Textures.TILE_METAL),
                InteriorBox(33.2f, -26.8f, 1.1f, 1.4f, 2.8f, floatArrayOf(0.28f, 0.32f, 0.38f, 1f), Textures.TILE_METAL)
            )
        )
        addLoot(30.2f, -30.2f, "weapon", "Оружейный шкаф", mapOf("ammo_9mm" to 18, "ammo_shells" to 8), listOf("shotgun"), police.bid, 1.2f)
        addLoot(31.8f, -26.8f, "ammo", "Ящик патронов", mapOf("ammo_9mm" to 14, "bandage" to 1), buildingId = police.bid)

        // SW: ОРУЖЕЙНАЯ
        val gunshop = addBuilding(
            "ОРУЖЕЙНАЯ", "gunshop", -23.5f, 9.5f, -9.8f, 21.5f,
            floatArrayOf(0.58f, 0.36f, 0.30f, 1f), floatArrayOf(0.26f, 0.22f, 0.20f, 1f),
            Textures.TILE_FLOOR_WOOD, Textures.TILE_BRICK, "flat", 0.55f,
            floatArrayOf(0.86f, 0.30f, 0.22f, 1f),
            doorSpecs = listOf("N" to 0.5f, "E" to 0.48f),
            windowSpecs = listOf("N" to 0.22f, "N" to 0.8f, "E" to 0.78f),
            interiorBoxes = listOf(
                InteriorBox(-19.8f, 16.2f, 1.2f, 1.25f, 3.8f, floatArrayOf(0.48f, 0.34f, 0.24f, 1f), Textures.TILE_WOOD),
                InteriorBox(-14.2f, 18.4f, 3.8f, 0.95f, 1.0f, floatArrayOf(0.46f, 0.36f, 0.26f, 1f), Textures.TILE_WOOD)
            )
        )
        addLoot(-18.2f, 16.2f, "weapon", "Стойка инструментов", mapOf("planks" to 4, "ammo_9mm" to 10), listOf("axe"), gunshop.bid, 1.1f)
        addLoot(-14.2f, 16.9f, "ammo", "Ящик с дробью", mapOf("ammo_shells" to 10, "ammo_9mm" to 10), listOf("pistol"), gunshop.bid)

        // SW: ГАРАЖ
        val garage = addBuilding(
            "ГАРАЖ", "garage", -34.5f, 24.5f, -22.5f, 34.0f,
            floatArrayOf(0.48f, 0.50f, 0.48f, 1f), floatArrayOf(0.32f, 0.34f, 0.33f, 1f),
            Textures.TILE_FLOOR_TILE, Textures.TILE_METAL, "flat", 0.5f,
            floatArrayOf(0.84f, 0.68f, 0.26f, 1f),
            doorSpecs = listOf("N" to 0.5f, "E" to 0.5f),
            windowSpecs = listOf("W" to 0.5f),
            interiorBoxes = listOf(
                InteriorBox(-31.5f, 31.2f, 2.8f, 1.0f, 1.2f, floatArrayOf(0.44f, 0.34f, 0.22f, 1f), Textures.TILE_WOOD),
                InteriorBox(-25.0f, 31.5f, 1.5f, 1.5f, 1.5f, floatArrayOf(0.34f, 0.36f, 0.38f, 1f), Textures.TILE_METAL)
            )
        )
        addLoot(-31.2f, 29.4f, "supply", "Верстак", mapOf("planks" to 5, "bandage" to 1), listOf("bat"), garage.bid)
        addLoot(-26.8f, 30.8f, "supply", "Канистра и припасы", mapOf("water" to 2, "ammo_shells" to 6), buildingId = garage.bid)

        // SE: ЗАКУСОЧНАЯ
        val diner = addBuilding(
            "ЗАКУСОЧНАЯ", "diner", 9.5f, 9.5f, 23.0f, 20.5f,
            floatArrayOf(0.76f, 0.66f, 0.56f, 1f), floatArrayOf(0.48f, 0.24f, 0.22f, 1f),
            Textures.TILE_FLOOR_TILE, Textures.TILE_PLASTER, "hip", 1.7f,
            floatArrayOf(0.90f, 0.42f, 0.24f, 1f),
            doorSpecs = listOf("N" to 0.5f, "W" to 0.5f),
            windowSpecs = listOf("N" to 0.22f, "N" to 0.78f, "S" to 0.5f),
            interiorBoxes = listOf(
                InteriorBox(16.2f, 17.5f, 5.2f, 0.95f, 1.0f, floatArrayOf(0.64f, 0.28f, 0.24f, 1f), Textures.TILE_WOOD),
                InteriorBox(12.8f, 13.5f, 1.4f, 0.75f, 1.4f, floatArrayOf(0.58f, 0.44f, 0.30f, 1f), Textures.TILE_WOOD),
                InteriorBox(19.6f, 13.5f, 1.4f, 0.75f, 1.4f, floatArrayOf(0.58f, 0.44f, 0.30f, 1f), Textures.TILE_WOOD)
            )
        )
        addLoot(16.2f, 16.0f, "food", "Барная стойка", mapOf("food" to 3, "water" to 2), buildingId = diner.bid)
        addLoot(19.6f, 12.1f, "supply", "Сумка у столика", mapOf("bandage" to 2, "ammo_9mm" to 8), buildingId = diner.bid)

        // SE: ДОМ 27
        val houseSe = addBuilding(
            "ДОМ 27", "house", 25.5f, 23.5f, 35.0f, 34.0f,
            floatArrayOf(0.62f, 0.64f, 0.56f, 1f), floatArrayOf(0.30f, 0.28f, 0.24f, 1f),
            Textures.TILE_FLOOR_WOOD, Textures.TILE_WOOD, "hip", 2.0f,
            floatArrayOf(0.68f, 0.76f, 0.52f, 1f),
            doorSpecs = listOf("N" to 0.45f, "W" to 0.5f),
            windowSpecs = listOf("N" to 0.78f, "E" to 0.5f, "S" to 0.5f),
            interiorBoxes = listOf(
                InteriorBox(32.5f, 31.2f, 2.0f, 0.7f, 1.8f, floatArrayOf(0.42f, 0.32f, 0.30f, 1f), Textures.TILE_WOOD)
            )
        )
        addLoot(31.0f, 29.8f, "medical", "Аптечка в доме", mapOf("medkit" to 1, "food" to 1, "planks" to 2), buildingId = houseSe.bid)

        // Cars
        addCar(-14.5f, -1.8f, 0.08f, floatArrayOf(0.58f, 0.22f, 0.20f, 1f), "sedan")
        addCar(14.0f, 2.0f, -0.15f, floatArrayOf(0.28f, 0.40f, 0.52f, 1f), "sedan")
        addCar(2.0f, -15.5f, 1.52f, floatArrayOf(0.82f, 0.80f, 0.76f, 1f), "van")
        addCar(-1.9f, 17.5f, 1.66f, floatArrayOf(0.26f, 0.30f, 0.36f, 1f), "police")
        addCar(28.0f, -13.0f, 0.0f, floatArrayOf(0.52f, 0.48f, 0.34f, 1f), "sedan")
        addCar(-29.0f, 13.5f, 0.2f, floatArrayOf(0.40f, 0.44f, 0.42f, 1f), "van")

        addLoot(-17.3f, -2.0f, "trunk", "Багажник", mapOf("planks" to 2, "ammo_9mm" to 8, "water" to 1))
        addLoot(-1.9f, 20.4f, "trunk", "Полиц. багажник", mapOf("ammo_9mm" to 12, "ammo_shells" to 6, "medkit" to 1))
        addLoot(2.0f, -18.6f, "trunk", "Фургон", mapOf("food" to 2, "planks" to 3, "bandage" to 2))

        // Crates & dumpsters
        addCrate(-8.6f, -22.2f, 1.15f)
        addCrate(-8.6f, -23.5f, 0.95f)
        addCrate(8.6f, 22.8f, 1.1f)
        addCrate(24.2f, -17.5f, 1.0f)
        addCrate(-25.2f, 18.0f, 1.15f)
        addCrate(26.5f, 12.2f, 1.0f)
        addLoot(-8.6f, -20.9f, "supply", "Уличный ящик", mapOf("planks" to 3, "food" to 1))
        addLoot(26.5f, 10.9f, "supply", "Ящик припасов", mapOf("water" to 2, "bandage" to 1, "ammo_9mm" to 6))

        addDumpster(-24.8f, -14.2f, 1.57f)
        addDumpster(23.5f, -13.0f, 1.57f)
        addDumpster(24.5f, 15.0f, 1.57f)

        // Fences
        addFence(-35.5f, -21.5f, -25.0f, -21.5f)
        addFence(-21.0f, -34.0f, -21.0f, -25.5f)
        addFence(24.0f, -21.5f, 35.5f, -21.5f)
        addFence(-35.5f, 22.5f, -26.0f, 22.5f)
        addFence(25.0f, 21.8f, 35.5f, 21.8f)
        addFence(-37.0f, -37.0f, -6.5f, -37.0f)
        addFence(6.5f, -37.0f, 37.0f, -37.0f)
        addFence(-37.0f, 37.0f, -6.5f, 37.0f)
        addFence(6.5f, 37.0f, 37.0f, 37.0f)
        addFence(-37.0f, -37.0f, -37.0f, -6.5f)
        addFence(-37.0f, 6.5f, -37.0f, 37.0f)
        addFence(37.0f, -37.0f, 37.0f, -6.5f)
        addFence(37.0f, 6.5f, 37.0f, 37.0f)

        // Streetlamps
        val lampCoords = listOf(
            Triple(-5.4f, -5.4f, 0.78f), Triple(5.4f, -5.4f, -0.78f),
            Triple(-5.4f, 5.4f, 2.35f), Triple(5.4f, 5.4f, -2.35f),
            Triple(-18.0f, -5.4f, 0.0f), Triple(18.0f, -5.4f, 0.0f),
            Triple(-18.0f, 5.4f, PI.toFloat()), Triple(18.0f, 5.4f, PI.toFloat()),
            Triple(-5.4f, -22.0f, (PI * 0.5).toFloat()), Triple(5.4f, 22.0f, (-PI * 0.5).toFloat())
        )
        for ((lx, lz, lyaw) in lampCoords) {
            lamps.add(StreetLamp(lx, lz, lyaw))
            colliders.add(Rect2D(lx - 0.16f, lz - 0.16f, lx + 0.16f, lz + 0.16f, "prop"))
        }

        // Trees
        val treeSpots = listOf(
            Triple(-30.0f, -14.0f, "oak"), Triple(-33.5f, -18.5f, "pine"), Triple(-27.0f, -9.5f, "oak"),
            Triple(-12.0f, -29.0f, "pine"), Triple(-17.5f, -31.5f, "oak"), Triple(-9.0f, -33.0f, "pine"),
            Triple(12.0f, -28.0f, "oak"), Triple(18.5f, -30.5f, "pine"), Triple(14.0f, -34.0f, "oak"),
            Triple(29.0f, -9.0f, "oak"), Triple(33.5f, -15.5f, "pine"),
            Triple(-32.0f, 10.0f, "oak"), Triple(-11.0f, 29.0f, "pine"), Triple(-16.5f, 32.5f, "oak"),
            Triple(11.5f, 29.5f, "oak"), Triple(18.0f, 32.0f, "pine"), Triple(29.5f, 11.0f, "oak"),
            Triple(33.0f, 17.5f, "pine"), Triple(-8.5f, 14.0f, "oak"), Triple(8.5f, -12.0f, "pine")
        )
        for ((tx, tz, tk) in treeSpots) addTree(tx, tz, tk)

        // Initial blood decals
        val bloodPts = listOf(
            Triple(-2.0f, 2.5f, 1.3f), Triple(3.4f, -1.8f, 1.1f), Triple(-11.8f, -1.2f, 1.4f),
            Triple(10.5f, -7.8f, 1.2f), Triple(-15.0f, 8.2f, 1.3f), Triple(14.2f, 8.0f, 1.1f),
            Triple(1.2f, -11.5f, 1.2f), Triple(-3.2f, 12.2f, 1.0f), Triple(22.0f, -22.5f, 1.3f)
        )
        for ((bx, bz, bs) in bloodPts) {
            initialBlood.add(BloodDecal(bx, bz, bs, rng.nextFloat() * 6.28f, 0.72f))
        }
    }

    fun buildingAt(x: Float, z: Float): Building? {
        for (b in buildings) {
            if (x in (b.x0 + 0.15f)..(b.x1 - 0.15f) && z in (b.z0 + 0.15f)..(b.z1 - 0.15f)) return b
        }
        return null
    }

    fun resolveCircleCollision(inX: Float, inZ: Float, radius: Float, out: FloatArray, ignoreDoors: Boolean = false) {
        val limit = Constants.WORLD_HALF - 1.4f - radius
        var x = inX.coerceIn(-limit, limit)
        var z = inZ.coerceIn(-limit, limit)

        fun pushFrom(rect: Rect2D) {
            val cx = x.coerceIn(rect.x0, rect.x1)
            val cz = z.coerceIn(rect.z0, rect.z1)
            val dx = x - cx
            val dz = z - cz
            val d2 = dx * dx + dz * dz
            if (d2 >= radius * radius) return
            if (d2 > 1e-8f) {
                val dist = sqrt(d2)
                val push = radius - dist
                x += (dx / dist) * push
                z += (dz / dist) * push
            } else {
                val dl = abs(x - rect.x0)
                val dr = abs(rect.x1 - x)
                val dt = abs(z - rect.z0)
                val db = abs(rect.z1 - z)
                val m = min(min(dl, dr), min(dt, db))
                when (m) {
                    dl -> x = rect.x0 - radius
                    dr -> x = rect.x1 + radius
                    dt -> z = rect.z0 - radius
                    else -> z = rect.z1 + radius
                }
            }
        }

        repeat(2) {
            for (r in colliders) pushFrom(r)
            if (!ignoreDoors) {
                for (d in doors) {
                    if (!d.broken && (!d.isOpen || d.barricadeHp > 0)) pushFrom(d.collider)
                }
            }
        }
        out[0] = x
        out[1] = z
    }

    fun segmentBlocked(x0: Float, z0: Float, x1: Float, z1: Float, checkDoors: Boolean = true): Boolean {
        val steps = max(2, (hypot(x1 - x0, z1 - z0) / 0.45f).toInt())
        for (i in 1 until steps) {
            val t = i.toFloat() / steps
            val px = x0 + (x1 - x0) * t
            val pz = z0 + (z1 - z0) * t
            for (r in colliders) {
                if (r.kind == "wall" && px in r.x0..r.x1 && pz in r.z0..r.z1) return true
            }
            if (checkDoors) {
                for (d in doors) {
                    if (!d.broken && (!d.isOpen || d.barricadeHp > 0)) {
                        val c = d.collider
                        if (px in c.x0..c.x1 && pz in c.z0..c.z1) return true
                    }
                }
            }
        }
        return false
    }
}
