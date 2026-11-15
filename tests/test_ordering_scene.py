"""Headless self-check for the ordering scene (Josh, storyboard 2).
Plays the scene in a hidden window down every path. Run from the repo root: python tests/test_ordering_scene.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet

import arcade                                 # noqa: E402
import main                                   # noqa: E402  (GameWindow)
from part2.ordering_scene import (FLOOR_Y, FOOD_IMAGE, MAX_ITEMS, MAX_PARTICLES, PRICE, SECTIONS, SOUNDS, VOLUME,  # noqa: E402
                                  OrderingScene, add_item, cart_total, coin_step, counter_bottom_y,
                                  counter_top_y, new_coin, rm)

pyglet.options["audio"] = ("silent",)         # after the imports: importing arcade resets this option

window = main.GameWindow(1920, 1080, "test", visible=False)


def frame(scene, n=1):
    for _ in range(n):
        scene.on_update(1 / 60)
        scene.on_draw()


def fresh():
    s = OrderingScene(next_view=None)         # stay on the end card instead of starting Sean's scene
    window.show_view(s)
    frame(s)
    return s


def to_kind(scene, kind, limit=3000):
    """Click through dialogue (and let zooms play) until the current step is `kind`."""
    for _ in range(limit):
        if scene.kind == kind:
            return
        if scene.kind == "say":
            scene.advance()
        elif scene.kind == "scare" and scene.scare_t is None:
            scene.click(scene.panel.x, scene.panel.y)        # tap "Touch to start"
        elif scene.kind == "dinein":
            scene.click(scene.dine_btns[0].x, scene.dine_btns[0].y)
        elif scene.kind == "extinguish":
            scene.spraying, scene.aim = True, scene.till_pt()
        frame(scene)
    raise AssertionError(f"never reached {kind}, stuck on {scene.kind}")


def press(scene, rect):
    scene.click(rect.x, rect.y)
    frame(scene)


def pick(scene, item):
    """Opens the menu section that has `item` and taps it."""
    section = next(name for name, items in SECTIONS.items() if item in items)
    press(scene, scene.tabs[section])
    press(scene, scene.tiles[item])


def fill_order(scene):
    """Two Big Mac meals and a box of nuggets: any choice works, this is just a typical one."""
    for item in ("Big Mac Meal", "Big Mac Meal", "McNuggets 6pc"):
        pick(scene, item)


def test_every_menu_item_has_a_picture_and_a_price():
    items = [i for section in SECTIONS.values() for i in section]
    assert len(items) == len(set(items)) and set(items) == set(PRICE) == set(FOOD_IMAGE)
    assert all(1 <= len(section) <= 4 for section in SECTIONS.values())    # fits the 2x2 grid


def test_tapped_food_flies_into_the_cart():
    s = fresh()
    to_kind(s, "order")
    pick(s, "Coke")
    assert s.flyers and s.flyers[-1][0] == "Coke"           # the Coke picture itself, not a dot


def test_total_counts_up_then_settles():
    s = fresh()
    to_kind(s, "order")
    pick(s, "Big Mac Meal")
    target = PRICE["Big Mac Meal"]
    assert 0 <= s.shown_total < target                       # starts rolling up from the old total
    assert s.total_flash > 0                                 # and flashes
    frame(s, 40)
    assert abs(s.shown_total - target) < 0.005               # lands exactly on the new total


def test_tabs_switch_sections_and_keep_the_cart():
    s = fresh()
    to_kind(s, "order")
    first = next(iter(SECTIONS))
    assert set(s.tiles) == set(SECTIONS[first])
    pick(s, "Coke")
    assert set(s.tiles) == set(SECTIONS["Drinks"])
    press(s, s.tabs[first])
    assert set(s.tiles) == set(SECTIONS[first]) and s.cart == {"Coke": 1}


def test_dialogue_types_then_advances():
    s = fresh()
    assert s.kind == "say"
    first = s.step
    s.advance(); frame(s)                     # first press finishes typing the line
    assert s.step == first and s.shown == len(first[2])
    s.advance(); frame(s)                     # second press moves on
    assert s.step != first


def test_talk_blips_follow_seans_rules():
    """One blip per 2 typed characters, letters only, in the speaker's own voice; skipping makes no blips."""
    s = fresh()
    heard = []
    s.play_blip = heard.append                        # record instead of playing
    assert all(len(s.talk.bank(who)) == 3 for who in ("Sean", "Jayvee", "Xue Xian"))
    line = s.step[2]
    while s.shown < len(line):
        frame(s)
    letters = sum(1 for n in range(2, len(line) + 1, 2) if line[n - 1].isalnum())
    assert heard and set(heard) == {s.step[1]}
    assert abs(len(heard) - letters) <= 2, (len(heard), letters)
    s.advance(); frame(s)                            # next line, then skip its typing at once
    heard.clear()
    s.advance(); frame(s)
    assert heard == []


