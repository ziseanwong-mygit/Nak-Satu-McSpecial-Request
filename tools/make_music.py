"""Audio + wow pass 1: longer procedural music, richer ambience beds, stingers and the new SFX.

python tools/make_music.py            writes assets/sounds/<name>.wav for every entry in SOUNDS

Why: the first beds were 4-8 s loops, so the repeat was easy to hear. These are 30-50 s songs
with an A and a B section, and ambience with random events (clinks, beeps, far tray drops),
so nothing obviously repeats during a scene. Same file names, so no scene code changes.
The three adaptive layers (music_calm / mid / tense) are ONE song arranged three ways at the
same tempo and length: audio.set_intensity() crossfades them and they stay in sync.
The older tools (make_sfx*.py) skip every name in OWNED, so re-running them never undoes this.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_sfx as M                                                     # noqa: E402  shared helpers
from make_sfx import (SR, OUT, t, noise, lowpass, highpass, bandpass, decay, env, norm, seamless,  # noqa: E402
                      midi, tone, kick, snare, hat, shaker, song, chord_notes)
from part3.core import synth                                             # noqa: E402

rng = np.random.default_rng(13)


def place(out, a_sec, snd, vol=1.0):
    """Mix snd into out starting at a_sec (clipped at the end)."""
    a = int(SR * a_sec)
    n = max(0, min(len(snd), len(out) - a))
    out[a:a + n] += snd[:n] * vol


# ================================================================ adaptive layers (S3, S4 and the default bed)
# A: Am F C G  (x2)   B: Dm F G E  (x2)  -> 16 bars at 108 bpm = 35.6 s
LAYER_BPM = 108
LAYER_PROG = ([(57, "m"), (53, "maj"), (48, "maj"), (55, "maj")] * 2 +
              [(50, "m"), (53, "maj"), (55, "maj"), (52, "maj")] * 2)
LAYER_TUNE = [76, None, 72, 74, 76, None, 79, 76, 72, None, 69, 71, 72, None, 74, None,   # A
              77, None, 76, 74, 72, None, 74, 76, 79, None, 77, 76, 76, None, 75, None]   # B (2 notes per bar)


def music_layer(level):
    """level 0 = calm, 1 = mid, 2 = tense. Same chords and tune, more energy per level."""
    parts = []
    for bar, (root, kind) in enumerate(LAYER_PROG):
        b0, notes = bar * 4, chord_notes(root + 12, kind)
        # chords: calm = long pads, mid = off-beat comping, tense = short brass stabs
        if level == 0:
            for n in notes:
                parts.append((b0, tone(midi(n), 3.6, "keys", 0.16)))
        elif level == 1:
            for hit in (0, 1.5, 2.5, 3.5):
                for n in notes:
                    parts.append((b0 + hit, tone(midi(n), 0.4, "keys", 0.12)))
        else:
            for hit in (0, 0.75, 2, 2.75):
                for n in notes:
                    parts.append((b0 + hit, tone(midi(n), 0.22, "brass", 0.1)))
        # bass
        if level == 0:
            parts.append((b0, tone(midi(root - 12), 2.0, "bass", 0.45)))
        elif level == 1:
            for i, step in enumerate((0, 7, 12, 7)):
                parts.append((b0 + i, tone(midi(root - 12 + step), 0.5, "bass", 0.5)))
        else:
            for e in range(8):
                parts.append((b0 + e * 0.5, tone(midi(root - 24 + (12 if e % 2 else 0)), 0.2, "bass", 0.6)))
        # drums
        for e in range(8):
            if level >= 1 or e % 2 == 0:
                parts.append((b0 + e * 0.5, shaker()))
        if level >= 1:
            for q in range(4):
                if q % 2 == 0 or level == 2:
                    parts.append((b0 + q, kick() * (0.55 if level == 1 else 0.8)))
                if q % 2:
                    parts.append((b0 + q, snare() * (0.35 if level == 1 else 0.6)))
        if level == 2:
            for e in range(8):
                parts.append((b0 + e * 0.5 + 0.25, hat()))
            for s in range(16):                       # ticking 16th arpeggio = clock running out
                parts.append((b0 + s * 0.25, tone(midi(notes[s % 3] + 12), 0.12, "lead", 0.06)))
    for i, n in enumerate(LAYER_TUNE):                # the tune: keys when calm, chip lead when busy
        if n:
            kind, vol = (("keys", 0.24), ("keys", 0.3), ("lead", 0.17))[level]
            parts.append((i * 2, tone(midi(n), 0.9 if level == 0 else 0.5, kind, vol)))
    return song(LAYER_BPM, len(LAYER_PROG), parts)


# ================================================================ counter / finale song (docs/08 name)
def mcd_dining_music():
    """Bright restaurant music, 112 bpm, 24 bars (~51 s): A (verse) / B (lift) / A' (tune an octave up)."""
    bpm, parts = 112, []
    a = [(48, "maj7"), (45, "m7"), (41, "maj7"), (43, "7")] * 2
    b = [(41, "maj7"), (40, "m7"), (38, "m7"), (43, "7")] * 2
    prog = a + b + a
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for hit in (0.5, 1.5, 2.5, 3.5):
            for n in chord_notes(root + 12, kind):
                parts.append((b0 + hit, tone(midi(n), 0.3, "keys", 0.13)))
        for i, step in enumerate((0, 4, 7, 9)):
            parts.append((b0 + i, tone(midi(root - 12 + step), 0.45, "bass", 0.5)))
        for q in range(4):
            if q % 2 == 0:
                parts.append((b0 + q, kick() * 0.5))
            else:
                parts.append((b0 + q, snare() * 0.35))
        for e in range(8):
            parts.append((b0 + e * 0.5, shaker()))
        if bar % 8 == 7:                                   # little drum fill into the next section
            for s in range(4):
                parts.append((b0 + 3 + s * 0.25, snare() * (0.25 + s * 0.1)))
    tune_a = [76, 79, 81, 79, 76, None, 74, 76, 72, None, 76, 77, 79, None, 77, 74]
    tune_b = [69, 72, 74, 72, 71, None, 67, 69, 74, None, 72, 71, 67, None, 71, None]
    for sec_i, (tune, shift) in enumerate(((tune_a, 0), (tune_b, 0), (tune_a, 12))):
        for i, n in enumerate(tune):
            if n:
                beat = sec_i * 32 + i * 2
                parts.append((beat, tone(midi(n + shift), 0.6, "keys", 0.26)))
                parts.append((beat + 1, tone(midi(n + shift - 3), 0.4, "keys", 0.11)))
    return song(bpm, len(prog), parts)


