"""Mobile survival HUD, radar minimap, title screen, inventory, pause, and game over UI."""

import math
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from game.constants import ITEMS, WEAPON_ORDER, WEAPONS, WORLD_HALF
from ui.controls import TactileButton, VirtualJoystick


class StatusBar(Widget):
    """Compact gritty survival stat bar (HP, Stamina, Hunger, Thirst)."""

    def __init__(self, label, fill_color, **kwargs):
        super().__init__(**kwargs)
        self.bar_label = label
        self.fill_color = fill_color
        self.ratio = 1.0
        self._txt = Label(
            text=label, font_name="BoldUI", font_size="10sp",
            color=(0.96, 0.94, 0.88, 0.95), halign="left", valign="middle",
        )
        self.add_widget(self._txt)
        self.bind(pos=self._redraw, size=self._redraw)

    def set_value(self, ratio):
        self.ratio = max(0.0, min(1.0, ratio))
        self._redraw()

    def _redraw(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0.07, 0.08, 0.08, 0.78)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[5])
            fw = max(0.0, (self.width - 4) * self.ratio)
            if fw > 1:
                Color(*self.fill_color)
                RoundedRectangle(pos=(self.x + 2, self.y + 2), size=(fw, self.height - 4), radius=[4])
            Color(0.45, 0.44, 0.38, 0.52)
            Line(rounded_rectangle=(self.x + 0.5, self.y + 0.5, self.width - 1, self.height - 1, 5), width=1.0)
        self._txt.pos = (self.x + 6, self.y)
        self._txt.size = (self.width - 10, self.height)
        self._txt.text_size = self._txt.size


class MiniMapWidget(Widget):
    """Top-down tactical survival radar showing roads, buildings, loot, zombies, and player."""

    def __init__(self, sim, **kwargs):
        super().__init__(**kwargs)
        self.sim = sim
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        if self.sim.world is None or self.width < 20:
            return
        w = self.sim.world
        p = self.sim.player
        pad = 4
        inner_w = self.width - pad * 2
        inner_h = self.height - pad * 2

        def w2m(wx, wz):
            # Map world (-WORLD_HALF..+WORLD_HALF) to minimap square
            nx = (wx + WORLD_HALF) / (WORLD_HALF * 2.0)
            nz = 1.0 - (wz + WORLD_HALF) / (WORLD_HALF * 2.0)
            return (self.x + pad + nx * inner_w, self.y + pad + nz * inner_h)

        sx = inner_w / (WORLD_HALF * 2.0)
        sz = inner_h / (WORLD_HALF * 2.0)

        with self.canvas:
            # Frame background
            Color(0.06, 0.08, 0.07, 0.78)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[8])
            # Roads
            Color(0.24, 0.25, 0.26, 0.85)
            for rx0, rz0, rx1, rz1 in w.road_rects:
                mx0, my1 = w2m(rx0, rz0)
                mx1, my0 = w2m(rx1, rz1)
                Rectangle(pos=(mx0, my0), size=(mx1 - mx0, my1 - my0))
            # Buildings
            for b in w.buildings:
                mx0, my1 = w2m(b.x0, b.z0)
                mx1, my0 = w2m(b.x1, b.z1)
                if b.bid == p.inside_building:
                    Color(0.46, 0.56, 0.42, 0.92)
                else:
                    Color(0.38, 0.34, 0.30, 0.88)
                Rectangle(pos=(mx0, my0), size=(mx1 - mx0, my1 - my0))
            # Unlooted supply dots (golden/green/red)
            for spot in w.loot_spots:
                if spot.looted:
                    continue
                lx, ly = w2m(spot.x, spot.z)
                if spot.kind == "medical":
                    Color(0.95, 0.30, 0.28, 0.9)
                elif spot.kind in ("weapon", "ammo"):
                    Color(0.96, 0.78, 0.24, 0.9)
                else:
                    Color(0.42, 0.88, 0.48, 0.85)
                Ellipse(pos=(lx - 2.2, ly - 2.2), size=(4.4, 4.4))
            # Nearby zombies
            Color(0.94, 0.22, 0.20, 0.92)
            for zmb in self.sim.zombies:
                if not zmb.alive:
                    continue
                if math.hypot(zmb.x - p.x, zmb.z - p.z) < 26.0:
                    zx, zy = w2m(zmb.x, zmb.z)
                    Ellipse(pos=(zx - 2.4, zy - 2.4), size=(4.8, 4.8))
            # Player marker + facing tick
            px, py = w2m(p.x, p.z)
            Color(0.98, 0.94, 0.68, 1.0)
            Ellipse(pos=(px - 3.6, py - 3.6), size=(7.2, 7.2))
            dx = math.sin(p.yaw) * 8.0
            dy = -math.cos(p.yaw) * 8.0
            Line(points=[px, py, px + dx, py + dy], width=1.6)
            # Border
            Color(0.82, 0.68, 0.38, 0.68)
            Line(rounded_rectangle=(self.x + 1, self.y + 1, self.width - 2, self.height - 2, 8), width=1.3)