def test_every_speakers_blips_are_audible_on_laptop_speakers():
    """Laptop speakers play little below ~400 Hz. Jayvee's original blips were a 170 Hz triangle wave with only
    1.5 % of their sound above that, so they were inaudible; every speaker here needs a real share up there."""
    import wave
    import numpy as np
    from talk_blips import BLIP_DIR
    for who in ("Sean", "Jayvee", "Xue Xian"):
        for i in range(3):
            with wave.open(f"{BLIP_DIR}/blip_{who}_{i}.wav") as w:
                sr = w.getframerate()
                a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
            power = np.abs(np.fft.rfft(a, len(a) * 8)) ** 2
            share = power[np.fft.rfftfreq(len(a) * 8, 1 / sr) > 400].sum() / power.sum()
            assert share > 0.08, f"blip_{who}_{i}.wav: only {share:.1%} of it is above 400 Hz"


def test_shared_talk_blips_work_on_their_own():
    """talk_blips.TalkBlips is what other scenes (Jayvee's DialogueBar) use: same rules, no scene needed."""
    from talk_blips import PUNCT_PAUSE, TalkBlips
    tb, heard = TalkBlips(), []
    line = "Hi, Sean... ok!"
    pauses = [tb.typed("Jayvee", line, n, on_blip=heard.append) for n in range(1, len(line) + 1)]
    letters = [n for n in range(2, len(line) + 1, 2) if line[n - 1].isalnum()]
    assert len(heard) == len(letters) and set(heard) == {"Jayvee"}
    assert pauses[line.index(",")] == PUNCT_PAUSE and pauses[-1] == 0          # no pause after the last "!"
    tb.start()                                                                  # a new line starts counting again
    assert tb.typed("Boss", "Hello", 2) == 0                                    # speaker with no files: silent, no crash


def test_typing_pauses_after_punctuation():
    s = fresh()
    line = s.step[2]                                  # "Welcome to McDonald's! What can I get for you?"
    frames = 0
    while s.shown < len(line):
        frame(s); frames += 1
    plain = len(line) / 55 * 60
    assert frames >= plain + 0.12 * 60 - 2           # at least one 0.12 s pause (after the "!")


def test_missing_sound_is_silent():
    s = fresh()
    s.play("no_such_sound", 1.0)
    s.play("no_such_sound", 1.0, loop=True)
    assert "no_such_sound" not in s.loops


def test_hands_over_to_the_next_scene():
    class Next(arcade.View):
        pass
    s = fresh()
    s.next_view = Next
    s.queue = []; s.next_step()                       # jump to the end
    frame(s, 60)
    assert isinstance(window.current_view, Next)


def test_not_linked_to_the_next_scene_yet():
    assert OrderingScene().next_view is None          # ends on its own end card until Sean's part is ready


def test_standalone_launch_uses_the_groups_audio_driver():
    """`python -m part2.ordering_scene` must pick the same driver as main.py (DirectSound on Windows): on Josh's
    laptop the talk blips are silent on XAudio2, which pyglet falls back to if arcade is imported first."""
    if sys.platform != "win32":
        return
    import subprocess
    root = pathlib.Path(__file__).resolve().parent.parent
    code = ("import part2.ordering_scene, arcade, pyglet; arcade.load_sound('assets/sounds/click.wav'); "
            "print(type(pyglet.media.get_audio_driver()).__name__)")
    out = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=60)
    assert out.stdout.strip().splitlines()[-1] == "DirectSoundDriver", out.stdout + out.stderr


def test_every_sound_has_a_volume():
    assert set(VOLUME) == set(SOUNDS) and all(0 < v <= 1 for v in VOLUME.values())


