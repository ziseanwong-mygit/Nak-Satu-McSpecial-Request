# STATUS S3 - Kitchen Rush (Milestone A), FROZEN 2026-11-12 (crash fixes only, see docs/16)

Run: `python main_dev.py --scene 3` (add `--demo` for the bot). Headless check: `python tests/s3_sim.py` (bot wins, 0 mistakes, about 50 s). Screenshots: `python tests/s3_shots.py OUTDIR`.
Proof: `build/recordings/part3_s3_kitchen_milestoneA.mp4`. Tunables: `S3_*` block at the end of `part3/config.py`. Text: `s3.*` keys in `part3/data/dialogue.json`.

## Implemented
Flow: intro (N3a, N3b narration + B5 bubble, Xue Xian and Sean slide in) -> how-to card (N3c + controls) -> 3-2-1-GO -> 2 waves (3 then 4 tickets) -> win (X2) or fail (X3 burnt/spill/charred/expired, X4 time) -> `flow.complete(3, stars, hype)` / `flow.fail(3)`.
Rules: 110 s shift clock, 3 mistakes = fail, tickets (max 3 lines, own timer), items fly to ticket lines, finished extras wait as "ready", stations cook only what orders still need (`want()`), combo, stars by mistakes + time left, boss shout, last-10-s red pulse, music intensity follows timer/tickets/mistakes.
- Fryer: CLICK basket = lower/lift, HOLD + WIGGLE = shake (stick meter), lift in golden 0.60-0.85 = 2 portions. Burnt at 1.0 = smoke + flames + mistake.
- Griddle: 4 patties with TWO sides each; pick up the SPATULA first; FLICK up (1000-4600 px/s) flips with a spin toss, CLICK scoops. Too hard = patty flies to the floor (mistake), side at 1.0 = charred (mistake).
- Soda: HOLD to pour, mouse right of nozzle tilts the cup (less foam); foam collapses after release; settled level 0.80-1.0 ok, >1.0 overflow (spill, puddle, wet sign).

## Files and key classes
- `part3/scenes/kitchen.py`: `KitchenScene` (state machine intro/card/countdown/play/end, `_print_ticket`, `fly_item`, `_arrive`, `mistake`, `shout`, `_end`, mouse handlers `press/release`), `Actor` (procedural walk bob + talk gestures), `Ticket`, `Line`, `script()`.
- `part3/scenes/kitchen_stations.py`: `Mouse` (flick speed), `Fryer`, `Griddle` + `Patty`, `Soda`, helpers `draw_tex`, `draw_gauge`, `hint`, `raw_fries_texture`.
- `part3/scenes/kitchen_bot.py`: `KitchenBot` demo player (generator tasks, uses the same `press()/release()`).
- `tools/make_sfx.py` (numpy sound effects -> `assets/sounds`), `tests/s3_sim.py`, `s3_shots.py`, `s3_dbg.py`.

## Playtest list and status
Done in code (awaiting your re-check): window size keys, narration/bubble fit, card layout, front-view fryer, empty cup + level tube, spatula pick-up, game-over smoke removed, Xue Xian animation, 21 generated sounds, Actor.lean crash on retry (R).
Open: art swaps in docs/asset_requests.md (all "requested"); Milestone B (grease fire spread, chaos events, 3rd wave, salt, towel) is deferred to the Wow pass.

## Known bugs / risks
- Never played end to end by a human on the laptop after the last fixes; flick thresholds are in game px/s, so a small window needs a faster flick (tune `S3_FLICK_MIN/MAX`).
- Fryer hint pills can overlap the vent hood; the shout bubble can cover the griddle gauge for 2.8 s.
- Narration font can shrink to `TEXT_MIN_SIZE` (18) on very long lines (N3b is about 24).
- `Scene.slow_mo` + hit-stop zero `dt_real`: stations freeze for the hit-stop frames (intended).
- HUD hype/stars icons and the S3 timer share the top-right corner; star display clamps at 3.
- All audio is procedural stand-ins (no real recordings, no CREDITS entry needed yet).

## Assets
Used (assets/gen): bg_kitchen_tiles, steel_counter, vent_hood, fryer_empty, fries_golden, fries_burnt, fry_single, griddle, patty_raw/cooked/burnt, spatula, soda_dispenser, ticket_blank, puddle, wet_sign, hand_open/grip/bottle, sean_idle/talk, xuexian_idle/talk/panic. cup_cola/cup_sprite are only used as flying icons.
Made in code: basket, cup, liquid, foam, gauges, smoke, flames, raw fries tint, sleeve extension of the hand cursor.
MISSING (requested): fry_basket_front, fx_smoke_puff, fx_flame_1-3, hand_spatula, xuexian_shout, xuexian_facepalm, xuexian_thumbs, wet_towel, salt_shaker, sean_nervous. Unused: sean_think, title_card (the S3 intro card is drawn in code).

## Engine (core) changes other scenes must know
- `core/dialogue.py`: text now shrinks to fit (`_Line.size`); line pitch `C.TEXT_LINE_H`=2.0; narration box `NARRATION_BOX_H` 190 -> 230, `BUBBLE_MAX_W` 820, `BUBBLE_MAX_H` 300. Draw keys include the size, so never mutate `font_size` on a live `arcade.Text` (crashes pyglet): use a size-keyed cache like `KitchenScene.sized`.
- `config.py`: new particle kinds `drop`, `fizz`, `flame`, `grease`; `VOL_BUS['amb']` 0.5 -> 0.8; `WINDOW_PRESETS`; PROP_MAX entries for requested assets.
- `flow.py`: dev keys F6/F7 (window size), F11 (fullscreen). `main_dev.py`: resizable window that fits 85% of the screen (`fit_size`), `build(size=None)`.
- `scenes/__init__.py`: `SCENES[3] = KitchenScene`. `scenes/gameover.py`: smoke emitter removed.
- `assets/sounds/*.wav` now exist for pop, chime, whoosh, fail, music_calm/mid/tense and S3 names: the engine plays them instead of the synth fallbacks (same names are safe to reuse).
- Mouse pattern for gameplay scenes: override `on_mouse_*`, convert with `self.camera.unproject` (camera drifts/shakes), draw the cursor in `draw_world`, hide the OS cursor only while playing.
