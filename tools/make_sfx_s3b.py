"""Extra S3 frying / spatula sounds (S3 polish, 13 Nov), made with numpy like tools/make_sfx.py.

python tools/make_sfx_s3b.py      -> assets/sounds/<name>.wav

fry_drop_sizzle  big hiss + crackle when the basket hits the hot oil (plays with splash_oil)
oil_crackle      seamless loop of popping oil bubbles; its volume follows how done the fries are
fry_lift         the hiss dying away as the basket comes out of the oil
oil_drip         little drops of oil falling back into the vat (each one a tiny sizzle tick)
fryer_beep       the fryer timer: beep-beep-beep when the fries are golden
fryer_alarm      faster, harsher beeping when they start to burn
spatula_clink    metal clink when the spatula is picked up / hung back on its hook
Replace any of these with a real recording later: the game loads files by name.
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import make_sfx as M  # noqa: E402  (reuse its noise / filter helpers)
from part3.core import synth  # noqa: E402

SR = M.SR
t, noise, decay, norm, pops = M.t, M.noise, M.decay, M.norm, M.pops
lowpass, highpass, bandpass, seamless = M.lowpass, M.highpass, M.bandpass, M.seamless


def fry_drop_sizzle():
    sec = 1.6
    hiss = highpass(noise(sec), 0.3) * np.minimum(1.0, t(sec) * 40) * decay(sec, 2.2)
    return norm(hiss * 0.7 + pops(sec, 260, 0.25) * decay(sec, 1.6) + lowpass(noise(sec), 0.03) * decay(sec, 4) * 0.5)


def oil_crackle():
    sec = 3.0
    return seamless(norm(pops(sec, 160, 0.35) + highpass(noise(sec), 0.4) * 0.08))


def fry_lift():
    sec = 1.1
    return norm(highpass(noise(sec), 0.35) * decay(sec, 3.5) * 0.6 + pops(sec, 120, 0.3) * decay(sec, 2.5))


def oil_drip():
    sec = 1.3
    out = np.zeros(int(SR * sec))
    for k in range(9):                                   # drops slow down as the basket drains
        i = int(SR * (0.05 + 0.12 * k + 0.012 * k * k))
        if i >= len(out) - 2000:
            break
        n = int(SR * 0.05)
        f = 1400 + 300 * M.rng.uniform(-1, 1)
        plink = np.sin(2 * np.pi * np.linspace(f * 1.3, f, n) * t(0.05)) * np.exp(-np.linspace(0, 9, n))
        tick = highpass(noise(0.05), 0.4) * np.exp(-np.linspace(0, 6, n)) * 0.5
        out[i:i + n] += (plink * 0.6 + tick) * (1 - k * 0.07)
    return norm(out, 0.8)


def _beeps(count, freq, on, off):
    parts = []
    for _ in range(count):
        b = np.sign(np.sin(2 * np.pi * freq * t(on))) * 0.35 + np.sin(2 * np.pi * freq * t(on)) * 0.65
        n = len(b)
        e = np.ones(n); e[:80] = np.linspace(0, 1, 80); e[-160:] = np.linspace(1, 0, 160)
        parts += [b * e, np.zeros(int(SR * off))]
    return norm(np.concatenate(parts), 0.7)


def fryer_beep(): return _beeps(3, 2000, 0.11, 0.07)
def fryer_alarm(): return _beeps(6, 2600, 0.06, 0.04)


def spatula_clink():
    sec = 0.35
    x = sum(np.sin(2 * np.pi * f * t(sec)) * decay(sec, r) * a for f, r, a in ((2350, 14, 1.0), (3720, 20, 0.6), (5100, 28, 0.35)))
    return norm(x + highpass(noise(sec), 0.5) * decay(sec, 60) * 0.4, 0.75)


SOUNDS = dict(fry_drop_sizzle=fry_drop_sizzle, oil_crackle=oil_crackle, fry_lift=fry_lift, oil_drip=oil_drip,
              fryer_beep=fryer_beep, fryer_alarm=fryer_alarm, spatula_clink=spatula_clink)


if __name__ == "__main__":
    for name, fn in SOUNDS.items():
        synth.write_wav(M.OUT / f"{name}.wav", fn())
        print("wrote", name)