def test_clicks_land_on_a_16_by_10_screen():
    """Josh's laptop is 1920x1200: the 16:9 game gets black bars, and a click must still hit what it shows."""
    window.set_size(1920, 1200)
    try:
        s = fresh()
        window.on_resize(1920, 1200)
        assert round(s.camera.viewport.bottom) == 60                 # 60 px bars top and bottom
        to_malfunction(s); to_kind(s, "choice")
        target = s.choices[1]
        px, py = s.camera.project((target.x, target.y))[:2]           # where the button is on the real screen
        assert py != target.y                                         # (the bars really shift it)
        s.on_mouse_press(px, py, 1, 0); frame(s)
        assert s.kind == "say" and "Next till" in s.step[2]
    finally:
        window.set_size(1920, 1080)
        window.on_resize(1920, 1080)


def test_cart():
    cart = {}
    assert add_item(cart, "Fries") and add_item(cart, "Fries") and add_item(cart, "Coke")
    assert cart == {"Fries": 2, "Coke": 1}
    assert abs(cart_total(cart) - (2 * PRICE["Fries"] + PRICE["Coke"])) < 1e-9
    while add_item(cart, "Coke"):
        pass
    assert sum(cart.values()) == MAX_ITEMS          # full cart refuses more
    assert rm(15.95) == "RM 15.95" and rm(0) == "RM 0.00"


def test_order_screen():
    s = fresh()
    to_kind(s, "order")
    assert s.view[2] > 1.5                          # camera zoomed in on the till
    press(s, s.confirm)
    assert s.kind == "order"                        # Confirm does nothing with an empty cart
    pick(s, "Coke"); pick(s, "Coke")
    assert s.cart == {"Coke": 2}
    press(s, s.start_over)
    assert s.cart == {}
    fill_order(s)
    assert s.cart == {"Big Mac Meal": 2, "McNuggets 6pc": 1}
    s.click(s.confirm.x, s.confirm.y); s.click(s.confirm.x, s.confirm.y); frame(s)
    assert s.kind == "malfunction"                  # double click on Confirm: one step, not two


def test_choice_adds_the_picked_path():
    for pick, first in ((0, "walk"), (1, "say")):
        s = fresh()
        to_kind(s, "order"); fill_order(s); press(s, s.confirm)
        to_kind(s, "choice")
        assert s.view[2] == 1.0                     # zoomed back out before the choice
        s.click(s.choices[pick].x, s.choices[pick].y); s.click(s.choices[pick].x, s.choices[pick].y); frame(s)
        assert s.kind == first, (pick, s.kind)
        assert s.queue[-1][0] == "say" and s.queue[-2] == ("stamp",)   # ending queued exactly once
        assert sum(st == ("stamp",) for st in s.queue) == 1


def test_next_counter_quotes_the_till_order():
    s = fresh()
    to_kind(s, "order"); fill_order(s); press(s, s.confirm)
    to_kind(s, "choice")
    s.click(s.choices[1].x, s.choices[1].y); frame(s)
    expected = rm(2 * PRICE["Big Mac Meal"] + PRICE["McNuggets 6pc"])
    assert expected in s.step[2], s.step[2]


def test_kiosk_starts_with_an_empty_cart():
    s = fresh()
    to_kind(s, "order"); fill_order(s); press(s, s.confirm)
    to_kind(s, "choice")
    s.click(s.choices[0].x, s.choices[0].y); frame(s)
    to_kind(s, "order")
    assert s.order_style == "kiosk" and s.cart == {}
    assert s.view[0] > 1400                         # camera moved over to the kiosks


def test_xuexian_stands_behind_the_counter():
    s = fresh()
    r = s.cast_rect("Xue Xian")
    assert r.bottom >= counter_bottom_y(r.x)          # his feet never poke out under the counter
    assert r.bottom < counter_top_y(r.x) < r.top      # the counter top cuts across his body
    order = s.cast_on_screen()
    assert order[0] == "Xue Xian"                     # drawn first, so the counter front covers him


def test_cast_stays_on_screen_during_payment():
    s = fresh()
    to_kind(s, "order"); fill_order(s); press(s, s.confirm)
    to_kind(s, "choice")
    s.click(s.choices[1].x, s.choices[1].y); frame(s)
    to_kind(s, "coin")
    assert set(s.cast_on_screen()) == {"Xue Xian", "Jayvee", "Sean"}
    to_kind(s, "stamp")
    assert set(s.cast_on_screen()) == {"Xue Xian", "Jayvee", "Sean"}


