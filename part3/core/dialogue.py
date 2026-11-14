"""Dialogue: speech/thought bubbles in speaker colours, narration box, typewriter,
per-speaker talk blips, optional VO clip per line, and choice menus.

Text lives in part3/data/dialogue.json (rule 7); scenes call play_key("s1.intro").
Input (already converted to game coordinates by Scene): on_key / on_click / on_move.
"""
import json
import math
import arcade
from .. import config as C
from .draw import TextCache, outlined_rounded_rect, rounded_rect, alpha
from .tween import TweenManager, Value, Spring
from . import vo as vo_lookup
from . import teamui

_scratch = None


def _measure(text, size, bold=False):
    global _scratch
    if _scratch is None:
        _scratch = arcade.Text("x", 0, 0, font_size=size, font_name=C.FONT, bold=bold)
    _scratch.font_size, _scratch.bold, _scratch.text = size, bold, text
    return _scratch.content_width


def wrap(text, max_w, size, bold=False):
    """Greedy word wrap using real glyph widths, so the typewriter never reflows mid-line."""
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            trial = (cur + " " + word).strip()
            if cur and _measure(trial, size, bold) > max_w:
                lines.append(cur); cur = word
            else:
                cur = trial
        lines.append(cur)
    return lines


class _Line:
    def __init__(self, speaker, text, anchor, style, vo, on_done):
        self.speaker, self.text, self.anchor, self.style = speaker, text, anchor, style
        self.vo, self.on_done = vo, on_done
        narr = style == "narration" and not C.DIALOGUE_BAR
        size = C.BUBBLE_FONT_SIZE
        max_w = C.BUBBLE_MAX_W if not narr else C.W - 360
        max_h = C.BUBBLE_MAX_H if not narr else C.NARRATION_BOX_H - 74
        if C.DIALOGUE_BAR:              # every line (narrator too) goes in the team's text bar
            size, max_w, max_h = C.BAR_BODY_SIZE, C.BAR_TEXT_W * C.BAR_W / 1240, C.BAR_TEXT_H * C.BAR_W / 1240
        while True:                     # shrink the font until the text fits its box (never overflows)
            self.lines = wrap(text, max_w, size, narr)
            if len(self.lines) * size * C.TEXT_LINE_H <= max_h or size <= C.TEXT_MIN_SIZE:
                break
            size -= 2
        self.size = size
        self.wrapped = "\n".join(self.lines)
        self.w = max(_measure(l, size, narr) for l in self.lines)
        self.h = len(self.lines) * size * C.TEXT_LINE_H
        self.shown = 0.0
        self.pause = 0.0
        self.done_typing = False
        self.pop = Value(0.0)          # 0 -> 1 elastic pop-in
        self.bounce = Spring(0.0, 0.0, 400, 10)   # little hop on each new line
        self.leaving = False
        self.last_blip = 0
        self.done_t = 0.0
        self.tw = TweenManager()
        self.voice = None              # playing VO clip (audio _Voice) or None
        self.cps = C.TYPEWRITER_CPS    # typing speed; fitted to the clip length when voiced
        self.voice_left = 0.0          # seconds of clip still to play (own clock: works with any audio driver)