# ================================================================ ambience beds
def crowd_background_noise():
    """30 s restaurant murmur (docs/08 name): two voice bands swelling independently, random cutlery
    clinks, cups set down, a far tray drop and a chair scrape. No words, so no copyright speech."""
    sec = 30.0
    tt = t(sec)
    low = bandpass(noise(sec), 0.02, 0.09)
    high = bandpass(noise(sec), 0.05, 0.16)
    walk = lambda f1, f2, ph: 0.65 + 0.35 * np.sin(2 * np.pi * f1 * tt + ph) * np.sin(2 * np.pi * f2 * tt)
    out = low * walk(1 / 7.5, 1 / 3.0, 0.4) + high * walk(1 / 5.0, 1 / 2.5, 1.7) * 0.6
    out = norm(out, 0.5)
    for _ in range(70):                                   # cutlery clinks
        f = rng.uniform(2500, 4800)
        clink = np.sin(2 * np.pi * f * t(0.12)) * decay(0.12, 35)
        place(out, rng.uniform(0, sec - 0.2), clink, rng.uniform(0.04, 0.12))
    for _ in range(10):                                   # cup put down
        place(out, rng.uniform(0, sec - 0.3), lowpass(noise(0.15), 0.15) * decay(0.15, 30), 0.15)
    place(out, 11.3, M.tray_clatter(), 0.12)              # far tray drop
    scrape = bandpass(noise(0.5), 0.1, 0.3) * np.sin(np.linspace(0, np.pi, int(SR * 0.5))) * (1 + 0.5 * np.sin(2 * np.pi * 30 * t(0.5)))
    place(out, 21.7, scrape, 0.1)                         # chair scrape
    return norm(seamless(out, 0.5), 0.7)


