"""Game constants, weapon definitions, items, and zombie archetypes."""

WORLD_HALF = 38.0          # Playable world extends -38..+38 (76m x 76m town block)
WALL_HEIGHT = 3.2
WALL_THICK = 0.34
PLAYER_RADIUS = 0.36
ZOMBIE_RADIUS = 0.36

DAY_DURATION_SEC = 180.0   # 3 real minutes per full in-game day cycle

WEAPONS = {
    "knife": {
        "id": "knife",
        "name": "Нож",
        "short": "НОЖ",
        "kind": "melee",
        "damage": 24,
        "range": 1.85,
        "arc": 1.35,
        "cooldown": 0.36,
        "stamina": 6.0,
        "knockback": 2.4,
        "noise": 3.5,
        "color": (0.78, 0.80, 0.84, 1.0),
    },
    "bat": {
        "id": "bat",
        "name": "Бита",
        "short": "БИТА",
        "kind": "melee",
        "damage": 36,
        "range": 2.35,
        "arc": 1.75,
        "cooldown": 0.56,
        "stamina": 11.0,
        "knockback": 5.8,
        "noise": 5.5,
        "color": (0.76, 0.55, 0.30, 1.0),
    },
    "axe": {
        "id": "axe",
        "name": "Топор",
        "short": "ТОПОР",
        "kind": "melee",
        "damage": 62,
        "range": 2.45,
        "arc": 1.55,
        "cooldown": 0.78,
        "stamina": 16.0,
        "knockback": 6.5,
        "noise": 7.0,
        "color": (0.76, 0.22, 0.18, 1.0),
    },
    "pistol": {
        "id": "pistol",
        "name": "Пистолет",
        "short": "9ММ",
        "kind": "ranged",
        "damage": 48,
        "range": 19.0,
        "cooldown": 0.34,
        "reload_time": 1.4,
        "mag_size": 10,
        "ammo_type": "ammo_9mm",
        "pellets": 1,
        "spread": 0.04,
        "knockback": 3.6,
        "noise": 24.0,
        "color": (0.28, 0.30, 0.34, 1.0),
    },
    "shotgun": {
        "id": "shotgun",
        "name": "Дробовик",
        "short": "ДРОБЬ",
        "kind": "ranged",
        "damage": 28,
        "range": 13.0,
        "cooldown": 0.88,
        "reload_time": 2.1,
        "mag_size": 6,
        "ammo_type": "ammo_shells",
        "pellets": 5,
        "spread": 0.22,
        "knockback": 8.2,
        "noise": 36.0,
        "color": (0.34, 0.22, 0.16, 1.0),
    },
}

WEAPON_ORDER = ["knife", "bat", "axe", "pistol", "shotgun"]

ITEMS = {
    "food": {"name": "Консервы", "kind": "consumable", "hunger": 38, "hp": 6, "color": (0.86, 0.62, 0.22, 1.0)},
    "water": {"name": "Вода", "kind": "consumable", "thirst": 45, "stamina": 20, "color": (0.28, 0.66, 0.90, 1.0)},
    "bandage": {"name": "Бинт", "kind": "consumable", "hp": 22, "cure_bleed": True, "color": (0.92, 0.90, 0.86, 1.0)},
    "medkit": {"name": "Аптечка", "kind": "consumable", "hp": 58, "cure_bleed": True, "color": (0.86, 0.24, 0.22, 1.0)},
    "planks": {"name": "Доски", "kind": "material", "color": (0.68, 0.48, 0.26, 1.0)},
    "ammo_9mm": {"name": "Патроны 9мм", "kind": "ammo", "color": (0.84, 0.72, 0.30, 1.0)},
    "ammo_shells": {"name": "Картечь", "kind": "ammo", "color": (0.78, 0.24, 0.22, 1.0)},
}

ZOMBIE_TYPES = {
    "walker": {
        "name": "Ходячий",
        "hp": 72,
        "speed": 2.05,
        "damage": 11,
        "attack_cd": 1.15,
        "scale": 1.0,
        "skin": (0.44, 0.50, 0.38, 1.0),
        "shirts": [
            (0.32, 0.38, 0.34, 1.0),
            (0.46, 0.40, 0.32, 1.0),
            (0.30, 0.34, 0.44, 1.0),
            (0.48, 0.32, 0.32, 1.0),
        ],
        "pants": (0.20, 0.22, 0.24, 1.0),
        "vision": 11.5,
        "xp": 10,
    },
    "runner": {
        "name": "Бегун",
        "hp": 48,
        "speed": 3.55,
        "damage": 9,
        "attack_cd": 0.82,
        "scale": 0.94,
        "skin": (0.48, 0.46, 0.38, 1.0),
        "shirts": [
            (0.68, 0.24, 0.20, 1.0),
            (0.72, 0.42, 0.18, 1.0),
        ],
        "pants": (0.16, 0.16, 0.18, 1.0),
        "vision": 13.5,
        "xp": 18,
    },
    "brute": {
        "name": "Громила",
        "hp": 165,
        "speed": 1.65,
        "damage": 22,
        "attack_cd": 1.45,
        "scale": 1.24,
        "skin": (0.36, 0.43, 0.32, 1.0),
        "shirts": [
            (0.24, 0.26, 0.28, 1.0),
            (0.30, 0.28, 0.22, 1.0),
        ],
        "pants": (0.14, 0.16, 0.18, 1.0),
        "vision": 10.5,
        "xp": 30,
    },
}
