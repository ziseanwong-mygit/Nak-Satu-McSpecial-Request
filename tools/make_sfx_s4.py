"""
Synthesises the Scene 4 sound effects (dining, QTE, fight, results) -> assets/sounds/*.wav
Numpy only, same approach as make_phonk.py.  Run: python tools/make_sfx.py

Names follow the proposal's sound list where it has one (tray_block_sound, chair_smash_sound,
character_eating_sound, crowd_background_noise); the rest are prefixed s4_.
"""

import os
import wave

import numpy as np

SR = 44100
rng = np.random.default_rng(11)
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "sounds")


def t_axis(dur):
    return np.arange(int(SR * dur)) / SR


def env(n, attack=0.003, decay=8.0):
    t = np.arange(n) / SR
    a = np.minimum(1.0, t / max(attack, 1e-4))
    return a * np.exp(-t * decay)


def sine(freq, dur, decay=8.0, attack=0.003):
    t = t_axis(dur)
    f = freq if np.ndim(freq) else np.full_like(t, freq)
    phase = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(phase) * env(len(t), attack, decay)


def square(freq, dur, decay=6.0, duty=0.5):
    t = t_axis(dur)
    s = np.where((t * freq) % 1.0 < duty, 1.0, -1.0)
    return s * env(len(t), 0.002, decay)


def noise(dur, decay=10.0, attack=0.002):
    return rng.uniform(-1, 1, int(SR * dur)) * env(int(SR * dur), attack, decay)