def mcd_machine_sound():
    """20 s fast-food kitchen hum (docs/08 name): mains hum, fridge rumble, fryer-timer beeps at
    irregular times, a receipt printer burst and one 3-beep fryer alarm."""
    sec = 20.0
    tt = t(sec)
    hum = np.sin(2 * np.pi * 60 * tt) * 0.35 + np.sin(2 * np.pi * 120 * tt) * 0.22 + np.sin(2 * np.pi * 180 * tt) * 0.08
    out = hum * (0.9 + 0.1 * np.sin(2 * np.pi * 0.13 * tt)) + lowpass(noise(sec), 0.03) * 0.8
    beep = lambda f, d: np.sin(2 * np.pi * f * t(d)) * env(int(SR * d), 0.005, 0.03)
    for s in (1.2, 4.9, 6.1, 10.4, 15.8, 17.0):
        place(out, s, beep(1760, 0.12), 0.3)
    for i in range(3):                                    # fryer alarm
        place(out, 12.0 + i * 0.3, beep(2093, 0.18), 0.32)
    place(out, 8.0, bandpass(noise(0.6), 0.1, 0.5) * (np.sin(2 * np.pi * 38 * t(0.6)) > 0), 0.12)   # printer
    return seamless(norm(out, 0.8), 0.3)


# ================================================================ stingers and crowd reactions
def sting_reveal():
    """Dramatic reveal hit (Joshua is the inspector): low brass chord + timpani boom + cymbal swell."""
    out = np.zeros(int(SR * 2.6))
    for n in (38, 45, 50, 53):                            # D minor, low brass
        place(out, 0.0, tone(midi(n), 2.2, "brass", 0.45))
    boom = np.sin(2 * np.pi * np.cumsum(np.linspace(90, 50, int(SR * 1.2))) / SR) * decay(1.2, 3)
    place(out, 0.0, boom, 1.0)
    cym = highpass(noise(2.4), 0.5) * np.exp(-1.5 * t(2.4)) * 0.4
    place(out, 0.0, cym)
    return norm(out)


def sting_success():
    """Short bright 'ta-daa' (S5 tray catch, perfect landings)."""
    out = np.zeros(int(SR * 1.0))
    for i, n in enumerate((72, 76, 79)):
        place(out, i * 0.07, tone(midi(n), 0.2, "brass", 0.5))
    for n in (72, 76, 79, 84):
        place(out, 0.24, tone(midi(n), 0.7, "brass", 0.3))
    return norm(out)


def _crowd_voices(sec, f_from, f_to, n=24):
    """Many detuned 'voices' sliding in pitch, shaped by an 'ooh' formant: a crowd reacting."""
    tt = t(sec)
    out = np.zeros(len(tt))
    for _ in range(n):
        f0 = rng.uniform(f_from[0], f_from[1])
        f = np.linspace(f0, f0 * rng.uniform(*f_to), len(tt)) * (1 + 0.01 * np.sin(2 * np.pi * rng.uniform(4, 7) * tt))
        saw = 2 * ((np.cumsum(f) / SR) % 1.0) - 1
        out += saw * rng.uniform(0.5, 1.0)
    vowel = bandpass(out, 0.012, 0.06)                     # keeps ~300-900 Hz: an 'oo' vowel
    return vowel


def crowd_ooh():
    sec = 1.6
    x = _crowd_voices(sec, (150, 320), (1.15, 1.45))
    return norm(x * np.sin(np.linspace(0, np.pi, len(x))) ** 0.7, 0.7)


