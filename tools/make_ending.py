"""Ending cutscene: Sean carries a passed-out Jayvee home at dusk, then THE END.
Run from anywhere:  python tools/make_ending.py        -> assets/ending_cutscene.mp4
Preview stills:     python tools/make_ending.py 3 8 14  -> /tmp/ending_<t>.png   (needs Pillow, numpy, ffmpeg)"""
import math, os, random, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CH = os.path.join(ROOT, "assets", "gen", "characters")
SND = os.path.join(ROOT, "assets", "sounds")
OUT = os.path.join(ROOT, "assets", "ending_cutscene.mp4")
W, H, FPS, TOTAL = 1920, 1080, 30, 21.5
D, V, SEAN_X, FEET = 2640, 240, 640, 965          # scroll distance, walk speed (px/s), Sean's screen x, feet y
DOOR_X = D + 1300                                 # house door in world pixels
T_WALK, T_ARRIVE = 1.0, 1.0 + D / V + (1300 - SEAN_X) / V    # start walking / reach the door (~14.75 s)
CAPTIONS = [(2.0, 5.0, "Sean", "Ten burgers, Jayvee. TEN."), (6.2, 9.2, "Sean", "Next time, we split the burgers."),
            (10.0, 12.6, "Jayvee", "...zzz... more fries... zzz..."), (13.4, 15.6, "Sean", "Home sweet home.")]


def font(size):
    for n in ("LiberationSans-Bold.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sprite(name, h):
    im = Image.open(os.path.join(CH, name + ".png")).convert("RGBA")
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


def passed_out(h):
    """Jayvee with X eyes (so he looks knocked out), scaled to height h."""
    im = Image.open(os.path.join(CH, "jayvee_hungry.png")).convert("RGBA")
    d = ImageDraw.Draw(im)
    for cx in (190, 356):
        d.ellipse([cx - 64, 213, cx + 64, 337], fill=(245, 245, 250, 255))
        for a, b in (((-34, -30), (34, 30)), ((-34, 30), (34, -30))):
            d.line([cx + a[0], 275 + a[1], cx + b[0], 275 + b[1]], fill=(20, 20, 30, 255), width=14)
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


# ------------------------------------------------------------------ background layers
def make_sky():
    a = np.zeros((H, W, 3), np.float32)
    stops = [(0.0, (38, 28, 78)), (0.55, (150, 70, 110)), (0.72, (250, 150, 90)), (1.0, (250, 150, 90))]
    for y in range(H):
        f = y / H
        for (f0, c0), (f1, c1) in zip(stops, stops[1:]):
            if f0 <= f <= f1:
                k = (f - f0) / (f1 - f0)
                a[y, :] = [c0[i] + (c1[i] - c0[i]) * k for i in range(3)]
    im = Image.fromarray(a.astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    rnd = random.Random(4)
    for _ in range(90):
        x, y, r = rnd.randint(0, W), rnd.randint(0, 380), rnd.choice((1, 1, 2))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(110, 230)))
    glow = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([100, 100, 300, 300], fill=(255, 235, 170, 120))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(35)), (1300, 0))
    d.ellipse([1430, 130, 1570, 270], fill=(255, 244, 205, 255))
    return im


def make_far(width):
    im = Image.new("RGBA", (width, H), (0, 0, 0, 0))
    d, rnd, x = ImageDraw.Draw(im), random.Random(7), 0
    while x < width:
        w, h = rnd.randint(90, 170), rnd.randint(120, 380)
        d.rectangle([x, 720 - h, x + w, H], fill=(72, 46, 92, 255))
        for wy in range(720 - h + 20, 700, 38):
            for wx in range(x + 14, x + w - 20, 34):
                if rnd.random() < 0.4:
                    d.rectangle([wx, wy, wx + 14, wy + 20], fill=(255, 210, 120, 255))
        x += w + rnd.randint(0, 30)
    return im


def make_mid(width):
    im = Image.new("RGBA", (width, H), (0, 0, 0, 0))
    d, rnd, x = ImageDraw.Draw(im), random.Random(3), 80
    d.rectangle([0, 830, width, H], fill=(30, 52, 62, 255))
    while x < width:
        r = rnd.randint(60, 92)
        d.rectangle([x - 9, 830 - 130, x + 9, 840], fill=(40, 30, 50, 255))
        for dx, dy, k in ((0, -190, 1.0), (-r * .6, -140, .8), (r * .6, -140, .8)):
            d.ellipse([x + dx - r * k, 830 + dy - r * k, x + dx + r * k, 830 + dy + r * k], fill=(32, 66, 76, 255))
        x += rnd.randint(260, 380)
    return im


