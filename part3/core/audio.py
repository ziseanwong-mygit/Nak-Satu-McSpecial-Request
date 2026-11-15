"""AudioManager: buses, scene-scoped loops, dialogue ducking, adaptive music, talk blips.

Buses: music / amb / sfx / blip (volumes in config.VOL_BUS).
- Loops started with scoped=True are stopped by stop_scene_loops() on scene exit,
  so ambience never leaks into the next scene.
- Music is three synced looping layers (calm / mid / tense) crossfaded by
  set_intensity(0..1): scenes feed it timer/danger and the mix reacts (Quality Bar 4).
- While anything is `speaking` (typewriter running) music + ambience duck.
Real files in assets/sounds win; otherwise numpy stand-ins from synth.py play and the
id is logged MISSING by the asset loader.
"""
import random
import arcade
from .. import config as C
from . import synth
from .assets import get_assets
from .tween import clamp, smoothstep


class _Voice:
    __slots__ = ("player", "bus", "base", "scoped", "loop", "fade_out", "level", "name", "owner", "fade_time")

    def __init__(self, player, bus, base, scoped, loop, name):
        self.player, self.bus, self.base, self.scoped, self.loop, self.name = player, bus, base, scoped, loop, name
        self.fade_out = False
        self.level = 1.0        # 0..1 multiplier used for fades
        self.owner = None       # the scene that started this loop
        self.fade_time = 0.25   # seconds to fade out when stopped