def band(sig, lo, hi):
    """FFT band-pass (lo=0 -> low-pass, hi>=SR/2 -> high-pass)."""
    spec = np.fft.rfft(sig)
    f = np.fft.rfftfreq(len(sig), 1 / SR)
    spec[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(spec, len(sig))


def mix(*parts, length=None):
    n = length or max(len(p) for p, _ in parts)
    out = np.zeros(n)
    for p, g in parts:
        out[: len(p)] += p[:n] * g
    return out


def seq(notes, step, fn):
    """Places fn(freq) every `step` seconds."""
    total = int(SR * (step * len(notes) + 0.6))
    out = np.zeros(total)
    for i, f in enumerate(notes):
        s = fn(f)
        a = int(i * step * SR)
        out[a:a + len(s)] += s[: total - a]
    return out


def save(name, sig, gain=0.9):
    sig = np.asarray(sig, dtype=np.float64)
    peak = np.max(np.abs(sig)) or 1.0
    pcm = (sig / peak * gain * 32767).astype(np.int16)
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", name, f"{len(pcm) / SR:.2f}s")


def clang(base=1180, dur=0.45):
    parts = [(sine(base * r, dur, decay=d), g) for r, d, g in
             ((1.0, 9, 1.0), (1.51, 11, 0.7), (2.23, 14, 0.5), (3.07, 18, 0.35))]
    return mix(*parts, (band(noise(0.05, 60), 2500, 12000), 0.8))


def splash(dur=0.55):
    """Liquid splash: a burst of filtered noise, a few rising bubble blips and a falling drip."""
    n = int(SR * dur)
    body = band(noise(0.5, 7, 0.004), 900, 9000)
    bub = np.zeros(n)
    for d, f in ((0.03, 420), (0.08, 610), (0.13, 520), (0.20, 760), (0.28, 640), (0.36, 900)):
        s = sine(np.linspace(f, f * 1.9, int(SR * 0.07)), 0.07, decay=45) * 0.5
        a = int(d * SR)
        bub[a:a + len(s)] += s[: n - a]
    drip = sine(np.linspace(900, 300, int(SR * 0.2)), 0.2, decay=14) * 0.35
    return mix((body, 0.9), (bub, 0.8), (drip, 0.5), length=n)


def build():
    # tray blocks an item
    save("tray_block_sound.wav", clang())
    # parry: higher clang with a rising sparkle on top
    sweep = sine(np.linspace(1800, 4200, int(SR * 0.28)), 0.28, decay=7)
    save("s4_parry.wav", mix((clang(1650, 0.5), 1.0), (sweep, 0.55)))
    # item thrown: whoosh
    n = int(SR * 0.3)
    w = band(rng.uniform(-1, 1, n), 500, 3500) * np.sin(np.linspace(0, np.pi, n)) ** 1.5
    save("s4_throw.wav", w)
    # player hit: thud + crack
    thud = sine(np.linspace(150, 45, int(SR * 0.35)), 0.35, decay=9)
    save("s4_hit.wav", mix((thud, 1.0), (band(noise(0.12, 30), 200, 5000), 0.6)))
    # whiff: soft swoosh
    n = int(SR * 0.22)
    save("s4_whiff.wav", band(rng.uniform(-1, 1, n), 800, 5000) * np.sin(np.linspace(0, np.pi, n)) * 0.6, 0.5)
    # meter full: rising chime arpeggio
    save("s4_meter_full.wav", seq([523, 659, 784, 1047, 1319], 0.07, lambda f: sine(f, 0.4, 6) + 0.4 * sine(f * 2, 0.4, 9)))
    # chair smash: boom + wood crack + debris
    boom = sine(np.linspace(110, 32, int(SR * 0.9)), 0.9, decay=4.5)
    crack = band(noise(0.25, 14), 300, 7000)
    crack2 = np.zeros(int(SR * 0.5))
    for d in (0.0, 0.07, 0.13, 0.22):
        s = band(noise(0.08, 40), 600, 6000)
        a = int(d * SR)
        crack2[a:a + len(s)] += s[: len(crack2) - a]
    save("chair_smash_sound.wav", mix((boom, 1.0), (crack, 0.9), (crack2, 0.7), length=int(SR * 1.0)))
    # K.O.: descending arcade tones + boom
    ko = seq([880, 740, 622, 494, 330, 220], 0.09, lambda f: square(f, 0.2, 7, 0.4) * 0.6)
    save("s4_ko.wav", mix((ko, 0.9), (boom[: int(SR * 0.7)], 0.6), length=int(SR * 1.3)))
    # round start: three ascending beeps then a long one
    rs = seq([440, 440, 440, 880], 0.28, lambda f: square(f, 0.22, 4, 0.5) * 0.7)
    save("s4_round.wav", rs)
    # QTE alarm and success
    save("s4_qte.wav", seq([988, 988], 0.13, lambda f: square(f, 0.1, 5, 0.5)))
    save("s4_qte_ok.wav", seq([784, 1175], 0.09, lambda f: sine(f, 0.3, 7)))
    # eating: three crunches
    cr = np.zeros(int(SR * 0.7))
    for d in (0.0, 0.2, 0.4):
        s = band(noise(0.14, 25, 0.001), 700, 6000)
        a = int(d * SR)
        cr[a:a + len(s)] += s[: len(cr) - a]
    save("character_eating_sound.wav", cr)
    # pouring fries: rustle
    n = int(SR * 0.7)
    save("s4_pour.wav", band(rng.uniform(-1, 1, n), 1500, 9000) * (0.5 + 0.5 * rng.uniform(0, 1, n) ** 3) * np.sin(np.linspace(0, np.pi, n)) ** 0.6, 0.6)
    # win fanfare (chiptune)
    fan = seq([523, 659, 784, 1047, 784, 1047, 1319], 0.12, lambda f: square(f, 0.3, 4, 0.5) * 0.5 + sine(f, 0.3, 4) * 0.3)
    save("s4_win.wav", fan)
    # restaurant crowd murmur (8 s, seamless-ish loop): band-limited noise with slow swells
    n = int(SR * 8)
    base = band(rng.uniform(-1, 1, n), 250, 1800)
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * np.arange(n) / SR * 0.35) * np.sin(2 * np.pi * np.arange(n) / SR * 0.11 + 1)
    blips = np.zeros(n)
    for _ in range(40):
        a = int(rng.uniform(0, 7.4) * SR)
        s = sine(rng.uniform(300, 700), 0.18, 12) * 0.5
        blips[a:a + len(s)] += s[: n - a]
    loop = base * swell + blips * 0.4
    fade = int(SR * 0.4)
    loop[:fade] *= np.linspace(0, 1, fade)
    loop[-fade:] *= np.linspace(1, 0, fade)
    save("crowd_background_noise.wav", loop, 0.45)
    # soda cup bursting (new): liquid splash
    save("s4_splash.wav", splash(), 0.9)


if __name__ == "__main__":
    build()