def make_near(width):
    im = Image.new("RGBA", (width, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 840, width, 905], fill=(46, 88, 70, 255))                      # grass strip
    for y in range(905, H):                                                        # pavement
        k = (y - 905) / (H - 905)
        d.line([0, y, width, y], fill=(int(158 - 38 * k), int(128 - 28 * k), int(128 - 22 * k), 255))
    for x in range(0, width, 220):
        d.line([x, 905, x - 60, H], fill=(105, 85, 92, 255), width=3)
    for lx in range(500, DOOR_X - 500, 760):                                       # street lamps
        d.rectangle([lx - 7, 380, lx + 7, 905], fill=(40, 35, 50, 255))
        d.rectangle([lx - 7, 380, lx + 60, 392], fill=(40, 35, 50, 255))
        g = Image.new("RGBA", (500, 500), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([150, 150, 350, 350], fill=(255, 225, 140, 150))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(45)), (lx + 40 - 250, 400 - 250))
        d.ellipse([lx + 38, 388, lx + 82, 412], fill=(255, 238, 170, 255))
    x0 = DOOR_X                                                                    # the house
    d.rectangle([x0 - 380, 440, x0 + 380, 905], fill=(205, 150, 120, 255))
    d.polygon([(x0 - 440, 445), (x0, 230), (x0 + 440, 445)], fill=(112, 52, 62, 255))
    for wx in (-250, 170):
        d.rectangle([x0 + wx - 12, 548, x0 + wx + 92, 712], fill=(90, 60, 50, 255))
        d.rectangle([x0 + wx, 560, x0 + wx + 80, 700], fill=(255, 218, 135, 255))
        d.line([x0 + wx + 40, 560, x0 + wx + 40, 700], fill=(90, 60, 50, 255), width=5)
    d.rectangle([x0 - 78, 552, x0 + 78, 905], fill=(95, 58, 46, 255))              # door frame
    d.rectangle([x0 - 150, 880, x0 + 150, 920], fill=(120, 90, 80, 255))
    d.rectangle([x0 - 150, 905, x0 + 150, 925], fill=(150, 60, 60, 255))           # doormat
    return im


SKY, FAR, MID, NEAR = make_sky(), make_far(W + int(.25 * D)), make_mid(W + int(.55 * D)), make_near(DOOR_X + W)
SEAN = [sprite(f"sean_walkr_{c}", 620) for c in "abcd"]
JAY = passed_out(440)
BOTTOM = round(922 * 620 / 946)                       # sean sprite: visible feet row
SHADOW = Image.new("RGBA", (360, 70), (0, 0, 0, 0))
ImageDraw.Draw(SHADOW).ellipse([0, 0, 360, 70], fill=(0, 0, 0, 110))
SHADOW = SHADOW.filter(ImageFilter.GaussianBlur(8))


def outline_text(d, xy, text, f, fill, anchor="mm", sw=5):
    d.text(xy, text, font=f, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=(20, 12, 30, 255))


