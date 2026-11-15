"""
Scene 4 Fight Scene Projectile System & Trajectory Physics.

Handles:
  - Jayvee throw telegraphs & spawning (normal, double, trick arc, trick curve)
  - Projectile trajectories, spin, ghost trails, and particle bursts
  - Tray deflection / collision detection against Sean (parry, block, chip, hit)
  - Reflection trajectories back towards Jayvee & impact handling
"""

import math
import random

import arcade

from ..common import img, ease_back, lerp
from .config import (
    ITEMS, ITEM_SPEED, SPEED_RAMP, THROW_GAP_START, THROW_GAP_END,
    WIND_UP, WIND_UP_HEAVY, DOUBLE_FROM, DOUBLE_CHANCE, DOUBLE_DELAY,
    TRICK_FROM, TRICK_CHANCE, ARC_HEIGHT, LANE_Y, HIT_X, JAY_X, JAY_HIT_X,
    GROUND_Y, FIGHT_SCALE, PARRY_REACH, JAY_FLOOR, JAY_REFLECT_DAMAGE,
    EXHAUST_DUR, PLAY
)


class ProjectileManager:
    def __init__(self):
        self.items = []
        self.throw_timer = 1.1
        self.throw_phase = None        # None / ("wind"|"release"|"follow", time_left, spec)
        self.last_lanes = []
        self.pending = None            # second item of a double throw: [delay_left, spec]
        self.danger_telegraph = None   # None or {"lane": int, "t": float, "dur": float}

    def clear(self):
        self.items.clear()
        self.throw_phase = None
        self.pending = None
        self.danger_telegraph = None

    def update_thrower(self, dt: float, progress: float, view):
        if self.pending:
            self.pending[0] -= dt
            pending_spec = self.pending[1]
            if view.round >= 2 and pending_spec[0][3] and self.pending[0] <= WIND_UP_HEAVY and not self.danger_telegraph:
                self.danger_telegraph = {"lane": pending_spec[1], "t": self.pending[0], "dur": WIND_UP_HEAVY}
                view.sfx.play("s4_qte", 0.8)
            if self.pending[0] <= 0:
                spec = self.pending[1]
                self.pending = None
                self.spawn_item(spec, progress, view)

        if self.throw_phase:
            name, left, spec = self.throw_phase
            left -= dt
            if name == "wind" and left <= 0:
                self.spawn_item(spec, progress, view)
                self.throw_phase = ("release", 0.12, spec)
            elif name == "release" and left <= 0:
                self.throw_phase = ("follow", 0.2, spec)
            elif name == "follow" and left <= 0:
                self.throw_phase = None
            else:
                self.throw_phase = (name, left, spec)
            return

        self.throw_timer -= dt
        if self.throw_timer <= 0:
            lane = random.randint(0, 2)
            while len(self.last_lanes) >= 2 and self.last_lanes[-1] == self.last_lanes[-2] == lane:
                lane = random.randint(0, 2)
            self.last_lanes.append(lane)
            if view.round == 1:
                # In Round 1: Only throw standard items (no red heavy sodas)
                standard_items = [it for it in ITEMS if not it[3]]
                item_choice = random.choice(standard_items)
            else:
                item_choice = random.choice(ITEMS)

            trick = None
            if view.round >= 2:
                # In Round 2: 100% trick projectiles from the start (no straight throws)
                if random.random() < 0.5:
                    adj = [1] if lane in (0, 2) else [0, 2]
                    trick = {"type": "curve", "start_lane": lane, "target_lane": random.choice(adj)}
                else:
                    trick = {"type": "arc", "height": ARC_HEIGHT}

            spec = (item_choice, lane, trick)
            is_heavy = item_choice[3]
            wind_dur = WIND_UP_HEAVY if is_heavy else WIND_UP
            if view.round >= 2 and progress >= DOUBLE_FROM and random.random() < DOUBLE_CHANCE:
                other = random.choice([l for l in range(3) if l != lane])
                if random.random() < 0.5:
                    adj_other = [1] if other in (0, 2) else [0, 2]
                    pending_trick = {"type": "curve", "start_lane": other, "target_lane": random.choice(adj_other)}
                else:
                    pending_trick = {"type": "arc", "height": ARC_HEIGHT}
                self.pending = [wind_dur + DOUBLE_DELAY, (random.choice(ITEMS), other, pending_trick)]
            self.throw_phase = ("wind", wind_dur, spec)
            self.throw_timer = lerp(THROW_GAP_START, THROW_GAP_END, progress)
            if is_heavy:
                if view.round >= 2:
                    self.danger_telegraph = {"lane": lane, "t": wind_dur, "dur": wind_dur}
                    view.sfx.play("s4_qte", 0.85)
                else:
                    view.sfx.play("s4_throw", 0.7)
            else:
                view.sfx.play("s4_throw", 0.55)

    def spawn_item(self, spec, progress: float, view):
        if len(spec) == 3:
            (name, scale, spin, heavy), lane, trick = spec
        else:
            (name, scale, spin, heavy), lane = spec
            trick = None
        hx, hy = view.j[2].hand(flip=True, scale=FIGHT_SCALE)
        x0, y0 = JAY_X + hx, GROUND_Y + hy
        speed = lerp(*ITEM_SPEED, random.random()) * (1.0 + SPEED_RAMP * progress)
        self.items.append({
            "img": img(name), "scale": scale, "spin": spin, "angle": 0.0, "x": x0, "y": y0,
            "x0": x0, "y0": y0, "lane": lane, "vx": -speed, "speed": speed, "state": "in",
            "heavy": heavy, "trick": trick, "curved": False
        })

    @staticmethod
    def eval_item_y(it, p: float) -> float:
        trick = it.get("trick")
        if not trick:
            return lerp(it["y0"], LANE_Y[it["lane"]], ease_back(p) if p < 1 else 1.0)

        ttype = trick.get("type")
        if ttype == "curve":
            start_l = trick["start_lane"]
            target_l = trick["target_lane"]
            if p < 0.35:
                cur_lane_y = LANE_Y[start_l]
            elif p <= 0.70:
                q = (p - 0.35) / 0.35
                smooth_q = 0.5 - 0.5 * math.cos(q * math.pi)
                cur_lane_y = lerp(LANE_Y[start_l], LANE_Y[target_l], smooth_q)
            else:
                cur_lane_y = LANE_Y[target_l]
            return lerp(it["y0"], cur_lane_y, ease_back(p) if p < 1 else 1.0)

        elif ttype == "arc":
            base_y = lerp(it["y0"], LANE_Y[it["lane"]], ease_back(p) if p < 1 else 1.0)
            arc_offset = math.sin(p * math.pi) * trick.get("height", ARC_HEIGHT)
            return base_y + arc_offset

        return lerp(it["y0"], LANE_Y[it["lane"]], ease_back(p) if p < 1 else 1.0)

    def update_items(self, dt: float, view):
        keep = []
        for it in self.items:
            it["x"] += it["vx"] * dt
            it["angle"] += it["spin"] * dt
            if it["heavy"] and it["state"] == "in":
                view.fx.burst(it["x"] + 20, it["y"] + random.uniform(-6, 6), 1,
                              [(255, 50, 40), (255, 140, 40), (200, 20, 20)],
                              speed=(20, 60), spread=(160, 200), life=(0.15, 0.3), size=(3, 7))

            if it["state"] == "in":
                p = max(0.0, min(1.0, (it["x0"] - it["x"]) / (it["x0"] - HIT_X)))
                it["y"] = self.eval_item_y(it, p)

                # Curve transition triggers whoosh sound and air vortex
                if it.get("trick") and it["trick"].get("type") == "curve":
                    if p >= 0.50:
                        it["lane"] = it["trick"]["target_lane"]
                        if not it["curved"]:
                            it["curved"] = True
                            view.sfx.play("s4_whiff", 0.75)
                            view.fx.burst(it["x"], it["y"], 14,
                                          [(255, 255, 255), (150, 220, 255), (210, 240, 255)],
                                          speed=(80, 260), life=(0.25, 0.45), size=(4, 9))

                # Arc apex floaty droplets
                elif it.get("trick") and it["trick"].get("type") == "arc":
                    if 0.30 < p < 0.70 and random.random() < 0.35:
                        view.fx.burst(it["x"], it["y"] - 10, 1,
                                      [(255, 240, 180), (255, 255, 255)],
                                      speed=(10, 35), gravity=150, life=(0.2, 0.4), size=(3, 6))

                dx = it["x"] - HIT_X
                on_lane = it["lane"] == view.lane

                # Tray bash parry check
                if view.bash_t > 0 and on_lane and -30.0 <= dx <= PARRY_REACH:
                    view._parry(it)
                elif dx <= 0:
                    if on_lane and view.bash_cd <= 0 and view.sean_exhaust <= 0:
                        if it["heavy"]:
                            view._chip(it)
                        else:
                            view._block(it)
                    else:
                        view._sean_hit(it)
                    continue
            else:
                # Reflected item flying back at Jayvee: emit high-speed electric parry trail sparks
                view.fx.burst(it["x"] - 15, it["y"] + random.uniform(-4, 4), 1,
                              [(100, 240, 255), (180, 250, 255), (255, 255, 255)],
                              speed=(20, 80), spread=(160, 200), life=(0.14, 0.28), size=(3, 6), gravity=40)
                if it["x"] >= JAY_HIT_X:
                    floor_hp = 0.0 if view.round == 1 else JAY_FLOOR
                    view.jay_hp = max(floor_hp, view.jay_hp - JAY_REFLECT_DAMAGE)
                    view.jay_hurt = 0.35
                    view.splashes.append([it["x"], it["y"], 0.0, 0.9])
                    view._hit_sound(it, 0.6)
                    view.shake, view.shake_amp = 0.12, 5

                    # In Round 1, depleting Jayvee's HP wins Round 1
                    if view.round == 1 and view.jay_hp <= 0:
                        view._win_round_1()
                        continue

                    # 3 Reflected Heavy Sodas trigger Jayvee Exhaust (Round 2+)
                    if view.round >= 2 and it.get("heavy") and view.jay_exhaust <= 0 and view.lift_qte is None:
                        view.jay_heavy_hits = min(3, view.jay_heavy_hits + 1)
                        view.fx.burst(JAY_HIT_X, it["y"], 20,
                                      [(255, 60, 40), (255, 220, 80), (255, 255, 255)], speed=(100, 360))
                        if view.jay_heavy_hits >= 3:
                            view.jay_exhaust = EXHAUST_DUR
                            view.sfx.play("s4_qte", 0.95)
                            for active_it in self.items:
                                if active_it is not it and active_it.get("state") == "in":
                                    view.fx.burst(active_it["x"], active_it["y"], 6, [(255, 255, 255)])
                            self.throw_phase = None
                            self.pending = None
                    continue

            keep.append(it)
        self.items = keep

    def draw(self, view):
        for it in self.items:
            r = max(it["img"].w, it["img"].h) * it["scale"] * 0.5

            if it.get("trick") and it["state"] == "in":
                ghost_col = (130, 220, 255) if it["trick"]["type"] == "curve" else (255, 220, 130)
                for g in (2, 1):
                    gx = it["x"] - it["vx"] * (g * 0.024)
                    gp = max(0.0, min(1.0, (it["x0"] - gx) / (it["x0"] - HIT_X)))
                    gy = self.eval_item_y(it, gp)
                    ghost_a = int(max(0, min(255, 90 * (1 - g * 0.35))))
                    it["img"].draw_center(gx, gy, it["scale"] * 0.92, ghost_a, it["angle"] - g * 14, tint=ghost_col)

            elif it["state"] != "in":
                # High-speed reflected contrail afterimages with electric parry tint
                trail_tint = (110, 235, 255)
                for g in (2, 1):
                    gx = it["x"] - it["vx"] * (g * 0.016)
                    gy = it["y"]
                    ghost_a = int(max(0, min(255, 120 * (1 - g * 0.38))))
                    it["img"].draw_center(gx, gy, it["scale"] * (1.0 - g * 0.06), ghost_a, it["angle"] - g * 12, tint=trail_tint)

            arcade.draw_circle_filled(it["x"], it["y"], r, (10, 8, 20, 120))
            if it["state"] != "in":
                # Glowing electric parry speed ring around reflected item
                pulse = 1.0 + 0.08 * math.sin(view.t * 22)
                arcade.draw_circle_outline(it["x"], it["y"], r * 1.20 * pulse, (90, 230, 255, 230), 4)
            elif it["heavy"] and it["state"] == "in":
                pulse = 1.0 + 0.08 * math.sin(view.t * 16)
                arcade.draw_circle_outline(it["x"], it["y"], r * 1.15 * pulse, (255, 70, 60, 235), 6)
            else:
                arcade.draw_circle_outline(it["x"], it["y"], r, (255, 255, 255, 150), 3)
            it["img"].draw_center(it["x"], it["y"], it["scale"], 255, it["angle"])

        # Lane indicator marker for nearest incoming item
        near = [it for it in self.items if it["state"] == "in" and it["x"] - HIT_X < 420]
        if near and view.state == PLAY:
            it = min(near, key=lambda i: i["x"])
            ly = LANE_Y[it["lane"]]
            a = int(120 + 100 * math.sin(view.t * 18))
            arcade.draw_triangle_filled(HIT_X + 62, ly, HIT_X + 96, ly + 18, HIT_X + 96, ly - 18, (255, 70, 60, a))
