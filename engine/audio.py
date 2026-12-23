"""Audio manager wrapping bundled procedural WAV SFX via Kivy SoundLoader."""

import os
import time


class SoundManager:
    SOUND_NAMES = (
        "hit_bat", "hit_axe", "swing", "gun_pistol", "gun_shotgun",
        "reload", "empty", "zombie_groan", "zombie_die", "player_hurt",
        "loot", "door", "barricade", "use_item",
    )

    def __init__(self, sounds_dir=None):
        self.muted = False
        self._sounds = {}
        self._last_play = {}
        if sounds_dir is None:
            base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            sounds_dir = os.path.join(base, "assets", "sounds")
        self._sounds_dir = sounds_dir
        self._loaded = False

    def load(self):
        if self._loaded:
            return
        self._loaded = True
        try:
            from kivy.core.audio import SoundLoader
            for name in self.SOUND_NAMES:
                path = os.path.join(self._sounds_dir, f"{name}.wav")
                if os.path.exists(path):
                    snd = SoundLoader.load(path)
                    if snd:
                        self._sounds[name] = snd
        except Exception:
            # Safe fallback on headless environments without audio device
            self._sounds = {}

    def play(self, name, volume=0.75, cooldown=0.06):
        if self.muted:
            return
        now = time.monotonic()
        if now - self._last_play.get(name, 0.0) < cooldown:
            return
        self._last_play[name] = now
        snd = self._sounds.get(name)
        if snd is None:
            return
        try:
            snd.stop()
            snd.volume = max(0.0, min(1.0, volume))
            snd.play()
        except Exception:
            pass
