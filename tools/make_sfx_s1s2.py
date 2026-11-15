"""S1 Seat Hunt + S2 Recruitment sounds (numpy, procedural stand-ins like tools/make_sfx.py).

python tools/make_sfx_s1s2.py     -> assets/sounds/<name>.wav

mcd_dining_music    required by docs/08: light, upbeat restaurant music for the counter (S1, S2 calm parts)
music_s2_panic      Xue Xian sprints in: fast, frantic, comedic (168 bpm)
music_s2_ponder     Sean thinks it over: slow "hmm" with a ticking clock (80 bpm)
stomach_growl       Jayvee's hungry stomach: a low wobbling rumble
receipt_printer     thermal printer chatter (looped while the absurdly long receipt prints)
bonk                cartoon head bonk (Sean trips on the receipt)
whistle             innocent whistle (Sean pretends not to hear)
sip_slurp           Joshua sips through a straw, then gulps (S1 Joshua hotspots)
dizzy_tweet         cartoon dizzy birdies (S2: Sean spun round by Xue Xian)
"""
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from make_sfx import SR, OUT, t, noise, lowpass, highpass, bandpass, decay, env, norm, seamless, midi, tone, kick, snare, hat, shaker, song, chord_notes  # noqa: E402
from part3.core import synth  # noqa: E402


# ---------------------------------------------------------------- music (one song per story phase)
def mcd_dining_music():
    """Counter music: bright and friendly (112 bpm). Cmaj7 Am7 Fmaj7 G7, bouncy keys, walking bass, light drums."""
    bpm, parts = 112, []
    prog = [(48, "maj7"), (45, "m7"), (41, "maj7"), (43, "7")] * 2
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for hit in (0.5, 1.5, 2.5, 3.5):                   # off-beat keys = "skank" feel
            for n in chord_notes(root + 12, kind):
                parts.append((b0 + hit, tone(midi(n), 0.3, "keys", 0.13)))
        for i, step in enumerate((0, 4, 7, 9)):
            parts.append((b0 + i, tone(midi(root - 12 + step), 0.45, "bass", 0.5)))
        for q in range(4):
            if q % 2 == 0:
                parts.append((b0 + q, kick() * 0.5))
            if q % 2:
                parts.append((b0 + q, snare() * 0.35))
        for e in range(8):
            parts.append((b0 + e * 0.5, shaker()))
    melody = [76, 79, 81, 79, 76, None, 74, 76, 72, None, 76, 77, 79, None, 77, 74]
    for i, n in enumerate(melody):
        if n:
            parts.append((i * 2, tone(midi(n), 0.6, "keys", 0.28)))
            parts.append((i * 2 + 1, tone(midi(n - 3), 0.4, "keys", 0.12)))
    return song(bpm, len(prog), parts)


