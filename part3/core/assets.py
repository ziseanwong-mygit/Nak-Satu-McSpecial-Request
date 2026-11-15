"""Asset loader: reads assets/gen/** by id, falls back to labelled placeholders.

CLAUDE.md rule 5: never block on art. If an id is missing we draw a coloured
labelled box and log `MISSING <id>` once (console + logs/missing_assets.txt).

An id is a file stem ("sean_idle") or a sub-path without extension
("characters/sean_idle"). Stems must be unique inside assets/gen.
"""
import colorsys
import hashlib
import logging
import arcade
from PIL import Image, ImageDraw, ImageFont
from .. import config as C

log = logging.getLogger("part3.assets")
IMG_EXT = {".png", ".webp", ".jpg", ".jpeg"}
SND_EXT = (".wav", ".mp3", ".ogg", ".flac")


class Assets:
    def __init__(self):
        self._index: dict[str, object] = {}
        self._tex: dict[tuple, arcade.Texture] = {}
        self._snd: dict[str, object] = {}
        self.missing: set[str] = set()
        self.scan()

    # ---- index ----
    def scan(self):
        """Index every image under assets/gen by stem and by relative path."""
        self._index.clear()
        if not C.GEN_DIR.exists():
            return
        for p in C.GEN_DIR.rglob("*"):
            if p.suffix.lower() in IMG_EXT:
                rel = p.relative_to(C.GEN_DIR).with_suffix("").as_posix()
                self._index[rel] = p
                self._index.setdefault(p.stem, p)

    def has(self, asset_id: str) -> bool:
        return asset_id in self._index

    # ---- textures ----
    def texture(self, asset_id: str, size=(256, 256), color=None) -> arcade.Texture:
        """Texture for `asset_id`, or a labelled placeholder of `size` (w, h) pixels."""
        key = (asset_id, tuple(size) if asset_id not in self._index else None)
        tex = self._tex.get(key)
        if tex:
            return tex
        path = self._index.get(asset_id)
        if path is not None:
            # bounding-box hit box: nothing in the game collides sprites by pixel, and Arcade's default
            # (detailed outline traced pixel by pixel) cost ~0.1 s per character image at first use
            tex = arcade.load_texture(path, hit_box_algorithm=arcade.hitbox.algo_bounding_box)
        else:
            self._log_missing(asset_id)
            tex = arcade.Texture(self._placeholder_image(asset_id, size, color), hash=f"ph:{asset_id}:{size}")
        self._tex[key] = tex
        return tex

    @staticmethod
    def _placeholder_image(asset_id, size, color):
        w, h = int(size[0]), int(size[1])
        if color is None:   # stable pastel colour per id
            hue = int(hashlib.md5(asset_id.encode()).hexdigest()[:4], 16) / 65535
            color = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hue, 0.45, 0.95))
        img = Image.new("RGBA", (w, h), (*color[:3], 255))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w - 1, h - 1], outline=(20, 16, 24, 255), width=max(3, min(w, h) // 40))
        d.line([0, 0, w, h], fill=(20, 16, 24, 90), width=2)
        d.line([0, h, w, 0], fill=(20, 16, 24, 90), width=2)
        font = ImageFont.load_default(size=max(12, min(w, h) // 8))
        text = asset_id.replace("/", "/\n")
        box = d.multiline_textbbox((0, 0), text, font=font, align="center")
        d.multiline_text(((w - (box[2] - box[0])) / 2, (h - (box[3] - box[1])) / 2), text,
                         fill=(20, 16, 24, 255), font=font, align="center")
        return img

    # ---- sounds ----
    def sound_path(self, name: str):
        for d in C.SOUND_DIRS:
            for ext in SND_EXT:
                p = d / f"{name}{ext}"
                if p.exists():
                    return p
        return None

    def sound(self, name: str):
        """arcade.Sound or None (caller then uses the synthesized stand-in, see audio.py)."""
        if name in self._snd:
            return self._snd[name]
        p = self.sound_path(name)
        snd = arcade.load_sound(p) if p else None
        if snd is None:
            self._log_missing("sound:" + name)
        self._snd[name] = snd
        return snd

    # ---- missing log ----
    def _log_missing(self, key):
        if key in self.missing:
            return
        self.missing.add(key)
        print(f"MISSING {key}")
        try:
            C.LOG_DIR.mkdir(exist_ok=True)
            with open(C.LOG_DIR / "missing_assets.txt", "a", encoding="utf-8") as f:
                f.write(key + "\n")
        except OSError:
            pass


_assets: Assets | None = None


def get_assets() -> Assets:
    global _assets
    if _assets is None:
        _assets = Assets()
    return _assets