def test_sean_walks_to_the_kiosks():
    s = fresh()
    to_kind(s, "order"); fill_order(s); press(s, s.confirm)
    to_kind(s, "choice")
    start = s.cast_rect("Sean").x
    s.click(s.choices[0].x, s.choices[0].y); frame(s, 20)
    assert s.kind == "walk" and s.cast_rect("Sean").x > start
    to_kind(s, "say")
    assert s.cast_rect("Sean").x >= 1480              # stays by the kiosks afterwards
    assert "Sean" in s.cast_on_screen()
    assert s.sean_frame() is s.walk_frames[1]         # still turned towards the kiosk, not the camera


def test_sean_faces_the_camera_at_the_counter():
    s = fresh()
    assert s.sean_frame() is None                     # his normal poses


def test_particles_are_capped_and_die():
    s = fresh()
    s.emit("spark", 960, 540, 500)
    assert 0 < len(s.parts) <= MAX_PARTICLES
    frame(s, 600)
    assert s.parts == []


def test_order_number_reels_stop_one_by_one_then_ring():
    s = fresh()
    s.queue.insert(0, ("roll",)); s.next_step()
    calls = []
    s.play = lambda key, *a, **k: calls.append(key)
    frame(s, 60)                                                   # 1 s: still spinning, clattering
    assert "click" in calls and "beep" not in calls
    frame(s, 18)                                                   # 1.3 s: first reel stopped
    assert calls.count("beep") == 1 and s.kind == "roll"
    frame(s, 70)                                                   # 2.5 s: all three, then the ding
    assert calls.count("beep") == 3 and calls[-1] == "clink" and s.flash > 0
    frame(s, 70)
    assert s.kind != "roll"


def test_cash_payment_succeeds_then_rolls_the_order_number():
    for catch in (True, False):
        s = fresh()
        to_coin(s)
        if catch:
            s.click(s.coin["x"], s.coin["y"])
        else:
            s.coin["x"] = 3000                                     # rolled away
        frame(s)
        seen = []
        for _ in range(3000):
            if s.kind == "stamp":
                break
            if s.kind == "say" and (not seen or seen[-1] != s.step[1:3]):
                seen.append(s.step[1:3])
            if s.kind == "roll" and seen[-1] != "roll":
                seen.append("roll")
            if s.kind == "say":
                s.advance()
            frame(s)
        assert seen[-2] == ("Xue Xian", "Payment successful! Now, let's see your order number...")
        assert seen[-1] == "roll" and s.kind == "stamp"            # caught or not: paid, roll, then ORDER 067


def test_till_cools_only_while_foam_hits_it():
    s = fresh()
    to_malfunction(s); to_kind(s, "extinguish")
    frame(s, 120)
    assert s.kind == "extinguish" and s.heat == 1.0                # waits: nothing cools it on its own
    s.spraying, s.aim = True, (100, 900)                          # spraying the wall: foam flies, no cooling
    frame(s, 30)
    assert s.heat == 1.0 and any(q["kind"] == "foam" for q in s.parts)
    s.aim = s.till_pt()
    frame(s, 75)                                                   # 1.25 s on target: about half cooled
    assert 0.4 < s.heat < 0.6
    s.spraying = False; frame(s, 30)
    assert 0.4 < s.heat < 0.6                                      # let go: stays where it was
    s.on_key_press(arcade.key.SPACE, 0)                            # keyboard sprays straight at it
    frame(s, 90)
    assert s.heat == 0.0 and s.kind == "extinguish"                # cooled: the last hiss plays out...
    frame(s, 60)
    assert s.kind == "zoom"                                        # ...then back out to the shouting


def to_malfunction(s):
    to_kind(s, "order"); fill_order(s); press(s, s.confirm)
    assert s.kind == "malfunction"


def to_coin(s):
    """Plays on to the dropped coin on the next-counter path."""
    to_malfunction(s); to_kind(s, "choice")
    s.click(s.choices[1].x, s.choices[1].y); frame(s)
    to_kind(s, "coin")


def test_malfunction_runs_five_seconds():
    s = fresh()
    to_malfunction(s)
    frame(s, 285)                                   # 4.75 s
    assert s.kind == "malfunction" and s.parts     # smoke and sparks by now
    frame(s, 30)
    assert s.kind != "malfunction"


def test_malfunction_sounds_stop_when_leaving():
    s = fresh()
    to_malfunction(s)
    frame(s, 120)                                   # 2 s in: grinding and alarm both loop
    assert {"grind", "alarm"} <= set(s.loops)
    s.on_hide_view()
    assert s.loops == {}


