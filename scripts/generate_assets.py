"""Generate custom app icon, splash screen, and procedural WAV SFX assets."""

import math
import os
import random
import struct
import wave

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
SOUNDS = os.path.join(ASSETS, "sounds")
FONT_BOLD = os.path.join(ASSETS, "fonts", "font_bold.ttf")
FONT_REG = os.path.join(ASSETS, "fonts", "font_regular.ttf")


def save_wav(filename: str, samples: list[float], sample_rate: int = 22050) -> None:
    path = os.path.join(SOUNDS, filename)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        data = bytearray()
        for s in samples:
            val = max(-1.0, min(1.0, s))
            data.extend(struct.pack("<h", int(val * 32000)))
        wf.writeframes(bytes(data))


def gen_sounds() -> None:
    os.makedirs(SOUNDS, exist_ok=True)
    rng = random.Random(42)
    sr = 22050

    # Bat hit (punchy low thump + woody crack)
    n = int(sr * 0.22)
    s = []
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 18.0)
        crack = (rng.random() * 2 - 1) * math.exp(-t * 45.0) * 0.65
        thump = math.sin(2 * math.pi * (160 * math.exp(-t * 9.0) + 55) * t) * env * 0.9
        s.append(thump + crack)
    save_wav("hit_bat.wav", s, sr)

    # Axe hit (heavy slice + crunch)
    n = int(sr * 0.28)
    s = []
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 14.0)
        noise = (rng.random() * 2 - 1) * math.exp(-t * 25.0) * 0.75
        body = math.sin(2 * math.pi * (120 * math.exp(-t * 7.0) + 42) * t) * env
        s.append(0.85 * body + 0.55 * noise)
    save_wav("hit_axe.wav", s, sr)

    # Swing whoosh
    n = int(sr * 0.16)
    s = []
    lp = 0.0
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * (t / 0.16)) ** 1.4
        n_val = rng.random() * 2 - 1
        lp = lp * 0.85 + n_val * 0.15
        s.append(lp * env * 0.65)
    save_wav("swing.wav", s, sr)

    # Pistol shot (sharp transient + tail)
    n = int(sr * 0.32)
    s = []
    lp = 0.0
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 16.0)
        snap = (rng.random() * 2 - 1) * math.exp(-t * 55.0)
        tail = (rng.random() * 2 - 1) * math.exp(-t * 11.0)
        lp = lp * 0.72 + tail * 0.28
        punch = math.sin(2 * math.pi * (240 * math.exp(-t * 20.0) + 70) * t) * math.exp(-t * 28.0)
        s.append(0.75 * snap + 0.55 * lp + 0.65 * punch)
    save_wav("gun_pistol.wav", s, sr)

    # Shotgun blast (massive boom)
    n = int(sr * 0.52)
    s = []
    lp = 0.0
    for i in range(n):
        t = i / sr
        snap = (rng.random() * 2 - 1) * math.exp(-t * 28.0)
        raw = (rng.random() * 2 - 1) * math.exp(-t * 6.5)
        lp = lp * 0.80 + raw * 0.20
        boom = math.sin(2 * math.pi * (140 * math.exp(-t * 8.0) + 38) * t) * math.exp(-t * 9.0)
        s.append(max(-1.0, min(1.0, 0.85 * snap + 0.75 * lp + 0.85 * boom)))
    save_wav("gun_shotgun.wav", s, sr)

    # Reload click-clack
    n = int(sr * 0.30)
    s = [0.0] * n
    for offset, freq in [(0.02, 720), (0.14, 980), (0.20, 560)]:
        start = int(offset * sr)
        for j in range(int(0.05 * sr)):
            idx = start + j
            if idx < n:
                t = j / sr
                env = math.exp(-t * 75.0)
                s[idx] += math.sin(2 * math.pi * freq * t) * env * 0.45 + (rng.random() * 2 - 1) * env * 0.25
    save_wav("reload.wav", s, sr)

    # Empty click
    n = int(sr * 0.08)
    s = [((rng.random() * 2 - 1) * 0.3 + math.sin(2 * math.pi * 1200 * (i / sr)) * 0.4) * math.exp(-(i / sr) * 90) for i in range(n)]
    save_wav("empty.wav", s, sr)

    # Zombie groan (low raspy formant sweep)
    n = int(sr * 0.65)
    s = []
    phase = 0.0
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * min(1.0, t / 0.65)) ** 0.8
        freq = 92 + 18 * math.sin(t * 7.5) - 22 * t
        phase += 2 * math.pi * freq / sr
        raspy = math.sin(phase) + 0.45 * math.sin(phase * 2.02) + 0.25 * math.sin(phase * 3.05)
        breath = (rng.random() * 2 - 1) * 0.14
        s.append((raspy * 0.32 + breath) * env)
    save_wav("zombie_groan.wav", s, sr)

    # Zombie death thud
    n = int(sr * 0.38)
    s = []
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 9.0)
        v = math.sin(2 * math.pi * (88 * math.exp(-t * 5.0) + 32) * t) * env
        n_v = (rng.random() * 2 - 1) * math.exp(-t * 14.0) * 0.35
        s.append(0.75 * v + n_v)
    save_wav("zombie_die.wav", s, sr)

    # Player hurt
    n = int(sr * 0.26)
    s = []
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 12.0)
        v = math.sin(2 * math.pi * (210 * math.exp(-t * 10.0) + 65) * t) * env
        s.append(0.7 * v + (rng.random() * 2 - 1) * math.exp(-t * 25.0) * 0.35)
    save_wav("player_hurt.wav", s, sr)

    # Loot pickup chime
    n = int(sr * 0.24)
    s = []
    for i in range(n):
        t = i / sr
        f = 520 if t < 0.08 else 780
        env = math.exp(-((t if t < 0.08 else t - 0.08) * 18.0))
        s.append(math.sin(2 * math.pi * f * t) * env * 0.38)
    save_wav("loot.wav", s, sr)

    # Door creak/toggle
    n = int(sr * 0.28)
    s = []
    ph = 0.0
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * t / 0.28)
        f = 220 + 95 * math.sin(t * 22.0)
        ph += 2 * math.pi * f / sr
        s.append((math.sin(ph) * 0.22 + (rng.random() * 2 - 1) * 0.12) * env)
    save_wav("door.wav", s, sr)

    # Barricade hammer
    n = int(sr * 0.24)
    s = []
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 24.0)
        s.append(math.sin(2 * math.pi * 190 * t) * env * 0.65 + (rng.random() * 2 - 1) * math.exp(-t * 50.0) * 0.5)
    save_wav("barricade.wav", s, sr)

    # Heal / eat / drink
    n = int(sr * 0.32)
    s = []
    for i in range(n):
        t = i / sr
        f = 420 + 260 * (t / 0.32)
        env = math.sin(math.pi * t / 0.32)
        s.append(math.sin(2 * math.pi * f * t) * env * 0.32)
    save_wav("use_item.wav", s, sr)


