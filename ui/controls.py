"""Multitouch mobile controls: Virtual Joystick and tactile circular action buttons."""

import math
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.uix.label import Label
from kivy.uix.widget import Widget


class VirtualJoystick(Widget):
    """Smooth multitouch virtual thumbstick outputting normalized (vec_x, vec_y) in [-1, 1]."""

    vec_x = NumericProperty(0.0)
    vec_y = NumericProperty(0.0)
    active = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._touch_uid = None
        self._origin = (0.0, 0.0)
        self._knob = (0.0, 0.0)
        self.bind(pos=self._redraw, size=self._redraw, active=self._redraw)

    def _base_center(self):
        return (self.x + self.width * 0.5, self.y + self.height * 0.5)

    def _max_radius(self):
        return min(self.width, self.height) * 0.40

    def _redraw(self, *_):
        self.canvas.clear()
        cx, cy = self._origin if self.active else self._base_center()
        r = self._max_radius()
        kx, ky = self._knob if self.active else (cx, cy)
        kr = r * 0.44

        with self.canvas:
            # Outer soft ring
            Color(0.08, 0.10, 0.09, 0.48 if self.active else 0.30)
            Ellipse(pos=(cx - r, cy - r), size=(r * 2, r * 2))
            Color(0.82, 0.72, 0.48, 0.58 if self.active else 0.32)
            Line(circle=(cx, cy, r), width=1.8)
            # Subtle directional crosshair ticks
            Color(0.82, 0.72, 0.48, 0.24)
            Line(points=[cx - r * 0.78, cy, cx - r * 0.55, cy], width=1.2)
            Line(points=[cx + r * 0.55, cy, cx + r * 0.78, cy], width=1.2)
            Line(points=[cx, cy - r * 0.78, cx, cy - r * 0.55], width=1.2)
            Line(points=[cx, cy + r * 0.55, cx, cy + r * 0.78], width=1.2)
            # Inner thumb knob
            Color(0.92, 0.74, 0.34, 0.72 if self.active else 0.42)
            Ellipse(pos=(kx - kr, ky - kr), size=(kr * 2, kr * 2))
            Color(0.14, 0.12, 0.09, 0.85)
            Line(circle=(kx, ky, kr), width=1.6)

    def on_touch_down(self, touch):
        if self._touch_uid is not None:
            return False
        if self.collide_point(*touch.pos):
            self._touch_uid = touch.uid
            self.active = True
            self._origin = self._base_center()
            self._update_knob(touch.pos)
            touch.grab(self)
            return True
        return False

    def on_touch_move(self, touch):
        if touch.grab_current is self and touch.uid == self._touch_uid:
            self._update_knob(touch.pos)
            return True
        return False

    def on_touch_up(self, touch):
        if touch.grab_current is self and touch.uid == self._touch_uid:
            touch.ungrab(self)
            self._touch_uid = None
            self.active = False
            self.vec_x = 0.0
            self.vec_y = 0.0
            self._redraw()
            return True
        return False

    def _update_knob(self, pos):
        ox, oy = self._origin
        dx = pos[0] - ox
        dy = pos[1] - oy
        r = max(12.0, self._max_radius())
        d = math.hypot(dx, dy)
        if d > r:
            dx = dx / d * r
            dy = dy / d * r
        self._knob = (ox + dx, oy + dy)
        self.vec_x = dx / r
        self.vec_y = dy / r
        self._redraw()


class TactileButton(Widget):
    """Circular or rounded mobile game button with hold/press callbacks & Cyrillic label."""

    text = StringProperty("")
    subtext = StringProperty("")
    bg_color = ListProperty([0.14, 0.16, 0.15, 0.72])
    border_color = ListProperty([0.84, 0.68, 0.36, 0.75])
    text_color = ListProperty([0.96, 0.92, 0.84, 1.0])
    pressed = BooleanProperty(False)
    is_circle = BooleanProperty(True)
    font_size_sp = NumericProperty(14)

    def __init__(self, on_press=None, on_release=None, **kwargs):
        super().__init__(**kwargs)
        self._on_press = on_press
        self._on_release = on_release
        self._touch_uid = None

        self._label = Label(
            text=self.text,
            font_name="BoldUI",
            color=self.text_color,
            halign="center",
            valign="middle",
            markup=False,
        )
        self._sub = Label(
            text=self.subtext,
            font_name="RegUI",
            color=(0.88, 0.82, 0.68, 0.92),
            halign="center",
            valign="middle",
        )
        self.add_widget(self._label)
        self.add_widget(self._sub)

        self.bind(
            pos=self._redraw, size=self._redraw, pressed=self._redraw,
            bg_color=self._redraw, border_color=self._redraw,
            text=self._sync_text, subtext=self._sync_text, text_color=self._sync_text,
            font_size_sp=self._sync_text,
        )
        self._sync_text()

    def _sync_text(self, *_):
        self._label.text = self.text
        self._label.color = self.text_color
        self._label.font_size = f"{self.font_size_sp}sp"
        self._sub.text = self.subtext
        self._sub.font_size = f"{max(9, self.font_size_sp - 4)}sp"
        self._layout_labels()

    def _layout_labels(self):
        if self.subtext:
            self._label.size = (self.width * 0.92, self.height * 0.56)
            self._label.pos = (self.x + self.width * 0.04, self.y + self.height * 0.34)
            self._sub.size = (self.width * 0.92, self.height * 0.32)
            self._sub.pos = (self.x + self.width * 0.04, self.y + self.height * 0.14)
        else:
            self._label.size = self.size
            self._label.pos = self.pos
            self._sub.size = (0, 0)
        self._label.text_size = self._label.size
        self._sub.text_size = self._sub.size

    def _redraw(self, *_):
        self.canvas.before.clear()
        bc = self.bg_color
        ec = self.border_color
        if self.pressed:
            bc = [min(1.0, bc[0] + 0.20), min(1.0, bc[1] + 0.18), min(1.0, bc[2] + 0.12), min(1.0, bc[3] + 0.18)]
            ec = [1.0, 0.92, 0.65, 0.98]

        with self.canvas.before:
            Color(*bc)
            if self.is_circle:
                s = min(self.width, self.height)
                cx = self.x + (self.width - s) * 0.5
                cy = self.y + (self.height - s) * 0.5
                Ellipse(pos=(cx, cy), size=(s, s))
                Color(*ec)
                Line(circle=(cx + s * 0.5, cy + s * 0.5, s * 0.5 - 1.5), width=2.0 if not self.pressed else 2.8)
            else:
                RoundedRectangle(pos=self.pos, size=self.size, radius=[12])
                Color(*ec)
                Line(rounded_rectangle=(self.x + 1, self.y + 1, self.width - 2, self.height - 2, 12), width=1.6)
        self._layout_labels()

    def on_touch_down(self, touch):
        if self.disabled or self.opacity < 0.05:
            return False
        if self.collide_point(*touch.pos):
            self._touch_uid = touch.uid
            self.pressed = True
            touch.grab(self)
            if self._on_press:
                self._on_press()
            return True
        return False

    def on_touch_up(self, touch):
        if touch.grab_current is self and touch.uid == self._touch_uid:
            touch.ungrab(self)
            self._touch_uid = None
            self.pressed = False
            if self._on_release:
                self._on_release()
            return True
        return False
