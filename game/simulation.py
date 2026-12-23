"""Complete headless survival simulation for Dead Block 3D."""

import json
import math
import os
import random

from engine.math3d import clamp, lerp, lerp_angle, normalize_angle
from game.constants import (
    DAY_DURATION_SEC,
    ITEMS,
    PLAYER_RADIUS,
    WEAPON_ORDER,
    WEAPONS,
    WORLD_HALF,
    ZOMBIE_RADIUS,
    ZOMBIE_TYPES,
)
from game.entities import BloodDecal, Particle, Player, Tracer, Zombie
from game.world import TownWorld


class GameSimulation:
    """Runs all game logic decoupled from rendering so it is fast, clean, and testable."""

    def __init__(self, sound=None, save_path=None):
        self.sound = sound
        self.save_path = save_path
        self.rng = random.Random()
        self.best_kills = 0
        self.best_days = 1
        self._load_best()

        self.mode = "title"  # title, playing, paused, gameover
        self.world = None
        self.player = None
        self.zombies = []
        self.tracers = []
        self.particles = []
        self.blood_decals = []

        self.day = 1
        self.time_of_day = 0.28   # 0..1 (0.25 dawn, 0.5 noon, 0.78 dusk, 0.0 midnight)
        self.kills = 0
        self.looted_count = 0
        self.elapsed = 0.0
        self.spawn_timer = 10.0
        self.horde_announced_day = 0
        self.screen_shake = 0.0
        self.world_dirty = True

        # Active contextual interaction prompt: (kind, target_obj, russian_label)
        self.interact_target = None
        # Toast messages: list of [text, ttl, color_rgba]
        self.toasts = []

        # Input state
        self.move_x = 0.0
        self.move_z = 0.0
        self.aim_override = None  # optional (dx, dz)
        self.sprint_hold = False
        self.attack_hold = False

        self._next_zid = 1
        self.reset_world(mode="title")

    def _load_best(self):
        if not self.save_path or not os.path.exists(self.save_path):
            return
        try:
            with open(self.save_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.best_kills = int(data.get("best_kills", 0))
            self.best_days = int(data.get("best_days", 1))
        except Exception:
            pass

    def _save_best(self):
        if not self.save_path:
            return
        try:
            os.makedirs(os.path.dirname(self.save_path), exist_ok=True)
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump({"best_kills": self.best_kills, "best_days": self.best_days}, f)
        except Exception:
            pass

    def _sfx(self, name, volume=0.75, cooldown=0.06):
        if self.sound:
            self.sound.play(name, volume=volume, cooldown=cooldown)

    def toast(self, text, color=(0.95, 0.88, 0.72, 1.0), ttl=2.6):
        self.toasts.append([text, ttl, color])
        if len(self.toasts) > 4:
            self.toasts.pop(0)

    def reset_world(self, mode="playing"):
        self.mode = mode
        self.world = TownWorld(seed=2026)
        self.player = Player(x=-1.0, z=6.2, yaw=0.0)
        self.zombies = []
        self.tracers = []
        self.particles = []
        self.blood_decals = list(self.world.initial_blood)
        self.day = 1
        self.time_of_day = 0.28  # crisp atmospheric morning light
        self.kills = 0
        self.looted_count = 0
        self.elapsed = 0.0
        self.spawn_timer = 14.0
        self.horde_announced_day = 0
        self.screen_shake = 0.0
        self.interact_target = None
        self.toasts = []
        self._next_zid = 1
        self.world_dirty = True

        # Initial zombie population around town
        self._spawn_initial_zombies()
        if mode == "playing":
            self.toast("Обыщите здания, найдите припасы и выживите!", (0.95, 0.78, 0.36, 1.0), 3.6)

    def start_game(self):
        self.reset_world(mode="playing")

    def toggle_pause(self):
        if self.mode == "playing":
            self.mode = "paused"
        elif self.mode == "paused":
            self.mode = "playing"

    def _spawn_zombie(self, x, z, ztype="walker"):
        spec = ZOMBIE_TYPES[ztype]
        scale_hp = 1.0 + (self.day - 1) * 0.14
        hp = spec["hp"] * scale_hp
        z = Zombie(
            zid=self._next_zid,
            ztype=ztype,
            x=x, z=z,
            yaw=self.rng.uniform(-math.pi, math.pi),
            hp=hp, max_hp=hp,
            speed=spec["speed"] * self.rng.uniform(0.92, 1.08),
            damage=spec["damage"],
            attack_cd_max=spec["attack_cd"],
            scale=spec["scale"],
            skin=spec["skin"],
            shirt=self.rng.choice(spec["shirts"]),
            pants=spec["pants"],
            vision=spec["vision"],
            xp=spec["xp"],
            walk_phase=self.rng.uniform(0.0, 6.28),
            groan_timer=self.rng.uniform(2.5, 9.0),
            last_pos_x=x, last_pos_z=z,
        )
        self._next_zid += 1
        self.zombies.append(z)
        return z

    def _spawn_initial_zombies(self):
        spots = [
            (-11.0, 1.0, "walker"), (9.5, -1.5, "walker"), (15.0, 2.5, "walker"),
            (1.5, -10.5, "walker"), (-1.5, -24.0, "walker"), (1.0, 25.0, "walker"),
            (-16.0, -7.8, "walker"), (16.5, -7.8, "walker"), (-16.0, 7.8, "walker"),
            (16.0, 7.8, "runner"), (-27.0, -14.0, "walker"), (28.0, -18.0, "brute"),
            (-26.0, 15.0, "walker"), (29.0, 16.0, "walker"), (-19.0, -28.0, "runner"),
            (17.0, -27.0, "walker"), (-18.0, 28.0, "brute"), (20.0, 29.0, "walker"),
            (-15.5, -14.5, "walker"), (15.5, 13.5, "walker"),
            (-15.5, 14.0, "walker"), (15.5, -14.0, "walker"),
        ]
        for x, z, zt in spots:
            sx, sz = self.world.resolve_circle_collision(x, z, ZOMBIE_RADIUS)
            self._spawn_zombie(sx, sz, zt)

    def _spawn_wave_zombie(self, count=1, force_alert=False):
        edge_pts = [
            (-35.0, self.rng.uniform(-3.0, 3.0)),
            (35.0, self.rng.uniform(-3.0, 3.0)),
            (self.rng.uniform(-3.0, 3.0), -35.0),
            (self.rng.uniform(-3.0, 3.0), 35.0),
        ]
        for _ in range(count):
            if len([z for z in self.zombies if z.alive]) >= 42:
                break
            ex, ez = self.rng.choice(edge_pts)
            ex += self.rng.uniform(-1.5, 1.5)
            ez += self.rng.uniform(-1.5, 1.5)
            # Don't spawn right on top of player
            if math.hypot(ex - self.player.x, ez - self.player.z) < 12.0:
                continue
            r = self.rng.random()
            if self.day >= 2 and r < 0.16:
                zt = "brute"
            elif r < 0.42:
                zt = "runner"
            else:
                zt = "walker"
            z = self._spawn_zombie(ex, ez, zt)
            if force_alert:
                z.state = "investigate"
                z.target_x = self.player.x + self.rng.uniform(-4.0, 4.0)
                z.target_z = self.player.z + self.rng.uniform(-4.0, 4.0)

    def clock_string(self):
        hours = int(self.time_of_day * 24.0) % 24
        mins = int((self.time_of_day * 24.0 * 60.0) % 60.0)
        return f"{hours:02d}:{mins:02d}"

    def night_factor(self):
        """Return 0.0 during full daylight, 1.0 during deep night."""
        # Noon at 0.5, midnight at 0.0/1.0
        sun_elev = -math.cos(self.time_of_day * 2.0 * math.pi)
        return clamp((0.28 - sun_elev) / 0.72, 0.0, 1.0)

    def _emit_noise(self, x, z, radius):
        for zmb in self.zombies:
            if not zmb.alive:
                continue
            dist = math.hypot(zmb.x - x, zmb.z - z)
            if dist <= radius:
                if zmb.state in ("idle", "investigate"):
                    zmb.state = "investigate"
                    zmb.target_x = x + self.rng.uniform(-1.8, 1.8)
                    zmb.target_z = z + self.rng.uniform(-1.8, 1.8)

    def _spawn_blood(self, x, y, z, dir_x, dir_z, count=9):
        for _ in range(count):
            spd = self.rng.uniform(1.6, 5.2)
            ang = math.atan2(dir_z, dir_x) + self.rng.uniform(-0.85, 0.85)
            self.particles.append(Particle(
                x=x, y=y, z=z,
                vx=math.cos(ang) * spd,
                vy=self.rng.uniform(1.4, 4.2),
                vz=math.sin(ang) * spd,
                size=self.rng.uniform(0.08, 0.17),
                color=(0.68 + self.rng.uniform(0, 0.18), 0.06, 0.06, 1.0),
                life=self.rng.uniform(0.28, 0.55),
                max_life=0.55,
                gravity=13.0,
            ))
        # Blood splatter decal on ground
        if len(self.blood_decals) > 70:
            self.blood_decals.pop(0)
        self.blood_decals.append(BloodDecal(
            x=x + dir_x * self.rng.uniform(0.15, 0.55),
            z=z + dir_z * self.rng.uniform(0.15, 0.55),
            size=self.rng.uniform(0.75, 1.35),
            yaw=self.rng.uniform(0.0, 6.28),
            alpha=0.84,
        ))

    def _spawn_sparks(self, x, y, z, color=(1.0, 0.82, 0.35, 1.0), count=6):
        for _ in range(count):
            ang = self.rng.uniform(0, 6.28)
            spd = self.rng.uniform(1.8, 4.6)
            self.particles.append(Particle(
                x=x, y=y, z=z,
                vx=math.cos(ang) * spd,
                vy=self.rng.uniform(1.0, 3.2),
                vz=math.sin(ang) * spd,
                size=self.rng.uniform(0.06, 0.12),
                color=color,
                life=self.rng.uniform(0.16, 0.32),
                max_life=0.32,
                gravity=9.0,
            ))

    # --- Player Actions (called by HUD buttons or keyboard) ---

    def switch_weapon(self, weapon_id=None):
        p = self.player
        if not p.alive:
            return
        if weapon_id is not None:
            if weapon_id in p.owned_weapons:
                p.equipped = weapon_id
                p.reload_timer = 0.0
                self.toast(f"Оружие: {WEAPONS[weapon_id]['name']}", (0.92, 0.86, 0.72, 1.0), 1.4)
            return
        owned = [w for w in WEAPON_ORDER if w in p.owned_weapons]
        if not owned:
            return
        idx = (owned.index(p.equipped) + 1) % len(owned) if p.equipped in owned else 0
        p.equipped = owned[idx]
        p.reload_timer = 0.0
        self.toast(f"Оружие: {WEAPONS[p.equipped]['name']}", (0.92, 0.86, 0.72, 1.0), 1.4)

    def toggle_flashlight(self):
        self.player.flashlight = not self.player.flashlight
        self.toast("Фонарь ВКЛ" if self.player.flashlight else "Фонарь ВЫКЛ", (0.94, 0.84, 0.56, 1.0), 1.2)

    def toggle_sneak(self):
        self.player.sneaking = not self.player.sneaking
        self.toast("Скрытный шаг" if self.player.sneaking else "Обычный шаг", (0.76, 0.88, 0.82, 1.0), 1.2)

    def reload_weapon(self):
        p = self.player
        w = WEAPONS[p.equipped]
        if w["kind"] != "ranged" or p.reload_timer > 0.0:
            return
        cur = p.mag.get(p.equipped, 0)
        if cur >= w["mag_size"]:
            return
        ammo_type = w["ammo_type"]
        if p.inventory.get(ammo_type, 0) <= 0:
            self._sfx("empty", 0.7)
            self.toast("Нет патронов!", (0.95, 0.42, 0.35, 1.0), 1.6)
            return
        p.reload_timer = w["reload_time"]
        self._sfx("reload", 0.75)
        self.toast("Перезарядка...", (0.90, 0.84, 0.55, 1.0), 1.2)

    def use_item(self, item_id):
        p = self.player
        if not p.alive:
            return False
        count = p.inventory.get(item_id, 0)
        if count <= 0:
            self.toast("Нет в рюкзаке", (0.85, 0.50, 0.42, 1.0), 1.2)
            return False
        spec = ITEMS.get(item_id)
        if not spec or spec["kind"] != "consumable":
            return False
        p.inventory[item_id] = count - 1
        if "hp" in spec:
            p.hp = min(p.max_hp, p.hp + spec["hp"])
        if "hunger" in spec:
            p.hunger = min(100.0, p.hunger + spec["hunger"])
        if "thirst" in spec:
            p.thirst = min(100.0, p.thirst + spec["thirst"])
        if "stamina" in spec:
            p.stamina = min(p.max_stamina, p.stamina + spec["stamina"])
        if spec.get("cure_bleed") and p.bleeding > 0:
            p.bleeding = 0.0
            self.toast(f"{spec['name']}: кровь остановлена!", (0.45, 0.92, 0.56, 1.0), 2.0)
        else:
            self.toast(f"Использовано: {spec['name']}", (0.58, 0.90, 0.62, 1.0), 1.6)
        self._sfx("use_item", 0.75)
        return True

    def craft_bandage(self):
        """Convert 1 plank + scrap idea -> quick emergency splint/bandage? Keep simple: 2 planks -> 1 bandage? Better: repair barricade or craft."""
        p = self.player
        if p.inventory.get("food", 0) >= 1 and p.inventory.get("water", 0) >= 1 and p.hp < p.max_hp:
            # Meal combo bonus
            self.use_item("food")
            self.use_item("water")
            p.hp = min(p.max_hp, p.hp + 12)
            self.toast("Сытный перекус: +12 HP!", (0.55, 0.95, 0.60, 1.0), 2.0)

    def _find_auto_aim_target(self, max_range):
        p = self.player
        best = None
        best_score = 999.0
        fx = math.sin(p.yaw)
        fz = math.cos(p.yaw)
        for zmb in self.zombies:
            if not zmb.alive:
                continue
            dx = zmb.x - p.x
            dz = zmb.z - p.z
            d = math.hypot(dx, dz)
            if d > max_range or d < 0.01:
                continue
            if self.world.segment_blocked(p.x, p.z, zmb.x, zmb.z, check_doors=True):
                continue
            dot = (dx * fx + dz * fz) / d
            # Prefer zombies in front, but allow close 360° snap on mobile!
            score = d - dot * 2.2
            if score < best_score:
                best_score = score
                best = zmb
        return best

    def trigger_attack(self):
        p = self.player
        if self.mode != "playing" or not p.alive:
            return
        if p.attack_cd > 0.0 or p.reload_timer > 0.0:
            return
        # Cancel looting if attacking
        p.searching_spot = None
        p.search_progress = 0.0

        w = WEAPONS[p.equipped]

        if w["kind"] == "melee":
            if p.stamina < w["stamina"] * 0.45:
                self.toast("Нет выносливости!", (0.94, 0.68, 0.30, 1.0), 1.2)
                return
            p.stamina = max(0.0, p.stamina - w["stamina"])
            p.attack_cd = w["cooldown"]
            p.swing_duration = min(0.32, w["cooldown"] * 0.78)
            p.swing_timer = p.swing_duration

            # Auto-face closest zombie in melee range for snappy mobile combat
            tgt = self._find_auto_aim_target(w["range"] + 0.9)
            if tgt is not None:
                p.yaw = math.atan2(tgt.x - p.x, tgt.z - p.z)

            fx = math.sin(p.yaw)
            fz = math.cos(p.yaw)
            hit_any = False
            for zmb in self.zombies:
                if not zmb.alive:
                    continue
                dx = zmb.x - p.x
                dz = zmb.z - p.z
                d = math.hypot(dx, dz)
                if d > w["range"] + ZOMBIE_RADIUS:
                    continue
                if d > 0.01:
                    ang = math.atan2(dx, dz)
                    if abs(normalize_angle(ang - p.yaw)) > w["arc"] * 0.5 and d > 1.1:
                        continue
                hit_any = True
                self._damage_zombie(zmb, w["damage"], fx, fz, w["knockback"])
            if hit_any:
                snd = "hit_axe" if p.equipped == "axe" else "hit_bat"
                self._sfx(snd, 0.85, cooldown=0.04)
                self.screen_shake = max(self.screen_shake, 0.22 if p.equipped == "axe" else 0.14)
            else:
                self._sfx("swing", 0.65, cooldown=0.05)
            self._emit_noise(p.x, p.z, w["noise"])
        else:
            # Ranged weapon
            mag = p.mag.get(p.equipped, 0)
            if mag <= 0:
                self.reload_weapon()
                return
            p.mag[p.equipped] = mag - 1
            p.attack_cd = w["cooldown"]
            p.swing_duration = 0.14
            p.swing_timer = 0.14

            tgt = self._find_auto_aim_target(w["range"])
            if tgt is not None:
                p.yaw = math.atan2(tgt.x - p.x, tgt.z - p.z)

            base_yaw = p.yaw
            mx = p.x + math.sin(base_yaw) * 0.85
            mz = p.z + math.cos(base_yaw) * 0.85
            p.muzzle_pos = (mx, 1.25, mz)
            p.muzzle_timer = 0.09

            self._sfx("gun_shotgun" if p.equipped == "shotgun" else "gun_pistol", 0.9, cooldown=0.03)
            self.screen_shake = max(self.screen_shake, 0.36 if p.equipped == "shotgun" else 0.18)
            self._emit_noise(p.x, p.z, w["noise"])

            for _ in range(w["pellets"]):
                ang = base_yaw + self.rng.uniform(-w["spread"], w["spread"])
                dx = math.sin(ang)
                dz = math.cos(ang)
                hit_dist = w["range"]
                hit_zmb = None
                # March ray against zombies and walls
                step = 0.45
                steps = int(w["range"] / step)
                end_x = mx + dx * w["range"]
                end_z = mz + dz * w["range"]
                for i in range(1, steps + 1):
                    dist = i * step
                    rx = mx + dx * dist
                    rz = mz + dz * dist
                    blocked = False
                    for rc in self.world.colliders:
                        if rc.kind in ("wall", "car") and rc.x0 <= rx <= rc.x1 and rc.z0 <= rz <= rc.z1:
                            blocked = True
                            end_x, end_z = rx, rz
                            self._spawn_sparks(rx, 1.15, rz, (1.0, 0.82, 0.35, 1.0), 4)
                            break
                    if blocked:
                        break
                    for zmb in self.zombies:
                        if not zmb.alive:
                            continue
                        if math.hypot(zmb.x - rx, zmb.z - rz) <= ZOMBIE_RADIUS * zmb.scale + 0.30:
                            hit_zmb = zmb
                            hit_dist = dist
                            end_x, end_z = rx, rz
                            break
                    if hit_zmb is not None:
                        break
                if hit_zmb is not None:
                    self._damage_zombie(hit_zmb, w["damage"], dx, dz, w["knockback"])
                self.tracers.append(Tracer(
                    mx, 1.22, mz, end_x, 1.15, end_z,
                    (1.0, 0.88, 0.45, 0.95), 0.08, 0.08,
                ))

            if p.mag[p.equipped] == 0 and p.inventory.get(w["ammo_type"], 0) > 0:
                self.reload_weapon()

    def _damage_zombie(self, zmb, dmg, dir_x, dir_z, knockback):
        zmb.hp -= dmg
        zmb.hit_flash = 0.16
        zmb.vx += dir_x * knockback
        zmb.vz += dir_z * knockback
        zmb.state = "chase"
        self._spawn_blood(zmb.x, 1.15 * zmb.scale, zmb.z, dir_x, dir_z, count=8)
        if zmb.hp <= 0.0:
            zmb.hp = 0.0
            zmb.alive = False
            zmb.state = "dead"
            zmb.death_timer = 0.0
            self.kills += 1
            self._sfx("zombie_die", 0.72, cooldown=0.05)
            self._spawn_blood(zmb.x, 0.8, zmb.z, dir_x, dir_z, count=14)
            if self.kills > self.best_kills:
                self.best_kills = self.kills
                self._save_best()

    def trigger_interact(self):
        if self.mode != "playing" or not self.player.alive:
            return
        if self.interact_target is None:
            return
        kind, obj, _ = self.interact_target
        p = self.player
        if kind == "loot":
            if obj.looted:
                return
            p.searching_spot = obj
            p.search_progress = 0.0
            p.yaw = math.atan2(obj.x - p.x, obj.z - p.z)
        elif kind == "door":
            if obj.broken:
                return
            if obj.barricade_hp > 0:
                # Remove barricade? Let's allow opening by toggling only if unbarricaded; else clear notice
                self.toast("Дверь забаррикадирована", (0.90, 0.78, 0.45, 1.0), 1.6)
                return
            obj.is_open = not obj.is_open
            self._sfx("door", 0.75)
            self._emit_noise(obj.cx, obj.cz, 7.0)
            self.toast("Дверь открыта" if obj.is_open else "Дверь закрыта", (0.86, 0.86, 0.80, 1.0), 1.2)
        elif kind == "barricade":
            if p.inventory.get("planks", 0) <= 0:
                self.toast("Нужны доски!", (0.92, 0.45, 0.36, 1.0), 1.5)
                return
            p.inventory["planks"] -= 1
            obj.is_open = False
            obj.broken = False
            obj.barricade_hp = min(obj.max_barricade, obj.barricade_hp + 60)
            self._sfx("barricade", 0.82)
            self._emit_noise(obj.cx, obj.cz, 11.0)
            self._spawn_sparks(obj.cx, 1.2, obj.cz, (0.76, 0.56, 0.30, 1.0), 8)
            self.toast("Дверь укреплена досками!", (0.94, 0.78, 0.42, 1.0), 1.8)

    def _finish_loot(self, spot):
        p = self.player
        spot.looted = True
        self.looted_count += 1
        self._sfx("loot", 0.85)
        gains = []
        for item_id, qty in spot.items.items():
            if qty > 0:
                p.inventory[item_id] = p.inventory.get(item_id, 0) + qty
                name = ITEMS[item_id]["name"]
                gains.append(f"+{qty} {name}")
        for wid in spot.weapons:
            if wid not in p.owned_weapons:
                p.owned_weapons.append(wid)
                p.mag[wid] = WEAPONS[wid].get("mag_size", 0)
                p.equipped = wid
                gains.append(f"НОВОЕ: {WEAPONS[wid]['name']}!")
            else:
                # Duplicate weapon -> extra ammo if ranged
                w = WEAPONS[wid]
                if w["kind"] == "ranged":
                    at = w["ammo_type"]
                    p.inventory[at] = p.inventory.get(at, 0) + 6
                    gains.append(f"+6 {ITEMS[at]['name']}")
        if gains:
            self.toast(", ".join(gains[:3]), (0.58, 0.94, 0.62, 1.0), 2.8)
        else:
            self.toast("Пусто...", (0.78, 0.78, 0.74, 1.0), 1.5)

    def _update_interaction_target(self):
        p = self.player
        best = None
        best_dist = 2.65
        for spot in self.world.loot_spots:
            if spot.looted:
                continue
            d = math.hypot(spot.x - p.x, spot.z - p.z)
            if d < best_dist:
                best_dist = d
                best = ("loot", spot, f"ОБЫСКАТЬ: {spot.label}")

        for door in self.world.doors:
            if door.broken and p.inventory.get("planks", 0) <= 0:
                continue
            d = math.hypot(door.cx - p.x, door.cz - p.z)
            if d < 2.25 and d < best_dist:
                best_dist = d
                if door.broken:
                    best = ("barricade", door, "ЗАБИТЬ ДОСКАМИ")
                elif not door.is_open and door.barricade_hp < door.max_barricade and p.inventory.get("planks", 0) > 0:
                    # Prefer opening if door is closed unless sneaking -> barricade!
                    if p.sneaking:
                        best = ("barricade", door, "БАРРИКАДА (+доска)")
                    else:
                        best = ("door", door, "ОТКРЫТЬ ДВЕРЬ")
                else:
                    lbl = "ЗАКРЫТЬ ДВЕРЬ" if door.is_open else "ОТКРЫТЬ ДВЕРЬ"
                    best = ("door", door, lbl)

        self.interact_target = best

    # --- Main Fixed-Timestep Simulation Update ---

    def step(self, dt):
        dt = min(dt, 0.05)
        self.elapsed += dt

        # Decay screen shake & toasts even on gameover
        self.screen_shake = max(0.0, self.screen_shake - dt * 2.1)
        for t in self.toasts:
            t[1] -= dt
        self.toasts = [t for t in self.toasts if t[1] > 0.0]

        if self.mode == "title":
            # Gentle living background: zombies shamble around town
            self.time_of_day = 0.72 + math.sin(self.elapsed * 0.04) * 0.14
            self._update_zombies(dt, chase_player=False)
            self._update_vfx(dt)
            return

        if self.mode != "playing":
            return

        p = self.player
        if not p.alive:
            self._update_vfx(dt)
            return

        # Day / night clock
        self.time_of_day += dt / DAY_DURATION_SEC
        if self.time_of_day >= 1.0:
            self.time_of_day -= 1.0
            self.day += 1
            if self.day > self.best_days:
                self.best_days = self.day
                self._save_best()
            self.toast(f"НАСТУПИЛ ДЕНЬ {self.day}!", (0.98, 0.82, 0.36, 1.0), 3.4)
            self._spawn_wave_zombie(count=4 + self.day, force_alert=False)

        # Dusk horde warning
        if self.time_of_day > 0.78 and self.horde_announced_day != self.day:
            self.horde_announced_day = self.day
            self.toast("НОЧЬ БЛИЗКО! Зомби активизируются!", (0.96, 0.42, 0.32, 1.0), 3.5)
            self._spawn_wave_zombie(count=3 + self.day, force_alert=True)

        # Periodic trickle spawning
        self.spawn_timer -= dt
        if self.spawn_timer <= 0.0:
            night_mul = 0.65 if self.night_factor() > 0.5 else 1.0
            self.spawn_timer = max(8.0, (19.0 - self.day * 1.5) * night_mul)
            self._spawn_wave_zombie(count=2 if self.night_factor() > 0.5 else 1, force_alert=False)

        # Survival needs
        self.player.hunger = max(0.0, p.hunger - dt * 0.28)
        self.player.thirst = max(0.0, p.thirst - dt * 0.40)
        if p.hunger <= 0.0 or p.thirst <= 0.0:
            p.hp -= dt * 1.6
        if p.bleeding > 0.0:
            p.bleeding = max(0.0, p.bleeding - dt)
            p.hp -= dt * 2.2
            if self.rng.random() < dt * 1.4:
                self.blood_decals.append(BloodDecal(p.x, p.z, 0.55, self.rng.uniform(0, 6.28), 0.7))

        # Player movement
        mag = math.hypot(self.move_x, self.move_z)
        if mag > 0.06:
            mx = self.move_x / max(1.0, mag)
            mz = self.move_z / max(1.0, mag)
            if p.searching_spot is not None:
                p.searching_spot = None
                p.search_progress = 0.0
            want_sprint = (self.sprint_hold or mag > 0.90) and not p.sneaking and p.stamina > 6.0
            p.sprinting = want_sprint
            if p.sneaking:
                spd = 2.65
            elif want_sprint:
                spd = 6.25
                p.stamina = max(0.0, p.stamina - dt * 17.0)
                if self.rng.random() < dt * 2.2:
                    self._emit_noise(p.x, p.z, 10.5)
            else:
                spd = 4.35
                p.stamina = min(p.max_stamina, p.stamina + dt * 13.0)
            p.x += mx * spd * dt
            p.z += mz * spd * dt
            p.x, p.z = self.world.resolve_circle_collision(p.x, p.z, PLAYER_RADIUS)
            target_yaw = math.atan2(mx, mz)
            if p.swing_timer <= 0.0:
                p.yaw = lerp_angle(p.yaw, target_yaw, min(1.0, dt * 14.0))
            p.walk_phase += dt * spd * 2.35
        else:
            p.sprinting = False
            p.stamina = min(p.max_stamina, p.stamina + dt * 19.0)

        # Building interior detection + smooth roof fade
        b = self.world.building_at(p.x, p.z)
        p.inside_building = b.bid if b else -1
        for bldg in self.world.buildings:
            target_alpha = 0.06 if (b and b.bid == bldg.bid) else 1.0
            bldg.roof_alpha = lerp(bldg.roof_alpha, target_alpha, min(1.0, dt * 7.5))

        # Doors smooth swing
        for d in self.world.doors:
            ta = 1.0 if d.is_open else 0.0
            d.open_amount = lerp(d.open_amount, ta, min(1.0, dt * 9.0))

        # Timers
        p.attack_cd = max(0.0, p.attack_cd - dt)
        p.swing_timer = max(0.0, p.swing_timer - dt)
        p.hit_flash = max(0.0, p.hit_flash - dt)
        p.muzzle_timer = max(0.0, p.muzzle_timer - dt)

        # Reload completion
        if p.reload_timer > 0.0:
            p.reload_timer -= dt
            if p.reload_timer <= 0.0:
                p.reload_timer = 0.0
                w = WEAPONS[p.equipped]
                if w["kind"] == "ranged":
                    at = w["ammo_type"]
                    need = w["mag_size"] - p.mag.get(p.equipped, 0)
                    take = min(need, p.inventory.get(at, 0))
                    p.mag[p.equipped] = p.mag.get(p.equipped, 0) + take
                    p.inventory[at] = p.inventory.get(at, 0) - take
                    self.toast("Обойма полна", (0.76, 0.92, 0.72, 1.0), 1.2)

        # Hold-to-attack convenience on mobile
        if self.attack_hold and p.attack_cd <= 0.0 and p.reload_timer <= 0.0:
            self.trigger_attack()

        # Active loot searching
        if p.searching_spot is not None:
            spot = p.searching_spot
            if spot.looted or math.hypot(spot.x - p.x, spot.z - p.z) > 2.9:
                p.searching_spot = None
                p.search_progress = 0.0
            else:
                p.search_progress += dt / max(0.25, spot.search_time)
                if p.search_progress >= 1.0:
                    p.searching_spot = None
                    p.search_progress = 0.0
                    self._finish_loot(spot)

        self._update_interaction_target()
        self._update_zombies(dt, chase_player=True)
        self._update_vfx(dt)

        if p.hp <= 0.0:
            p.hp = 0.0
            p.alive = False
            self.mode = "gameover"
            if self.kills > self.best_kills:
                self.best_kills = self.kills
            if self.day > self.best_days:
                self.best_days = self.day
            self._save_best()

    def _update_zombies(self, dt, chase_player=True):
        p = self.player
        nf = self.night_factor()
        for zmb in self.zombies:
            zmb.hit_flash = max(0.0, zmb.hit_flash - dt)
            zmb.swing_timer = max(0.0, zmb.swing_timer - dt)
            zmb.attack_cd = max(0.0, zmb.attack_cd - dt)

            if not zmb.alive:
                zmb.death_timer += dt
                continue

            # Knockback decay
            if abs(zmb.vx) > 0.05 or abs(zmb.vz) > 0.05:
                zmb.x += zmb.vx * dt
                zmb.z += zmb.vz * dt
                damp = math.exp(-dt * 8.5)
                zmb.vx *= damp
                zmb.vz *= damp
                zmb.x, zmb.z = self.world.resolve_circle_collision(zmb.x, zmb.z, ZOMBIE_RADIUS * zmb.scale)

            dx_p = p.x - zmb.x
            dz_p = p.z - zmb.z
            dist_p = math.hypot(dx_p, dz_p)

            # Sight detection
            if chase_player and p.alive:
                sight_range = zmb.vision * (0.68 if p.sneaking else 1.0)
                if nf > 0.45 and p.flashlight:
                    sight_range *= 1.18
                elif nf > 0.45:
                    sight_range *= 0.72
                if dist_p < sight_range:
                    if not self.world.segment_blocked(zmb.x, zmb.z, p.x, p.z, check_doors=False):
                        zmb.state = "chase"
                        zmb.target_x = p.x
                        zmb.target_z = p.z
                elif dist_p > sight_range * 1.9 and zmb.state == "chase":
                    zmb.state = "investigate"

                # Occasional eerie groan nearby
                zmb.groan_timer -= dt
                if zmb.groan_timer <= 0.0:
                    zmb.groan_timer = self.rng.uniform(5.5, 13.0)
                    if dist_p < 14.0 and self.rng.random() < 0.45:
                        self._sfx("zombie_groan", 0.35 * (1.0 - dist_p / 16.0), cooldown=1.4)

            move_tx, move_tz = None, None
            spd = zmb.speed

            if zmb.state == "chase" and chase_player and p.alive:
                if dist_p <= 1.25 * zmb.scale + 0.12:
                    zmb.yaw = lerp_angle(zmb.yaw, math.atan2(dx_p, dz_p), min(1.0, dt * 10.0))
                    if zmb.attack_cd <= 0.0:
                        zmb.attack_cd = zmb.attack_cd_max
                        zmb.swing_timer = 0.35
                        p.hp -= zmb.damage
                        p.hit_flash = 0.24
                        self.screen_shake = max(self.screen_shake, 0.25)
                        self._sfx("player_hurt", 0.85, cooldown=0.15)
                        self._spawn_blood(p.x, 1.1, p.z, dx_p / max(dist_p, 0.1), dz_p / max(dist_p, 0.1), count=6)
                        if self.rng.random() < 0.22:
                            p.bleeding = max(p.bleeding, 18.0)
                            self.toast("КРОВОТЕЧЕНИЕ! Нужен бинт!", (0.96, 0.28, 0.26, 1.0), 2.5)
                else:
                    move_tx, move_tz = p.x, p.z
            elif zmb.state == "investigate":
                if math.hypot(zmb.target_x - zmb.x, zmb.target_z - zmb.z) < 1.2:
                    zmb.state = "idle"
                    zmb.wander_timer = self.rng.uniform(1.0, 2.8)
                else:
                    move_tx, move_tz = zmb.target_x, zmb.target_z
                    spd *= 0.78
            else:
                # Idle wander
                zmb.wander_timer -= dt
                if zmb.wander_timer <= 0.0:
                    zmb.wander_timer = self.rng.uniform(2.0, 5.0)
                    ang = self.rng.uniform(0.0, 6.28)
                    r = self.rng.uniform(2.5, 6.5)
                    zmb.target_x = clamp(zmb.x + math.cos(ang) * r, -WORLD_HALF + 3, WORLD_HALF - 3)
                    zmb.target_z = clamp(zmb.z + math.sin(ang) * r, -WORLD_HALF + 3, WORLD_HALF - 3)
                if math.hypot(zmb.target_x - zmb.x, zmb.target_z - zmb.z) > 0.6:
                    move_tx, move_tz = zmb.target_x, zmb.target_z
                    spd *= 0.36

            if move_tx is not None:
                dx = move_tx - zmb.x
                dz = move_tz - zmb.z
                dl = math.hypot(dx, dz) or 1.0
                nx, nz = dx / dl, dz / dl

                # Check if banging on closed/barricaded door
                if zmb.state == "chase":
                    banged = False
                    for d in self.world.doors:
                        if not d.broken and (not d.is_open or d.barricade_hp > 0):
                            if math.hypot(d.cx - zmb.x, d.cz - zmb.z) < 1.35:
                                banged = True
                                if zmb.attack_cd <= 0.0:
                                    zmb.attack_cd = zmb.attack_cd_max
                                    zmb.swing_timer = 0.32
                                    if d.barricade_hp > 0:
                                        d.barricade_hp = max(0, d.barricade_hp - int(zmb.damage * 0.9))
                                        self._sfx("barricade", 0.55, cooldown=0.4)
                                    else:
                                        d.hp -= int(zmb.damage * 0.85)
                                        self._sfx("hit_bat", 0.45, cooldown=0.45)
                                        if d.hp <= 0:
                                            d.broken = True
                                            d.is_open = True
                                            self.toast("Зомби выломали дверь!", (0.95, 0.38, 0.28, 1.0), 2.4)
                                break
                    if banged:
                        continue

                zmb.x += nx * spd * dt
                zmb.z += nz * spd * dt
                zmb.x, zmb.z = self.world.resolve_circle_collision(zmb.x, zmb.z, ZOMBIE_RADIUS * zmb.scale)
                zmb.yaw = lerp_angle(zmb.yaw, math.atan2(nx, nz), min(1.0, dt * 8.0))
                zmb.walk_phase += dt * spd * 2.5

        # Soft zombie-zombie separation so hordes look organic instead of stacking
        alive_z = [z for z in self.zombies if z.alive]
        for i in range(len(alive_z)):
            a = alive_z[i]
            for j in range(i + 1, len(alive_z)):
                b = alive_z[j]
                dx = b.x - a.x
                dz = b.z - a.z
                d2 = dx * dx + dz * dz
                min_d = (ZOMBIE_RADIUS * (a.scale + b.scale)) * 0.92
                if 1e-4 < d2 < min_d * min_d:
                    d = math.sqrt(d2)
                    push = (min_d - d) * 0.35
                    px, pz = (dx / d) * push, (dz / d) * push
                    a.x -= px
                    a.z -= pz
                    b.x += px
                    b.z += pz

        # Remove faded old corpses beyond 22s to keep mobile frame rate crisp
        self.zombies = [z for z in self.zombies if z.alive or z.death_timer < 22.0]

    def _update_vfx(self, dt):
        for tr in self.tracers:
            tr.life -= dt
        self.tracers = [tr for tr in self.tracers if tr.life > 0.0]

        for pt in self.particles:
            pt.life -= dt
            pt.vy -= pt.gravity * dt
            pt.x += pt.vx * dt
            pt.y += pt.vy * dt
            pt.z += pt.vz * dt
            if pt.y < 0.05:
                pt.y = 0.05
                pt.vy *= -0.2
                pt.vx *= 0.65
                pt.vz *= 0.65
        self.particles = [pt for pt in self.particles if pt.life > 0.0]