class AudioManager:
    def __init__(self, debug=False):
        self.debug = debug
        self.master = C.VOL_MASTER
        self.muted = False
        self.voices: list[_Voice] = []
        self.assets = get_assets()
        self._synth_cache: dict[str, arcade.Sound] = {}
        self._blips: dict[str, list[arcade.Sound]] = {}
        self.duck = 1.0
        self._duck_target = 1.0
        self.speaking = 0           # counter: dialogue / VO
        self._meme_duck = 0.0       # seconds left of the meme-sound dip
        self.muffled = False        # slow-mo "underwater" feel (volume-only stand-in, no lowpass in pyglet)
        self.intensity = 0.0
        self._layers: dict[str, _Voice] = {}
        self._layer_target = {k: 0.0 for k in C.MUSIC_LAYERS}
        self._layer_level = {k: 0.0 for k in C.MUSIC_LAYERS}
        self.track: _Voice | None = None     # optional scene track that replaces the adaptive layers
        self.owner = None                    # scene being built/shown: tags the loops it starts

    # ---------- sound lookup ----------
    def _sound(self, name):
        """Real asset if present, else a synthesized stand-in written to .cache/synth."""
        snd = self.assets.sound(name)
        if snd is not None:
            return snd
        if name not in self._synth_cache:
            gen = synth.PLACEHOLDER_SFX.get(name.split("_")[0], synth.PLACEHOLDER_SFX["pop"])
            path = synth.write_wav(C.CACHE_DIR / "synth" / f"{name}.wav", gen())
            self._synth_cache[name] = arcade.load_sound(path)
        return self._synth_cache[name]

    def _synth_file(self, key, make):
        if key not in self._synth_cache:
            self._synth_cache[key] = arcade.load_sound(synth.write_wav(C.CACHE_DIR / "synth" / f"{key}.wav", make()))
        return self._synth_cache[key]

    def _play(self, snd, bus, volume, loop=False, pan=0.0, speed=1.0, scoped=False, name="") -> _Voice | None:
        try:
            player = snd.play(volume=0.0, pan=pan, loop=loop, speed=speed)
        except Exception as e:      # no audio device etc: game must still run
            if self.debug:
                print("[audio] play failed:", e)
            return None
        if player is None:
            return None
        v = _Voice(player, bus, volume, scoped, loop, name)
        v.owner = self.owner
        self.voices.append(v)
        self._apply(v)
        return v

    def _log(self, *a):
        if self.debug:
            print("[audio]", *a)

    # ---------- public: one-shots ----------
    def meme(self, key):
        """Meme sound effect for a comedy beat (config MEME_SFX / MEME_MOMENTS). Music and ambience dip under it."""
        if not C.MEME_SFX or key not in C.MEME_MOMENTS:
            return None
        name, vol = C.MEME_MOMENTS[key]
        self._meme_duck = C.MEME_DUCK_S
        for v in self.voices:                        # the failure sound that just started dips right away
            if v.bus == "sfx":
                self._apply(v)
        self._log("meme", name)
        return self._play(self._sound(name), "meme", vol, name=name)     # own bus: no sfx-bus attenuation, other sfx dip

    def sfx(self, name, volume=1.0, pan=0.0, speed=1.0):
        self._log("sfx", name)
        return self._play(self._sound(name), "sfx", volume, pan=pan, speed=speed, name=name)

    def blip(self, speaker):
        """One talk blip in the speaker's voice (numpy pitch, small random detune)."""
        spec = C.SPEAKERS.get(speaker, C.SPEAKERS[C.SPEAKER_DEFAULT])
        bank = self._blips.get(speaker)
        if bank is None:
            bank = [self._synth_file(f"blip_{speaker}_{i}", lambda i=i: synth.blip(spec["pitch"] * (1 + 0.09 * (i - 1)), spec["wave"]))
                    for i in range(3)]
            self._blips[speaker] = bank
        speed = 1.0 + random.uniform(-C.BLIP_PITCH_JITTER, C.BLIP_PITCH_JITTER)
        self._play(random.choice(bank), "blip", spec.get("gain", 1.0), speed=speed, name="blip")

    # ---------- public: loops ----------
    def loop(self, name, bus="amb", volume=1.0, scoped=True):
        """Looping ambience/sfx. scoped=True: stopped automatically when the scene exits."""
        self._log("loop", name)
        snd = self.assets.sound(name)
        if snd is None:
            snd = self._synth_file(f"loop_{name}", synth.amb_loop)
        return self._play(snd, bus, volume, loop=True, scoped=scoped, name=name)

    def stop(self, voice: _Voice | None, fade=0.25):
        if voice:
            voice.fade_out = True
            voice.fade_time = max(0.01, fade)

    def length(self, name) -> float:
        """Duration of a sound in seconds (0 if unknown); used to pace the typewriter to a VO clip."""
        snd = self.assets.sound(name)
        try:
            return float(snd.get_length()) if snd else 0.0
        except Exception:
            return 0.0

    def is_playing(self, voice: _Voice | None) -> bool:
        return voice is not None and voice in self.voices and not voice.fade_out and self._alive(voice)

    def stop_scene_loops(self, owner=None):
        """Fade out scene-scoped loops. With `owner`, only that scene's loops: the NEXT scene is
        built (and starts its ambience) before the old scene's on_hide_view runs, so a blanket
        stop would also kill the new scene's loops."""
        for v in self.voices:
            if v.scoped and (owner is None or v.owner is owner):
                v.fade_out = True
                if v is self.track:
                    self.track = None
        self.speaking = 0

    def cut_lines(self, owner=None):
        """Stop talk blips NOW (no fade). With `owner`, only the lines that scene started."""
        for v in list(self.voices):
            if v.bus == "blip" and (owner is None or v.owner is owner):
                self._kill(v)
                self.voices.remove(v)
        self.speaking = 0

    # ---------- adaptive music ----------
    def start_music(self):
        """Start the three layers together (kept in sync); real tracks: music_calm/mid/tense in assets/sounds."""
        if self._layers:
            return
        for k in C.MUSIC_LAYERS:
            snd = self.assets.sound(f"music_{k}") or self._synth_file(f"music_{k}", lambda k=k: synth.music_layer(k))
            v = self._play(snd, "music", 1.0, loop=True, name=f"music_{k}")
            if v:
                v.level = 0.0
                self._layers[k] = v
        self.set_intensity(self.intensity)

    def set_intensity(self, i: float):
        """0 calm .. 1 panic. Crossfades the layers (calm<->mid<->tense)."""
        self.intensity = clamp(i)
        self._layer_target["calm"] = clamp(1 - self.intensity * 2)
        self._layer_target["mid"] = clamp(1 - abs(self.intensity - 0.5) * 2)
        self._layer_target["tense"] = clamp(self.intensity * 2 - 1)
        # keep at least a whisper of calm so the bed never drops out
        self._layer_target["calm"] = max(self._layer_target["calm"], 0.15)

    # ---------- scene tracks (one named song per phase of a scene) ----------
    def play_track(self, name, volume=1.0):
        """Play a named looping song on the music bus (e.g. "music_s5_intro", then "music_s5_run").
        While a track plays the adaptive layers fade out; the previous track fades out; the new one
        fades in. Tracks are scene-scoped, so they stop on scene exit and the layers come back."""
        if self.track and self.track.name == name and not self.track.fade_out:
            return self.track
        self.stop_track()
        self._log("track", name)
        v = self.loop(name, "music", volume, scoped=True)
        if v:
            v.level = 0.0               # faded in by update()
        self.track = v
        return v

    def stop_track(self):
        if self.track:
            self.track.fade_out = True
        self.track = None

    def _track_on(self):
        return self.track is not None and not self.track.fade_out and self.track in self.voices

    # ---------- master volume / mute ----------
    def set_master(self, v):
        self.master = max(0.0, min(1.0, v))
        self.muted = False

    def toggle_mute(self):
        self.muted = not self.muted

    # ---------- ducking + mixing ----------
    def begin_speaking(self): self.speaking += 1
    def end_speaking(self): self.speaking = max(0, self.speaking - 1)

    def _bus_gain(self, v: _Voice):
        g = C.VOL_BUS[v.bus] * (0.0 if self.muted else self.master)
        if v.bus == "sfx" and self._meme_duck > 0:       # a meme sound is playing: the failure sounds step aside
            g *= C.MEME_SFX_DIP
        if v.bus in ("music", "amb"):
            g *= self.duck * (0.5 if self.muffled else 1.0)
        return g

    def _apply(self, v: _Voice):
        try:
            v.player.volume = max(0.0, min(1.0, v.base * v.level * self._bus_gain(v)))
        except Exception:
            pass

    def update(self, dt):
        was = self._meme_duck > 0
        self._meme_duck = max(0.0, self._meme_duck - dt)
        if was != (self._meme_duck > 0):
            for v in self.voices:
                if v.bus == "sfx":
                    self._apply(v)
        self._duck_target = C.DUCK_AMOUNT if (self.speaking or self._meme_duck > 0) else 1.0
        rate = (C.DUCK_ATTACK if self._duck_target < self.duck else C.DUCK_RELEASE)
        self.duck += (self._duck_target - self.duck) * min(1.0, dt / max(rate, 1e-3))

        for k, v in self._layers.items():       # music crossfade
            cur, tgt = self._layer_level[k], (0.0 if self._track_on() else self._layer_target[k])
            step = C.MUSIC_FADE_SPEED * dt
            cur += max(-step, min(step, tgt - cur))
            self._layer_level[k] = cur
            v.level = smoothstep(cur)

        if self._track_on() and self.track.level < 1.0:           # track fade-in
            self.track.level = min(1.0, self.track.level + dt / C.MUSIC_TRACK_FADE)
        elif self.track is not None and self.track not in self.voices:
            self.track = None

        keep = []
        for v in self.voices:
            if v.fade_out:
                v.level -= dt / v.fade_time
                if v.level <= 0:
                    self._kill(v)
                    continue
            elif not v.loop and not self._alive(v):
                continue
            self._apply(v)
            keep.append(v)
        self.voices = keep

    @staticmethod
    def _alive(v):
        try:
            return v.player.playing
        except Exception:
            return False

    @staticmethod
    def _kill(v):
        try:
            v.player.pause(); v.player.delete()
        except Exception:
            pass

    def shutdown(self):
        for v in self.voices:
            self._kill(v)
        self.voices.clear(); self._layers.clear()


_audio: AudioManager | None = None


def get_audio(debug=False) -> AudioManager:
    global _audio
    if _audio is None:
        _audio = AudioManager(debug)
    return _audio
