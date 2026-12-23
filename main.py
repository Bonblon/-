"""Dead Block 3D (Мёртвый Квартал) — 3D Project Zomboid-style mobile survival game in Python."""

import os

# Disable multisamples before Window creation for maximum OpenGL ES 2.0 compatibility on Android
from kivy.config import Config
Config.set("graphics", "multisamples", "0")
Config.set("kivy", "exit_on_escape", "0")

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.uix.floatlayout import FloatLayout
from kivy.utils import platform

from engine.audio import SoundManager
from engine.renderer import WorldRenderer3D
from game.simulation import GameSimulation
from ui.hud import GameHUD

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))


def register_fonts():
    reg = os.path.join(ROOT_DIR, "assets", "fonts", "font_regular.ttf")
    bold = os.path.join(ROOT_DIR, "assets", "fonts", "font_bold.ttf")
    if os.path.exists(reg):
        LabelBase.register(name="RegUI", fn_regular=reg, fn_bold=bold if os.path.exists(bold) else reg)
    if os.path.exists(bold):
        LabelBase.register(name="BoldUI", fn_regular=bold, fn_bold=bold)


class DeadBlockApp(App):
    title = "Мёртвый Квартал"

    def build(self):
        register_fonts()

        if platform not in ("android", "ios"):
            Window.size = (1152, 648)
        Window.clearcolor = (0.10, 0.12, 0.11, 1.0)

        self.sound = SoundManager(os.path.join(ROOT_DIR, "assets", "sounds"))
        self.sound.load()

        save_path = os.path.join(self.user_data_dir, "save_stats.json")
        self.sim = GameSimulation(sound=self.sound, save_path=save_path)

        self.root_layout = FloatLayout()
        self.renderer = WorldRenderer3D(self.sim, size_hint=(1, 1))
        self.hud = GameHUD(self.sim, self.renderer, size_hint=(1, 1))

        self.root_layout.add_widget(self.renderer)
        self.root_layout.add_widget(self.hud)

        # Desktop keyboard fallback for testing & PC play
        self._keys = set()
        if platform not in ("android", "ios"):
            Window.bind(on_key_down=self._on_key_down, on_key_up=self._on_key_up)

        # Optional automated screenshot mode for visual verification
        self._shot_path = os.environ.get("DEADBLOCK_SCREENSHOT")
        self._shot_mode = os.environ.get("DEADBLOCK_SHOT_MODE", "title")
        self._shot_frames = 0

        Clock.schedule_interval(self._tick, 1.0 / 60.0)
        return self.root_layout

    def _on_key_down(self, window, key, scancode, codepoint, modifiers):
        self._keys.add(key)
        # Escape / P -> pause
        if key in (27, 112):
            if self.hud.inv_open:
                self.hud.toggle_inventory()
            else:
                self.sim.toggle_pause()
                self.hud.sync_visibility()
        elif key == 32:  # Space -> attack / start
            if self.sim.mode == "title":
                self.sim.start_game()
                self.hud.sync_visibility()
            else:
                self.sim.attack_hold = True
                self.sim.trigger_attack()
        elif key == 101:  # E -> interact
            self.sim.trigger_interact()
        elif key == 102:  # F -> flashlight
            self.sim.toggle_flashlight()
        elif key == 99:   # C -> sneak
            self.sim.toggle_sneak()
        elif key == 114:  # R -> reload
            self.sim.reload_weapon()
        elif key == 105:  # I -> inventory
            self.hud.toggle_inventory()
        elif key == 113:  # Q -> switch weapon
            self.sim.switch_weapon()
        elif key == 104:  # H -> quick heal
            self.hud._quick_heal()
        elif key in (49, 50, 51, 52, 53):  # 1-5 weapons
            from game.constants import WEAPON_ORDER
            idx = key - 49
            if idx < len(WEAPON_ORDER):
                self.sim.switch_weapon(WEAPON_ORDER[idx])
        return True

    def _on_key_up(self, window, key, scancode):
        self._keys.discard(key)
        if key == 32:
            self.sim.attack_hold = False
        return True

    def _gather_input(self):
        # Touch virtual joystick (primary mobile input)
        jx = self.hud.joystick.vec_x
        jy = self.hud.joystick.vec_y

        # Desktop WASD / Arrows fallback
        kx = ky = 0.0
        if 97 in self._keys or 276 in self._keys:   # A / Left
            kx -= 1.0
        if 100 in self._keys or 275 in self._keys:  # D / Right
            kx += 1.0
        if 119 in self._keys or 273 in self._keys:  # W / Up
            ky += 1.0
        if 115 in self._keys or 274 in self._keys:  # S / Down
            ky -= 1.0

        sx = jx if abs(jx) > 0.04 else kx
        sy = jy if abs(jy) > 0.04 else ky

        wx, wz = self.renderer.screen_to_world_dir(sx, sy)
        self.sim.move_x = wx
        self.sim.move_z = wz
        self.sim.sprint_hold = (304 in self._keys or 303 in self._keys)

    def _tick(self, dt):
        self._gather_input()
        self.sim.step(dt)
        self.renderer.render()
        self.hud.update()

        if self._shot_path:
            self._shot_frames += 1
            if self._shot_mode == "playing" and self._shot_frames == 5:
                self.sim.start_game()
                self.sim.player.x = -1.5
                self.sim.player.z = 5.5
                self.sim.time_of_day = 0.42
                self.hud.sync_visibility()
            elif self._shot_mode == "night" and self._shot_frames == 5:
                self.sim.start_game()
                self.sim.player.x = -1.0
                self.sim.player.z = 2.5
                self.sim.player.flashlight = True
                self.sim.player.equipped = "pistol"
                self.sim.time_of_day = 0.96
                self.hud.sync_visibility()
            elif self._shot_mode == "inventory" and self._shot_frames == 5:
                self.sim.start_game()
                self.hud.toggle_inventory()
            elif self._shot_mode == "interior" and self._shot_frames == 5:
                self.sim.start_game()
                self.sim.player.x = -16.5
                self.sim.player.z = -14.2
                self.sim.time_of_day = 0.45
                self.hud.sync_visibility()
            if self._shot_frames == 14:
                self.root_layout.export_to_png(self._shot_path)
                self.stop()

    def on_pause(self):
        if self.sim.mode == "playing":
            self.sim.mode = "paused"
            self.hud.sync_visibility()
        return True

    def on_resume(self):
        pass


if __name__ == "__main__":
    DeadBlockApp().run()