def test_clicks_do_nothing_during_malfunction():
    s = fresh()
    to_malfunction(s)
    for _ in range(10):
        press(s, s.confirm)
    assert s.kind == "malfunction"


def test_coin_falls_in_slow_motion_first():
    s = fresh()
    to_coin(s)
    start = s.coin["y"]
    frame(s, 30)                                    # 0.5 s: at full speed it would drop ~325 px
    assert start - s.coin["y"] < 60


def drag(scene, start, end):
    """Mouse down at start, drag to end, let go (screen = restaurant coordinates at 1920x1080)."""
    scene.on_mouse_press(*start, 1, 0)
    scene.on_mouse_drag(*end, 0, 0, 1, 0)
    scene.on_mouse_release(*end, 1, 0)
    frame(scene)


def to_kiosk(s):
    to_malfunction(s); to_kind(s, "choice")
    s.click(s.choices[0].x, s.choices[0].y); frame(s)


def test_kiosk_scare_waits_for_a_tap_then_glitches_then_loads():
    s = fresh()
    to_kiosk(s); to_kind(s, "scare")
    frame(s, 120)
    assert s.kind == "scare" and s.scare_t is None                 # asleep: promo loops, waits for a tap
    press(s, s.panel)
    frame(s, 10)
    assert s.scare_stage() == "power"                              # 0.17 s: screen powering on
    frame(s, 25)
    assert s.scare_stage() == "glitch" and s.shake > 0             # 0.58 s
    frame(s, 60)
    assert s.scare_stage() == "loading"                            # 1.58 s
    frame(s, 60)
    assert s.kind == "zoom"                                        # then back out to Sean panicking
    to_kind(s, "say")
    assert s.step[1] == "Sean" and s.pose["Sean"] == "worried" and s.sean_frame() is None


def test_kiosk_asks_eat_in_or_take_away():
    for pick_i, word in ((0, "DINE IN"),(1, "TAKE AWAY")):
        s = fresh()
        to_kiosk(s); to_kind(s, "dinein")
        frame(s, 60)
        assert s.kind == "dinein"                                  # waits for the choice
        s.click(s.dine_btns[pick_i].x, s.dine_btns[pick_i].y); s.click(s.dine_btns[1 - pick_i].x, s.dine_btns[1 - pick_i].y)
        frame(s, 30)
        assert s.kind == "order" and s.order_style == "kiosk"
        assert word in s.receipt_lines()                           # first pick counts; printed on the receipt


def test_kiosk_pay_needs_the_card_tapped():
    s = fresh()
    to_kiosk(s); to_kind(s, "order")
    pick(s, "Fries")
    s.click(s.confirm.x, s.confirm.y); s.click(s.confirm.x, s.confirm.y); frame(s, 30)
    assert s.pay_stage() == "card"                                 # waits for the card
    press(s, s.tiles["Fries"])
    assert s.cart == {"Fries": 1}                                  # the menu is locked meanwhile
    drag(s, (s.card.x, s.card.y), (s.card.x + 40, s.card.y + 300))  # let go away from the reader
    frame(s, 30)
    assert s.pay_stage() == "card"                                 # springs back, still waiting
    drag(s, (s.card.x, s.card.y), (s.reader.x, s.reader.y))
    frame(s, 17)
    assert s.kind == "order" and s.pay_stage() == "processing"     # 0.3 s: card being processed
    frame(s, 54)
    assert s.kind == "order" and s.pay_stage() == "approved"       # 1.2 s: approved, receipt printing
    assert any(p["kind"] == "sparkle" for p in s.parts)
    frame(s, 70)
    assert s.kind == "zoom"                                        # then, once, on to the next step


def test_catching_the_coin_lights_sean_up():
    s = fresh()
    to_coin(s)
    assert s.aura_t is None
    s.click(s.coin["x"], s.coin["y"]); frame(s, 20)
    assert s.aura_t is not None and any(p["kind"] == "ki" for p in s.parts)    # aura on, ki rising off him


def test_aura_music_is_loud_enough_to_hear():
    """Its opening (what plays during the coin drop) must be about as loud as the coin drop itself (-22 dB):
    at volume 0.41 it was -30 dB, under the talk beeps, and inaudible."""
    import wave
    import numpy as np
    with wave.open("assets/sounds/aura_farming.wav") as w:
        sr, ch = w.getframerate(), w.getnchannels()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float).reshape(-1, ch).mean(axis=1)
    opening = a[:4 * sr] / 32768 * VOLUME["aura"]
    assert 20 * np.log10(np.sqrt(np.mean(opening ** 2))) > -24