def gen_icon() -> None:
    size = 512
    img = Image.new("RGBA", (size, size), (18, 22, 20, 255))
    draw = ImageDraw.Draw(img)

    # Moody dark radial vignette backdrop
    for r in range(255, 0, -4):
        k = 1.0 - r / 255.0
        col = (
            int(22 + k * 42),
            int(26 + k * 32),
            int(24 + k * 18),
            255,
        )
        draw.ellipse((256 - r, 256 - r, 256 + r, 256 + r), fill=col)

    # Grid lines like a tactical survival map
    for g in range(64, 512, 64):
        draw.line([(g, 24), (g, 488)], fill=(45, 58, 48, 90), width=2)
        draw.line([(24, g), (488, g)], fill=(45, 58, 48, 90), width=2)

    # Isometric glowing block silhouette in center
    cx, cy = 256, 270
    # Top face
    draw.polygon([(cx, cy - 110), (cx + 125, cy - 45), (cx, cy + 20), (cx - 125, cy - 45)], fill=(68, 76, 62, 255))
    # Left face
    draw.polygon([(cx - 125, cy - 45), (cx, cy + 20), (cx, cy + 145), (cx - 125, cy + 78)], fill=(44, 50, 42, 255))
    # Right face
    draw.polygon([(cx + 125, cy - 45), (cx, cy + 20), (cx, cy + 145), (cx + 125, cy + 78)], fill=(30, 34, 30, 255))

    # Warm lit windows on faces
    draw.polygon([(cx - 95, cy + 2), (cx - 58, cy + 21), (cx - 58, cy + 62), (cx - 95, cy + 43)], fill=(238, 170, 62, 255))
    draw.polygon([(cx - 42, cy + 29), (cx - 12, cy + 45), (cx - 12, cy + 86), (cx - 42, cy + 70)], fill=(238, 170, 62, 220))
    draw.polygon([(cx + 35, cy + 25), (cx + 80, cy + 2), (cx + 80, cy + 45), (cx + 35, cy + 68)], fill=(185, 52, 42, 235))

    # Crimson blood splatter accent / hazard slash
    draw.ellipse((320, 78, 412, 170), fill=(176, 36, 32, 230))
    draw.ellipse((372, 148, 416, 192), fill=(155, 28, 25, 220))
    draw.ellipse((110, 365, 165, 420), fill=(165, 32, 28, 190))

    # Bold "Z" survivor mark
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    font = ImageFont.truetype(FONT_BOLD, 168)
    gd.text((cx, cy - 48), "Z", font=font, fill=(230, 72, 48, 220), anchor="mm")
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)
    draw.text((cx, cy - 48), "Z", font=font, fill=(246, 236, 210, 255), anchor="mm", stroke_width=6, stroke_fill=(32, 18, 14, 255))

    # Amber rounded border
    draw.rounded_rectangle((16, 16, 496, 496), radius=76, outline=(218, 152, 54, 220), width=10)

    img.convert("RGB").save(os.path.join(ASSETS, "icon.png"), "PNG")


