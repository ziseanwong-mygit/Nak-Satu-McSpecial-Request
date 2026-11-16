"""
Talk blips shared by every scene's dialogue box, so characters sound the same everywhere.
Plays the group's blip set (assets/sounds/blip_sounds/blip_<Speaker>_0..2.wav, made by Sean's part3 synth)
with the same rules as Sean's part3/core/dialogue.py: one blip per 2 typed characters, letters and digits
only, a random one of the speaker's 3 variants, +-6% pitch wobble, volume 0.35 x 0.9, and a 0.12 s pause
after . , ! ?

Use in a typewriter:
    blips = TalkBlips()
    blips.start()                                   # when a new line starts
    pause = blips.typed(speaker, line, shown)       # each update, after advancing `shown`; wait `pause` s

Pick the audio driver the way main.py does: on Josh's laptop the blips are silent on XAudio2.
"""

import os
import random

import arcade

BLIP_DIR = os.path.join(os.path.dirname(__file__), "assets", "sounds", "blip_sounds")
EVERY_N_CHARS = 2
PITCH_JITTER = 0.06
VOLUME = 0.9 * 0.35         # Sean's master volume x his blip bus
PUNCT_PAUSE = 0.12


class TalkBlips:
    """Plays the talk blips for a dialogue box. The module description above shows how to use it."""
    def __init__(self):
        """No sounds are loaded yet: each speaker's set loads the first time they talk."""
        self.banks = {}         # speaker -> their loaded blip variants ([] if the files are missing)
        self.start()

    def start(self):
        """Call when a new line starts typing."""
        self.last = 0
        self.paused_at = -1

    def bank(self, speaker):
        """The speaker's 3 blip sounds, loaded once and kept. An empty list if their files are missing, so the
        game stays silent instead of crashing."""
        if speaker not in self.banks:
            try:
                self.banks[speaker] = [arcade.load_sound(os.path.join(BLIP_DIR, f"blip_{speaker}_{i}.wav"))
                                       for i in range(3)]
            except Exception:
                self.banks[speaker] = []
        return self.banks[speaker]

    def play(self, speaker):
        """Plays one of the speaker's blips at random, slightly higher or lower each time (skipped if missing)."""
        bank = self.bank(speaker)
        if not bank:
            return
        try:
            arcade.play_sound(random.choice(bank), volume=VOLUME, speed=1 + random.uniform(-PITCH_JITTER, PITCH_JITTER))
        except Exception:
            pass

    def typed(self, speaker, line, shown, on_blip=None):
        """After the typewriter has shown `shown` characters of `line`: blips if due, and returns how many
        seconds to pause (after punctuation, else 0). on_blip replaces playing, e.g. for a test."""
        n = int(shown)
        if n - self.last >= EVERY_N_CHARS:
            if line[n - 1].isalnum():
                (on_blip or self.play)(speaker)
            self.last = n
        if 0 < n < len(line) and line[n - 1] in ".,!?" and n != self.paused_at:
            self.paused_at = n
            return PUNCT_PAUSE
        return 0.0