def test_sean_glows_and_cheers_until_the_stamp():
    s = fresh()
    to_coin(s)
    s.click(s.coin["x"], s.coin["y"]); frame(s, 12)
    assert s._aura() and s.sean_frame() is None                     # 0.2 s: still the lunge, grabbing it
    frame(s, 48)
    assert s.sean_frame() is s.cheer                                # then he cheers while glowing
    frame(s, 300)                                                    # 6 s of reading: still glowing
    assert s._aura() and s.kind == "say"
    to_kind(s, "stamp"); frame(s, 20)
    assert not s._aura() and s.sean_frame() is None                 # glow and cheer end with ORDER 067


def test_aura_music_starts_with_the_coin_drop_and_stops_at_payment_successful():
    s = fresh()
    calls = []
    real_play, real_stop = s.play, s.stop
    s.play = lambda key, *a, **kw: (calls.append(("play", key, kw.get("loop", False))), real_play(key, *a, **kw))
    s.stop = lambda key: (calls.append(("stop", key)), real_stop(key))
    to_malfunction(s); to_kind(s, "choice")
    s.click(s.choices[1].x, s.choices[1].y); frame(s)
    assert ("play", "aura", True) not in calls
    to_kind(s, "coin")
    assert ("play", "aura", True) in calls                         # starts as the coin slips
    s.click(s.coin["x"], s.coin["y"]); frame(s)
    assert s.step[2].startswith("Got it") and ("stop", "aura") not in calls      # still playing on "Got it!"
    s.advance(); s.advance(); frame(s)
    assert s.step[2].startswith("Payment successful") and ("stop", "aura") in calls   # stops right here
    assert "aura" not in s.loops and s._aura()                      # (the glow carries on to ORDER 067)


def test_coin_clang_draws_attention():
    s = fresh()
    to_coin(s)
    assert s.alert_t is None
    while s.first_bounce is None:
        frame(s)
    assert s.alert_t is not None                                   # "!" over the others, CLANG! at the coin


def test_stamp_lands_with_confetti():
    s = fresh()
    to_coin(s); s.click(s.coin["x"], s.coin["y"]); frame(s)
    to_kind(s, "stamp"); frame(s, 20)
    assert any(p["kind"] == "confetti" for p in s.parts) and s.shake > 0


def test_coin_falls_bounces_and_rolls():
    c = new_coin()
    x0, bounces = c["x"], 0
    for _ in range(600):
        bounces += coin_step(c, 1 / 60)
        assert c["y"] >= FLOOR_Y
    assert bounces >= 2 and c["vy"] == 0 and c["x"] > x0


def play_through(choice, catch=True, limit=60 * 180):
    """Plays the whole scene like a player would; returns it once it has finished."""
    s = fresh()
    for _ in range(limit):
        if s.done:
            return s
        k = s.kind
        if k == "say":
            s.advance()
        elif k == "order" and s.pay_stage() == "card":
            drag(s, (s.card.x, s.card.y), (s.reader.x, s.reader.y))
        elif k == "order" and s.pay_stage() is None:      # (while the receipt prints, just wait)
            fill_order(s)
            s.click(s.confirm.x, s.confirm.y)
        elif k == "scare":
            s.click(s.panel.x, s.panel.y)
        elif k == "dinein":
            s.click(s.dine_btns[0].x, s.dine_btns[0].y)
        elif k == "choice":
            s.click(s.choices[choice].x, s.choices[choice].y)
        elif k == "coin" and catch:
            s.click(s.coin["x"], s.coin["y"])
        elif k == "extinguish":
            s.on_mouse_press(*s.camera.project(s.till_pt())[:2], 1, 0)     # hold the real mouse on the till
        else:
            s.click(960, 1000)                     # steps that take no input must ignore clicks
        frame(s)
    raise AssertionError(f"scene never finished, stuck on {s.kind}")


def test_kiosk_path():
    s = play_through(0)
    assert s.at_kiosk and s.view[2] == 1.0


def test_counter_path_coin_caught():
    assert play_through(1, catch=True).caught is True


def test_counter_path_coin_missed():
    assert play_through(1, catch=False).caught is False


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
