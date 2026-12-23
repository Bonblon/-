"""Pure-Python procedural 4x4 RGBA texture atlas for crisp low-poly Zomboid surfaces."""

import random

ATLAS_GRID = 4
TILE_SIZE = 64
ATLAS_SIZE = ATLAS_GRID * TILE_SIZE  # 256x256 - ultra-fast load & crisp stylized look

# Tile IDs (row * 4 + col)
TILE_SOLID = 0       # Pure white (tinted by vertex color)
TILE_GRASS = 1       # Dry autumn grass grain
TILE_ASPHALT = 2     # Cracked dark road asphalt
TILE_SIDEWALK = 3    # Concrete sidewalk slabs
TILE_WOOD = 4        # Warm plank siding / crates
TILE_BRICK = 5       # Weathered red/brown brick wall
TILE_PLASTER = 6     # Interior/exterior stucco plaster
TILE_ROOF = 7        # Shingle / corrugated roof
TILE_FLOOR_WOOD = 8  # Interior hardwood floor
TILE_FLOOR_TILE = 9  # Interior checkered/ceramic tile
TILE_METAL = 10      # Riveted painted metal / cars
TILE_FOLIAGE = 11    # Leafy tree canopy
TILE_DIRT = 12       # Earth / mud path
TILE_SHADOW = 13     # Soft radial contact shadow (alpha gradient!)
TILE_BLOOD = 14      # Irregular crimson splatter (alpha cutout!)
TILE_GLOW = 15       # Soft radial glow ring (loot marker / lamp halo!)


def tile_uv(tile_id, u0=0.0, v0=0.0, u1=1.0, v1=1.0):
    """Return inset UV rectangle (u0, v0, u1, v1) inside the atlas to avoid bleeding."""
    col = tile_id % ATLAS_GRID
    row = tile_id // ATLAS_GRID
    step = 1.0 / ATLAS_GRID
    pad = 0.008  # ~2 texels inset
    x0 = col * step + pad + (step - 2 * pad) * u0
    x1 = col * step + pad + (step - 2 * pad) * u1
    y0 = row * step + pad + (step - 2 * pad) * v0
    y1 = row * step + pad + (step - 2 * pad) * v1
    return x0, y0, x1, y1


def _put(buf, x, y, r, g, b, a=255):
    idx = (y * ATLAS_SIZE + x) * 4
    buf[idx] = 0 if r < 0 else (255 if r > 255 else int(r))
    buf[idx + 1] = 0 if g < 0 else (255 if g > 255 else int(g))
    buf[idx + 2] = 0 if b < 0 else (255 if b > 255 else int(b))
    buf[idx + 3] = 0 if a < 0 else (255 if a > 255 else int(a))


