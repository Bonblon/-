"""Data classes for player, zombies, world geometry, loot, and VFX."""

from dataclasses import dataclass, field


@dataclass
class Rect2D:
    x0: float
    z0: float
    x1: float
    z1: float
    kind: str = "wall"   # wall, prop, car, fence, tree, door, barricade
    ref: object = None

    def contains(self, x, z, margin=0.0):
        return (self.x0 - margin) <= x <= (self.x1 + margin) and (self.z0 - margin) <= z <= (self.z1 + margin)


@dataclass
class Building:
    bid: int
    name: str
    theme: str           # house, pharmacy, market, gunshop, garage, diner, police
    x0: float
    z0: float
    x1: float
    z1: float
    wall_color: tuple
    roof_color: tuple
    floor_tile: int
    wall_tile: int
    roof_height: float = 1.9
    roof_style: str = "hip"   # hip, flat
    roof_alpha: float = 1.0
    sign_color: tuple = (0.85, 0.65, 0.25, 1.0)
    interior_boxes: list = field(default_factory=list)  # (cx, cz, sx, sy, sz, color, tile_id)
    windows: list = field(default_factory=list)         # (cx, cz, w, is_x_wall)
    doors: list = field(default_factory=list)


@dataclass
class Door:
    did: int
    cx: float
    cz: float
    width: float
    horizontal: bool     # True = spans along X (wall faces Z), False = spans along Z
    is_open: bool = False
    open_amount: float = 0.0
    barricade_hp: int = 0
    max_barricade: int = 120
    hp: int = 120
    broken: bool = False
    collider: Rect2D = None


@dataclass
class LootSpot:
    lid: int
    x: float
    z: float
    kind: str            # crate, medical, food, weapon, trunk, ammo, supply
    label: str
    looted: bool = False
    search_time: float = 0.9
    items: dict = field(default_factory=dict)
    weapons: list = field(default_factory=list)
    building_id: int = -1


@dataclass
class CarProp:
    x: float
    z: float
    yaw: float
    color: tuple
    kind: str = "sedan"  # sedan, van, police
    collider: Rect2D = None


@dataclass
class TreeProp:
    x: float
    z: float
    radius: float
    height: float
    kind: str = "oak"    # oak, pine
    color: tuple = (0.24, 0.36, 0.20, 1.0)


@dataclass
class StreetLamp:
    x: float
    z: float
    yaw: float


@dataclass
class Player:
    x: float = 0.0
    z: float = 6.0
    yaw: float = 0.0
    vx: float = 0.0
    vz: float = 0.0

    hp: float = 100.0
    max_hp: float = 100.0
    stamina: float = 100.0
    max_stamina: float = 100.0
    hunger: float = 100.0
    thirst: float = 100.0
    bleeding: float = 0.0      # seconds remaining (>0 means bleeding!)

    sneaking: bool = False
    sprinting: bool = False
    flashlight: bool = True

    owned_weapons: list = field(default_factory=lambda: ["knife", "bat", "pistol"])
    equipped: str = "bat"
    mag: dict = field(default_factory=lambda: {"pistol": 8, "shotgun": 4})
    inventory: dict = field(default_factory=lambda: {
        "food": 1,
        "water": 1,
        "bandage": 2,
        "medkit": 0,
        "planks": 2,
        "ammo_9mm": 16,
        "ammo_shells": 0,
    })

    attack_cd: float = 0.0
    swing_timer: float = 0.0
    swing_duration: float = 0.28
    reload_timer: float = 0.0
    hit_flash: float = 0.0
    walk_phase: float = 0.0
    muzzle_timer: float = 0.0
    muzzle_pos: tuple = (0.0, 1.2, 0.0)
    alive: bool = True
    inside_building: int = -1

    # Active loot search
    searching_spot: LootSpot = None
    search_progress: float = 0.0


@dataclass
class Zombie:
    zid: int
    ztype: str
    x: float
    z: float
    yaw: float
    hp: float
    max_hp: float
    speed: float
    damage: float
    attack_cd_max: float
    scale: float
    skin: tuple
    shirt: tuple
    pants: tuple
    vision: float
    xp: int

    vx: float = 0.0
    vz: float = 0.0
    state: str = "idle"        # idle, investigate, chase, attack, dead
    target_x: float = 0.0
    target_z: float = 0.0
    attack_cd: float = 0.0
    swing_timer: float = 0.0
    hit_flash: float = 0.0
    walk_phase: float = 0.0
    wander_timer: float = 1.5
    groan_timer: float = 4.0
    death_timer: float = 0.0
    alive: bool = True
    stuck_timer: float = 0.0
    last_pos_x: float = 0.0
    last_pos_z: float = 0.0


@dataclass
class Tracer:
    x0: float
    y0: float
    z0: float
    x1: float
    y1: float
    z1: float
    color: tuple
    life: float
    max_life: float


@dataclass
class Particle:
    x: float
    y: float
    z: float
    vx: float
    vy: float
    vz: float
    size: float
    color: tuple
    life: float
    max_life: float
    gravity: float = 11.0


@dataclass
class BloodDecal:
    x: float
    z: float
    size: float
    yaw: float
    alpha: float = 0.85
