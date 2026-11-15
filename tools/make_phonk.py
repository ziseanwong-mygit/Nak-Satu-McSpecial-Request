"""
Synthesises the main-menu phonk loop -> assets/sounds/phonk_menu.wav
Memphis-style: detuned cowbell melody in F minor, distorted sliding 808, rolling hats, clap.
Run: python tools/make_phonk.py
"""

import os
import wave

import numpy as np

SR = 44100
BPM = 140
BEAT = 60 / BPM
STEP = BEAT / 4                       # 16th note
BARS = 8
N = int(SR * STEP * 16 * BARS)
rng = np.random.default_rng(7)


def hz(semi_from_a4):
    return 440.0 * 2 ** (semi_from_a4 / 12)


def place(buf, sig, start_step, gain=1.0):
    i = int(start_step * STEP * SR)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i] * gain


def cowbell(freq, dur=0.35):
    t = np.arange(int(SR * dur)) / SR
    sig = np.sign(np.sin(2 * np.pi * freq * t)) + np.sign(np.sin(2 * np.pi * freq * 1.504 * t))
    sig = sig * 0.5 + 0.3 * np.sin(2 * np.pi * freq * 2.76 * t)
    return sig * np.exp(-t * 11)


def bass808(freq, dur, glide_to=None):
    t = np.arange(int(SR * dur)) / SR
    f = freq * (1 + 0.0) if glide_to is None else np.linspace(freq, glide_to, len(t))
    f = f * (1 + 1.4 * np.exp(-t * 45))                      # pitch drop at the attack
    phase = 2 * np.pi * np.cumsum(f) / SR
    sig = np.tanh(3.2 * np.sin(phase))                       # heavy saturation
    env = np.minimum(1, t * 400) * np.exp(-t * 2.4)
    return sig * env


def kick():
    t = np.arange(int(SR * 0.25)) / SR
    f = 45 + 150 * np.exp(-t * 38)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)


def clap():
    t = np.arange(int(SR * 0.28)) / SR
    n = rng.standard_normal(len(t))
    env = np.exp(-t * 20) + 0.7 * np.exp(-((t - 0.012) % 0.02) * 120) * (t < 0.06)
    n = n - np.convolve(n, np.ones(6) / 6, mode="same")      # crude high-pass
    return n * env * 0.8


def hat(dur=0.05, open_=False):
    d = 0.22 if open_ else dur
    t = np.arange(int(SR * d)) / SR
    n = rng.standard_normal(len(t))
    n = n - np.convolve(n, np.ones(4) / 4, mode="same")
    return n * np.exp(-t * (18 if open_ else 70)) * 0.5


F = -4                                 # F4 relative to A4
mel_notes = {                          # step in 2-bar phrase -> semitones (F minor: F Ab C Db Eb)
    0: F + 12, 3: F + 15, 6: F + 12, 8: F + 10, 11: F + 8, 14: F + 7,
    16: F + 12, 19: F + 15, 22: F + 17, 24: F + 15, 27: F + 12, 30: F + 8,
}
bass_line = [(0, 6, F - 24), (6, 4, F - 24), (10, 6, F - 22), (16, 6, F - 24), (22, 4, F - 19),
             (26, 3, F - 24), (29, 3, F - 26)]

drums = np.zeros(N)
bass = np.zeros(N)
mel = np.zeros(N)

for bar in range(BARS):
    b0 = bar * 16
    for s in (0, 7, 10):
        place(drums, kick(), b0 + s, 1.0)
    for s in (4, 12):
        place(drums, clap(), b0 + s, 0.9)
    for s in range(16):
        roll = bar % 4 == 3 and s >= 12            # hat roll at the end of every 4 bars
        place(drums, hat(0.04), b0 + s, 0.55 if s % 2 else 0.8)
        if roll:
            place(drums, hat(0.03), b0 + s + 0.5, 0.5)
    place(drums, hat(open_=True), b0 + 14, 0.7)

for phrase in range(BARS // 2):
    p0 = phrase * 32
    for step, semi in mel_notes.items():
        sem = semi - (2 if phrase % 4 == 3 and step >= 16 else 0)
        place(mel, cowbell(hz(sem)), p0 + step, 0.55)
    for step, length, semi in bass_line:
        glide = hz(semi - 2) if step == 26 else None
        place(bass, bass808(hz(semi), length * STEP * 1.05, glide), p0 + step, 0.9)

# simple tape-ish delay on the cowbell
delay = int(SR * BEAT * 0.75)
mel[delay:] += mel[:-delay] * 0.35
mix = drums * 0.8 + np.tanh(bass * 1.5) * 0.95 + mel * 0.5
mix = np.tanh(mix * 1.25)
mix /= np.max(np.abs(mix))
mix *= 0.85

pcm = (mix * 32767).astype(np.int16)
out = os.path.join(os.path.dirname(__file__), "..", "assets", "sounds", "phonk_menu.wav")
with wave.open(os.path.normpath(out), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", os.path.normpath(out), f"{N / SR:.1f}s")