def applause(sec=3.2, claps_per_sec=90):
    out = np.zeros(int(SR * sec))
    for _ in range(int(sec * claps_per_sec)):
        c = bandpass(noise(0.03), rng.uniform(0.15, 0.3), rng.uniform(0.5, 0.8)) * decay(0.03, 120)
        place(out, rng.uniform(0, sec - 0.05), c, rng.uniform(0.3, 1.0))
    shape = np.minimum(1, t(sec) / 0.25) * np.minimum(1, (sec - t(sec)) / 1.2)
    return norm(out * shape, 0.7)


def crowd_cheer():
    """Applause + a rising 'whoo' (finale stamp, S2 ID card)."""
    a = applause(3.4)
    v = _crowd_voices(3.4, (220, 420), (1.3, 1.7), 30)
    v = v * np.minimum(1, t(3.4) / 0.2) * np.exp(-0.8 * t(3.4))
    return norm(a + norm(v, 0.5), 0.8)


# ================================================================ transitions
def sfx_wipe():
    return norm(synth.whoosh(0.6) + bandpass(noise(0.6), 0.3, 0.7) * np.sin(np.linspace(0, np.pi, int(SR * 0.6))) * 0.3, 0.7)


def sfx_iris():
    """Camera-shutter iris: closing whoosh, then a mechanical click."""
    out = np.zeros(int(SR * 0.75))
    place(out, 0.0, synth.whoosh(0.55) * np.linspace(0.4, 1, int(SR * 0.55)))
    place(out, 0.52, highpass(noise(0.03), 0.4) * decay(0.03, 90), 1.3)
    place(out, 0.56, np.sin(2 * np.pi * 900 * t(0.06)) * decay(0.06, 70), 0.4)
    return norm(out, 0.75)


def sfx_tray_slide():
    """A tray shoved across a counter: rough slide, then a little rattle as it stops."""
    out = np.zeros(int(SR * 0.9))
    slide = bandpass(noise(0.6), 0.05, 0.25) * np.sin(np.linspace(0, np.pi, int(SR * 0.6))) * (1 + 0.4 * np.sin(2 * np.pi * 45 * t(0.6)))
    place(out, 0.0, slide)
    for i, f in enumerate((2100, 2900)):
        place(out, 0.58 + i * 0.07, np.sin(2 * np.pi * f * t(0.18)) * decay(0.18, 25), 0.35)
    return norm(out, 0.75)


# ================================================================ scene SFX (block D)
def creak():
    """Wooden creak (S6 tower about to topple): slow stick-slip pulses at a wandering pitch."""
    sec = 0.9
    tt = t(sec)
    rate = 32 + 18 * np.sin(2 * np.pi * 1.3 * tt)
    pulses = (np.sin(2 * np.pi * np.cumsum(rate) / SR) > 0.92).astype(float)
    body = bandpass(np.convolve(pulses, np.exp(-np.arange(300) / 40), "same"), 0.03, 0.2)
    return norm(body * np.sin(np.linspace(0, np.pi, len(tt))), 0.7)


def topple_crash():
    """Burger tower falls: soft thumps cascading, plate rattle, squish."""
    out = np.zeros(int(SR * 1.2))
    for i in range(6):
        th = lowpass(noise(0.2), 0.08) * decay(0.2, 20) + np.sin(2 * np.pi * (90 - i * 6) * t(0.2)) * decay(0.2, 18)
        place(out, i * 0.09 + rng.uniform(0, 0.03), th, 1 - i * 0.1)
    place(out, 0.5, M.tray_clatter() * 0.6)
    return norm(out)


def drumroll_loop():
    """Seamless 1 s snare roll for suspense; loops until the reveal (finale)."""
    sec = 1.0
    out = np.zeros(int(SR * sec))
    hits = 24
    for i in range(hits):
        place(out, i / hits, snare() * rng.uniform(0.35, 0.5))
    return norm(seamless(out, 0.05), 0.6)


def chomp_crunch():
    """Big cartoon bite: bun crunch (crackly noise) + jaw thump."""
    out = np.zeros(int(SR * 0.45))
    for _ in range(18):
        place(out, rng.uniform(0, 0.25), highpass(noise(0.02), 0.3) * decay(0.02, 150), rng.uniform(0.3, 0.9))
    place(out, 0.0, lowpass(noise(0.2), 0.08) * decay(0.2, 22) * 1.2)
    return norm(out)