def music_s2_panic():
    """Xue Xian runs in: frantic chase (168 bpm). Em C D B, racing 8th bass, chip lead running up and down."""
    bpm, parts = 168, []
    prog = [(52, "m"), (48, "maj"), (50, "maj"), (47, "maj")] * 2
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for e in range(8):
            parts.append((b0 + e * 0.5, tone(midi(root - 24 + (12 if e % 2 else 0)), 0.2, "bass", 0.55)))
        for q in range(4):
            parts.append((b0 + q, kick() * 0.7))
            parts.append((b0 + q + 0.5, snare() * (0.6 if q % 2 else 0.25)))
        for e in range(8):
            parts.append((b0 + e * 0.5 + 0.25, hat()))
        notes = chord_notes(root + 12, kind)
        for s in range(16):                                # 16th-note arpeggio, very busy = panic
            n = notes[s % 3] + (12 if (s // 3) % 2 else 0)
            parts.append((b0 + s * 0.25, tone(midi(n), 0.14, "lead", 0.1)))
    return song(bpm, len(prog), parts)


def music_s2_ponder():
    """Sean thinks: slow and sparse (80 bpm). Dm7 G7 with long keys, a woodblock tick-tock like a clock."""
    bpm, parts = 80, []
    prog = [(50, "m7"), (43, "7")] * 2
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for n in chord_notes(root + 12, kind):
            parts.append((b0, tone(midi(n), 2.6, "keys", 0.14)))
        parts.append((b0, tone(midi(root - 12), 2.0, "bass", 0.45)))
        for q in range(4):                                 # tick ... tock
            f = 1800 if q % 2 == 0 else 1300
            tick = np.sin(2 * np.pi * f * t(0.05)) * decay(0.05, 60) * 0.35
            parts.append((b0 + q, tick))
    hmm = [69, None, 72, None, 71, None, 67, None]
    for i, n in enumerate(hmm):
        if n:
            parts.append((i * 2 + 1, tone(midi(n), 1.2, "keys", 0.22)))
    return song(bpm, len(prog), parts)


# ---------------------------------------------------------------- sfx
def stomach_growl():
    """Low rumble with a wobbling pitch (60-110 Hz) and gurgles: 1.1 s."""
    sec = 1.1
    tt = t(sec)
    f = 75 + 25 * np.sin(2 * np.pi * 3.3 * tt) + 15 * np.sin(2 * np.pi * 7.1 * tt)
    body = np.tanh(2.5 * np.sin(2 * np.pi * np.cumsum(f) / SR))
    grit = lowpass(noise(sec), 0.05) * 1.5
    shape = np.minimum(1, tt / 0.15) * np.exp(-1.6 * tt) * (0.7 + 0.3 * np.sin(2 * np.pi * 5 * tt))
    gurgle = bandpass(noise(sec), 0.02, 0.08) * (np.sin(2 * np.pi * 9 * tt) > 0.6) * 0.8
    return norm(lowpass((body + grit) * shape + gurgle * shape, 0.25))


def receipt_printer():
    """Thermal printer: fast motor buzz with ratchet clicks (1.0 s seamless loop)."""
    sec = 1.0
    tt = t(sec)
    motor = np.sin(2 * np.pi * 220 * tt) * 0.3 + np.sign(np.sin(2 * np.pi * 110 * tt)) * 0.12
    clicks = np.zeros(len(tt))
    for k in range(0, len(tt), int(SR / 38)):              # 38 dot-lines per second
        n = min(140, len(tt) - k)
        clicks[k:k + n] += highpass(noise(n / SR), 0.5)[:n] * np.exp(-np.linspace(0, 8, n))
    return norm(seamless(bandpass(motor + clicks * 0.9, 0.05, 0.8), 0.05), 0.7)


def bonk():
    """Cartoon bonk: a woody knock with a falling 'boing'."""
    knock = lowpass(noise(0.08), 0.2) * decay(0.08, 40)
    boing = synth.sweep(700, 180, 0.4) * decay(0.4, 6) * (1 + 0.3 * np.sin(2 * np.pi * 18 * t(0.4)))
    out = np.zeros(int(SR * 0.42))
    out[:len(knock)] += knock * 1.2
    out[:len(boing)] += boing[:len(out)] * 0.7
    return norm(out)


def sip_slurp():
    """Joshua sips his drink through a straw (S1, Sean 14 Nov): airy straw hiss + bubbly slurp chirps, then a soft gulp."""
    r = np.random.default_rng(1414)
    slurp_s, total = 0.72, 1.05
    out = np.zeros(int(SR * total))
    n = int(SR * slurp_s)
    shape = np.sin(np.pi * np.linspace(0, 1, n)) ** 0.6              # swells in, fades out
    gurgle = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 7.5 * t(slurp_s) + 3 * np.sin(2 * np.pi * 1.3 * t(slurp_s))))
    air = bandpass(noise(slurp_s), 0.08, 0.45) * shape * gurgle
    out[:n] += air * 0.35
    k = 0.0
    while k < slurp_s - 0.04:                                         # bubbles: tiny rising chirps
        dur = r.uniform(0.012, 0.03)
        f0 = r.uniform(380, 700)
        ph = 2 * np.pi * np.cumsum(np.linspace(f0, f0 * r.uniform(1.6, 2.4), int(SR * dur))) / SR
        b = np.sin(ph) * np.exp(-np.linspace(0, 5, len(ph)))
        i = int(SR * k)
        out[i:i + len(b)] += b * r.uniform(0.25, 0.6) * shape[min(i, n - 1)]
        k += r.uniform(0.012, 0.035)
    g0 = int(SR * 0.83)                                               # gulp
    gd = 0.11
    gph = 2 * np.pi * np.cumsum(np.linspace(260, 110, int(SR * gd))) / SR
    gulp = np.sin(gph) * np.sin(np.pi * np.linspace(0, 1, len(gph))) ** 1.5
    out[g0:g0 + len(gulp)] += gulp * 0.7
    return norm(out * env(len(out), 0.01, 0.06), 0.8)


def dizzy_tweet():
    """Cartoon dizzy birdies (S2: Sean spun round by Xue Xian's rush): little chirps circling, twice round."""
    r = np.random.default_rng(1515)
    total = 1.6
    out = np.zeros(int(SR * total))
    k = 0.05
    while k < total - 0.15:
        dur = r.uniform(0.06, 0.09)
        f0 = r.uniform(2300, 2900)
        n = len(t(dur))
        f = np.linspace(f0, f0 * 1.35, n)
        f = f * (1 + 0.04 * np.sin(2 * np.pi * 38 * t(dur)))          # trill
        ph = 2 * np.pi * np.cumsum(f) / SR
        chirp = (np.sin(ph) + 0.25 * np.sin(2 * ph)) * np.sin(np.pi * np.linspace(0, 1, len(ph))) ** 1.2
        pan = 0.6 + 0.4 * np.sin(2 * np.pi * k / 0.8)                  # "circling": louder / softer
        i = int(SR * k)
        out[i:i + len(chirp)] += chirp * pan
        k += r.uniform(0.11, 0.16)
    return norm(out * env(len(out), 0.02, 0.25), 0.55)


def whistle():
    """Two innocent whistled notes going up, then down (fi-fu)."""
    out = []
    for f0, f1, sec in ((1250, 1650, 0.28), (1650, 1150, 0.36)):
        tt = t(sec)
        f = np.linspace(f0, f1, len(tt)) * (1 + 0.01 * np.sin(2 * np.pi * 6 * tt))
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) + bandpass(noise(sec), 0.3, 0.6) * 0.08
        out.append(x * env(len(x), 0.03, 0.06))
        out.append(np.zeros(int(SR * 0.05)))
    return norm(np.concatenate(out), 0.7)


SOUNDS = {
    "mcd_dining_music": mcd_dining_music, "music_s2_panic": music_s2_panic, "music_s2_ponder": music_s2_ponder,
    "stomach_growl": stomach_growl, "receipt_printer": receipt_printer, "bonk": bonk, "whistle": whistle,
    "sip_slurp": sip_slurp, "dizzy_tweet": dizzy_tweet,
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
