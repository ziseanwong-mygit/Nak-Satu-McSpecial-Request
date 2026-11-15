"""Frame-exact recorder: plays the game with a FIXED time step and writes mp4 (+ optional gif).

python tools/record.py [--scene N] [--demo] [--seconds 10] [--fps 30] [--width 1280] [--out recordings/x.mp4] [--gif]

Why fixed step instead of screen capture: the output is smooth and identical every run even if
the PC stutters. mp4 encoding uses the ffmpeg binary shipped with imageio-ffmpeg (optional tool
dependency); without it we write a GIF with Pillow only. Audio is NOT captured (video only);
mux the game audio in the editor or use OBS for the final demo video.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pyglet  # noqa: E402

pyglet.options["audio"] = ("directsound", "openal", "silent")

import arcade  # noqa: E402
from PIL import Image  # noqa: E402
from main_dev import build  # noqa: E402


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--demo", action="store_true", help="auto-play the placeholder flow")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--out", default=None)
    ap.add_argument("--gif", action="store_true")
    ap.add_argument("--overlay", action="store_true")
    ap.add_argument("--linger", type=float, default=0.8, help="seconds to keep recording after hand-off")
    a = ap.parse_args()

    out = Path(a.out) if a.out else ROOT / "recordings" / f"part3_s{a.scene}_{time.strftime('%H%M%S')}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    window, flow = build(a.scene, overlay=a.overlay, demo=a.demo, size=(1280, 720))
    flow.audio.master = 0.0                       # silent while recording

    w = a.width - a.width % 2
    h = int(round(w * 9 / 16)) // 2 * 2
    dt = 1.0 / a.fps
    ff = ffmpeg_exe()
    proc = None
    if ff and not a.gif:
        proc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                                 "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)],
                                stdin=subprocess.PIPE)
    gif_frames = []
    total = int(a.seconds * a.fps)
    linger_left = None
    for i in range(total):
        window.dispatch_events()
        # NOTE: no pyglet.clock.tick() here - it would fire the window's own scheduled on_update/on_draw
        # on top of our fixed-step calls and double the game speed.
        view = window.current_view
        view.on_update(dt)
        window.switch_to()
        view.on_draw()
        img = arcade.get_image().convert("RGB")
        if img.size != (w, h):
            img = img.resize((w, h), Image.LANCZOS)
        if proc:
            proc.stdin.write(img.tobytes())
        if a.gif or not proc:
            if i % 3 == 0:
                gif_frames.append(img.resize((640, 360)))
        window.flip()
        if flow.finished:                          # stop shortly after the hand-off screen appears
            linger_left = (linger_left if linger_left is not None else a.linger) - dt
            if linger_left <= 0:
                break
    if proc:
        proc.stdin.close(); proc.wait()
        print("wrote", out, f"({i + 1} frames, {(i + 1) / a.fps:.1f}s)")
    if gif_frames:
        gif = out.with_suffix(".gif")
        gif_frames[0].save(gif, save_all=True, append_images=gif_frames[1:], duration=int(1000 * 3 / a.fps), loop=0)
        print("wrote", gif)
    window.close()


if __name__ == "__main__":
    main()