def nom_nom():
    """Cartoon 'nom nom nom': three quick wet chews, each a falling-pitch 'mm' blob plus a tiny smack."""
    out = np.zeros(int(SR * 0.62))
    for i, f0 in enumerate((260, 235, 215)):
        a = 0.03 + i * 0.19
        n = 0.15
        tt = t(n)
        f = f0 * (1.35 - 0.7 * tt / n)                              # pitch dips like a mouth closing
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.4 * np.sin(4 * np.pi * np.cumsum(f) / SR)
        body = lowpass(body, 0.25) * np.sin(np.linspace(0, np.pi, len(tt))) ** 0.7
        place(out, a, body, 0.8)
        place(out, a + 0.11, bandpass(noise(0.03), 0.2, 0.6) * decay(0.03, 110), 0.5)     # lip smack
    return norm(out, 0.9)


def splash():
    """Foot in a puddle (S5)."""
    x = bandpass(noise(0.35), 0.1, 0.6) * decay(0.35, 9)
    drops = np.zeros(len(x))
    for _ in range(8):
        place(drops, rng.uniform(0.05, 0.3), np.sin(2 * np.pi * rng.uniform(900, 1600) * t(0.05)) * decay(0.05, 60), 0.3)
    return norm(x + drops)


def bot_beep():
    """Cleaning robot warning: two bright beeps (S5 hazard cue)."""
    out = np.zeros(int(SR * 0.4))
    for i in range(2):
        place(out, i * 0.18, np.sign(np.sin(2 * np.pi * 1320 * t(0.1))) * env(int(SR * 0.1), 0.004, 0.02), 0.5)
    return norm(lowpass(out, 0.5), 0.6)


def toy_whirr():
    """Wind-up toy car motor (S5 hazard cue)."""
    tt = t(0.8)
    f = 380 + 60 * np.sin(2 * np.pi * 9 * tt)
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.4 + bandpass(noise(0.8), 0.2, 0.5) * 0.3
    return norm(lowpass(x, 0.3) * np.sin(np.linspace(0, np.pi, len(tt))), 0.6)


def catch_tick():
    """S5 last chance: the shrinking ring ticks faster (one tick; the scene repeats it)."""
    return norm(np.sin(2 * np.pi * 2200 * t(0.04)) * decay(0.04, 80), 0.5)


SOUNDS = {
    "music_calm": lambda: music_layer(0), "music_mid": lambda: music_layer(1), "music_tense": lambda: music_layer(2),
    "mcd_dining_music": mcd_dining_music,
    "crowd_background_noise": crowd_background_noise, "mcd_machine_sound": mcd_machine_sound,
    "sting_reveal": sting_reveal, "sting_success": sting_success, "crowd_ooh": crowd_ooh,
    "applause": applause, "crowd_cheer": crowd_cheer,
    "sfx_wipe": sfx_wipe, "sfx_iris": sfx_iris, "sfx_tray_slide": sfx_tray_slide,
    "creak": creak, "topple_crash": topple_crash, "drumroll_loop": drumroll_loop, "chomp_crunch": chomp_crunch,
    "nom_nom": nom_nom, "splash": splash, "bot_beep": bot_beep, "toy_whirr": toy_whirr, "catch_tick": catch_tick,
}
OWNED = set(SOUNDS)          # make_sfx*.py skip these names
# Round 4 (13 Nov): these two beds are now REAL recordings (Sean's crowd_talking_noise.mp3 and
# mcdonald_beeping_noise.mp3, looped and levelled to -24 dB). This tool must never overwrite them.
EXTERNAL = {"crowd_background_noise", "mcd_machine_sound"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        if name in EXTERNAL and (OUT / f"{name}.wav").exists():
            print(f"kept  {name:24s} (real recording)")
            continue
        x = fn()
        synth.write_wav(OUT / f"{name}.wav", x)
        print(f"wrote {name:24s} {len(x) / SR:5.1f} s")


if __name__ == "__main__":
    main()