def build_atlas_bytes():
    """Return (ATLAS_SIZE, ATLAS_SIZE, bytes) RGBA texture atlas."""
    buf = bytearray(ATLAS_SIZE * ATLAS_SIZE * 4)
    rng = random.Random(1337)

    for tid in range(16):
        ox = (tid % ATLAS_GRID) * TILE_SIZE
        oy = (tid // ATLAS_GRID) * TILE_SIZE
        for ly in range(TILE_SIZE):
            for lx in range(TILE_SIZE):
                x = ox + lx
                y = oy + ly
                if tid == TILE_SOLID:
                    _put(buf, x, y, 255, 255, 255, 255)
                elif tid == TILE_GRASS:
                    n = rng.randint(-18, 18)
                    blade = 14 if ((lx * 7 + ly * 3) % 19 == 0) else 0
                    tuft = -12 if ((lx * 5 + ly * 11) % 23 == 0) else 0
                    v = 212 + n + blade + tuft
                    _put(buf, x, y, v - 8, v + 6, v - 22)
                elif tid == TILE_ASPHALT:
                    n = rng.randint(-16, 16)
                    speck = 20 if rng.random() < 0.05 else 0
                    crack = -38 if (abs((lx - ly * 0.7) % 37 - 18) < 1 and rng.random() < 0.55) else 0
                    v = 198 + n + speck + crack
                    _put(buf, x, y, v, v, v + 4)
                elif tid == TILE_SIDEWALK:
                    seam = -44 if (lx in (0, 31, 32, 63) or ly in (0, 31, 32, 63)) else 0
                    bevel = 14 if (lx in (1, 33) or ly in (1, 33)) else 0
                    n = rng.randint(-10, 10)
                    v = 224 + seam + bevel + n
                    _put(buf, x, y, v, v - 2, v - 6)
                elif tid == TILE_WOOD:
                    plank = (ly % 16 == 0)
                    grain = int(10 * ((lx * 3 + (ly // 16) * 17) % 9 - 4) / 4.0)
                    n = rng.randint(-8, 8)
                    shade = -58 if plank else (grain + n)
                    nail = -48 if (ly % 16 == 8 and lx in (5, 58)) else 0
                    v = 216 + shade + nail
                    _put(buf, x, y, v + 8, v - 2, v - 18)
                elif tid == TILE_BRICK:
                    row = ly // 12
                    off = (row % 2) * 16
                    mortar = (ly % 12 == 0 or (lx + off) % 32 == 0)
                    if mortar:
                        v = 172 + rng.randint(-8, 8)
                        _put(buf, x, y, v, v - 4, v - 10)
                    else:
                        bv = ((row * 13 + (lx + off) // 32 * 29) % 28) - 14
                        n = rng.randint(-12, 12)
                        v = 216 + bv + n
                        _put(buf, x, y, v + 12, v - 10, v - 14)
                elif tid == TILE_PLASTER:
                    n = rng.randint(-9, 9)
                    stain = -18 if (ly < 10 or ly > 56) else 0
                    v = 228 + n + stain
                    _put(buf, x, y, v, v - 3, v - 8)
                elif tid == TILE_ROOF:
                    row = ly // 8
                    off = (row % 2) * 8
                    edge = -46 if (ly % 8 == 0) else 0
                    gap = -22 if ((lx + off) % 16 == 0) else 0
                    v = 212 + edge + gap + rng.randint(-10, 10)
                    _put(buf, x, y, v, v, v + 4)
                elif tid == TILE_FLOOR_WOOD:
                    strip = (lx % 10 == 0)
                    joint = ((ly + (lx // 10) * 23) % 32 == 0)
                    shade = -44 if (strip or joint) else (((lx // 10) * 19) % 18 - 9)
                    v = 214 + shade + rng.randint(-6, 6)
                    _put(buf, x, y, v + 10, v - 2, v - 16)
                elif tid == TILE_FLOOR_TILE:
                    chk = ((lx // 16) + (ly // 16)) % 2
                    grout = (lx % 16 == 0 or ly % 16 == 0)
                    v = (158 if grout else (238 if chk == 0 else 196)) + rng.randint(-5, 5)
                    _put(buf, x, y, v, v, v - 2)
                elif tid == TILE_METAL:
                    rib = 14 if (lx % 8 < 4) else -14
                    rivet = -35 if (ly in (4, 59) and lx % 16 == 8) else 0
                    v = 218 + rib + rivet + rng.randint(-6, 6)
                    _put(buf, x, y, v, v + 2, v + 6)
                elif tid == TILE_FOLIAGE:
                    d = ((lx * 13 + ly * 7) % 17) - 8
                    n = rng.randint(-16, 16)
                    hi = 22 if ((lx + ly * 3) % 29 == 0) else 0
                    v = 206 + d * 2 + n + hi
                    _put(buf, x, y, v - 14, v + 14, v - 18)
                elif tid == TILE_DIRT:
                    n = rng.randint(-18, 18)
                    peb = 26 if rng.random() < 0.04 else (-24 if rng.random() < 0.04 else 0)
                    v = 202 + n + peb
                    _put(buf, x, y, v + 12, v - 4, v - 22)
                elif tid == TILE_SHADOW:
                    dx = (lx - 31.5) / 30.0
                    dy = (ly - 31.5) / 30.0
                    r2 = dx * dx + dy * dy
                    a = max(0.0, 1.0 - r2)
                    a = a * a * 205
                    _put(buf, x, y, 0, 0, 0, a)
                elif tid == TILE_BLOOD:
                    dx = (lx - 31.5) / 25.0
                    dy = (ly - 31.5) / 25.0
                    dist = (dx * dx + dy * dy) ** 0.5
                    import math
                    ang = math.atan2(dy, dx)
                    wobble = 0.66 + 0.20 * math.sin(ang * 3.0 + 0.7) + 0.14 * math.cos(ang * 5.0 - 0.4)
                    if dist < wobble:
                        core = max(0.0, 1.0 - dist / wobble)
                        _put(buf, x, y, 125 + int(45 * core), 10, 10, 238)
                    elif dist < wobble + 0.18 and ((lx * 11 + ly * 17) % 13 < 2):
                        _put(buf, x, y, 105, 8, 8, 215)
                    else:
                        _put(buf, x, y, 105, 8, 8, 0)
                elif tid == TILE_GLOW:
                    dx = (lx - 31.5) / 31.0
                    dy = (ly - 31.5) / 31.0
                    r = (dx * dx + dy * dy) ** 0.5
                    a = max(0.0, 1.0 - r)
                    a = (a * a) * 210
                    _put(buf, x, y, 255, 255, 255, a)

    return ATLAS_SIZE, ATLAS_SIZE, bytes(buf)


def create_kivy_atlas_texture():
    from kivy.graphics.texture import Texture
    w, h, data = build_atlas_bytes()
    tex = Texture.create(size=(w, h), colorfmt="rgba")
    tex.blit_buffer(data, colorfmt="rgba", bufferfmt="ubyte")
    tex.min_filter = "linear"
    tex.mag_filter = "linear"
    tex.wrap = "clamp_to_edge"
    return tex
