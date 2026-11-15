"""Game over in the team's style (jv-fight FightOverView: pixel GAME OVER, caption pill, MAIN MENU / RETRY
buttons, game-over sound) with our own funny reason as the caption, and the placeholder for Jayvee's DiningView hand-off."""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.draw import outlined_rounded_rect
from ..core.scene import Scene
from ..core.assets import get_assets
from ..core import teamui


class GameOverView(Scene):
    bg_color = (40, 16, 24)
    show_header = False
    show_hud = False
    music_intensity = 1.0

    def __init__(self, flow, scene_index, reason):
        self.scene_index, self.reason = scene_index, reason
        self.index = 0
        super().__init__(flow)

    def setup(self):
        self.timer = 0.0
        self.card_y = 1500.0                     # the pixel GAME OVER title drops in from above
        self.hover = None
        self.chosen = False
        self.tweens.to(self, "card_y", C.GO_TITLE_Y, 0.55, "out_bounce")
        self.tweens.after(0.1, self._crash)
        S.add_hype(-10)
        # same layout as the teammates' FightOverView: MAIN MENU left, RETRY right
        self.btns = {"menu": (C.CX - C.GO_BUTTON_DX, C.GO_BUTTONS_Y), "retry": (C.CX + C.GO_BUTTON_DX, C.GO_BUTTONS_Y)}
        self.btn_tex = {"menu": teamui.texture("main_menubutton.png"), "retry": teamui.texture("retrybutton.png")}

    def _crash(self):
        self.rig.shake(0.8)
        snd = C.TEAM_SND_DIR / C.GO_SOUND                 # the team's game-over sound (falls back to ours)
        if snd.exists():
            self.audio._play(arcade.load_sound(str(snd)), "sfx", C.GO_SOUND_VOL, name="game_over")
        else:
            self.audio.sfx("fail")

    def update_scene(self, dt):
        self.timer += dt
        if self.flow.demo and self.timer > C.DEMO_GAMEOVER_SECONDS:
            self._retry()

    def _retry(self):
        if not self.flow.transitions.active and not self.chosen:
            self.chosen = True
            self.flow.retry(self.scene_index)

    def _menu(self):
        if not self.flow.transitions.active and not self.chosen:
            self.chosen = True
            self.flow.main_menu()

    # ---- draw: scene background, the disappointed cast, pixel title, caption pill, buttons ----
    def draw_world(self):
        bg = get_assets().texture(C.GO_BG.get(self.scene_index, "bg_dining2"), (C.W, C.H))
        arcade.draw_texture_rect(bg, arcade.LBWH(-40, -20, C.W + 80, C.H + 40))
        arcade.draw_lbwh_rectangle_filled(-200, -200, C.W + 400, C.H + 400, (10, 8, 18, 120))
        A = get_assets()
        if A.has(C.GO_GROUP_ART):                          # the one-picture group shot (asset request, round 4)
            tex = A.texture(C.GO_GROUP_ART)
            h = C.GO_GROUP_H
            w = h * tex.width / tex.height
            arcade.draw_ellipse_filled(C.CX, C.GO_CAST_Y + 10, w * 0.9, 50, (0, 0, 0, 110))
            arcade.draw_texture_rect(tex, arcade.LBWH(C.CX - w / 2, C.GO_CAST_Y + math.sin(self.time * 1.6) * 4, w, h))
            return
        # until then: the whole cast lined up, slumped and greyed out, sighing one after another
        for i, (asset_id, dx, h, lean) in enumerate(C.GO_CAST):
            tex = A.texture(asset_id, (300, 400))
            w = h * tex.width / tex.height
            sigh = (math.sin(self.time * 1.7 - i * 0.9) + 1) * 0.5      # 0..1: breathe in, then slump
            sink = sigh * 12
            x = C.CX + dx
            arcade.draw_ellipse_filled(x, C.GO_CAST_Y + 8, w * 0.8, 34, (0, 0, 0, 120))
            arcade.draw_texture_rect(tex, arcade.LBWH(x - w / 2, C.GO_CAST_Y - sink, w, h * (1 - 0.025 * sigh)),
                                     angle=lean, color=arcade.types.Color(*C.GO_CAST_TINT))

    def draw_ui(self):
        teamui.draw_vignette()
        title = teamui.texture("s4/fx_game_over.png")
        if title is not None:
            k = 1.35 + 0.02 * math.sin(self.time * 5)
            arcade.draw_texture_rect(title, arcade.XYWH(C.CX, self.card_y, title.width * k, title.height * k))
        else:
            self.text.draw("go_t", "GAME OVER", C.CX, self.card_y, 84, C.GOLD, anchor_x="center", font_name=C.FONT_BOLD)
        from .kitchen import script
        sub = script().get("ui.go_sub", "Attempt {n}").format(n=S.retries.get(self.scene_index, 1))
        teamui.caption_pill(self.text, C.CX, C.GO_CAPTION_Y, self.reason, sub)
        for name, (x, y) in self.btns.items():
            tex = self.btn_tex[name]
            if tex is None:
                continue
            k = 1.06 if self.hover == name else 1.0
            arcade.draw_texture_rect(tex, arcade.XYWH(x, y, tex.width * k, tex.height * k))

    def _button_at(self, x, y):
        for name, (bx, by) in self.btns.items():
            tex = self.btn_tex[name]
            if tex is not None and abs(x - bx) <= tex.width / 2 and abs(y - by) <= tex.height / 2:
                return name
        return None

    def on_mouse_motion(self, x, y, dx, dy):
        super().on_mouse_motion(x, y, dx, dy)
        self.hover = self._button_at(*self.to_game(x, y))

    def on_press(self, x, y):
        hit = self._button_at(x, y)
        if hit == "menu":
            self._menu()
        elif hit == "retry":
            self._retry()

    def on_key_scene(self, sym):
        if sym in (arcade.key.R, arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN):
            self._retry()
        elif sym == arcade.key.BACKSPACE:
            self._menu()


class HandoffPlaceholder(Scene):
    """Stands in for DiningView in standalone dev (docs/15). Shows the hand-off state."""
    bg_color = (20, 24, 40)
    show_header = False

    def __init__(self, flow):
        self.index = 7
        super().__init__(flow)

    def setup(self):
        self.particles.emitter("confetti", C.CX, C.H + 20, 18, spread=(900, 10), angle=(260, 280), speed=(50, 120))

    def draw_ui(self):
        self.text.draw("h1", "HAND-OFF  ->  DiningView (Jayvee, Part 4)", C.CX, C.CY + 60, 56, C.GOLD,
                       anchor_x="center", font_name=C.FONT_BOLD)
        self.text.draw("h2", f"hype {S.hype:.0f}   stars {S.total_stars}   burger {S.burger_quality:.2f}   retries {sum(S.retries.values())}",
                       C.CX, C.CY - 20, 36, C.WHITE, anchor_x="center", font_name=C.FONT)