class Dialogue:
    def __init__(self, scene):
        self.scene = scene
        self.audio = scene.audio
        self.queue: list[_Line] = []
        self.cur: _Line | None = None
        self.choice = None             # dict(prompt, options, on_pick, hover, pop)
        self.text = TextCache()
        self.t = 0.0
        self._data = None
        self.auto = C.BUBBLE_AUTO_ADVANCE_S or None   # seconds to wait after typing, None = wait for input
        self.cps_mult = 1.0                           # demo/recorder speed-up
        self._last_end = -9.0                         # when the previous line left (keeps the bar up between lines)
        self.silent = False                           # True once the scene is being left: no new VO or blips

    # ------------------------------------------------------------------ API
    @property
    def busy(self): return self.cur is not None or bool(self.queue) or self.choice is not None

    def say(self, speaker, text, anchor=None, style=None, vo=None, on_done=None):
        """Queue one line. style: bubble | thought | narration (Narrator defaults to narration)."""
        style = style or ("narration" if speaker == "Narrator" else "bubble")
        self.queue.append(_Line(speaker, text, anchor, style, vo, on_done))

    def play(self, lines, anchors=None, on_done=None):
        """lines: [{"s": speaker, "t": text, "style"?: .., "vo"?: clip}, ...]"""
        anchors = anchors or {}
        for i, ln in enumerate(lines):
            last = i == len(lines) - 1
            self.say(ln["s"], ln["t"], anchors.get(ln["s"]), ln.get("style"), ln.get("vo"), on_done if last else None)

    def play_key(self, key, anchors=None, on_done=None):
        if self._data is None:
            self._data = json.loads(C.DIALOGUE_JSON.read_text(encoding="utf-8"))
        self.play(self._data[key], anchors, on_done)

    def ask(self, prompt, options, on_pick, speaker="Sean"):
        """Choice menu. on_pick(index, label). Keys 1..9 or click."""
        self.choice = dict(prompt=prompt, options=list(options), on_pick=on_pick, speaker=speaker,
                           hover=-1, pop=Value(0.0), picked=-1)
        self.scene.tweens.to(self.choice["pop"], "v", 1.0, 0.45, "out_back")
        self.audio.sfx("pop")

    # ------------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        if self.cur is None and self.queue and self.choice is None:
            self._start(self.queue.pop(0))
        c = self.cur
        if c:
            c.tw.update(dt)
            c.bounce.update(dt)
            c.voice_left -= dt
            if c.voice and (c.voice_left <= 0 or not self.audio.is_playing(c.voice)):
                c.voice = None
                c.done_typing = c.done_typing or c.shown >= len(c.wrapped)
                self._talk(c, False)
            if not c.leaving:
                self._type(c, dt)
                if c.done_typing and c.voice is None and self.auto is not None:   # auto-advance waits for the clip
                    c.done_t += dt
                    if c.done_t >= self.auto:
                        self._advance()
        if self.choice:
            ch = self.choice
            if ch["picked"] >= 0 and ch["pop"].v <= 0.02:
                cb, i, label = ch["on_pick"], ch["picked"], ch["options"][ch["picked"]]
                self.choice = None
                cb(i, label)

    def _start(self, line: _Line):
        self.cur = line
        self.scene.on_line_start(line)       # dramatic lines: camera push-in + cinema bars (Scene, Wow pass 2)
        if C.DIALOGUE_BAR and self.t - self._last_end < 0.25:
            line.pop.v = 1.0                 # next line of the same conversation: the bar stays where it is
        elif C.DIALOGUE_BAR:
            line.tw.to(line.pop, "v", 1.0, 0.25, "out_cubic")     # the bar slides up once per conversation
        else:
            line.tw.to(line.pop, "v", 1.0, C.BUBBLE_POP_TIME, "out_elastic")
        line.bounce.kick(5)
        self.audio.begin_speaking()
        clip = line.vo or vo_lookup.find_clip(line.speaker, line.text)
        if clip and not self.silent:
            self._start_voice(line, clip)

    def _start_voice(self, line: _Line, clip):
        """Voiced line: play the clip and fit the typewriter to its length, so the words appear
        as they are spoken (text done at VO_TYPE_LEAD of the clip). Blips stay quiet meanwhile."""
        line.voice = self.audio.vo(clip)
        secs = self.audio.length(clip)
        line.voice_left = secs or C.VO_FALLBACK_LEN
        if secs:
            lo, hi = C.VO_CPS_RANGE
            line.cps = max(lo, min(hi, len(line.wrapped) / max(0.2, secs * C.VO_TYPE_LEAD)))
        self._talk(line, True)          # mouth flaps for the whole clip

    def _type(self, c: _Line, dt):
        if c.done_typing:
            return
        if c.pause > 0:
            c.pause -= dt
            return
        c.shown = min(len(c.wrapped), c.shown + c.cps * self.cps_mult * dt)
        n = int(c.shown)
        if c.voice:                     # voiced: no blips or punctuation pauses, the clip sets the pace
            if c.shown >= len(c.wrapped):
                c.done_typing = True
            return
        if n - c.last_blip >= C.BLIP_EVERY_N_CHARS and n > 0:
            ch = c.wrapped[n - 1]
            if ch.isalnum() and not self.silent:     # letters only: "..." stays silent
                self.audio.blip(c.speaker)          # one babble blip per couple of letters
                self._talk(c, True)
            c.last_blip = n
        if n > 0 and c.wrapped[n - 1] in ".,!?" and c.shown < len(c.wrapped):
            c.pause = C.TYPEWRITER_PUNCT_PAUSE
        if c.shown >= len(c.wrapped):
            c.done_typing = True
            self._talk(c, False)

    def _talk(self, c, on):
        """Let the scene's rigs flap their mouths: scene.speaking_rigs maps speaker -> Rig."""
        rig = getattr(self.scene, "speaking_rigs", {}).get(c.speaker)
        if rig:
            rig.talking = on

    # ------------------------------------------------------------------ input
    def on_key(self, sym) -> bool:
        if self.choice:
            K, ch = arcade.key, self.choice
            i = sym - K.KEY_1
            n = len(ch["options"])
            if 0 <= i < n:
                self._pick(i)
            elif sym in (K.UP, K.W, K.LEFT, K.A, K.DOWN, K.S, K.RIGHT, K.D) and ch["picked"] < 0:
                step = -1 if sym in (K.UP, K.W, K.LEFT, K.A) else 1        # same keys as the team's Yes / No
                ch["hover"] = (max(0, ch["hover"]) + step) % n if ch["hover"] >= 0 else (0 if step > 0 else n - 1)
                self.audio.sfx("pop", 0.3, speed=1.4)
            elif sym in (K.ENTER, K.RETURN, K.SPACE) and ch["hover"] >= 0:
                self._pick(ch["hover"])
            return True
        if self.cur and sym in (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN):
            self._advance()
            return True
        return False

    def on_click(self, x, y) -> bool:
        if self.choice:
            i = self._hit(x, y)
            if i >= 0:
                self._pick(i)
            return True
        if self.cur:
            self._advance()
            return True
        return False

    def on_move(self, x, y):
        if self.choice and self.choice["picked"] < 0:
            h = self._hit(x, y)
            if h != self.choice["hover"] and h >= 0:
                self.audio.sfx("pop", 0.3, speed=1.4)
            self.choice["hover"] = h

    def _advance(self):
        c = self.cur
        if not c.done_typing:           # first press = finish typing instantly (a clip keeps playing)
            c.shown = len(c.wrapped)
            c.done_typing = True
            if not c.voice:
                self._talk(c, False)
            return
        c.leaving = True
        self.audio.end_speaking()
        if c.voice:                     # skipping a line cuts its clip
            self.audio.stop(c.voice, C.VO_STOP_FADE)
            c.voice = None
            self._talk(c, False)
        if C.DIALOGUE_BAR and self.queue:
            self._finish(c)             # more lines follow: swap the text, the bar stays
        elif C.DIALOGUE_BAR:
            c.tw.to(c.pop, "v", 0.0, 0.18, "in_cubic", on_done=lambda: self._finish(c))
        else:
            c.tw.to(c.pop, "v", 0.0, 0.18, "in_back", on_done=lambda: self._finish(c))

    def _finish(self, c):
        if self.cur is c:
            self.cur = None
        self._last_end = self.t
        self.scene.on_line_end(c)
        if c.on_done:
            c.on_done()

    def _pick(self, i):
        ch = self.choice
        if ch["picked"] >= 0:
            return
        ch["picked"] = i
        self.audio.sfx("chime")
        self.scene.tweens.to(ch["pop"], "v", 0.0, 0.3, "in_back", delay=0.15)

    # ------------------------------------------------------------------ layout helpers
    def _choice_size(self):
        return (C.CHOICE_PILL_W, C.CHOICE_PILL_H, C.CHOICE_PILL_GAP) if C.DIALOGUE_BAR else (C.CHOICE_W, C.CHOICE_H, C.CHOICE_GAP)

    def _choice_rects(self):
        ch = self.choice
        _, bh, gap = self._choice_size()
        n = len(ch["options"])
        total = n * bh + (n - 1) * gap
        top = C.H * 0.46 + total / 2
        return [(C.W / 2, top - bh / 2 - i * (bh + gap)) for i in range(n)]

    def _hit(self, x, y):
        if not self.choice:
            return -1
        bw, bh, _ = self._choice_size()
        for i, (cx, cy) in enumerate(self._choice_rects()):
            if abs(x - cx) <= bw / 2 and abs(y - cy) <= bh / 2:
                return i
        return -1

    # ------------------------------------------------------------------ draw (screen space)
    def draw(self):
        if self.cur and C.DIALOGUE_BAR:
            self._draw_bar(self.cur)
        elif self.cur:
            c = self.cur
            if c.style == "narration":
                self._draw_narration(c)
            else:
                self._draw_bubble(c)
        if self.choice:
            self._draw_choices_team() if C.DIALOGUE_BAR else self._draw_choices()

    def _draw_bar(self, c: _Line):
        """The team's dialogue bar (s4_common.DialogueBar / CutsceneView): text_bar.png at the bottom
        centre, speaker name on the gold plate, typewriter body text, blinking "Space / Click" when done.
        Narrator lines use the same bar with "Narrator" on the plate; thoughts are in italics."""
        bar = teamui.texture("text_bar.png")
        k = max(0.0, min(1.0, c.pop.v))
        if bar is None or k <= 0.01:
            return
        s = C.BAR_W / bar.width                         # image px -> screen px
        bh = bar.height * s
        bl = (C.W - C.BAR_W) / 2
        if C.BAR_POS == "top":          # top of the screen: the characters below stay fully visible
            bb = C.H - C.BAR_TOP_MARGIN - bh + (1 - k) * C.BAR_SLIDE
        else:
            bb = C.BAR_BOTTOM - (1 - k) * C.BAR_SLIDE
        arcade.draw_texture_rect(bar, arcade.LBWH(bl, bb, C.BAR_W, bh), alpha=int(255 * k))
        if k < 0.6:
            return
        name = c.speaker
        self.text.draw("bar_name", name, bl + 210 * s, bb + (bar.height - 50) * s, C.BAR_NAME_SIZE, C.BAR_NAME_COLOR,
                       font_name=C.FONT_BOLD, anchor_x="center", anchor_y="center")
        shown = c.wrapped[: int(c.shown)]
        t = self.text.get(f"bar_body{c.size}{c.style == 'thought'}", shown, c.size, C.INK, width=int(C.BAR_TEXT_W * s),
                          multiline=True, font_name=C.FONT, anchor_y="top", italic=(c.style == "thought"))
        t.x, t.y = bl + 70 * s, bb + (bar.height - 100) * s
        t.draw()
        if c.done_typing and int(self.t * 2) % 2 == 0:
            self.text.draw("bar_hint", C.BAR_HINT, bl + C.BAR_W - 105 * s, bb + 62 * s, 16, (150, 100, 70),
                           font_name=C.FONT_BOLD, anchor_x="right", anchor_y="center")

    def _draw_choices_team(self):
        """Choices like the team's "Eat at McDonald's?" screen: dimmed scene, big white question,
        red (picked) / grey pill buttons, hint line underneath."""
        ch = self.choice
        s = max(0.001, ch["pop"].v)
        bw, bh, _ = self._choice_size()
        rects = self._choice_rects()
        arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (6, 8, 18, int(170 * min(1, s))))
        top = rects[0][1] + bh / 2
        self.text.draw("ch_prompt", ch["prompt"], C.W / 2, top + 80 + 30 * (1 - min(1, s)), 52, C.WHITE,
                       anchor_x="center", anchor_y="center", font_name=C.FONT_BOLD)
        for i, (cx, cy) in enumerate(rects):
            picked = i == ch["hover"] or i == ch["picked"]
            grow = (1.05 + 0.012 * math.sin(self.t * 6) if picked else 1.0) * min(1.0, s)
            off = (1 - min(1, s)) * (300 if i % 2 else -300)           # alternate sides slide in
            teamui.draw_choice(cx + off, cy, bw, bh, picked, grow)
            if s < 0.7:
                continue
            self.text.draw(f"ch{i}", f"{i + 1}.  {ch['options'][i]}", cx + off, cy + 2, 30, C.WHITE,
                           anchor_x="center", anchor_y="center", font_name=C.FONT_BOLD)
        n = len(ch["options"])
        keys = " / ".join(str(i + 1) for i in range(n))
        self.text.draw("ch_hint", f"{keys}  or  Up / Down  to pick      Enter  or  Click  to confirm",
                       C.W / 2, rects[-1][1] - bh / 2 - 50, 16, C.MUTED, anchor_x="center", anchor_y="center", font_name=C.FONT)

    def _draw_bubble(self, c: _Line):
        spec = C.SPEAKERS.get(c.speaker, C.SPEAKERS[C.SPEAKER_DEFAULT])
        pad = C.BUBBLE_PAD
        w, h = c.w + pad * 2, c.h + pad * 2
        ax, ay = c.anchor or (C.W / 2, 300)             # anchor = character's head position
        cx = max(w / 2 + 30, min(C.W - w / 2 - 30, ax))
        cy = min(C.H - h / 2 - 40, ay + 120 + h / 2) + c.bounce.value
        s = max(0.001, c.pop.v)
        ww, hh = w * s, h * s

        # tail first (under the bubble body), pointing at the speaker
        edge = spec["edge"]
        if c.style == "thought":
            for i, r in enumerate((16, 11, 7)):
                px = cx + (ax - cx) * (i + 1) / 6          # little trail of circles toward the thinker
                py = cy - hh / 2 - 14 - i * 26
                arcade.draw_circle_filled(px, py, r * s, edge)
                arcade.draw_circle_filled(px, py, (r - 3) * s, spec["fill"])
        else:
            bx = max(cx - ww / 2 + 50, min(cx + ww / 2 - 50, ax))
            tip = (ax, max(ay + 70, cy - hh / 2 - 60 * s))
            arcade.draw_triangle_filled(bx - 30, cy - hh / 2 + 6, bx + 30, cy - hh / 2 + 6, tip[0], tip[1], edge)
            arcade.draw_triangle_filled(bx - 22, cy - hh / 2 + 10, bx + 22, cy - hh / 2 + 10, tip[0], tip[1] + 8, spec["fill"])
        outlined_rounded_rect(cx, cy, ww, hh, C.BUBBLE_RADIUS * s, spec["fill"], edge, C.BUBBLE_OUTLINE)

        if s < 0.85:
            return
        # name tag
        rounded_rect(cx - ww / 2 + 90, cy + hh / 2 + 8, _measure(c.speaker, C.BUBBLE_NAME_SIZE, True) + 36, 34, 14, spec["name"])
        self.text.draw("name", c.speaker, cx - ww / 2 + 90, cy + hh / 2 - 2, C.BUBBLE_NAME_SIZE, C.WHITE,
                       anchor_x="center", font_name=C.FONT_BOLD)
        shown = c.wrapped[: int(c.shown)]
        t = self.text.get(f"body{c.size}", shown, c.size, C.BLACK, width=int(c.w + 60), multiline=True,
                          font_name=C.FONT, anchor_y="top", italic=(c.style == "thought"))
        if t.width != int(c.w + 60):
            t.width = int(c.w + 60)
        t.x, t.y = cx - c.w / 2, cy + c.h / 2 + 4
        t.draw()
        if c.done_typing:   # bobbing "next" arrow
            by = cy - hh / 2 + 18 + math.sin(self.t * 8) * 4
            arcade.draw_triangle_filled(cx + ww / 2 - 52, by + 8, cx + ww / 2 - 28, by + 8, cx + ww / 2 - 40, by - 8, edge)

    def _draw_narration(self, c: _Line):
        spec = C.SPEAKERS["Narrator"]
        s = max(0.001, c.pop.v)
        h = C.NARRATION_BOX_H
        y = C.NARRATION_BOX_LIFT + h / 2 - (1 - s) * 220
        # the panel reaches down to the screen edge (no gap); the text stays NARRATION_BOX_LIFT above it
        arcade.draw_lbwh_rectangle_filled(0, y - h / 2 - C.NARRATION_BOX_LIFT, C.W, h + C.NARRATION_BOX_LIFT, (20, 14, 26, 215))
        arcade.draw_lbwh_rectangle_filled(0, y + h / 2 - 5, C.W, 5, C.GOLD)
        if s < 0.9:
            return
        self.text.draw("nar_tag", "NARRATOR", 60, y + h / 2 - 34, 18, C.GOLD, font_name=C.FONT_BOLD)
        shown = c.wrapped[: int(c.shown)]
        t = self.text.get(f"nar{c.size}", shown, c.size, spec["fill"], width=C.W - 280, multiline=True,
                          font_name=C.FONT_BOLD, anchor_y="top")
        t.x, t.y = 180, y + h / 2 - 48
        t.draw()
        if c.done_typing:
            by = y - h / 2 + 26 + math.sin(self.t * 8) * 4
            arcade.draw_triangle_filled(C.W - 90, by + 8, C.W - 62, by + 8, C.W - 76, by - 8, C.GOLD)

    def _draw_choices(self):
        ch = self.choice
        s = max(0.001, ch["pop"].v)
        spec = C.SPEAKERS.get(ch["speaker"], C.SPEAKERS[C.SPEAKER_DEFAULT])
        arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (10, 8, 16, int(120 * min(1, s))))   # dim the scene
        self.text.draw("ch_prompt", ch["prompt"], C.W / 2, C.H * 0.46 + (len(ch["options"]) * (C.CHOICE_H + C.CHOICE_GAP)) / 2 + 40 * s,
                       36, C.WHITE, anchor_x="center", font_name=C.FONT_BOLD)
        for i, (cx, cy) in enumerate(self._choice_rects()):
            hov = i == ch["hover"] or i == ch["picked"]
            grow = (1.06 if hov else 1.0) * s
            off = (1 - s) * (300 if i % 2 else -300)           # alternate sides slide in
            outlined_rounded_rect(cx + off, cy, C.CHOICE_W * grow, C.CHOICE_H * grow, 24,
                                  C.GOLD if hov else spec["fill"], spec["edge"], 6)
            if s < 0.7:
                continue
            self.text.draw(f"ch{i}", f"{i + 1}.  {ch['options'][i]}", cx + off, cy - 12, 30, C.BLACK,
                           anchor_x="center", font_name=C.FONT_BOLD)
