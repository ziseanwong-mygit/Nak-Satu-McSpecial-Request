"""numpy sound synthesis: talk blips, placeholder SFX, ambience and music beds.

Real recorded assets in assets/sounds win over anything here (assets.py checks first).
Output is written once to .cache/synth/*.wav and loaded like any other sound.
"""
import wave
import numpy as np
from .. import config as C

SR = C.SAMPLE_RATE
_rng = np.random.default_rng(7)


def _t(sec): return np.arange(int(SR * sec)) / SR


def _env(n, attack=0.005, release=0.02):
    e = np.ones(n)
    a, r = max(1, int(SR * attack)), max(1, int(SR * release))
    e[:a] = np.linspace(0, 1, a)
    e[-r:] = np.minimum(e[-r:], np.linspace(1, 0, r))
    return e


def _wave(kind, freq):
    ph = 2 * np.pi * freq
    if kind == "sq":
        return np.sign(np.sin(ph)) * 0.6 + np.sin(ph) * 0.2
    if kind == "tri":
        return 2 / np.pi * np.arcsin(np.sin(ph))
    return np.sin(ph)


def blip(pitch, kind="sq", length=C.BLIP_LEN):
    """One 'Animal Crossing' style babble syllable: short pitched chirp with a tiny glide."""
    t = _t(length)
    f = pitch * (1 + 0.12 * (1 - t / length))
    phase = 2 * np.pi * np.cumsum(f) / SR
    if kind == "saw":       # bright, buzzy "quack" with a wobble: cuts through laptop speakers (Jayvee, 15 Nov)
        ph = phase * (1 + 0.015 * np.sin(2 * np.pi * 28 * t))
        base = (2 * ((ph / (2 * np.pi)) % 1.0) - 1) * 0.6 + np.sign(np.sin(2 * ph)) * 0.2
    elif kind == "fm":      # woody "bonk": a carrier bent by a decaying modulator, rich in mid harmonics (Joshua, 15 Nov)
        idx = 3.2 * np.exp(-t / (length * 0.45))
        base = np.sin(phase + idx * np.sin(2 * phase)) * 0.9
    else:
        base = {"sq": np.sign(np.sin(phase)) * 0.55 + np.sin(phase) * 0.25,
                "tri": 2 / np.pi * np.arcsin(np.sin(phase))}.get(kind, np.sin(phase))
    return base * _env(len(t), 0.004, 0.025) * 0.8


def sweep(f0, f1, length, kind="sine"):
    t = _t(length)
    f = np.linspace(f0, f1, len(t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) if kind == "sine" else np.sign(np.sin(ph)) * 0.5) * _env(len(t), 0.005, length * 0.4)


def noise(length, lowpass=0.2):
    n = _rng.uniform(-1, 1, int(SR * length))
    k = max(1, int(1 / max(lowpass, 0.01)))
    return np.convolve(n, np.ones(k) / k, mode="same")


def whoosh(length=0.5):
    n = noise(length, 0.12)
    e = np.sin(np.linspace(0, np.pi, len(n))) ** 2
    return n * e * 1.8


def thunk(length=0.18):
    return sweep(180, 50, length) * 0.9 + noise(length, 0.3) * np.linspace(0.4, 0, int(SR * length))


def ding(length=0.9):
    t = _t(length)
    return (np.sin(2 * np.pi * 1760 * t) + 0.5 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 5) * 0.5


def pop(length=0.12):
    return sweep(500, 1400, length) * 0.7


def chime_up(length=0.5):
    out = np.zeros(int(SR * length))
    for i, f in enumerate((523, 659, 784, 1047)):
        s = ding(0.3)[: len(out) - int(i * SR * 0.07)] * 0.6
        out[int(i * SR * 0.07):int(i * SR * 0.07) + len(s)] += s[: len(out) - int(i * SR * 0.07)]
    return out


def buzz_fail(length=0.5):
    return sweep(220, 80, length, "sq") * 0.7


def amb_loop(length=4.0):
    """Low rumble bed (kitchen/restaurant stand-in); ends faded so it loops without a click."""
    n = noise(length, 0.04) * 0.5
    f = int(SR * 0.05)
    n[:f] *= np.linspace(0, 1, f)
    n[-f:] *= np.linspace(1, 0, f)
    return n


def music_layer(kind, length=C.MUSIC_LOOP_SECONDS):
    """Looping pad layers. Frequencies are snapped to whole cycles per loop => seamless."""
    t = _t(length)
    chords = {"calm": ((220, 277, 330), 0.5, 0.0),     # Am-ish pad, slow pulse
              "mid": ((196, 247, 294, 392), 1.0, 0.5),  # adds a bouncy pulse
              "tense": ((185, 233, 277, 370), 2.0, 1.0)}  # faster, edgier
    freqs, pulse_hz, edge = chords[kind]
    out = np.zeros_like(t)
    for f in freqs:
        f = round(f * length) / length
        out += np.sin(2 * np.pi * f * t) + edge * 0.25 * np.sign(np.sin(2 * np.pi * f * t))
    pulse = 0.65 + 0.35 * np.sin(2 * np.pi * round(pulse_hz * length) / length * t)
    out = out / len(freqs) * pulse
    if kind != "calm":   # simple bass pulse
        bf = round(55 * length) / length
        out += 0.5 * np.sin(2 * np.pi * bf * t) * (np.sin(2 * np.pi * 2 * pulse_hz * t / 2) > 0)
    return out * 0.45


# name -> generator, used by AudioManager when no real file exists
PLACEHOLDER_SFX = {
    "whoosh": whoosh, "thunk": thunk, "ding": ding, "pop": pop, "chime": chime_up,
    "fail": buzz_fail, "boing": lambda: sweep(200, 700, 0.25),
}


def write_wav(path, data):
    data = np.clip(data, -1, 1)
    pcm = (data * 32000).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path
