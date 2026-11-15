"""Generate the S3 sound effects with numpy (no third-party audio) into assets/sounds/*.wav.

python tools/make_sfx.py [--no-voice]

Every file name matches the id the game asks for (docs/08 names + the S3 extras), so the
"MISSING sound:" lines disappear and the game plays these instead of the stand-in beeps.
Loops are made seamless by cross-fading the tail into the head. Replace any file with a real
recording later: the loader prefers real files by name, nothing else changes.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from part3 import config as C  # noqa: E402
from part3.core import synth  # noqa: E402

SR = synth.SR
rng = np.random.default_rng(7)
OUT = ROOT / "assets" / "sounds"


def t(sec): return np.arange(int(round(SR * sec))) / SR
def noise(sec): return rng.uniform(-1, 1, int(round(SR * sec)))


def lowpass(x, k):
    """One-pole low-pass, k in 0..1 (smaller = darker)."""
    y = np.empty_like(x); a = 0.0
    for i, v in enumerate(x):
        a += k * (v - a); y[i] = a
    return y


def highpass(x, k): return x - lowpass(x, k)
def bandpass(x, lo, hi): return lowpass(highpass(x, lo), hi)


def env(n, a=0.005, r=0.05):
    e = np.ones(n); ia, ir = max(1, int(SR * a)), max(1, int(SR * r))
    e[:ia] = np.linspace(0, 1, ia); e[-ir:] = np.linspace(1, 0, ir)
    return e


def decay(sec, rate=6.0): return np.exp(-rate * t(sec))


def seamless(x, fade=0.08):
    """Cross-fade the tail into the head so the loop has no click."""
    f = int(SR * fade)
    y = x[:-f].copy()
    y[:f] = y[:f] * np.linspace(0, 1, f) + x[-f:] * np.linspace(1, 0, f)
    return y


def norm(x, peak=0.9): return x / max(1e-9, np.abs(x).max()) * peak


def pops(sec, rate, bright, depth=0.9):
    """Random little pops/crackles (oil bubbles, sizzle)."""
    out = np.zeros(int(round(SR * sec)))
    for _ in range(int(sec * rate)):
        i = rng.integers(0, len(out) - 600)
        n = int(SR * rng.uniform(0.004, 0.02))
        out[i:i + n] += rng.uniform(-1, 1, n) * np.exp(-np.linspace(0, 7, n)) * rng.uniform(0.2, 1) * depth
    return highpass(out, bright)


# ---------------------------------------------------------------- loops
def frying():
    x = bandpass(noise(3.4), 0.05, 0.5) * 0.25 + pops(3.4, 90, 0.2) * 1.0 + lowpass(noise(3.4), 0.02) * 0.4
    return seamless(norm(x))


def sizzling():
    x = highpass(noise(3.4), 0.25) * (0.5 + 0.5 * np.abs(lowpass(noise(3.4), 0.01)) * 8) + pops(3.4, 140, 0.4) * 0.8
    return seamless(norm(x))


def flowing():
    tt = t(2.4)
    base = bandpass(noise(2.4), 0.04, 0.35)
    warble = 0.6 + 0.4 * np.sin(2 * np.pi * 7 * tt) * np.sin(2 * np.pi * 2.3 * tt)
    gurgle = np.sin(2 * np.pi * (180 + 90 * np.sin(2 * np.pi * 3 * tt)) * tt) * 0.2
    return seamless(norm(base * warble + gurgle))


def machine():
    tt = t(4.2)
    hum = np.sin(2 * np.pi * 60 * tt) * 0.4 + np.sin(2 * np.pi * 120 * tt) * 0.25 + np.sin(2 * np.pi * 180 * tt) * 0.1
    rumble = lowpass(noise(4.2), 0.03) * 0.8
    out = hum + rumble
    for start in (0.9, 2.9):      # a fryer-timer beep twice per loop
        i = int(SR * start); n = int(SR * 0.12)
        out[i:i + n] += np.sin(2 * np.pi * 1760 * t(0.12)) * env(n, 0.005, 0.03) * 0.35
    return seamless(norm(out, 0.8))


# ---------------------------------------------------------------- one-shots
def soda_activate():
    click = np.zeros(int(round(SR * 0.7))); n = int(SR * 0.02)
    click[:n] = noise(0.02) * np.exp(-np.linspace(0, 6, n))
    valve = np.sin(2 * np.pi * 140 * t(0.7)) * decay(0.7, 9) * 0.5
    fizz = highpass(noise(0.7), 0.3) * np.clip(t(0.7) / 0.05, 0, 1) * decay(0.7, 3.5) * 0.6
    return norm(click + valve + fizz)


def pop(): return norm(np.sin(2 * np.pi * np.linspace(500, 1400, int(SR * 0.09)) * t(0.09)) * decay(0.09, 25))
def pop_basket(): return norm(synth.sweep(300, 700, 0.14) * decay(0.14, 14) + noise(0.14) * 0.05)
def thunk_grab(): return norm(lowpass(noise(0.12), 0.1) * decay(0.12, 25) + np.sin(2 * np.pi * 110 * t(0.12)) * decay(0.12, 25))
def thunk_patty(): return norm(lowpass(noise(0.2), 0.08) * decay(0.2, 18) * 0.6 + np.sin(2 * np.pi * 85 * t(0.2)) * decay(0.2, 16) + pops(0.2, 60, 0.4) * 0.3)


def splash_oil():
    return norm(bandpass(noise(0.6), 0.05, 0.5) * decay(0.6, 5) + pops(0.6, 120, 0.3) * decay(0.6, 3))


def whoosh():
    n = int(SR * 0.5); sweep_gain = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
    return norm(bandpass(noise(0.5), 0.03, 0.2 + 0.2 * sweep_gain.mean()) * sweep_gain)


def whoosh_flick():
    n = int(SR * 0.28); g = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5
    return norm(highpass(noise(0.28), 0.1) * g + np.sin(2 * np.pi * np.linspace(300, 900, n) * t(0.28)) * g * 0.15)


def ding_printer():
    out = np.zeros(int(round(SR * 1.1)))
    for k in range(5):            # receipt printer: five quick chirps, then a bell
        i = int(SR * 0.07 * k); n = int(SR * 0.04)
        out[i:i + n] += noise(0.04) * np.exp(-np.linspace(0, 5, n)) * 0.7
    i = int(SR * 0.4); tt = t(0.7)
    out[i:i + len(tt)] += (np.sin(2 * np.pi * 1318 * tt) + 0.4 * np.sin(2 * np.pi * 2637 * tt)) * decay(0.7, 5) * 0.6
    return norm(out)


def ding_station():
    tt = t(0.7)
    return norm((np.sin(2 * np.pi * 988 * tt) + 0.5 * np.sin(2 * np.pi * 1976 * tt)) * decay(0.7, 6))


def chime():
    out = np.zeros(int(round(SR * 0.9)))
    for k, f in enumerate((523, 659, 784, 1046)):
        i = int(SR * 0.08 * k); tt = t(0.6)
        out[i:i + len(tt)] += np.sin(2 * np.pi * f * tt) * decay(0.6, 6) * 0.6
    return norm(out)


def fail():
    tt = t(0.7)
    saw = (2 * ((np.linspace(200, 60, len(tt)) * tt) % 1) - 1)
    return norm(lowpass(saw, 0.2) * decay(0.7, 3) + noise(0.7) * 0.05 * decay(0.7, 8))


def fail_soft(): return norm(np.sin(2 * np.pi * np.linspace(330, 200, int(SR * 0.22)) * t(0.22)) * decay(0.22, 10))
def tick_timer(): return norm(np.sin(2 * np.pi * 1500 * t(0.05)) * decay(0.05, 40))


def squeak_voice():
    """Fallback 'panicked bark' when edge-tts is unavailable: two rising squeaks."""
    out = np.zeros(int(round(SR * 0.7)))
    for k, (f0, f1) in enumerate(((420, 760), (480, 880))):
        i = int(SR * 0.3 * k); n = int(SR * 0.22)
        out[i:i + n] += np.sin(2 * np.pi * np.linspace(f0, f1, n).cumsum() / SR) * env(n, 0.02, 0.06)
    return norm(out, 0.6)


def music(kind):
    return synth.music_layer(kind)


# ---- S5 Tray Run (docs/08 names: crowd, walking, jumping, slipping) ----
def crowd():
    """Restaurant murmur: band-passed noise with slow random swells, no words."""
    sec = 6.0
    x = bandpass(noise(sec), 0.02, 0.12)
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.31 * t(sec)) * np.sin(2 * np.pi * 0.17 * t(sec) + 1.0)
    clink = pops(sec, 1.2, 0.9) * 0.25
    return norm(seamless(x * swell + clink, 0.4), 0.7)


def walking(): return norm(lowpass(noise(0.11), 0.25) * decay(0.11, 30) + np.sin(2 * np.pi * 140 * t(0.11)) * decay(0.11, 35) * 0.6)
def jumping(): return norm(synth.sweep(260, 760, 0.22) * decay(0.22, 7) * env(int(SR * 0.22)))


def slipping():
    skid = bandpass(noise(0.35), 0.2, 0.6) * np.linspace(1, 0.2, int(SR * 0.35)) * 0.6 + synth.sweep(900, 250, 0.35) * 0.5
    thud = lowpass(noise(0.3), 0.06) * decay(0.3, 12) + np.sin(2 * np.pi * 70 * t(0.3)) * decay(0.3, 10)
    return norm(np.concatenate([skid * env(len(skid)), thud]))


def tray_clatter():
    out = np.zeros(int(SR * 0.7))
    for i, f in enumerate((1900, 2600, 1500, 3100)):
        seg = (np.sin(2 * np.pi * f * t(0.25)) + noise(0.25) * 0.4) * decay(0.25, 18)
        a = int(SR * (0.02 + i * 0.11)); out[a:a + len(seg)] += seg * (1 - i * 0.18)
    return norm(out)


# ---- scene music (procedural songs, one per phase of a scene: audio.play_track) ----
def midi(n): return 440.0 * 2 ** ((n - 69) / 12)


def tone(freq, sec, kind="keys", vol=1.0):
    """One note. keys = soft electric piano, bass = round bass, lead = square-ish chip lead, brass = buzzy horn."""
    tt = t(sec)
    if kind == "keys":
        x = np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(4 * np.pi * freq * tt) * np.exp(-6 * tt)
        e = np.exp(-2.2 * tt)
    elif kind == "bass":
        x = np.sin(2 * np.pi * freq * tt) + 0.25 * np.sin(4 * np.pi * freq * tt)
        e = np.exp(-3.0 * tt)
    elif kind == "lead":
        x = np.tanh(3 * np.sin(2 * np.pi * freq * tt)) * 0.6 + 0.2 * np.sin(6 * np.pi * freq * tt)
        e = np.exp(-4.0 * tt)
    else:   # brass
        vib = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * tt)
        ph = 2 * np.pi * np.cumsum(freq * vib) / SR
        x = np.tanh(2.2 * np.sin(ph)) + 0.3 * np.sin(2 * ph)
        e = np.minimum(1, tt / 0.04) * np.exp(-1.2 * tt)
    return x * e * env(len(x), 0.004, min(0.05, sec / 3)) * vol


def kick(): return np.sin(2 * np.pi * np.cumsum(np.linspace(150, 45, int(SR * 0.18))) / SR) * decay(0.18, 14)
def snare(): return highpass(noise(0.16), 0.3) * decay(0.16, 18) * 0.7 + np.sin(2 * np.pi * 190 * t(0.16)) * decay(0.16, 25) * 0.4
def hat(): return highpass(noise(0.05), 0.6) * decay(0.05, 70) * 0.35
def shaker():
    x = bandpass(noise(0.07), 0.4, 0.9)
    return x * env(len(x), 0.02, 0.04) * 0.25


def song(bpm, bars, parts):
    """parts: list of (beat, generator) with beats from the start; returns a seamless loop."""
    beat = 60.0 / bpm
    total = int(SR * beat * 4 * bars)
    out = np.zeros(total + SR * 2)
    for b, snd in parts:
        a = int(SR * b * beat)
        n = min(len(snd), len(out) - a)
        out[a:a + n] += snd[:n]
    tail = out[total:total + SR * 2]          # notes ringing past the loop point wrap to the start
    out = out[:total]
    out[:len(tail)] += tail[:total]
    return norm(out, 0.8)


def chord_notes(root, kind):
    return [root + i for i in {"maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "7": (0, 4, 7, 10), "m": (0, 3, 7), "maj": (0, 4, 7)}[kind]]


def music_s5_intro():
    """Before the run: relaxed lounge (98 bpm). Fmaj7 Em7 Dm7 Cmaj7, soft keys, walking bass, shaker."""
    bpm, parts = 98, []
    prog = [(53, "maj7"), (52, "m7"), (50, "m7"), (48, "maj7")] * 2
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for hit in (0, 1.5, 2.5):                                  # syncopated comping
            for n in chord_notes(root + 12, kind):
                parts.append((b0 + hit, tone(midi(n), 0.9, "keys", 0.22)))
        for i, step in enumerate((0, 7, 12, 7)):                   # walking bass
            parts.append((b0 + i, tone(midi(root - 12 + step), 0.55, "bass", 0.55)))
        for e in range(8):
            parts.append((b0 + e * 0.5, shaker()))
        parts.append((b0, kick() * 0.4))
    melody = [77, 76, 72, 74, None, 72, 69, 72, 76, 74, 72, 71, None, 69, 67, None]
    for i, n in enumerate(melody):                             # lazy whistle-like tune
        if n:
            parts.append((i * 2, tone(midi(n), 0.8, "keys", 0.3)))
    return song(bpm, len(prog), parts)


def music_s5_run():
    """During the run: chase music (150 bpm). Am F C G, driving 8th bass, chip lead, full drums."""
    bpm, parts = 150, []
    prog = [(57, "m"), (53, "maj"), (48, "maj"), (55, "maj")] * 2
    for bar, (root, kind) in enumerate(prog):
        b0 = bar * 4
        for e in range(8):                                          # driving bass, octave bounce
            parts.append((b0 + e * 0.5, tone(midi(root - 24 + (12 if e % 2 else 0)), 0.22, "bass", 0.6)))
        notes = chord_notes(root, kind)
        for e in range(8):                                          # fast arpeggio
            parts.append((b0 + e * 0.5, tone(midi(notes[e % 3] + 12), 0.2, "lead", 0.12)))
        for q in range(4):
            parts.append((b0 + q, kick() * 0.8))
            if q % 2:
                parts.append((b0 + q, snare()))
        for e in range(8):
            parts.append((b0 + e * 0.5 + 0.25, hat()))
    hook = [81, 79, 76, 79, 81, 84, 83, 81, 79, 76, 74, 76, 79, 76, 72, 74]
    for i, n in enumerate(hook):                                # catchy hook, half notes
        parts.append((i * 2, tone(midi(n), 0.42, "lead", 0.22)))
        parts.append((i * 2 + 1, tone(midi(n), 0.3, "lead", 0.14)))
    return song(bpm, len(prog), parts)


def jingle_win():
    """Short victory fanfare: rising arpeggio, then a held major chord with a drum roll."""
    out = np.zeros(int(SR * 2.4))
    for i, n in enumerate((60, 64, 67, 72, 76)):
        seg = tone(midi(n), 0.3, "brass", 0.5); a = int(SR * i * 0.11); out[a:a + len(seg)] += seg
    for n in (60, 64, 67, 72):
        seg = tone(midi(n + 12), 1.6, "brass", 0.3); a = int(SR * 0.6); out[a:a + len(seg)] += seg
    for i in range(10):
        seg = snare() * (0.3 + i * 0.05); a = int(SR * (0.05 + i * 0.05)); out[a:a + len(seg)] += seg
    seg = kick(); a = int(SR * 0.6); out[a:a + len(seg)] += seg
    return norm(out)


def jingle_fail():
    """Sad trombone: three falling 'wah' notes and a long wobbling last one."""
    out = np.zeros(int(SR * 3.0))
    for i, (n, d) in enumerate(((62, 0.42), (61, 0.42), (60, 0.42), (59, 1.3))):
        seg = tone(midi(n - 12), d, "brass", 0.6)
        if i == 3:
            seg = seg * (1 + 0.35 * np.sin(2 * np.pi * 6 * t(d)))
        a = int(SR * i * 0.45); out[a:a + len(seg)] += seg
    return norm(lowpass(out, 0.35))


def amb_placeholder():
    """Room tone for the placeholder scenes: soft air + distant murmur (replaces the MISSING beep)."""
    sec = 5.0
    x = lowpass(noise(sec), 0.03) * 0.8 + bandpass(noise(sec), 0.03, 0.1) * (0.4 + 0.2 * np.sin(2 * np.pi * 0.4 * t(sec)))
    return norm(seamless(x, 0.4), 0.5)


SOUNDS = {
    "food_frying_sound": frying, "food_sizzling_sound": sizzling, "drink_flowing_sound": flowing,
    "mcd_machine_sound": machine, "soda_dispenser_activate_sound": soda_activate,
    "pop": pop, "pop_basket": pop_basket, "thunk": thunk_grab, "thunk_grab": thunk_grab, "thunk_patty": thunk_patty,
    "splash_oil": splash_oil, "whoosh": whoosh, "whoosh_flick": whoosh_flick, "ding_printer": ding_printer,
    "ding_station": ding_station, "chime": chime, "fail": fail, "fail_soft": fail_soft, "tick_timer": tick_timer,
    "crowd_background_noise": crowd, "sprite_walking_sound": walking, "sprite_jumping_sound": jumping,
    "sprite_slipping_sound": slipping, "tray_clatter": tray_clatter,
    "music_s5_intro": music_s5_intro, "music_s5_run": music_s5_run, "jingle_win": jingle_win,
    "jingle_fail": jingle_fail, "amb_placeholder": amb_placeholder,
    "music_calm": lambda: music("calm"), "music_mid": lambda: music("mid"), "music_tense": lambda: music("tense"),
}


def bark_with_tts():
    """edge-tts (tool use, needs internet once): a short panicked line for the boss shout."""
    try:
        import asyncio
        import edge_tts
        from imageio_ffmpeg import get_ffmpeg_exe
        mp3 = OUT / "vo_xuexian_shout.mp3"
        asyncio.run(edge_tts.Communicate("Faster, Sean!", "en-US-AnaNeural", rate="+25%", pitch="+8Hz").save(str(mp3)))
        wav = OUT / "vo_xuexian_shout.wav"
        subprocess.run([get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(mp3), "-ar", str(SR), "-ac", "1", str(wav)], check=True)
        mp3.unlink()
        return True
    except Exception as e:
        print("edge-tts unavailable, using synthesized squeak:", e)
        return False


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--no-voice", action="store_true"); a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    from make_music import OWNED            # newer, longer versions live in make_music.py
    for name, fn in SOUNDS.items():
        if name in OWNED:
            continue
        synth.write_wav(OUT / f"{name}.wav", fn())
        print("wrote", name)
    if a.no_voice or not bark_with_tts():
        synth.write_wav(OUT / "vo_xuexian_shout.wav", squeak_voice())
        print("wrote vo_xuexian_shout (synth)")


if __name__ == "__main__":
    main()
