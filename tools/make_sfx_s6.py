"""S6 Burger Architect sounds (numpy, procedural stand-ins like tools/make_sfx.py).

python tools/make_sfx_s6.py     -> assets/sounds/<name>.wav

food_squish_sound   required by docs/08: soft wet squish when an ingredient lands on the stack
sauce_squirt        bottle squeeze: a gurgling squirt (looped while the sauce flows)
drumroll            Jayvee drums on the table (distraction event)
music_s6_intro      intro + how-to card: warm, curious (104 bpm)
music_s6_build      the stacking game: bouncy, focused, a bit tense (126 bpm)
"""
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import make_sfx as M                         # reuse the helpers (noise, filters, tone, song, drums)
from make_sfx import SR, OUT, t, noise, lowpass, bandpass, decay, env, norm, midi, tone, kick, snare, hat, shaker, song, chord_notes
from part3.core import synth


def food_squish():
    """A wet 'splotch': low thud + filtered noise burst with a falling pitch wobble."""
    sec = 0.32
    tt = t(sec)
    body = np.sin(2 * np.pi * np.cumsum(np.linspace(180, 70, len(tt))) / SR) * decay(sec, 12)
    wet = bandpass(noise(sec), 0.02, 0.15) * decay(sec, 9) * (1 + 0.6 * np.sin(2 * np.pi * 38 * tt))
    return norm(body * 0.8 + wet * 1.2)


def sauce_squirt():
    """Squeeze bottle: airy hiss + bubbly gurgle pops, 0.7 s (the scene loops/retriggers it)."""
    sec = 0.7
    tt = t(sec)
    hiss = bandpass(noise(sec), 0.08, 0.35) * 0.35
    gurgle = M.pops(sec, 28, 0.35, 0.9) * 0.9
    tone_ = np.sin(2 * np.pi * (220 + 60 * np.sin(2 * np.pi * 7 * tt)) * tt) * 0.25
    return norm((hiss + gurgle + tone_) * env(len(tt), 0.03, 0.12))


def drumroll():
    """Fingers drumming on a table: 14 quick knocks getting louder, then a thump."""
    out = np.zeros(int(SR * 1.1))
    for i in range(14):
        k = lowpass(noise(0.06), 0.12) * decay(0.06, 50) + np.sin(2 * np.pi * 240 * t(0.06)) * decay(0.06, 60) * 0.5
        a = int(SR * i * 0.055)
        out[a:a + len(k)] += k * (0.35 + i * 0.045)
    a = int(SR * 0.8)
    th = kick() * 0.9
    out[a:a + len(th)] += th[:len(out) - a]
    return norm(out)


def music_s6_intro():
    """Before the build: warm and curious (104 bpm). Cmaj7 Am7 Dm7 G7, plucky keys, soft bass."""
    bpm, parts = 104, []
    prog = [(48, "maj7"), (45, "m7"), (50, "m7"), (43, "7")] * 2
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for hit in (0, 1, 2.5, 3):
            for n in chord_notes(root + 12, kind):
                parts.append((b0 + hit, tone(midi(n), 0.5, "keys", 0.17)))
        for i, step in enumerate((0, 7, 12, 10)):
            parts.append((b0 + i, tone(midi(root - 12 + step), 0.5, "bass", 0.5)))
        for e in range(8):
            parts.append((b0 + e * 0.5, shaker()))
    melody = [76, None, 79, 77, 76, 74, None, 72, 74, 76, 77, None, 79, 77, 74, None]
    for i, n in enumerate(melody):
        if n:
            parts.append((i * 2, tone(midi(n), 0.7, "keys", 0.3)))
    return song(bpm, len(prog), parts)


def music_s6_build():
    """While stacking: bouncy and focused (126 bpm). Dm Bb F C, staccato lead, tick-tock hats."""
    bpm, parts = 126, []
    prog = [(50, "m"), (46, "maj"), (53, "maj"), (48, "maj")] * 2
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for e in range(8):
            parts.append((b0 + e * 0.5, tone(midi(root - 24 + (7 if e % 4 == 2 else 0)), 0.25, "bass", 0.6)))
        notes = chord_notes(root, kind)
        for e in (0, 1.5, 3):
            for n in notes:
                parts.append((b0 + e, tone(midi(n + 12), 0.3, "keys", 0.14)))
        for q in range(4):
            parts.append((b0 + q, kick() * (0.75 if q % 2 == 0 else 0.4)))
            if q % 2:
                parts.append((b0 + q, snare() * 0.7))
        for e in range(8):
            parts.append((b0 + e * 0.5 + 0.25, hat()))
    hook = [74, 77, 81, 79, 77, 74, 72, 74, 77, 79, 81, 84, 81, 79, 77, 76]
    for i, n in enumerate(hook):
        parts.append((i * 2, tone(midi(n), 0.3, "lead", 0.2)))
        parts.append((i * 2 + 0.75, tone(midi(n + 12), 0.18, "lead", 0.08)))
    return song(bpm, len(prog), parts)


SOUNDS = {
    "food_squish_sound": food_squish, "sauce_squirt": sauce_squirt, "drumroll": drumroll,
    "music_s6_intro": music_s6_intro, "music_s6_build": music_s6_build,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    from make_music import OWNED            # newer, longer versions live in make_music.py
    for name, fn in SOUNDS.items():
        if name in OWNED:
            continue
        synth.write_wav(OUT / f"{name}.wav", fn())
        print("wrote", name)


if __name__ == "__main__":
    main()
