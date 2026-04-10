"""
audio_manager.py
================
Frontend Module 4 — Audio & SFX Manager
Generates and plays procedural sound effects using pygame.sndarray.
No external audio files required — all sounds are synthesised at runtime.
Compatible with Python 3.10.11
"""

from __future__ import annotations

import math
import array
import random
from typing import Optional

import pygame


SAMPLE_RATE = 22050   # Hz
CHANNELS    = 1


def _sine_wave(freq: float, duration: float, amplitude: int = 8000, fade: bool = True) -> array.array:
    """Generate a mono 16-bit PCM sine wave."""
    n_samples = int(SAMPLE_RATE * duration)
    buf = array.array("h", [0] * n_samples)
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        val = amplitude * math.sin(2 * math.pi * freq * t)
        if fade:
            env = 1.0 - (i / n_samples)   # linear fade-out
            val *= env
        buf[i] = int(val)
    return buf


def _noise_burst(duration: float, amplitude: int = 4000) -> array.array:
    """White noise burst."""
    n_samples = int(SAMPLE_RATE * duration)
    buf = array.array("h", [0] * n_samples)
    for i in range(n_samples):
        env = 1.0 - (i / n_samples)
        buf[i] = int(random.randint(-amplitude, amplitude) * env)
    return buf


def _chord(freqs: list[float], duration: float, amplitude: int = 5000) -> array.array:
    n_samples = int(SAMPLE_RATE * duration)
    buf = array.array("h", [0] * n_samples)
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        env = 1.0 - (i / n_samples)
        sample = sum(math.sin(2 * math.pi * f * t) for f in freqs)
        buf[i] = int((amplitude / len(freqs)) * sample * env)
    return buf


def _buf_to_sound(buf: array.array) -> pygame.sndarray.make_sound:
    import numpy as np
    data = np.array(buf, dtype=np.int16)
    if CHANNELS == 1:
        data = np.column_stack([data, data])   # stereo
    return pygame.sndarray.make_sound(data)


class AudioManager:
    """
    Manages all game sound effects.
    Sounds are synthesised once at startup to avoid file dependencies.
    """

    def __init__(self) -> None:
        self._enabled   = True
        self._sounds: dict[str, Optional[pygame.mixer.Sound]] = {}
        self._init_mixer()
        self._build_sounds()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def play(self, name: str, volume: float = 0.6) -> None:
        if not self._enabled:
            return
        snd = self._sounds.get(name)
        if snd:
            snd.set_volume(volume)
            snd.play()

    def toggle(self) -> bool:
        self._enabled = not self._enabled
        return self._enabled

    @property
    def enabled(self) -> bool:
        return self._enabled

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def _init_mixer(self) -> None:
        try:
            pygame.mixer.pre_init(SAMPLE_RATE, -16, 2, 512)
            pygame.mixer.init()
        except pygame.error:
            self._enabled = False

    def _build_sounds(self) -> None:
        if not self._enabled:
            return
        try:
            import numpy as np
            # step — soft tick
            self._sounds["step"] = _buf_to_sound(_sine_wave(440, 0.05, amplitude=3000))
            # wall_hit — buzz
            self._sounds["wall"]  = _buf_to_sound(_noise_burst(0.06, amplitude=5000))
            # level_clear — ascending chord
            self._sounds["clear"] = _buf_to_sound(_chord([523, 659, 784], 0.5))
            # game_over — descending
            self._sounds["over"]  = _buf_to_sound(_chord([392, 330, 262], 0.6, amplitude=4000))
            # hint — short bleep
            self._sounds["hint"]  = _buf_to_sound(_sine_wave(880, 0.08, amplitude=2500))
            # win — triumphant
            self._sounds["win"]   = _buf_to_sound(_chord([523, 659, 784, 1047], 0.8))
        except Exception:
            self._enabled = False