def gen_presplash() -> None:
    w, h = 1280, 720
    img = Image.new("RGBA", (w, h), (15, 19, 18, 255))
    draw = ImageDraw.Draw(img)

    # Sky/horizon gradient
    for y in range(h):
        k = y / h
        r = int(14 + 28 * (1 - abs(k - 0.55)))
        g = int(19 + 24 * (1 - abs(k - 0.55)))
        b = int(18 + 18 * (1 - abs(k - 0.55)))
        draw.line([(0, y), (w, y)], fill=(r, g, b, 255))

    # Subtle city silhouette
    rng = random.Random(7)
    x = 0
    while x < w:
        bw = rng.randint(60, 140)
        bh = rng.randint(120, 310)
        top = h - 180 - bh
        draw.rectangle((x, top, x + bw - 6, h), fill=(11, 14, 13, 255))
        # occasional warm window
        for wy in range(top + 22, h - 220, 36):
            for wx in range(x + 12, x + bw - 24, 28):
                if rng.random() < 0.12:
                    draw.rectangle((wx, wy, wx + 12, wy + 18), fill=(215, 145, 52, 165))
        x += bw

    # Ground road strip
    draw.rectangle((0, h - 180, w, h), fill=(20, 22, 22, 255))
    for rx in range(20, w, 140):
        draw.rectangle((rx, h - 102, rx + 70, h - 92), fill=(186, 152, 62, 120))

    # Amber flashlight cone from left
    cone = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cone)
    cd.polygon([(140, 420), (w, 160), (w, 600)], fill=(235, 185, 92, 26))
    cone = cone.filter(ImageFilter.GaussianBlur(28))
    img = Image.alpha_composite(img, cone)

    draw = ImageDraw.Draw(img)
    title_font = ImageFont.truetype(FONT_BOLD, 88)
    sub_font = ImageFont.truetype(FONT_REG, 28)
    small_font = ImageFont.truetype(FONT_BOLD, 22)

    draw.text((w // 2, h // 2 - 58), "МЁРТВЫЙ КВАРТАЛ", font=title_font, fill=(244, 232, 206, 255), anchor="mm", stroke_width=5, stroke_fill=(14, 12, 10, 255))
    draw.rectangle((w // 2 - 220, h // 2 + 8, w // 2 + 220, h // 2 + 13), fill=(214, 72, 46, 255))
    draw.text((w // 2, h // 2 + 52), "3D ВЫЖИВАНИЕ • МОБИЛЬНОЕ ИЗДАНИЕ", font=sub_font, fill=(218, 174, 96, 240), anchor="mm")
    draw.text((w // 2, h - 48), "ЗАГРУЗКА ГОРОДА...", font=small_font, fill=(160, 170, 156, 220), anchor="mm")

    img.convert("RGB").save(os.path.join(ASSETS, "presplash.png"), "PNG")


if __name__ == "__main__":
    gen_sounds()
    gen_icon()
    gen_presplash()
    print("Generated assets successfully:", sorted(os.listdir(SOUNDS)))