class GameHUD(FloatLayout):
    """Complete responsive mobile HUD + Title + Inventory + Pause + Game Over layers."""

    def __init__(self, sim, renderer, **kwargs):
        super().__init__(**kwargs)
        self.sim = sim
        self.renderer = renderer
        self.inv_open = False

        self._build_gameplay_hud()
        self._build_title_overlay()
        self._build_inventory_modal()
        self._build_pause_overlay()
        self._build_gameover_overlay()
        self.sync_visibility()

    def _build_gameplay_hud(self):
        self.hud_layer = FloatLayout(size_hint=(1, 1))

        # --- Top-left: Status bars + Minimap ---
        bars_box = BoxLayout(
            orientation="vertical", spacing=4,
            size_hint=(None, None), size=(158, 92),
            pos_hint={"x": 0.015, "top": 0.98},
        )
        self.bar_hp = StatusBar("ЗДОРОВЬЕ", (0.82, 0.22, 0.20, 0.92), size_hint=(1, 1))
        self.bar_stam = StatusBar("ЭНЕРГИЯ", (0.88, 0.68, 0.22, 0.92), size_hint=(1, 1))
        self.bar_food = StatusBar("ГОЛОД", (0.36, 0.72, 0.34, 0.92), size_hint=(1, 1))
        self.bar_water = StatusBar("ЖАЖДА", (0.24, 0.60, 0.86, 0.92), size_hint=(1, 1))
        for b in (self.bar_hp, self.bar_stam, self.bar_food, self.bar_water):
            bars_box.add_widget(b)
        self.hud_layer.add_widget(bars_box)

        self.bleed_lbl = Label(
            text="● КРОВОТЕЧЕНИЕ", font_name="BoldUI", font_size="11sp",
            color=(1.0, 0.28, 0.24, 1.0), size_hint=(None, None), size=(158, 20),
            pos_hint={"x": 0.015, "top": 0.82}, halign="left", valign="middle",
        )
        self.bleed_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.hud_layer.add_widget(self.bleed_lbl)

        self.minimap = MiniMapWidget(
            self.sim, size_hint=(None, None), size=(108, 108),
            pos_hint={"x": 0.19, "top": 0.98},
        )
        self.hud_layer.add_widget(self.minimap)

        # --- Top-center: Day / Time / Kills banner ---
        self.clock_bg = Widget(size_hint=(None, None), size=(210, 44), pos_hint={"center_x": 0.52, "top": 0.98})
        with self.clock_bg.canvas:
            Color(0.06, 0.08, 0.07, 0.72)
            self._clock_rect = RoundedRectangle(pos=self.clock_bg.pos, size=self.clock_bg.size, radius=[8])
            Color(0.82, 0.66, 0.36, 0.55)
            self._clock_line = Line(rounded_rectangle=(0, 0, 100, 44, 8), width=1.2)
        self.clock_bg.bind(pos=self._sync_clock_bg, size=self._sync_clock_bg)
        self.hud_layer.add_widget(self.clock_bg)

        self.clock_lbl = Label(
            text="ДЕНЬ 1 • 06:45  |  ☠ 0", font_name="BoldUI", font_size="14sp",
            color=(0.95, 0.90, 0.78, 1.0),
            size_hint=(None, None), size=(210, 44),
            pos_hint={"center_x": 0.52, "top": 0.98},
            halign="center", valign="middle",
        )
        self.hud_layer.add_widget(self.clock_lbl)

        # Location indicator under clock
        self.loc_lbl = Label(
            text="", font_name="BoldUI", font_size="11sp",
            color=(0.92, 0.78, 0.44, 0.95),
            size_hint=(None, None), size=(220, 22),
            pos_hint={"center_x": 0.52, "top": 0.89},
            halign="center", valign="middle",
        )
        self.hud_layer.add_widget(self.loc_lbl)

        # Toast feed under location
        self.toast_lbl = Label(
            text="", font_name="BoldUI", font_size="13sp",
            color=(0.98, 0.92, 0.72, 1.0),
            size_hint=(0.46, None), height=72,
            pos_hint={"center_x": 0.52, "top": 0.83},
            halign="center", valign="top",
        )
        self.toast_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.hud_layer.add_widget(self.toast_lbl)

        # Active search progress bar
        self.search_bar = StatusBar("ОБЫСК...", (0.94, 0.72, 0.24, 0.95), size_hint=(None, None), size=(200, 24), pos_hint={"center_x": 0.5, "y": 0.24})
        self.search_bar.opacity = 0.0
        self.hud_layer.add_widget(self.search_bar)

        # --- Top-right: Utility buttons (Backpack, Zoom, Pause) ---
        top_r = BoxLayout(
            orientation="horizontal", spacing=6,
            size_hint=(None, None), size=(214, 46),
            pos_hint={"right": 0.985, "top": 0.98},
        )
        self.btn_inv = TactileButton(
            text="РЮКЗАК", is_circle=False, font_size_sp=11,
            bg_color=[0.16, 0.19, 0.16, 0.82], border_color=[0.84, 0.68, 0.36, 0.78],
            on_press=self.toggle_inventory,
        )
        self.btn_zoom = TactileButton(
            text="±", is_circle=False, font_size_sp=16, size_hint_x=0.52,
            bg_color=[0.14, 0.16, 0.18, 0.78], border_color=[0.66, 0.72, 0.76, 0.68],
            on_press=lambda: self.renderer.cycle_zoom(),
        )
        self.btn_pause = TactileButton(
            text="II", is_circle=False, font_size_sp=14, size_hint_x=0.52,
            bg_color=[0.18, 0.14, 0.14, 0.80], border_color=[0.86, 0.58, 0.42, 0.75],
            on_press=self._on_pause_btn,
        )
        top_r.add_widget(self.btn_inv)
        top_r.add_widget(self.btn_zoom)
        top_r.add_widget(self.btn_pause)
        self.hud_layer.add_widget(top_r)

        # --- Bottom-left: Virtual Joystick + Sprint/Sneak/Light mini pills ---
        self.joystick = VirtualJoystick(
            size_hint=(None, None), size=(158, 158),
            pos_hint={"x": 0.025, "y": 0.045},
        )
        self.hud_layer.add_widget(self.joystick)

        left_utils = BoxLayout(
            orientation="horizontal", spacing=6,
            size_hint=(None, None), size=(162, 36),
            pos_hint={"x": 0.025, "y": 0.34},
        )
        self.btn_sneak = TactileButton(
            text="ТИХО", is_circle=False, font_size_sp=10,
            bg_color=[0.12, 0.16, 0.15, 0.72], border_color=[0.52, 0.74, 0.68, 0.68],
            on_press=lambda: self.sim.toggle_sneak(),
        )
        self.btn_light = TactileButton(
            text="СВЕТ", is_circle=False, font_size_sp=10,
            bg_color=[0.26, 0.22, 0.10, 0.78], border_color=[0.96, 0.82, 0.38, 0.80],
            on_press=lambda: self.sim.toggle_flashlight(),
        )
        left_utils.add_widget(self.btn_sneak)
        left_utils.add_widget(self.btn_light)
        self.hud_layer.add_widget(left_utils)

        # --- Bottom-right: Combat & Action buttons ---
        self.btn_attack = TactileButton(
            text="УДАР", subtext="БИТА", is_circle=True, font_size_sp=17,
            size_hint=(None, None), size=(116, 116),
            pos_hint={"right": 0.975, "y": 0.055},
            bg_color=[0.62, 0.16, 0.14, 0.82], border_color=[0.98, 0.68, 0.44, 0.92],
            on_press=self._attack_down, on_release=self._attack_up,
        )
        self.hud_layer.add_widget(self.btn_attack)

        self.btn_interact = TactileButton(
            text="ДЕЙСТВИЕ", subtext="", is_circle=False, font_size_sp=11,
            size_hint=(None, None), size=(136, 48),
            pos_hint={"right": 0.83, "y": 0.07},
            bg_color=[0.18, 0.34, 0.22, 0.84], border_color=[0.54, 0.92, 0.58, 0.88],
            on_press=lambda: self.sim.trigger_interact(),
        )
        self.hud_layer.add_widget(self.btn_interact)

        self.btn_weapon = TactileButton(
            text="ОРУЖИЕ", subtext="", is_circle=True, font_size_sp=10,
            size_hint=(None, None), size=(82, 82),
            pos_hint={"right": 0.842, "y": 0.20},
            bg_color=[0.18, 0.20, 0.24, 0.84], border_color=[0.84, 0.72, 0.40, 0.84],
            on_press=lambda: self.sim.switch_weapon(),
        )
        self.hud_layer.add_widget(self.btn_weapon)

        self.btn_reload = TactileButton(
            text="ПЕРЕЗ.", subtext="R", is_circle=True, font_size_sp=10,
            size_hint=(None, None), size=(62, 62),
            pos_hint={"right": 0.97, "y": 0.29},
            bg_color=[0.20, 0.19, 0.16, 0.82], border_color=[0.90, 0.76, 0.36, 0.78],
            on_press=lambda: self.sim.reload_weapon(),
        )
        self.hud_layer.add_widget(self.btn_reload)

        # Quick-heal bandage button near right cluster
        self.btn_heal = TactileButton(
            text="БИНТ", subtext="2", is_circle=False, font_size_sp=10,
            size_hint=(None, None), size=(68, 40),
            pos_hint={"right": 0.845, "y": 0.36},
            bg_color=[0.28, 0.14, 0.14, 0.80], border_color=[0.92, 0.42, 0.38, 0.78],
            on_press=self._quick_heal,
        )
        self.hud_layer.add_widget(self.btn_heal)

        # Subtle weapon indicator pill bottom-center
        self.weapon_pill = Label(
            text="", font_name="BoldUI", font_size="12sp",
            color=(0.95, 0.86, 0.62, 0.94),
            size_hint=(None, None), size=(240, 26),
            pos_hint={"center_x": 0.5, "y": 0.02},
            halign="center", valign="middle",
        )
        self.hud_layer.add_widget(self.weapon_pill)

        self.add_widget(self.hud_layer)

    def _build_title_overlay(self):
        self.title_layer = FloatLayout(size_hint=(1, 1))
        # Dark translucent vignette panel
        bg = Widget(size_hint=(1, 1))
        with bg.canvas:
            Color(0.04, 0.05, 0.05, 0.44)
            self._title_bg_rect = Rectangle(pos=bg.pos, size=bg.size)
        bg.bind(pos=lambda w, p: setattr(self._title_bg_rect, "pos", p),
                size=lambda w, s: setattr(self._title_bg_rect, "size", s))
        self.title_layer.add_widget(bg)

        title = Label(
            text="МЁРТВЫЙ КВАРТАЛ", font_name="BoldUI", font_size="44sp",
            color=(0.96, 0.91, 0.80, 1.0),
            size_hint=(0.9, None), height=74,
            pos_hint={"center_x": 0.5, "center_y": 0.68},
            halign="center", valign="middle",
        )
        sub = Label(
            text="3D ВЫЖИВАНИЕ В СТИЛЕ ZOMBOID", font_name="BoldUI", font_size="15sp",
            color=(0.92, 0.66, 0.30, 0.96),
            size_hint=(0.9, None), height=34,
            pos_hint={"center_x": 0.5, "center_y": 0.57},
            halign="center", valign="middle",
        )
        self.best_lbl = Label(
            text="РЕКОРД: ДЕНЬ 1 • 0 УБИЙСТВ", font_name="RegUI", font_size="13sp",
            color=(0.82, 0.82, 0.76, 0.90),
            size_hint=(0.9, None), height=28,
            pos_hint={"center_x": 0.5, "center_y": 0.49},
            halign="center", valign="middle",
        )
        play_btn = TactileButton(
            text="ИГРАТЬ", is_circle=False, font_size_sp=22,
            size_hint=(None, None), size=(250, 68),
            pos_hint={"center_x": 0.5, "center_y": 0.33},
            bg_color=[0.66, 0.18, 0.14, 0.92], border_color=[0.98, 0.76, 0.42, 0.96],
            on_press=self._start_game,
        )
        hint = Label(
            text="Левый стик — движение  •  Правые кнопки — удар, обыск, двери, фонарь",
            font_name="RegUI", font_size="12sp", color=(0.78, 0.80, 0.74, 0.80),
            size_hint=(0.9, None), height=28,
            pos_hint={"center_x": 0.5, "y": 0.05},
            halign="center", valign="middle",
        )
        for w in (title, sub, self.best_lbl, play_btn, hint):
            self.title_layer.add_widget(w)
        self.add_widget(self.title_layer)

    def _build_inventory_modal(self):
        self.inv_layer = FloatLayout(size_hint=(1, 1))
        dim = Widget(size_hint=(1, 1))
        with dim.canvas:
            Color(0.03, 0.04, 0.04, 0.72)
            self._inv_dim = Rectangle(pos=dim.pos, size=dim.size)
        dim.bind(pos=lambda w, p: setattr(self._inv_dim, "pos", p),
                 size=lambda w, s: setattr(self._inv_dim, "size", s))
        self.inv_layer.add_widget(dim)

        panel = FloatLayout(size_hint=(0.74, 0.78), pos_hint={"center_x": 0.5, "center_y": 0.5})
        with panel.canvas.before:
            Color(0.10, 0.12, 0.11, 0.96)
            self._inv_pbg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[14])
            Color(0.84, 0.66, 0.34, 0.82)
            self._inv_pline = Line(rounded_rectangle=(0, 0, 100, 100, 14), width=1.8)
        panel.bind(pos=self._sync_inv_bg, size=self._sync_inv_bg)

        header = Label(
            text="РЮКЗАК И СНАРЯЖЕНИЕ", font_name="BoldUI", font_size="18sp",
            color=(0.96, 0.86, 0.62, 1.0), size_hint=(0.7, None), height=40,
            pos_hint={"x": 0.04, "top": 0.96}, halign="left", valign="middle",
        )
        header.bind(size=lambda w, s: setattr(w, "text_size", s))
        panel.add_widget(header)

        close_btn = TactileButton(
            text="ЗАКРЫТЬ", is_circle=False, font_size_sp=12,
            size_hint=(None, None), size=(110, 38),
            pos_hint={"right": 0.97, "top": 0.96},
            bg_color=[0.46, 0.16, 0.14, 0.9], border_color=[0.94, 0.64, 0.44, 0.85],
            on_press=self.toggle_inventory,
        )
        panel.add_widget(close_btn)

        # Consumables + Materials grid
        self.inv_grid = GridLayout(cols=2, spacing=8, size_hint=(0.56, 0.72), pos_hint={"x": 0.04, "y": 0.08})
        panel.add_widget(self.inv_grid)

        # Weapons list on right
        self.weap_box = BoxLayout(orientation="vertical", spacing=8, size_hint=(0.32, 0.72), pos_hint={"right": 0.96, "y": 0.08})
        panel.add_widget(self.weap_box)

        self.inv_layer.add_widget(panel)
        self.add_widget(self.inv_layer)

    def _build_pause_overlay(self):
        self.pause_layer = FloatLayout(size_hint=(1, 1))
        dim = Widget(size_hint=(1, 1))
        with dim.canvas:
            Color(0.03, 0.04, 0.04, 0.68)
            self._pause_dim = Rectangle(pos=dim.pos, size=dim.size)
        dim.bind(pos=lambda w, p: setattr(self._pause_dim, "pos", p),
                 size=lambda w, s: setattr(self._pause_dim, "size", s))
        self.pause_layer.add_widget(dim)

        lbl = Label(
            text="ПАУЗА", font_name="BoldUI", font_size="34sp",
            color=(0.96, 0.90, 0.76, 1.0), pos_hint={"center_x": 0.5, "center_y": 0.68},
            size_hint=(0.6, None), height=56,
        )
        resume = TactileButton(
            text="ПРОДОЛЖИТЬ", is_circle=False, font_size_sp=16,
            size_hint=(None, None), size=(230, 56),
            pos_hint={"center_x": 0.5, "center_y": 0.50},
            bg_color=[0.18, 0.42, 0.24, 0.92], border_color=[0.62, 0.92, 0.62, 0.90],
            on_press=self._resume_game,
        )
        restart = TactileButton(
            text="ЗАНОВО", is_circle=False, font_size_sp=15,
            size_hint=(None, None), size=(230, 52),
            pos_hint={"center_x": 0.5, "center_y": 0.36},
            bg_color=[0.42, 0.22, 0.14, 0.92], border_color=[0.94, 0.66, 0.38, 0.85],
            on_press=self._start_game,
        )
        for w in (lbl, resume, restart):
            self.pause_layer.add_widget(w)
        self.add_widget(self.pause_layer)

    def _build_gameover_overlay(self):
        self.over_layer = FloatLayout(size_hint=(1, 1))
        dim = Widget(size_hint=(1, 1))
        with dim.canvas:
            Color(0.14, 0.03, 0.03, 0.76)
            self._over_dim = Rectangle(pos=dim.pos, size=dim.size)
        dim.bind(pos=lambda w, p: setattr(self._over_dim, "pos", p),
                 size=lambda w, s: setattr(self._over_dim, "size", s))
        self.over_layer.add_widget(dim)

        lbl = Label(
            text="ВЫ ПОГИБЛИ", font_name="BoldUI", font_size="40sp",
            color=(0.96, 0.30, 0.26, 1.0), pos_hint={"center_x": 0.5, "center_y": 0.70},
            size_hint=(0.8, None), height=64,
        )
        self.over_stats = Label(
            text="", font_name="BoldUI", font_size="16sp",
            color=(0.94, 0.88, 0.76, 1.0), pos_hint={"center_x": 0.5, "center_y": 0.54},
            size_hint=(0.8, None), height=88, halign="center", valign="middle",
        )
        retry = TactileButton(
            text="СНОВА В БОЙ", is_circle=False, font_size_sp=18,
            size_hint=(None, None), size=(250, 62),
            pos_hint={"center_x": 0.5, "center_y": 0.32},
            bg_color=[0.66, 0.18, 0.14, 0.94], border_color=[0.98, 0.74, 0.40, 0.96],
            on_press=self._start_game,
        )
        for w in (lbl, self.over_stats, retry):
            self.over_layer.add_widget(w)
        self.add_widget(self.over_layer)

    def _sync_clock_bg(self, w, _):
        self._clock_rect.pos = w.pos
        self._clock_rect.size = w.size
        self._clock_line.rounded_rectangle = (w.x + 1, w.y + 1, w.width - 2, w.height - 2, 8)

    def _sync_inv_bg(self, w, _):
        self._inv_pbg.pos = w.pos
        self._inv_pbg.size = w.size
        self._inv_pline.rounded_rectangle = (w.x + 1, w.y + 1, w.width - 2, w.height - 2, 14)

    def _start_game(self):
        self.inv_open = False
        self.sim.start_game()
        self.sync_visibility()

    def _on_pause_btn(self):
        self.inv_open = False
        self.sim.toggle_pause()
        self.sync_visibility()

    def _resume_game(self):
        self.sim.mode = "playing"
        self.sync_visibility()

    def _attack_down(self):
        self.sim.attack_hold = True
        self.sim.trigger_attack()

    def _attack_up(self):
        self.sim.attack_hold = False

    def _quick_heal(self):
        p = self.sim.player
        if p.inventory.get("bandage", 0) > 0:
            self.sim.use_item("bandage")
        elif p.inventory.get("medkit", 0) > 0:
            self.sim.use_item("medkit")
        else:
            self.sim.toast("Нет бинтов и аптечек!", (0.94, 0.46, 0.36, 1.0), 1.4)

    def toggle_inventory(self):
        if self.sim.mode != "playing" and not self.inv_open:
            return
        self.inv_open = not self.inv_open
        if self.inv_open:
            self.refresh_inventory()
        self.sync_visibility()

    def refresh_inventory(self):
        p = self.sim.player
        self.inv_grid.clear_widgets()
        for item_id in ("food", "water", "bandage", "medkit", "planks", "ammo_9mm", "ammo_shells"):
            spec = ITEMS[item_id]
            qty = p.inventory.get(item_id, 0)
            usable = spec["kind"] == "consumable" and qty > 0
            btn = TactileButton(
                text=f"{spec['name']}  ×{qty}",
                subtext="Нажми чтобы использовать" if usable else ("Материал" if spec["kind"] == "material" else ("Патроны" if spec["kind"] == "ammo" else "Пусто")),
                is_circle=False, font_size_sp=12,
                bg_color=[0.18, 0.28, 0.20, 0.90] if usable else [0.14, 0.15, 0.16, 0.72],
                border_color=[0.56, 0.88, 0.56, 0.82] if usable else [0.42, 0.42, 0.40, 0.45],
                on_press=(lambda iid=item_id: (self.sim.use_item(iid), self.refresh_inventory())) if usable else None,
            )
            self.inv_grid.add_widget(btn)

        self.weap_box.clear_widgets()
        for wid in WEAPON_ORDER:
            if wid not in p.owned_weapons:
                continue
            w = WEAPONS[wid]
            eq = (p.equipped == wid)
            sub = "В РУКАХ" if eq else ("Нажми: выбрать")
            if w["kind"] == "ranged":
                sub = f"{p.mag.get(wid, 0)}/{w['mag_size']}  •  запас {p.inventory.get(w['ammo_type'], 0)}"
            btn = TactileButton(
                text=w["name"], subtext=sub, is_circle=False, font_size_sp=13,
                bg_color=[0.44, 0.24, 0.14, 0.94] if eq else [0.16, 0.18, 0.20, 0.84],
                border_color=[0.98, 0.76, 0.36, 0.96] if eq else [0.58, 0.56, 0.48, 0.60],
                on_press=lambda wd=wid: (self.sim.switch_weapon(wd), self.refresh_inventory()),
            )
            self.weap_box.add_widget(btn)

    def sync_visibility(self):
        m = self.sim.mode
        self.title_layer.opacity = 1.0 if m == "title" else 0.0
        self.title_layer.disabled = (m != "title")

        show_hud = (m == "playing") and not self.inv_open
        self.hud_layer.opacity = 1.0 if show_hud else 0.0
        self.hud_layer.disabled = not show_hud

        self.inv_layer.opacity = 1.0 if (self.inv_open and m == "playing") else 0.0
        self.inv_layer.disabled = not (self.inv_open and m == "playing")

        self.pause_layer.opacity = 1.0 if m == "paused" else 0.0
        self.pause_layer.disabled = (m != "paused")

        self.over_layer.opacity = 1.0 if m == "gameover" else 0.0
        self.over_layer.disabled = (m != "gameover")

        if m == "title":
            self.best_lbl.text = f"РЕКОРД: ДЕНЬ {self.sim.best_days}  •  {self.sim.best_kills} УБИЙСТВ"
        elif m == "gameover":
            self.over_stats.text = (
                f"Дней прожито: {self.sim.day}\n"
                f"Зомби уничтожено: {self.sim.kills}\n"
                f"Обыскано точек: {self.sim.looted_count}\n"
                f"Лучший рекорд: День {self.sim.best_days} • {self.sim.best_kills} убийств"
            )

    def update(self):
        sim = self.sim
        self.sync_visibility()
        if sim.mode != "playing" or self.inv_open:
            return
        p = sim.player

        self.bar_hp.set_value(p.hp / p.max_hp)
        self.bar_stam.set_value(p.stamina / p.max_stamina)
        self.bar_food.set_value(p.hunger / 100.0)
        self.bar_water.set_value(p.thirst / 100.0)
        self.bleed_lbl.opacity = 1.0 if p.bleeding > 0 else 0.0

        self.clock_lbl.text = f"ДЕНЬ {sim.day} • {sim.clock_string()}  |  ☠ {sim.kills}"
        b = sim.world.building_at(p.x, p.z)
        self.loc_lbl.text = b.name if b else ("УЛИЦА • НОЧЬ" if sim.night_factor() > 0.55 else "УЛИЦА")

        if sim.toasts:
            self.toast_lbl.text = "\n".join(t[0] for t in reversed(sim.toasts))
        else:
            self.toast_lbl.text = ""

        # Equipped weapon status
        w = WEAPONS[p.equipped]
        if w["kind"] == "ranged":
            ammo_s = f"{p.mag.get(p.equipped, 0)}/{w['mag_size']} (+{p.inventory.get(w['ammo_type'], 0)})"
            self.btn_attack.text = "ОГОНЬ"
            self.btn_attack.subtext = ammo_s
            self.btn_reload.opacity = 1.0
            self.btn_reload.disabled = False
            self.weapon_pill.text = f"{w['name']}  •  {ammo_s}"
        else:
            self.btn_attack.text = "УДАР"
            self.btn_attack.subtext = w["short"]
            self.btn_reload.opacity = 0.28
            self.btn_reload.disabled = True
            self.weapon_pill.text = f"{w['name']}  •  Доски: {p.inventory.get('planks', 0)}"

        self.btn_weapon.subtext = w["short"]
        med_cnt = p.inventory.get("bandage", 0) + p.inventory.get("medkit", 0)
        self.btn_heal.subtext = str(med_cnt)

        # Sneak & Flashlight visual toggle feedback
        self.btn_sneak.bg_color = [0.22, 0.44, 0.36, 0.90] if p.sneaking else [0.12, 0.16, 0.15, 0.72]
        self.btn_light.bg_color = [0.56, 0.46, 0.14, 0.90] if p.flashlight else [0.14, 0.14, 0.14, 0.68]

        # Contextual interact button
        if sim.interact_target is not None:
            kind, _, label = sim.interact_target
            self.btn_interact.opacity = 1.0
            self.btn_interact.disabled = False
            if kind == "loot":
                self.btn_interact.text = "ОБЫСКАТЬ"
                self.btn_interact.subtext = label.replace("ОБЫСКАТЬ: ", "")[:14]
                self.btn_interact.bg_color = [0.18, 0.42, 0.22, 0.92]
            elif kind == "barricade":
                self.btn_interact.text = "БАРРИКАДА"
                self.btn_interact.subtext = "+1 доска"
                self.btn_interact.bg_color = [0.48, 0.34, 0.14, 0.92]
            else:
                self.btn_interact.text = "ДВЕРЬ"
                self.btn_interact.subtext = label.replace(" ДВЕРЬ", "")
                self.btn_interact.bg_color = [0.22, 0.30, 0.44, 0.90]
        else:
            self.btn_interact.opacity = 0.62
            self.btn_interact.disabled = True
            self.btn_interact.text = "ДЕЙСТВИЕ"
            self.btn_interact.subtext = ""
            self.btn_interact.bg_color = [0.12, 0.14, 0.13, 0.65]

        # Loot search bar
        if p.searching_spot is not None:
            self.search_bar.opacity = 1.0
            self.search_bar.set_value(p.search_progress)
        else:
            self.search_bar.opacity = 0.0

        self.minimap.redraw()
