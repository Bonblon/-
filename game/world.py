"""Procedural Project Zomboid-style town block generator."""

import math
import random

from engine.textures import (
    TILE_BRICK,
    TILE_FLOOR_TILE,
    TILE_FLOOR_WOOD,
    TILE_METAL,
    TILE_PLASTER,
    TILE_WOOD,
)
from game.constants import WALL_HEIGHT, WALL_THICK, WORLD_HALF
from game.entities import (
    BloodDecal,
    Building,
    CarProp,
    Door,
    LootSpot,
    Rect2D,
    StreetLamp,
    TreeProp,
)


class TownWorld:
    """Contains the complete town geometry descriptors, collision map, doors, and loot."""

    def __init__(self, seed=2026):
        self.rng = random.Random(seed)
        self.buildings = []
        self.doors = []
        self.loot_spots = []
        self.cars = []
        self.trees = []
        self.lamps = []
        self.fences = []     # list of (x0, z0, x1, z1)
        self.crates = []     # list of (x, z, s, color)
        self.dumpsters = []  # list of (x, z, yaw, color)
        self.colliders = []  # static Rect2D list
        self.road_rects = [] # (x0, z0, x1, z1)
        self.sidewalk_rects = []
        self.initial_blood = []

        self._next_door = 1
        self._next_loot = 1
        self._next_bldg = 1

        self._build_town()

    def _add_wall_rect(self, x0, z0, x1, z1):
        self.colliders.append(Rect2D(min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1), kind="wall"))

    def _add_building(self, name, theme, x0, z0, x1, z1, wall_color, roof_color,
                      floor_tile, wall_tile, roof_style="hip", roof_height=1.9,
                      sign_color=(0.85, 0.65, 0.25, 1.0), door_specs=(),
                      window_specs=(), interior_boxes=()):
        """door_specs: list of (side, offset_ratio) where side in ('S','N','E','W')."""
        b = Building(
            bid=self._next_bldg,
            name=name,
            theme=theme,
            x0=x0, z0=z0, x1=x1, z1=z1,
            wall_color=wall_color,
            roof_color=roof_color,
            floor_tile=floor_tile,
            wall_tile=wall_tile,
            roof_height=roof_height,
            roof_style=roof_style,
            sign_color=sign_color,
            interior_boxes=list(interior_boxes),
        )
        self._next_bldg += 1

        ht = WALL_THICK * 0.5
        door_w = 1.6

        # Build wall colliders leaving gaps for doors
        side_doors = {"N": [], "S": [], "E": [], "W": []}
        for side, ratio in door_specs:
            if side in ("N", "S"):
                cx = x0 + (x1 - x0) * ratio
                cz = z0 if side == "N" else z1
                d = Door(
                    did=self._next_door, cx=cx, cz=cz, width=door_w, horizontal=True,
                    is_open=False,
                )
                d.collider = Rect2D(cx - door_w * 0.5, cz - ht, cx + door_w * 0.5, cz + ht, kind="door", ref=d)
                self._next_door += 1
                self.doors.append(d)
                b.doors.append(d)
                side_doors[side].append(cx)
            else:
                cz = z0 + (z1 - z0) * ratio
                cx = x0 if side == "W" else x1
                d = Door(
                    did=self._next_door, cx=cx, cz=cz, width=door_w, horizontal=False,
                    is_open=False,
                )
                d.collider = Rect2D(cx - ht, cz - door_w * 0.5, cx + ht, cz + door_w * 0.5, kind="door", ref=d)
                self._next_door += 1
                self.doors.append(d)
                b.doors.append(d)
                side_doors[side].append(cz)

        # Horizontal walls N (z0) and S (z1)
        for side, zval in (("N", z0), ("S", z1)):
            gaps = sorted(side_doors[side])
            cursor = x0
            for gx in gaps:
                g0 = max(x0, gx - door_w * 0.5)
                g1 = min(x1, gx + door_w * 0.5)
                if g0 - cursor > 0.15:
                    self._add_wall_rect(cursor, zval - ht, g0, zval + ht)
                cursor = g1
            if x1 - cursor > 0.15:
                self._add_wall_rect(cursor, zval - ht, x1, zval + ht)

        # Vertical walls W (x0) and E (x1)
        for side, xval in (("W", x0), ("E", x1)):
            gaps = sorted(side_doors[side])
            cursor = z0
            for gz in gaps:
                g0 = max(z0, gz - door_w * 0.5)
                g1 = min(z1, gz + door_w * 0.5)
                if g0 - cursor > 0.15:
                    self._add_wall_rect(xval - ht, cursor, xval + ht, g0)
                cursor = g1
            if z1 - cursor > 0.15:
                self._add_wall_rect(xval - ht, cursor, xval + ht, z1)

        # Windows (visual)
        for side, ratio in window_specs:
            if side in ("N", "S"):
                wx = x0 + (x1 - x0) * ratio
                wz = z0 if side == "N" else z1
                b.windows.append((wx, wz, 1.5, True))
            else:
                wz = z0 + (z1 - z0) * ratio
                wx = x0 if side == "W" else x1
                b.windows.append((wx, wz, 1.5, False))

        # Interior furniture colliders (only taller solid objects)
        for cx, cz, sx, sy, sz, col, tile_id in interior_boxes:
            if sy >= 0.65:
                self.colliders.append(Rect2D(
                    cx - sx * 0.5, cz - sz * 0.5,
                    cx + sx * 0.5, cz + sz * 0.5,
                    kind="prop",
                ))

        self.buildings.append(b)
        return b

    def _add_loot(self, x, z, kind, label, items, weapons=None, building_id=-1, search_time=0.85):
        spot = LootSpot(
            lid=self._next_loot,
            x=x, z=z,
            kind=kind,
            label=label,
            search_time=search_time,
            items=dict(items),
            weapons=list(weapons or []),
            building_id=building_id,
        )
        self._next_loot += 1
        self.loot_spots.append(spot)
        return spot

    def _add_car(self, x, z, yaw, color, kind="sedan"):
        car = CarProp(x=x, z=z, yaw=yaw, color=color, kind=kind)
        if kind == "van":
            hl, hw = 2.45, 1.08
        else:
            hl, hw = 2.15, 0.96
        # Axis-aligned bounding approximation based on yaw
        c = abs(math.cos(yaw))
        s = abs(math.sin(yaw))
        hx = hl * c + hw * s
        hz = hl * s + hw * c
        car.collider = Rect2D(x - hx, z - hz, x + hx, z + hz, kind="car", ref=car)
        self.colliders.append(car.collider)
        self.cars.append(car)
        return car

    def _add_tree(self, x, z, kind="oak"):
        if kind == "pine":
            rad = self.rng.uniform(0.32, 0.42)
            h = self.rng.uniform(4.8, 6.2)
            col = (0.16 + self.rng.uniform(0, 0.04), 0.30 + self.rng.uniform(0, 0.06), 0.18, 1.0)
        else:
            rad = self.rng.uniform(0.34, 0.46)
            h = self.rng.uniform(4.0, 5.2)
            # Moody autumn Kentucky foliage variations
            palette = [
                (0.24, 0.37, 0.19, 1.0),
                (0.30, 0.39, 0.18, 1.0),
                (0.46, 0.36, 0.17, 1.0),
                (0.20, 0.33, 0.18, 1.0),
            ]
            col = self.rng.choice(palette)
        self.trees.append(TreeProp(x=x, z=z, radius=rad, height=h, kind=kind, color=col))
        self.colliders.append(Rect2D(x - rad, z - rad, x + rad, z + rad, kind="tree"))

    def _add_fence(self, x0, z0, x1, z1):
        self.fences.append((x0, z0, x1, z1))
        ht = 0.16
        self.colliders.append(Rect2D(min(x0, x1) - ht, min(z0, z1) - ht, max(x0, x1) + ht, max(z0, z1) + ht, kind="fence"))

    def _add_crate(self, x, z, s=1.0, color=(0.56, 0.40, 0.24, 1.0)):
        self.crates.append((x, z, s, color))
        hs = s * 0.5
        self.colliders.append(Rect2D(x - hs, z - hs, x + hs, z + hs, kind="prop"))

    def _add_dumpster(self, x, z, yaw=0.0, color=(0.20, 0.34, 0.24, 1.0)):
        self.dumpsters.append((x, z, yaw, color))
        c = abs(math.cos(yaw))
        s = abs(math.sin(yaw))
        hx = 0.95 * c + 0.58 * s
        hz = 0.95 * s + 0.58 * c
        self.colliders.append(Rect2D(x - hx, z - hz, x + hx, z + hz, kind="prop"))

    def _build_town(self):
        # Main crossroads (East-West avenue at z in [-5, +5], North-South street at x in [-5, +5])
        self.road_rects = [
            (-WORLD_HALF, -4.6, WORLD_HALF, 4.6),
            (-4.6, -WORLD_HALF, 4.6, WORLD_HALF),
        ]
        # Sidewalks hugging the roads
        self.sidewalk_rects = [
            (-WORLD_HALF, -7.2, -4.6, -4.6),
            (4.6, -7.2, WORLD_HALF, -4.6),
            (-WORLD_HALF, 4.6, -4.6, 7.2),
            (4.6, 4.6, WORLD_HALF, 7.2),
            (-7.2, -WORLD_HALF, -4.6, -7.2),
            (4.6, -WORLD_HALF, 7.2, -7.2),
            (-7.2, 7.2, -4.6, WORLD_HALF),
            (4.6, 7.2, 7.2, WORLD_HALF),
        ]

        # ---- NW Quadrant: МАГАЗИН (Mini-Market) + ЖИЛОЙ ДОМ ----
        market = self._add_building(
            "МИНИ-МАРКЕТ", "market",
            -23.0, -20.5, -10.0, -9.5,
            wall_color=(0.76, 0.72, 0.62, 1.0),
            roof_color=(0.30, 0.34, 0.36, 1.0),
            floor_tile=TILE_FLOOR_TILE,
            wall_tile=TILE_PLASTER,
            roof_style="flat",
            roof_height=0.55,
            sign_color=(0.86, 0.58, 0.20, 1.0),
            door_specs=[("S", 0.55), ("E", 0.5)],
            window_specs=[("S", 0.25), ("S", 0.82), ("E", 0.22)],
            interior_boxes=[
                (-20.2, -16.8, 1.1, 1.35, 3.8, (0.48, 0.44, 0.38, 1.0), TILE_METAL),
                (-16.5, -16.8, 1.1, 1.35, 3.8, (0.48, 0.44, 0.38, 1.0), TILE_METAL),
                (-12.2, -18.5, 2.8, 0.95, 0.9, (0.62, 0.46, 0.30, 1.0), TILE_WOOD),
            ],
        )
        self._add_loot(-18.8, -16.2, "food", "Полка продуктов", {"food": 2, "water": 2}, building_id=market.bid)
        self._add_loot(-15.0, -16.2, "food", "Ящик с едой", {"food": 2, "water": 1}, building_id=market.bid)
        self._add_loot(-12.2, -17.3, "supply", "Касса", {"bandage": 1, "ammo_9mm": 8}, building_id=market.bid)

        house_nw = self._add_building(
            "ДОМ 14", "house",
            -34.5, -34.0, -23.0, -24.5,
            wall_color=(0.66, 0.56, 0.44, 1.0),
            roof_color=(0.38, 0.24, 0.20, 1.0),
            floor_tile=TILE_FLOOR_WOOD,
            wall_tile=TILE_WOOD,
            roof_style="hip",
            roof_height=2.1,
            sign_color=(0.74, 0.62, 0.44, 1.0),
            door_specs=[("S", 0.45), ("E", 0.55)],
            window_specs=[("S", 0.75), ("W", 0.5), ("N", 0.5)],
            interior_boxes=[
                (-31.8, -31.8, 2.2, 0.7, 1.6, (0.44, 0.32, 0.28, 1.0), TILE_WOOD),
                (-25.8, -31.5, 2.4, 0.9, 1.2, (0.52, 0.40, 0.26, 1.0), TILE_WOOD),
            ],
        )
        self._add_loot(-31.0, -30.1, "supply", "Шкаф", {"bandage": 1, "planks": 2, "water": 1}, building_id=house_nw.bid)
        self._add_loot(-25.8, -29.8, "food", "Кухонный стол", {"food": 1, "water": 2}, building_id=house_nw.bid)

        # ---- NE Quadrant: АПТЕКА (Pharmacy) + БЛОКПОСТ (Police Post) ----
        pharm = self._add_building(
            "АПТЕКА", "pharmacy",
            9.5, -20.5, 22.0, -9.5,
            wall_color=(0.72, 0.78, 0.76, 1.0),
            roof_color=(0.24, 0.38, 0.38, 1.0),
            floor_tile=TILE_FLOOR_TILE,
            wall_tile=TILE_PLASTER,
            roof_style="flat",
            roof_height=0.6,
            sign_color=(0.20, 0.74, 0.66, 1.0),
            door_specs=[("S", 0.45), ("W", 0.5)],
            window_specs=[("S", 0.78), ("W", 0.22), ("N", 0.5)],
            interior_boxes=[
                (14.5, -17.8, 4.5, 0.95, 0.95, (0.82, 0.86, 0.86, 1.0), TILE_PLASTER),
                (19.6, -15.0, 1.0, 1.4, 4.2, (0.74, 0.82, 0.80, 1.0), TILE_METAL),
            ],
        )
        self._add_loot(14.5, -16.4, "medical", "Прилавок аптеки", {"medkit": 1, "bandage": 3}, building_id=pharm.bid)
        self._add_loot(18.2, -14.8, "medical", "Мед. шкаф", {"medkit": 1, "bandage": 2, "water": 1}, building_id=pharm.bid)

        police = self._add_building(
            "ПОЛИЦИЯ", "police",
            25.5, -34.0, 35.0, -23.0,
            wall_color=(0.54, 0.58, 0.66, 1.0),
            roof_color=(0.22, 0.25, 0.32, 1.0),
            floor_tile=TILE_FLOOR_TILE,
            wall_tile=TILE_BRICK,
            roof_style="flat",
            roof_height=0.65,
            sign_color=(0.30, 0.52, 0.88, 1.0),
            door_specs=[("S", 0.5), ("W", 0.6)],
            window_specs=[("S", 0.22), ("S", 0.8), ("N", 0.5)],
            interior_boxes=[
                (30.2, -31.8, 3.8, 0.95, 0.95, (0.34, 0.38, 0.44, 1.0), TILE_METAL),
                (33.2, -26.8, 1.1, 1.4, 2.8, (0.28, 0.32, 0.38, 1.0), TILE_METAL),
            ],
        )
        self._add_loot(30.2, -30.2, "weapon", "Оружейный шкаф", {"ammo_9mm": 18, "ammo_shells": 8}, weapons=["shotgun"], building_id=police.bid, search_time=1.2)
        self._add_loot(31.8, -26.8, "ammo", "Ящик патронов", {"ammo_9mm": 14, "bandage": 1}, building_id=police.bid)

        # ---- SW Quadrant: ОРУЖЕЙНАЯ / ХОЗМАГ (Hardware & Gunshop) + ГАРАЖ ----
        gunshop = self._add_building(
            "ОРУЖЕЙНАЯ", "gunshop",
            -23.5, 9.5, -9.8, 21.5,
            wall_color=(0.58, 0.36, 0.30, 1.0),
            roof_color=(0.26, 0.22, 0.20, 1.0),
            floor_tile=TILE_FLOOR_WOOD,
            wall_tile=TILE_BRICK,
            roof_style="flat",
            roof_height=0.55,
            sign_color=(0.86, 0.30, 0.22, 1.0),
            door_specs=[("N", 0.5), ("E", 0.48)],
            window_specs=[("N", 0.22), ("N", 0.8), ("E", 0.78)],
            interior_boxes=[
                (-19.8, 16.2, 1.2, 1.25, 3.8, (0.48, 0.34, 0.24, 1.0), TILE_WOOD),
                (-14.2, 18.4, 3.8, 0.95, 1.0, (0.46, 0.36, 0.26, 1.0), TILE_WOOD),
            ],
        )
        self._add_loot(-18.2, 16.2, "weapon", "Стойка инструментов", {"planks": 4, "ammo_9mm": 10}, weapons=["axe"], building_id=gunshop.bid, search_time=1.1)
        self._add_loot(-14.2, 16.9, "ammo", "Ящик с дробью", {"ammo_shells": 10, "ammo_9mm": 10}, weapons=["pistol"], building_id=gunshop.bid)

        garage = self._add_building(
            "ГАРАЖ", "garage",
            -34.5, 24.5, -22.5, 34.0,
            wall_color=(0.48, 0.50, 0.48, 1.0),
            roof_color=(0.32, 0.34, 0.33, 1.0),
            floor_tile=TILE_FLOOR_TILE,
            wall_tile=TILE_METAL,
            roof_style="flat",
            roof_height=0.5,
            sign_color=(0.84, 0.68, 0.26, 1.0),
            door_specs=[("N", 0.5), ("E", 0.5)],
            window_specs=[("W", 0.5)],
            interior_boxes=[
                (-31.5, 31.2, 2.8, 1.0, 1.2, (0.44, 0.34, 0.22, 1.0), TILE_WOOD),
                (-25.0, 31.5, 1.5, 1.5, 1.5, (0.34, 0.36, 0.38, 1.0), TILE_METAL),
            ],
        )
        self._add_loot(-31.2, 29.4, "supply", "Верстак", {"planks": 5, "bandage": 1}, weapons=["bat"], building_id=garage.bid)
        self._add_loot(-26.8, 30.8, "supply", "Канистра и припасы", {"water": 2, "ammo_shells": 6}, building_id=garage.bid)

        # ---- SE Quadrant: ЗАКУСОЧНАЯ (Diner) + ЖИЛОЙ ДОМ ----
        diner = self._add_building(
            "ЗАКУСОЧНАЯ", "diner",
            9.5, 9.5, 23.0, 20.5,
            wall_color=(0.76, 0.66, 0.56, 1.0),
            roof_color=(0.48, 0.24, 0.22, 1.0),
            floor_tile=TILE_FLOOR_TILE,
            wall_tile=TILE_PLASTER,
            roof_style="hip",
            roof_height=1.7,
            sign_color=(0.90, 0.42, 0.24, 1.0),
            door_specs=[("N", 0.5), ("W", 0.5)],
            window_specs=[("N", 0.22), ("N", 0.78), ("S", 0.5)],
            interior_boxes=[
                (16.2, 17.5, 5.2, 0.95, 1.0, (0.64, 0.28, 0.24, 1.0), TILE_WOOD),
                (12.8, 13.5, 1.4, 0.75, 1.4, (0.58, 0.44, 0.30, 1.0), TILE_WOOD),
                (19.6, 13.5, 1.4, 0.75, 1.4, (0.58, 0.44, 0.30, 1.0), TILE_WOOD),
            ],
        )
        self._add_loot(16.2, 16.0, "food", "Барная стойка", {"food": 3, "water": 2}, building_id=diner.bid)
        self._add_loot(19.6, 12.1, "supply", "Сумка у столика", {"bandage": 2, "ammo_9mm": 8}, building_id=diner.bid)

        house_se = self._add_building(
            "ДОМ 27", "house",
            25.5, 23.5, 35.0, 34.0,
            wall_color=(0.62, 0.64, 0.56, 1.0),
            roof_color=(0.30, 0.28, 0.24, 1.0),
            floor_tile=TILE_FLOOR_WOOD,
            wall_tile=TILE_WOOD,
            roof_style="hip",
            roof_height=2.0,
            sign_color=(0.68, 0.76, 0.52, 1.0),
            door_specs=[("N", 0.45), ("W", 0.5)],
            window_specs=[("N", 0.78), ("E", 0.5), ("S", 0.5)],
            interior_boxes=[
                (32.5, 31.2, 2.0, 0.7, 1.8, (0.42, 0.32, 0.30, 1.0), TILE_WOOD),
            ],
        )
        self._add_loot(31.0, 29.8, "medical", "Аптечка в доме", {"medkit": 1, "food": 1, "planks": 2}, building_id=house_se.bid)

        # ---- Abandoned Cars on Streets & Lots ----
        self._add_car(-14.5, -1.8, 0.08, (0.58, 0.22, 0.20, 1.0), "sedan")
        self._add_car(14.0, 2.0, -0.15, (0.28, 0.40, 0.52, 1.0), "sedan")
        self._add_car(2.0, -15.5, 1.52, (0.82, 0.80, 0.76, 1.0), "van")
        self._add_car(-1.9, 17.5, 1.66, (0.26, 0.30, 0.36, 1.0), "police")
        self._add_car(28.0, -13.0, 0.0, (0.52, 0.48, 0.34, 1.0), "sedan")
        self._add_car(-29.0, 13.5, 0.2, (0.40, 0.44, 0.42, 1.0), "van")

        # Car trunk loot spots
        self._add_loot(-17.3, -2.0, "trunk", "Багажник", {"planks": 2, "ammo_9mm": 8, "water": 1})
        self._add_loot(-1.9, 20.4, "trunk", "Полиц. багажник", {"ammo_9mm": 12, "ammo_shells": 6, "medkit": 1})
        self._add_loot(2.0, -18.6, "trunk", "Фургон", {"food": 2, "planks": 3, "bandage": 2})

        # ---- Exterior Street Crates, Dumpsters & Loot ----
        self._add_crate(-8.6, -22.2, 1.15)
        self._add_crate(-8.6, -23.5, 0.95)
        self._add_crate(8.6, 22.8, 1.1)
        self._add_crate(24.2, -17.5, 1.0)
        self._add_crate(-25.2, 18.0, 1.15)
        self._add_crate(26.5, 12.2, 1.0)
        self._add_loot(-8.6, -20.9, "supply", "Уличный ящик", {"planks": 3, "food": 1})
        self._add_loot(26.5, 10.9, "supply", "Ящик припасов", {"water": 2, "bandage": 1, "ammo_9mm": 6})

        self._add_dumpster(-24.8, -14.2, 1.57)
        self._add_dumpster(23.5, -13.0, 1.57)
        self._add_dumpster(24.5, 15.0, 1.57)

        # ---- Wooden Fences (courtyard borders & tactical choke points) ----
        self._add_fence(-35.5, -21.5, -25.0, -21.5)
        self._add_fence(-21.0, -34.0, -21.0, -25.5)
        self._add_fence(24.0, -21.5, 35.5, -21.5)
        self._add_fence(-35.5, 22.5, -26.0, 22.5)
        self._add_fence(25.0, 21.8, 35.5, 21.8)
        # Perimeter boundary hint fences (with gaps, outer clamp handles real edge)
        self._add_fence(-37.0, -37.0, -6.5, -37.0)
        self._add_fence(6.5, -37.0, 37.0, -37.0)
        self._add_fence(-37.0, 37.0, -6.5, 37.0)
        self._add_fence(6.5, 37.0, 37.0, 37.0)
        self._add_fence(-37.0, -37.0, -37.0, -6.5)
        self._add_fence(-37.0, 6.5, -37.0, 37.0)
        self._add_fence(37.0, -37.0, 37.0, -6.5)
        self._add_fence(37.0, 6.5, 37.0, 37.0)

        # ---- Streetlamps along crossroads ----
        lamp_coords = [
            (-5.4, -5.4, 0.78),
            (5.4, -5.4, -0.78),
            (-5.4, 5.4, 2.35),
            (5.4, 5.4, -2.35),
            (-18.0, -5.4, 0.0),
            (18.0, -5.4, 0.0),
            (-18.0, 5.4, math.pi),
            (18.0, 5.4, math.pi),
            (-5.4, -22.0, math.pi * 0.5),
            (5.4, 22.0, -math.pi * 0.5),
        ]
        for lx, lz, lyaw in lamp_coords:
            self.lamps.append(StreetLamp(lx, lz, lyaw))
            self.colliders.append(Rect2D(lx - 0.16, lz - 0.16, lx + 0.16, lz + 0.16, kind="prop"))

        # ---- Trees around yards & parks (avoiding roads & buildings) ----
        tree_spots = [
            (-30.0, -14.0, "oak"), (-33.5, -18.5, "pine"), (-27.0, -9.5, "oak"),
            (-12.0, -29.0, "pine"), (-17.5, -31.5, "oak"), (-9.0, -33.0, "pine"),
            (12.0, -28.0, "oak"), (18.5, -30.5, "pine"), (14.0, -34.0, "oak"),
            (29.0, -9.0, "oak"), (33.5, -15.5, "pine"),
            (-32.0, 10.0, "oak"), (-11.0, 29.0, "pine"), (-16.5, 32.5, "oak"),
            (11.5, 29.5, "oak"), (18.0, 32.0, "pine"), (29.5, 11.0, "oak"), (33.0, 17.5, "pine"),
            (-8.5, 14.0, "oak"), (8.5, -12.0, "pine"),
        ]
        for tx, tz, tk in tree_spots:
            self._add_tree(tx, tz, tk)

        # ---- Environmental Storytelling: Initial Blood Decals ----
        blood_pts = [
            (-2.0, 2.5, 1.3), (3.4, -1.8, 1.1), (-11.8, -1.2, 1.4),
            (10.5, -7.8, 1.2), (-15.0, 8.2, 1.3), (14.2, 8.0, 1.1),
            (1.2, -11.5, 1.2), (-3.2, 12.2, 1.0), (22.0, -22.5, 1.3),
        ]
        for bx, bz, bs in blood_pts:
            self.initial_blood.append(BloodDecal(bx, bz, bs, self.rng.uniform(0, 6.28), 0.72))

    def building_at(self, x, z):
        for b in self.buildings:
            if b.x0 + 0.15 <= x <= b.x1 - 0.15 and b.z0 + 0.15 <= z <= b.z1 - 0.15:
                return b
        return None

    def resolve_circle_collision(self, x, z, radius, ignore_doors=False):
        """Push circle (x, z, radius) out of all solid AABBs cleanly with wall sliding."""
        limit = WORLD_HALF - 1.4 - radius
        if x < -limit:
            x = -limit
        elif x > limit:
            x = limit
        if z < -limit:
            z = -limit
        elif z > limit:
            z = limit

        def push_from(rect):
            nonlocal x, z
            cx = max(rect.x0, min(x, rect.x1))
            cz = max(rect.z0, min(z, rect.z1))
            dx = x - cx
            dz = z - cz
            dist2 = dx * dx + dz * dz
            if dist2 >= radius * radius:
                return
            if dist2 > 1e-8:
                dist = math.sqrt(dist2)
                push = radius - dist
                x += (dx / dist) * push
                z += (dz / dist) * push
            else:
                # Inside rect: push out through nearest edge
                dl = abs(x - rect.x0)
                dr = abs(rect.x1 - x)
                dt = abs(z - rect.z0)
                db = abs(rect.z1 - z)
                m = min(dl, dr, dt, db)
                if m == dl:
                    x = rect.x0 - radius
                elif m == dr:
                    x = rect.x1 + radius
                elif m == dt:
                    z = rect.z0 - radius
                else:
                    z = rect.z1 + radius

        for _ in range(2):
            for r in self.colliders:
                push_from(r)
            if not ignore_doors:
                for d in self.doors:
                    if not d.broken and (not d.is_open or d.barricade_hp > 0):
                        push_from(d.collider)

        return x, z

    def segment_blocked(self, x0, z0, x1, z1, check_doors=True):
        """Check if a line segment intersects any wall (for zombie sight & bullets)."""
        steps = max(2, int(math.hypot(x1 - x0, z1 - z0) / 0.45))
        for i in range(1, steps):
            t = i / steps
            px = x0 + (x1 - x0) * t
            pz = z0 + (z1 - z0) * t
            for r in self.colliders:
                if r.kind == "wall" and r.x0 <= px <= r.x1 and r.z0 <= pz <= r.z1:
                    return True
            if check_doors:
                for d in self.doors:
                    if not d.broken and (not d.is_open or d.barricade_hp > 0):
                        c = d.collider
                        if c.x0 <= px <= c.x1 and c.z0 <= pz <= c.z1:
                            return True
        return False
