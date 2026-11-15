"""Typewriter blip: a short beep while a character's line is being typed out.

The clips live in assets/sounds/blip_sounds/blip_sounds/ as blip_<Speaker>_0/1/2.wav. Each speaker has its
own three pitches; one is picked at random per blip with a small speed wobble. Speakers without clips
(or a missing folder) fall back to Narrator, and everything fails silently so dialogue never breaks.
"""
import os
import random

import arcade

BLIP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sounds", "blip_sounds", "blip_sounds")
SPEAKERS = ("Sean", "Jayvee", "Joshua", "Xue Xian", "Narrator")      # one set of clips each
VARIANTS = 3
EVERY = 2            # one blip per this many typed characters
VOLUME = 0.35

_clips = {}


def _load(speaker: str):
    if speaker not in _clips:
        clips = []
        for i in range(VARIANTS):
            try:
                clips.append(arcade.load_sound(os.path.join(BLIP_DIR, f"blip_{speaker}_{i}.wav")))
            except Exception:
                pass
        _clips[speaker] = clips
    return _clips[speaker]


def blip(speaker: str):
    clips = _load(speaker) or _load("Narrator")
    if not clips:
        return
    try:
        arcade.play_sound(random.choice(clips), volume=VOLUME, speed=random.uniform(0.96, 1.04))
    except Exception:
        pass


def tick(speaker: str, line: str, old: int, new: int):
    """Call as the typewriter moves from `old` to `new` visible characters of `line`."""
    for n in range(old + 1, new + 1):
        if n % EVERY == 0 and line[n - 1] not in " \n":
            blip(speaker)