def render(t):
    cam = min(max(V * (t - T_WALK), 0), D)
    frame = SKY.copy()
    for layer, k in ((FAR, .25), (MID, .55), (NEAR, 1.0)):
        o = int(cam * k)
        part = layer.crop((o, 0, o + W, H))
        frame.paste(part, (0, 0), part)
    walking = T_WALK <= t < T_ARRIVE
    sx = SEAN_X + max(0, min(V * (t - 12.0), 1300 - SEAN_X)) if t >= 12.0 else SEAN_X
    sx = min(sx, 1300)
    # warm light spills out of the door once it opens
    door = min(max((t - T_ARRIVE + 0.3) / 0.7, 0), 1)
    if door > 0:
        dx = DOOR_X - cam
        lit = Image.new("RGBA", (156, 353), (255, 214, 130, int(255 * door)))
        frame.paste(lit, (int(dx - 78), 552), lit)
    # Sean + Jayvee on a small canvas so they can fade together at the door
    CW = 1000
    canvas = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
    step = (t - T_WALK) * 5 if walking else 0
    bob = abs(math.sin(step * math.pi / 2)) * 9 if walking else 0
    sean = SEAN[int(step) % 4]
    top = 940 - BOTTOM - bob
    canvas.paste(sean, ((CW - sean.width) // 2, int(top)), sean)
    sway = 82 + 2.5 * math.sin(t * 3.1)
    jay = JAY.rotate(sway, expand=True, resample=Image.BICUBIC)
    jx, jy = CW // 2 + 6, top + 0.62 * 620 + 15
    canvas.paste(jay, (int(jx - jay.width / 2), int(jy - jay.height / 2)), jay)
    d = ImageDraw.Draw(canvas)
    for i, ch in enumerate("zZZ"):                                      # snoring Zzz drifting up from Jayvee's head
        ph = (t * 0.8 + i * 0.33) % 1.0
        outline_text(d, (jx - 250 - i * 8 + 18 * math.sin(ph * 6), jy - 150 - ph * 190), ch, font(54 + 24 * i),
                     (255, 255, 255, int(255 * math.sin(ph * math.pi))), sw=4)
    alpha = 1 - min(max((t - 15.2) / 0.7, 0), 1)
    canvas.putalpha(canvas.getchannel("A").point(lambda v: int(v * alpha)))
    frame.paste(SHADOW, (int(sx - 180), FEET - 28), SHADOW)
    frame.paste(canvas, (int(sx - CW // 2), FEET - 940), canvas)
    # captions
    for t0, t1, who, text in CAPTIONS:
        if t0 <= t < t1:
            a = min((t - t0) / 0.3, (t1 - t) / 0.3, 1)
            bar = Image.new("RGBA", (1300, 120), (0, 0, 0, int(165 * a)))
            frame.paste(bar, ((W - 1300) // 2, 940), bar)
            d = ImageDraw.Draw(frame)
            d.text((W // 2, 1000), f"{who}: {text}", font=font(48), fill=(255, 255, 255, int(255 * a)), anchor="mm")
    frame = frame.convert("RGB")
    if t >= 17.6:                                                    # THE END card
        frame = Image.new("RGB", (W, H), (8, 6, 14))
        a1, a2 = min((t - 17.8) / 0.8, 1), min((t - 18.8) / 0.8, 1)
        d = ImageDraw.Draw(frame)
        if a1 > 0:
            d.text((W // 2, H // 2 - 30), "THE END", font=font(190), fill=(int(255 * a1), int(205 * a1), int(70 * a1)), anchor="mm")
        if a2 > 0:
            d.text((W // 2, H // 2 + 120), "Nak Satu McSpecial Request", font=font(48), fill=(int(235 * a2),) * 3, anchor="mm")
    fade = max(1 - t / 1.0, 0, min(max(t - 16.6, 0), 1.0) if t < 17.6 else 0, min(max(t - 20.6, 0) / 0.8, 1))
    return Image.blend(frame, Image.new("RGB", (W, H), (0, 0, 0)), fade) if fade > 0 else frame


# ------------------------------------------------------------------ audio
def read_wav(name):
    try:
        with wave.open(os.path.join(SND, name)) as w:
            raw = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
            return raw.reshape(-1, w.getnchannels()).mean(axis=1) if w.getnchannels() > 1 else raw
    except Exception:
        return None


def make_audio(path, sr=44100):
    out = np.zeros(int(sr * TOTAL), np.float32)

    def add(x, at, vol):
        i = int(at * sr)
        if i < len(out):
            out[i:i + len(x)] += (x * vol)[:len(out) - i]

    def note(f, dur):                                               # soft plucked note
        t = np.arange(int(sr * dur)) / sr
        return (np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t)) * np.exp(-3 * t) * np.minimum(1, t * 120)

    chords = [(220, 261.63, 329.63), (174.61, 220, 261.63), (261.63, 329.63, 392), (196, 246.94, 293.66)]
    beat, t0, n = 0.45, 0.5, 0
    while t0 < 17.4:
        c = chords[(n // 8) % 4]
        add(note(c[[0, 1, 2, 1, 0, 1, 2, 1][n % 8]] * (1 if n % 8 else .5), 1.6), t0, .16)
        t0, n = t0 + beat, n + 1
    for f in (261.63, 329.63, 392, 523.25):                          # closing chord under THE END
        add(note(f, 3.6) * np.exp(1.8 * np.arange(int(sr * 3.6)) / sr * .35), 17.7, .13)
    step, chime = read_wav("footstep.wav"), read_wav("door_chime.wav")
    if step is not None:
        for s in np.arange(T_WALK + 0.2, T_ARRIVE, 0.4):
            add(step[:int(sr * .35)], s, .45)
    if chime is not None:
        add(chime, T_ARRIVE - 0.2, .5)
    out *= np.clip(TOTAL - np.arange(len(out)) / sr, 0, 1.2) / 1.2     # fade the last second
    out = np.clip(out / max(np.abs(out).max(), 1e-6) * .9, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    if len(sys.argv) > 1:                                            # stills for a quick look
        for s in sys.argv[1:]:
            render(float(s)).save(os.path.join(tempfile.gettempdir(), f"ending_{s}.png"))
        sys.exit()
    tmp = tempfile.mkdtemp()
    wav, silent = os.path.join(tmp, "a.wav"), os.path.join(tmp, "v.mp4")
    make_audio(wav)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                          "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for i in range(int(TOTAL * FPS)):
        p.stdin.write(render(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "160k", "-shortest", OUT], check=True)
    print("wrote", OUT)
