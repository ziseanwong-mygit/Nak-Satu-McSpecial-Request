# KIRO HANDOFF - Nak Satu McSpecial Request, Part 3

Written Fri 13 Nov 2026, 18:00 SGT, from the Claude project "ISE Nak Satu McSpecial Request" (all threads, project memory and the repo as it is on Sean's laptop right now).
Purpose: Kiro (Opus 5.5) takes over as a backup developer when the Claude project's limit runs out, and must work exactly like the project threads did.

How to read this file: section 1-4 are the rules and roles (read every time), 5-8 describe the program, 9-11 are the current state and open work, 12-14 are workflows, 15 is the gotcha list. Detailed source docs are in `docs/kiro_reference/` (section 16).

---

## 1. Project in one paragraph

Student Wong Zi Sean (APU, module CT029-3-2-ISE Imaging and Special Effects) builds Part 3 "Cooking, Preparing and Serving Meal" of the group game "Nak Satu McSpecial Request": an interactive McDonald's dining story in Python Arcade 3.3.3. Part 3 = storyboard scenes S1-S6 plus a finale (S7). It is demonstrated live to an audience that rates it, so it needs a "wow factor": special effects, physics, transitions, voice-over and music. An earlier ChatGPT version was rejected because it was a slideshow of flat images; this is a full rebuild ("V2"). Part 3 sits between the teammates' InsideScene and DiningView.

## 2. Deadlines (SGT, UTC+8)

| When | What |
|---|---|
| Sat 14 Nov 2026, 16:00 | FEATURE FREEZE. After this: only crash fixes, demo video, docs/report_notes.md, docs/CODE_WALKTHROUGH.md |
| Sun 15 Nov | Documentation + rehearsal only. Crash fixes only |
| Mon 16 Nov 2026, 08:00 | Deadline: program AND individual documentation |

If time is short, cut in this order: post-FX extras, S1 extras, S3 chaos events. Never cut: the three mini-games (S3, S5, S6), audio, the finale rating card.

## 3. Roles and how we work together

- **Sean = QA + product owner.** He playtests on his Windows laptop, reports bugs and ideas per scene, makes decisions, generates all images in ChatGPT, and normally commits/pushes himself.
- **Kiro (you) = developer.** You write all code, review art Sean generates, write ChatGPT prompts for any new art, and proactively report bugs you find and decisions Sean must make.
- **ChatGPT (web app, used by hand by Sean) = art department.** No API, no automation. You write prompts; Sean pastes them.
- When Sean reports several items, fix them all in one round, then reply with: what you changed (per item, plain language), the files changed, what he must check in the playtest, any ASSET REQUESTS, and a suggested commit message.
- If a request can be read more than one way, start on the most likely reading and say which one you chose. If a choice changes the design (not just a fix), give Sean 2-3 options with your recommendation and wait.
- Be concise. Lead with the result. No long replays of how you worked.

## 4. Hard rules (never break these)

1. **Storyboard order S1..S6 + finale and every storyboard beat stay.** Additions welcome, removals not.
2. **Story text verbatim.** All narration (N1a..N6b) and bubble text (B1..B11) from `docs/kiro_reference/04_NARRATION_AND_DIALOGUE.md` appear word for word on screen. It lives in `part3/data/dialogue.json`. Extra jokes/lines are allowed; deleting words is not.
3. **All tunables in `part3/config.py`**, story/UI text in `part3/data/dialogue.json`. No magic numbers in scene code.
4. **Never invent or edit character art yourself** (no drawing characters in code, no pixel edits beyond background removal). Character poses only come from ChatGPT images that Sean approves.
5. **Never mirror Sean.** His polo is asymmetric (blue left / white / red right). `CastActor` in `counter.py` enforces this. Other characters/props may be mirrored (S5 hazards face left).
6. **Brand logos stay exactly as approved:** Coca-Cola on coke_bottle and soda_dispenser, McDonald's "M" on cups and fries_box, the ORIGINAL sauce_bottle with the McDonald's logo and "Limited Edition". Credit line in assets/CREDITS.md: "Brand artwork redrawn in cartoon style for coursework only; trademarks belong to their owners."
7. **Never block on art.** Keep a labelled placeholder, write an ASSET REQUESTS block (section 12), carry on.
8. **Build in code, don't request as art:** particles, fire, smoke, steam, liquid, foam, glow, sauce lines, shadows, ghost outlines, UI shapes, progress bars, cards, stars, confetti.
9. **No still scenes.** Every scene always has motion (idle breathing, ambient particles, camera drift).
10. **Python only.** Allowed packages: arcade==3.3.3, pymunk, pillow, numpy, edge-tts (+ imageio-ffmpeg for recording). Verify Arcade/Pymunk APIs against the installed version: Arcade 3 differs from most online tutorials.
11. **Explainable code.** Sean must present and explain it: small functions, comments on the interesting parts (formulas, physics, easing), clear names.
12. **Git:** branch `sean-part3`. NEVER push to `main`. Sean commits and pushes himself unless he asks you to; when you finish a round, give him a suggested commit message (style below). Shared engine changes (core/*, flow.py) must be small and additive; such commits start with `core:`.
13. **S3 Kitchen Rush is frozen** except crash fixes and items Sean explicitly asks for. Tell Sean before touching S3 files.
14. **Every AI-assisted step is logged** in `docs/AI_USAGE_LOG.md` (the GenAI declaration is mandatory for the report). Effects go in `docs/build_log.md` (name, technique, trigger, tunables).
15. **The game must run end to end after every change** (S1 -> finale -> hand-off). Run the headless sims (section 13) before you say a round is done.

Commit message style used so far (Sean pastes these):
```
polish(s1): Jayvee walks forward, remove crowd silhouettes, scale hungry pose
fix(s1,s2): restore DirectWrite font-size fix, one-shot printer sound, new poses
feat(s6): Burger Architect alpha
core: transparent PNG support in prep_assets
```
Longer rounds get a title line plus bullet sections (see the "Wow pass 2" commit 044c9fe). No AI co-author trailer unless Sean asks.

## 5. Repo, folders, running the game

- Local repo (the real one): `C:\Users\DELL\Documents\my_repos\nak_satu_mcspecial_request`, branch `sean-part3`, Python venv in `.venv`.
- GitHub: github.com/Swong-Gitzbos44/nak_satu_mcspecial_request. `origin/sean-part3` is at 044c9fe; local is 1 commit ahead (eaa8853) plus a lot of uncommitted work (section 9).
- Teammates' branches (read only for us): `feat/josh` and `xuexian-test` (menu, intro cutscene `cutscene.py`, OutsideScene, team `ui.py`), `jv-fight` (Jayvee's DiningView: dining QTE -> VS -> tray-deflect fight -> results; `s4_common.py`). `main` only has constants.py + an old main.py.
- Old worktrees p3-s5 / p3-s6 were removed; everything is built in the ONE main folder now.
- `.gitignore`: `CLAUDE.md`, `docs/*` (except docs/16), `prompts/*`, `build/`, `logs/`, `__pycache__`, `_claude_transfer/*`, `assets_gen/_keyed_originals/`, `assets/vo/_audition`. Use `git add -f` for a doc that must be committed.
- NOTE: Sean's local folder no longer has CLAUDE.md, prompts/ or most of docs/ (only docs/16 + STATUS_S3). Copies are in `docs/kiro_reference/` (gitignored). If you need to write docs/build_log.md, docs/asset_requests.md or docs/AI_USAGE_LOG.md and they don't exist, start them from the copies in kiro_reference.

Commands (from the repo root, venv active):
```
python main_dev.py [--scene N] [--presenter] [--overlay] [--windowed W H] [--demo] [--debug-audio]
python tools/prep_assets.py              # after any new art (see section 12)
python tools/make_vo.py [--audition|--prune]   # voice-over clips (needs internet; edge-tts)
python tools/make_music.py               # procedural music/beds (already run)
python tools/record.py --scene N --demo --seconds 25 --out build/recordings/<name>.mp4
python tests/s1s2_sim.py | s3_sim.py | s4fin_sim.py [0|1|2] | s5_sim.py | s6_sim.py | wow2_sim.py
```
`--scene 7` = the finale. `--demo` = the scene plays itself (bot), used for recordings. `--presenter` = demo/presenter mode on at start.

## 6. Architecture (where things are)

- Game space 1920x1080. Scenes are `arcade.View` with `self.camera` (Camera2D) and chain with `window.show_view()`. Window is resizable; `Scene.on_resize` letterboxes 16:9.
- `main_dev.py`: dev launcher (fits the window to the Windows work area, centres it). `part3/entry.py`: `Part3Start` view for the group game; the last view hands off to `from dining import DiningView` (module name still to confirm with jv-fight).
- `part3/flow.py`: scene order, transitions, retry, fail -> GameOver, presenter keys, hush (cuts VO on transitions), toasts. API: `flow.complete(n, stars, hype)`, `flow.fail(n, reason)`, `flow.retry(n)`.
- `part3/state.py`: shared state `S` (hype, stars per scene, choices like `S.choices["seat"]`, `S.burger_quality`, `S.joshua_noticed`).
- `part3/scenes/__init__.py`: registry `SCENES[1..7]`.
- `part3/core/`: `scene.py` (base class: hooks `setup / update_scene / draw_world / draw_ui / on_press / on_key_scene`, `hit_stop`, `slow_mo`, line hooks, mood, presenter tags, letterbox), `dialogue.py` (team text bar, typewriter 55 cps, choices, auto VO), `vo.py`, `audio.py` (buses, ducking, loops, mute/volume, cut_lines), `camera.py` (rig + drama zoom layer), `hud.py` (Hype meter, stars, ID badge), `postfx.py` (moods, vignette, light pools, edge pulses, cinema bars), `transitions.py` (dissolve, tray push, iris, wipe, fade, chapter card), `particles.py`, `tween.py`, `rig.py`, `walkcycle.py`, `draw.py` (TextCache), `teamui.py` (teammates' look: header, objective, control-hint pill, buttons), `winfit.py` (fit_size, centre, leave_fullscreen), `assets.py` (loads `assets/gen/<kind>/<id>.png` by id, MISSING fallback), `synth.py`.
- `ui.py` at the repo root = the teammates' shared UI (jv-fight version), copied so merges are identical adds. Fonts Segoe UI Semibold / Segoe UI Black (`C.FONT`, `C.FONT_BOLD`), palette RED (218,41,28), GOLD (255,199,44), NAVY, INK (34,38,56).
- `part3/config.py` is split in blocks: base, `S3`, `# --- S5 ---`, `# --- S6 ---`, `# --- S1 S2 ---`, `# --- S4 + FINALE ---`, `# --- AUDIO ---`, `# --- WOW 2 ---`, `# --- GENERAL ---` (+ consistency pass), `ROUND 4`. **Later blocks re-assign earlier values** (e.g. `TRANSITION_AFTER`, `W2_CHAPTER_CARDS`, `VOL_BUS["amb"]`). Always grep for the LAST assignment before changing a value, or add your change in the latest block.
- Assets: `assets_gen/` = raw ChatGPT PNGs (+ `APPROVED.txt` for characters); `assets/gen/` = prepared images the game loads (output of `tools/prep_assets.py`, with `characters/meta.json` for alignment); `assets/sounds/` (wav/mp3); `assets/vo/` (voice clips); `assets/images/` (team UI PNGs: text_bar, buttons, s4/fx_game_over).

## 7. The scenes (official names, files, mechanics)

Flow: S1 -> S2 -> S3 -> S4 -> S5 -> S6 -> S7 finale -> DiningView. (An opening logo slam, `scenes/opening.py`, exists but is OFF.)
Header shows "SCENE 3 · PART n OF 6" + title (Part 3 is the group's Scene 3) and an OBJECTIVE at top right.

| # | Name | Files | Config / text |
|---|---|---|---|
| S1 | The Seat Hunt | `seat_hunt.py`, `counter.py` (shared counter set) | `S12_*`, `s1.*` |
| S2 | The Recruitment | `recruitment.py`, `counter.py`, `thought_choice.py` | `S12_*`, `S2_*`, `W2_*`, `s2.*` |
| S3 | Kitchen Rush | `kitchen.py`, `kitchen_stations.py`, `kitchen_bot.py` | `S3_*`, `s3.*` |
| S4 | The Special Request | `special.py` | `S4_*`, `s4.*` |
| S5 | Tray Run: Wet Floor Rampage | `trayrun.py`, `trayrun_tray.py`, `core/walkcycle.py` | `S5_*`, `s5.*` |
| S6 | Burger Architect | `burger.py`, `burger_stack.py` | `S6_*`, `s6.*` |
| S7 | The Inspector's Verdict (finale) | `finale.py` | `FIN_*`, `fin.*` |
| - | Game Over | `gameover.py` | `GO_*`, `ui.go_sub` |

- **S1:** living counter (menu flicker, steam, Joshua sipping in the background; crowd silhouettes OFF via `S12_CROWD_ON=False`). N1a, Jayvee's stomach growl (jayvee_hungry, drawn at 0.89 scale via `S12_POSE_SCALE`), B1, seat choice "Window seat or aircon?", N1b + B2, Jayvee walks off left with walk frames (no extra flip), 14 s look-around: click 4 hotspots for Hype.
- **S2:** bell, receipt printer spits an 87-item slip + receipt close-up with joke lines and TOTAL stamp, Xue Xian sprints in (xuexian_run -> panic), N2a + B3, thought "...", thought-bubble choice with icons Run / Pretend / Help (each with its own gag), N2b + B4 "Urm... sure I can do that.", ID card slam (sean_idcard photo) that shrinks into a STAFF badge on the HUD.
- **S3 (all mouse):** fryer (click basket to lower/lift, hold + wiggle to shake, lift in golden 0.60-0.85), griddle (pick up spatula, flick up to flip, click to scoop, 4 patties x 2 sides), soda (hold to pour, tilt cup with mouse to reduce foam, stop at the line). Tickets on a rail, 2 waves (3 then 4), 110 s clock, 3 mistakes = fail, combo, stars, adaptive music, demo bot.
- **S4:** N4 + B6, Sean picks the tone (polite / cheeky / dramatic) and delivers B7 in that tone (dramatic = lights down, spotlight, push-in, drumroll), Xue Xian reacts, B8, mise-en-place montage (10 ingredients fly onto the tray; Space/click speeds up), far-away growl, "ORDER READY!", tray push transition into S5.
- **S5:** 9600 px scrolling hall (mirror-tiled bg_dining1), keyboard: momentum run, jump (coyote time, jump buffer, short hop), brace (hold Down). Tray items are Pymunk bodies in the tray's own frame. Hazards: puddle, ice, wet sign, rolling soda can, toy car, cleaning bot. First slip of a run = last-chance CATCH (time x0.2, shrinking ring, click/SPACE saves once, costs one item). Slip = Game Over with slow-mo + food flying. 2 items lost = fail. Win = slow-mo, confetti, stars by items lost. Sean uses sean_run_a..d frames.
- **S6:** swinging hand (pendulum, angle = A sin(2 pi t / T)) carries each layer; SPACE drops. Full Big Mac: bottom bun, patty, cheese, middle bun, patty, pickles, onions, sauce (trace the zigzag with the mouse), top bun. Mat starts empty. Pymunk stack with wobble/shear, landings judged perfect/good/miss, big_mac ghost target, topple (tilt > 38 deg or slide > 150 px) or 3 misses = fail, Jayvee drumroll distraction, danger meter (creak + red frame), stars + `S.burger_quality`.
- **S7 finale:** Big Mac glows, Jayvee "I'm eating now!", drumroll, giant bite (CHOMP x3, hit-stop, crumbs, swaps to big_mac_bitten), lights down + spotlight: Joshua is the SECRET FOOD INSPECTOR, rating card (stars per mini-game, Hype, burger quality, grade, APPROVED stamp, confetti cannons, recap of S1/S2/S4 choices), Space -> hand-off (fade through black).
- **Game Over:** team style (pixel GAME OVER art, caption pill with our funny reason, yellow MAIN MENU / RETRY buttons, team game-over sound). Shows the four cast poses slumped and greyed until `group_disappointed.png` exists (`GO_GROUP_ART`). MAIN MENU -> group `cutscene.MenuView` if present, else restart Part 3.

## 8. Decisions already made by Sean (do not reopen)

Art and assets
- New character poses from ChatGPT are OK (same design, Sean approves each). Upgraded redraws of proposal assets OK; one unified cartoon style; no watermarked photos.
- Prompts ask for a REAL transparent PNG background; flat magenta #FF00FF (green #00FF00 for pink/magenta objects) only after two failed tries. Full-scene bg_* stay opaque. All raw files in assets_gen were converted to real transparency (originals in `assets_gen/_keyed_originals/`).
- New art goes ONLY into the main folder's `assets_gen/` + APPROVED.txt + prep_assets.

Audio (13 Nov)
- Voice-over for every character EXCEPT the Narrator (narrator = text in the bar + talk blips). VO_CAST: Sean `en-GB-RyanNeural`, Jayvee `en-AU-WilliamNeural`, Xue Xian `en-US-GuyNeural`, Joshua `en-SG-WayneNeural`, Boss empty. Sean may drop a voice later: set it to `""` in VO_CAST and that character falls back to blips.
- Procedural music is fine (no Pixabay). Music: calm in story scenes, tense in mini-games (same tempo, crossfaded by `set_intensity`).
- Ambience = Sean's own recordings (crowd chatter, McDonald's machines) looped by `tools/loopify.py` at -24 dB into `crowd_background_noise.wav` / `mcd_machine_sound.wav`; `make_music.py` must not overwrite them (EXTERNAL list). `VOL_BUS["amb"]=0.55`, about 8-10 dB under the music; `AMB_EXTRA` adds the machine bed in S5/S6/finale. Ambience must never cover the music. (Not yet confirmed by ear.)
- Any scene change cuts VO and blips instantly (`flow.hush`).

Gameplay / wow
- S5 last-chance catch: YES, once per run, miss = Game Over.
- S6 = full Big Mac including bottom bun, middle bun and second patty; player places every layer.
- Safe mode = a fail is "rescued by the manager" and the scene passes with 1 star. Hype mood words: Peckish / Hungry / Very hungry / STARVING!.
- S2 receipt gag = close-up panel (no camera pan). S2 choice = thought bubble with ChatGPT icons. ID card uses the sean_idcard headshot.

Look and feel (consistency with teammates, 13 Nov)
- Same look as teammates: their `ui.py`, `text_bar.png` dialogue bar with gold name plate, Segoe UI fonts, team palette, red/grey pill choice buttons (also Up/Down + Enter), dark control-hint pill with key caps, scene header + OBJECTIVE, team Game Over screen, typing speed 55 chars/s.
- Narrator uses the same text bar with a "Narrator" name plate.
- Numbering: "SCENE 3 · PART n OF 6".
- Dialogue bar at the BOTTOM (`BAR_POS = "bottom"`; Sean set it back himself; keep it). Bar width 960 (`BAR_W`).
- NO chapter cards and NO opening logo slam (`W2_CHAPTER_CARDS = False`, `W2_OPENING = False`; toggles kept). Scenes flow continuously: cross-dissolve between scenes (`"dissolve"`), the tray push only for S4 -> S5, fade only for the hand-off after the finale. No black screens.
- Esc = leave fullscreen (back to the starting window size, centred), never quit. Quit with the window X.

Keys (full list: `docs/kiro_reference/HOTKEYS.md`)
- Ctrl+F1..F6 jump to S1..S6, Ctrl+F7 finale (always on, `JUMP_KEYS_NEED_CTRL=True`).
- Plain F1 stats overlay, F2/F3 next/previous scene, F4 fail, F5 retry, F6/F7 window smaller/bigger, F11 fullscreen.
- F8 demo/presenter mode (DEMO tag); with it on: F9 safe mode, F10 forced fail.
- M mute, - / + volume. Space / Enter / click advance dialogue; 1/2/3 or click choose.

## 9. Current state (Fri 13 Nov, 18:00 SGT)

Commits on sean-part3 (newest first): `eaa8853` window/audio/presenter/S1 polish (local only, not pushed) · `044c9fe` Wow pass 2 (pushed) · `32b466f` Audio + wow pass 1 · `3fdeda2` S1/S2 restore fix · `3af8c3f` S4 · `f60fcd9` core blocks · `5f55832` S6 alpha · `1c05a7b` S1/S2 alpha · `a878c1e` merge S5 · `3132b52` S5 alpha · `51e4399` transparent PNG prep · `ed9ee32`/`7f7f792` S3.

UNCOMMITTED in the main folder (built by the "general fixes" thread, md5-verified, waiting for Sean's playtest + commit):
- Consistency pass: `ui.py`, `part3/core/teamui.py`, `assets/images/*`, team game-over mp3 + click.wav, dialogue bar/fonts/header/hint pill/pill buttons/Game Over/Esc changes across core and scenes, dialogue keys `ui.*`, config "consistency pass" block. S3 touched only for font + HUD offset.
- Round 3: dialogue bar size, `part3/core/winfit.py` (Esc/F11 restore window), VO cut on transitions.
- Round 4: dissolve + tray-push transitions (core/transitions.py), no chapter cards/opening, ambience recordings (`tools/loopify.py`, the two wavs), Game Over cast poses.
Suggested commit for Sean when he is happy:
```
Consistency pass + playtest rounds 3-4: team look, seamless transitions, ambience

- Team UI from ui.py: text bar dialogue (Narrator plate), Segoe UI fonts, palette,
  pill choice buttons, control-hint pill, SCENE 3 · PART n OF 6 header + objective
- Team-style Game Over (pixel title, caption pill, MAIN MENU / RETRY), cast poses
- Esc leaves fullscreen and restores the start window size (core/winfit.py)
- VO and blips cut on every scene change
- Seamless cross-dissolve between scenes, tray push S4 -> S5; chapter cards and
  opening slam off (toggles kept)
- Ambience from real recordings (crowd chatter, McDonald's machines), loopify tool,
  balanced under the music
```

## 10. Open items, known bugs, things to verify

Waiting on Sean (playtest / by ear / on the laptop)
1. Round 4 playtest: dissolve feel, tray push, ambience vs music balance (levels in the ROUND 4 block), Game Over cast poses.
2. FPS >= 50 in every scene (F1 overlay, presenter mode off). Never measured on the laptop.
3. `sean_idcard` (a headshot) went through prep_assets as a standing pose and widened every Sean canvas 592 -> 668 px in `assets/gen/characters/meta.json`. Watch for Sean off-centre / wrong hit area in S1, S5, S6 and a cut-off ID photo. Fix prep_assets (exclude non-standing ids from the shared canvas) if it shows.
4. Optional art: `group_disappointed.png` (prompt in `kiro_reference/ASSET_group_disappointed.md`). Optional `sean_run_c` re-do for a truer stride (prompt in the S5 history; low priority).
5. Hand-off import `from dining import DiningView` in `part3/entry.py` must match the jv-fight module name before final integration (docs/15).

S3 Kitchen Rush bugs (from `S3_REVIEW.md`; still present in code as of 13 Nov 18:00; S3 frozen, fix only if Sean says so)
1. Spatula is hung back every time you click the fryer or soda (kitchen.py ~863): most likely demo frustration.
2. Shout cooldown `shout_cd` set but never checked in `shout()` (kitchen.py:369) -> shouts chain and cover the griddle.
3. How-to card says "drag the basket" (it is a click) and omits "pick up the spatula" (dialogue.json `s3.card`). The new control-hint pill repeats it: `ui.controls` "3" says "Drag: Basket in / out of the oil".
4. Last ticket of each wave vanishes instead of flying off (kitchen.py ~490).
5. Win line uses Xue Xian idle; `xuexian_thumbs` exists (kitchen.py ~402).
6-9. Item to an expired ticket flies back; item made while the pass is full is lost but says "ready"; hard-coded expiry shout text (rule 3); fryer hint always on (`or True`, kitchen_stations.py:327).
S3 wow ideas ranked: spreading grease fire, chaos events (power flicker, oil splatter, rush hour), 3rd "final rush" wave, big combo meter, griddle flare-ups + wet towel, VO for shouts, reaction poses, ice into cup, salt shaker.

Deferred (build_log): S4 per-ingredient landing sounds, S1 hotspot hover tick, Xue Xian running steps, voiced barks for floaters ("SAVED!"), Joshua cameo in S4, S1 extras (seat-choice thought bubble, growl shockwave), payoff gags for the seat choice.

After the freeze (Sat 16:00)
- Record the demo video (`tools/record.py`, plus a real playthrough by Sean).
- `docs/report_notes.md` (effects, techniques, formulas, screenshots) and `docs/CODE_WALKTHROUGH.md` (how each scene and core module works, in student-friendly words).
- Bring `docs/AI_USAGE_LOG.md`, `docs/build_log.md`, `docs/asset_requests.md`, `assets/CREDITS.md` up to date.
- Live demo plan: presenter mode, safe mode on, Ctrl+F jumps; optional volunteer plays S5 or S3 for 30 s.

## 11. Approved art (load by id from assets/gen)

Characters: sean_idle, sean_talk, sean_think, sean_jump, sean_slip, sean_carry, sean_cheer, sean_walk_a/b, sean_run_a..d, sean_whistle, sean_idcard (headshot); jayvee_idle, jayvee_talk, jayvee_excited, jayvee_eat, jayvee_laugh, jayvee_hungry, jayvee_walk_a/b; xuexian_idle, xuexian_talk, xuexian_panic, xuexian_run, xuexian_point, xuexian_thumbs; joshua_idle, joshua_talk, joshua_sip, joshua_inspector, joshua_thumbs; hand_open, hand_grip, hand_bottle.
Props: fryer, fryer_empty, fryer_oil_cartoon, fry_basket_empty, fry_basket_raw, fries_golden, fries_burnt, fry_single, griddle, spatula, patty_raw/cooked/burnt, soda_dispenser, cup_cola, cup_sprite, ice_pile, steel_counter, vent_hood, ticket_blank, tray, sean_carry_tray, plate, fries_box, coke_bottle, wet_sign, puddle, soda_can, toy_car, cleaning_bot, bun_bottom, bun_middle, bun_top, patty_side, cheese, cheese_side, pickles, pickle_side, onions, onion_side, sauce_bottle, sauce_bottle_generic, big_mac, big_mac_bitten, burger_mat, easel_board, dining_table_side, title_card, icon_run, icon_pretend, icon_help.
Backgrounds: bg_counter_back (S1/S2), bg_kitchen_tiles (S3), bg_kitchen_area (S4), bg_dining1 (S5, mirror-tiled), bg_dining2 (S6/finale), fg_table (S6 foreground, ~260 px).
Rejected: bg_counter_front, bg_dining1_floor. Requested for S3 but never loaded (skip unless the feature is built): fry_basket_front, fx_smoke_puff, fx_flame_1-3, hand_spatula, xuexian_shout, xuexian_facepalm, wet_towel, salt_shaker, sean_nervous. kid_running exists raw but is not wired in S5.

## 12. Asset workflow (ChatGPT, by hand)

When a feature needs art: keep a labelled placeholder (the loader shows MISSING), then END your reply with an **ASSET REQUESTS** section, one block per asset, ordered: blocks the scene / big visual win / nice to have:

```
### ASSET REQUEST: <id>
- Used for: <one line>
- Type and size: <character | prop | background>, about <W x H> px on screen at 1920x1080
- Attach in ChatGPT: <files, e.g. assets/gen/characters/sean_idle.png + the character sheet + one approved pose; for exact proposal objects the reference image>
- New chat: yes (ChatGPT reuses earlier wrong images inside one chat)
- Prompt (paste everything below):
  ID: <ID>. <complete prompt>
- Drop-in: save as assets_gen/<characters|props|backgrounds>/<id>.png (lower case, PNG), characters: add <id> to assets_gen/APPROVED.txt, then run python tools/prep_assets.py
- Code switch: <what changes when it arrives, or "picked up automatically">
```
Prompt rules (docs/13): ONE asset per prompt; same cartoon style (thick clean black outline about 3 % of image height, flat colours with at most one soft shade tone, large expressive eyes, chunky proportions, no gradients, no photo textures, no watermarks); no text unless needed; for everything that is not a full scene use exactly "transparent background (real PNG alpha channel, not a checkerboard pattern), no floor, no drop shadow, nothing behind the subject"; download as PNG. Characters: full body, centred, same scale, feet on a baseline at 90 % of the height, portrait 1024x1536, "same design (face, glasses, hair, outfit colours, shoes)"; attach the character sheet + original sprite + one approved pose. Corrections are short one-liners in the same chat ("keep the glasses exactly as in the sheet; mouth only open"). If the background comes back fake: "The background is not really transparent. Give me the exact same image again as a PNG with a real transparent background (alpha channel). Change nothing else." After two failures: flat pure magenta #FF00FF (green #00FF00 for pink objects). If ChatGPT refuses a logo: same design with a generic logo of the same colours, note it for the report.
Templates and the Master Style Prompt: `kiro_reference/13_CHATGPT_ASSET_WORKFLOW_AND_PROMPTS.md` and `chatgpt_transparent_prompts.md`.

When Sean says "delivered": check the image (style match, real transparency, no mirrored Sean, logos intact, same scale as other poses), run `python tools/prep_assets.py`, look at `build/review/gen_sheet.png` + `build/review/prep_report.txt`, wire it in, move its row in docs/13 from section 10 to section 5 (characters) or 6 (props/backgrounds) (prep_assets reads ONLY sections 5 and 6 and prints MISSING for listed ids without a file), and mark it delivered/used in docs/asset_requests.md. Note: running prep_assets re-encodes PNGs in assets/gen; if unrelated files show as modified, restore them with `git checkout -- <file>`.

## 13. Testing

- Headless sims (bots play the scenes): `tests/s1s2_sim.py`, `s3_sim.py` (bot wins, 0 mistakes), `s4fin_sim.py [0|1|2]` (S4 tone), `s5_sim.py`, `s6_sim.py`, `wow2_sim.py` (presenter keys, transitions, full flow). Run the ones you touched plus `wow2_sim.py` before saying "done". On Windows they open a hidden window; if a sim needs a display, run it normally.
- Screenshot helpers: `tests/s3_shots.py OUTDIR`, `tests/s5_shots.py`. Recording: `tools/record.py`.
- Linux headless tests do NOT catch Windows DirectWrite font crashes (section 15): look at your text code.
- You can run the game yourself on the laptop: `python main_dev.py --scene N`. Still ask Sean to playtest feel, sound and FPS.

## 14. Voice-over workflow

- Clips are named `vo_<speaker>_<md5(text)[:10]>.mp3` in `assets/vo/`; `core/vo.py` finds the clip by speaker + exact text, fits the typewriter to the clip length, flaps the mouth and ducks the music.
- **Changing any voiced line's text needs `python tools/make_vo.py`** again (new hash), then `--prune` to delete unused clips. A line is voiced only if its speaker has a non-empty VO_CAST entry AND the clip exists.
- edge-tts needs internet: it works on Sean's laptop (Kiro can run it there).
- Narrator never gets VO (decision).

## 15. Gotchas (learned the hard way)

1. **DirectWrite crash on Windows:** an `arcade.Text` with font size 0 (pop-in text growing from 0) raises `OSError: [WinError -2147024809] The parameter is incorrect`. Clamp sizes to >= 12 and step them (e.g. 4 px steps), one cached Text per size.
2. **Never change `font_size` on a live `arcade.Text`** (pyglet crash). `core/draw.py` TextCache keeps the first size/alpha of a key, so put the size in the cache key (see `KitchenScene.sized`, `special.py draw_pop_floaters`). Glyphs larger than ~150 pt break the glyph atlas.
3. `draw_texture_rect(color=...)` needs `arcade.types.Color`, not a tuple. Alpha values must stay 0-255 (a negative alpha on the last frame crashed `draw_toast` once: clamp).
4. Mouse in gameplay: convert with `self.camera.unproject` (the camera drifts and shakes); draw a custom cursor in `draw_world`; hide the OS cursor only while playing. Bots call the same `press()/release()` as the player.
5. A new scene can be drawn before its first update (retry): initialise every attribute used in `draw` in `__init__`.
6. config.py: later blocks override earlier ones; check the last assignment. Patch your own block in place; never paste a whole old copy of config.py or dialogue.json over the current one (it wiped other scenes' work twice).
7. Many .py files have Windows CRLF line endings; keep the file's existing endings. Git diffs can look huge because of this.
8. Never restore scene files from old copies (project-files copies were stale once and overwrote S1/S2 fixes). Always work on the current file in the repo.
9. Window: game space stays 1920x1080, letterboxed; flick thresholds in S3 are in game px/s (small window = harder flick).
10. `Scene.slow_mo` + hit-stop set `dt_real` to 0 during hit-stop frames (intended).
11. `--demo` = self-playing bot; presenter mode is a different thing (named `presenter` in code).
12. pymunk must be installed (`pip install -r requirements.txt`).

## 16. Reference files (in `docs/kiro_reference/`, gitignored)

| File | What it is |
|---|---|
| PROJECT_CONTEXT.md | Original project context (12 Nov): roles, locked decisions, repo facts |
| ../16_FINAL_SPRINT_PLAN.md | The sprint plan, wow list, demo mode, alpha scope (in docs/, tracked) |
| ../STATUS_S3.md | S3 status at freeze (in docs/, tracked) |
| CLAUDE.md | Hard rules + working style from the original Claude Code setup |
| 04_NARRATION_AND_DIALOGUE.md | The verbatim story text (N1a..N6b, B1..B11) |
| 03_SCENE_SPEC.md, 12_V2_MASTER_PLAN.md | Storyboard beats, scene designs, quality bar |
| 08_AUDIO_PLAN.md | The 11 required sound names |
| 13_CHATGPT_ASSET_WORKFLOW_AND_PROMPTS.md, chatgpt_transparent_prompts.md | Art workflow, Master Style Prompt, templates, asset lists |
| 15_GROUP_INTEGRATION.md | How Part 3 plugs into the group game |
| SCENE_SUMMARY.md | Per-scene features and files (13 Nov) |
| S3_REVIEW.md | S3 features, assets, 9 bugs, 9 wow ideas |
| CONSISTENCY_AUDIT.md | Part 3 vs teammates' look |
| HOTKEYS.md | Every key |
| ASSET_group_disappointed.md | Pending optional Game Over art prompt |
| build_log.md, asset_requests.md, AI_USAGE_LOG.md | Logs as of Wow pass 2 (later rounds are summarised in sections 8-9 above; append new entries) |
