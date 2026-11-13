# 16 - Final sprint plan (replaces the schedule in docs/12 section 8)

Deadline: Mon 16 Nov 2026, 08:00 SGT (program + individual documentation).
Goal: development done by Sat 14 Nov 16:00; Sat evening and Sun are for documentation, understanding the code and rehearsing the demo.

## 1. Sprint rules (Claude Code must follow these)
1. ALPHA FIRST. Every remaining scene gets a playable "alpha" before any scene gets polished. Alpha = the core mechanic works, the scene starts and ends, it chains to the next scene, real assets where they exist, placeholders elsewhere. It may look unpolished.
2. TIMEBOX. One alpha = at most ~90 minutes of work. If something is not working after that, simplify it, note it in docs/build_log.md under "Deferred", and move on.
3. S3 IS FROZEN for new features. Only crash fixes until the polish pass. S3 Milestone B (grease fire, chaos events, 3rd wave, combo, stars) moves to the Wow pass.
4. The game must run end to end (S1 to S6 to finale) after every task. Commit after every working step on branch sean-part3 (or the scene's worktree branch, merged back into sean-part3).
5. Never block on art. Use placeholders, then request the asset with a ChatGPT prompt (section 5).
6. Each scene puts its tunables in its own section of part3/config.py (# --- S5 --- etc.) so parallel sessions merge cleanly.
7. Hard rules in CLAUDE.md still apply (storyboard beats, docs/04 text verbatim, 11 required sound names, no still scenes, never edit character art yourself).

## 2. Schedule (SGT)

| When | Goal | Claude Code session A | Claude Code session B | You |
|---|---|---|---|---|
| Thu 12, 21:45-22:00 | Freeze S3 | finish the current fix, commit, stop | - | set up the Claude project (PROJECT_CONTEXT.md) |
| Thu 12, 22:00-02:00 | **S5 + S6 alpha** | S5 Tray Run alpha (branch `part3-s5`) | S6 Burger Architect alpha (branch `part3-s6`) | generate requested assets in ChatGPT; playtest each alpha; merge |
| Fri 13, 09:30-13:30 | **S1+S2, S4, finale alpha** | S1 + S2 alpha | S4 + finale alpha | approve generated character poses |
| Fri 13, 13:30-15:00 | **Alpha complete** | merge, full run S1 to finale, hand-off to DiningView (docs/15) | write the missing-asset prompt batch | full playthrough; generate the asset batch |
| Fri 13, 15:00-21:00 | **Audio + Wow pass 1** | audio pass (V3: VO with edge-tts, SFX, music layers, ducking) | Wow items 1-4 (section 3) | playtest |
| Sat 14, 09:30-16:00 | **Wow pass 2 + polish + bugs** | Wow items 5-8, polish by playtest notes | bug fixes, performance (>= 50 FPS), demo mode (section 4) | 3 full playtests |
| Sat 14, 16:00 | **FEATURE FREEZE** | record demo video; V4: docs/report_notes.md + docs/CODE_WALKTHROUGH.md | final asset swaps | start documentation |
| Sun 15 | Documentation + rehearsal | only crash fixes | - | write the report, learn the code walkthrough, rehearse, submit by Sun night |
| Mon 16, 08:00 | Deadline | | | |

Each scene thread works on its own branch in its own folder (git worktree), see section 8. Merge each into sean-part3 when its alpha passes the user's playtest.

## 3. Wow list (in priority order; these are what the audience remembers)
1. Narrator voice-over (edge-tts) on every narration line + character talk blips + music that gets tense in the mini-games and calm in the story scenes.
2. S5 slip: slow motion, burger parts fly off the tray with Pymunk physics, tray clatter, narrator quip, and the "tap to catch the tray" last chance.
3. S6: the burger tower wobbles and can topple; finale with Jayvee's giant cartoon bite, crumbs and confetti, Joshua revealed as the secret inspector with a drumroll and a rating card (stars).
4. S3: grease fire that spreads (particles + glow), screen shake and hit-stop on mistakes, combo counter.
5. Transitions: iris wipe, tray-slide wipe, title_card slam with confetti between scenes.
6. Hype meter always visible, reacting with bounce and colour.
7. S1/S2 comedy beats: the absurdly long receipt unrolling, the thought-bubble choices, the ID card slam.
8. Post-FX: vignette and soft glow; camera push-in on dramatic lines.
Cut order if behind schedule: 8, then 7, then S3 chaos events. Never cut: the three mini-games, audio, the finale rating card.

## 4. Demo mode (for the live presentation)
- F1-F6 jump to S1-S6, F7 to the finale; F9 toggles "safe mode" (no Game Over, so the live demo cannot fail); F10 forces a fail to show the Game Over and retry effects.
- A small on-screen "DEMO" tag when demo mode is on (toggle with F8).
- Optional audience moment: invite a volunteer to play S5 or S3 for 30 seconds.

## 5. Asset workflow (manual ChatGPT, decided Thu 12 Nov)
No API automation. Claude writes the prompts, the user generates the images in ChatGPT (project with the Master Style Prompt) and drops the files into the repo.
1. When a scene needs art, keep a labelled placeholder (log MISSING) and end your reply with an "ASSET REQUESTS" section, one block per asset:
   - ID (snake_case file name the code loads), Used for (one line), Type (character / prop / background / fx) and on-screen size at 1920x1080
   - Attach in ChatGPT: which files to attach (style bible; for characters the character sheet + original sprite + one approved pose; for EXACT proposal objects the file from reference/)
   - ChatGPT prompt: complete and paste-ready, following docs/13: ONE asset per prompt, same cartoon style (thick black outline, flat colours, one soft shade tone), a real transparent background for anything that is not a full scene (phrase: "transparent background (real PNG alpha channel, not a checkerboard pattern), no floor, no drop shadow"; fallback flat magenta #FF00FF only if ChatGPT fails twice, docs/13 section 2), no text unless needed, no shadow on the background
   - Drop-in: assets_gen/<characters|props|backgrounds>/<id>.png, add the id to assets_gen/APPROVED.txt after the user approves it, run python tools/prep_assets.py
2. Batch all requests of a scene into one list, ordered: blocks the scene / big visual win / nice to have. Track them in docs/asset_requests.md (requested / delivered / used).
3. Build in code instead of requesting art: particles, fire, smoke, steam, liquid, foam, glow, UI shapes, progress bars, ghost outlines.
4. When the user says "delivered", run prep_assets.py, swap the placeholder and show it in the next recording.

## 6. Alpha scope per remaining scene (acceptance criteria)
- **S5 Tray Run:** dining hall scrolls (mirror-tiled bg_dining1), Sean runs right with momentum + jump with coyote time + brace (hold Down); tray items (patty, fries_box, coke_bottle, plate) sit on the tray as Pymunk bodies and slide when you accelerate/jump; hazards: puddle, wet_sign, soda_can, toy_car, cleaning_bot (mirrored to face left); slip = Game Over with retry; reach the end = success; narration from docs/04.
- **S6 Burger Architect:** bg_dining2 + fg_table (cropped to ~260 px) + burger_mat; hand (hand_grip) swings like a pendulum carrying the next ingredient; Space drops it; Pymunk stack of bun_bottom, patty_side, cheese, pickles, onions, bun_top (Big Mac order); sauce zigzag traced with the mouse; ghost outline of big_mac as the target; stack can topple; accuracy + stability = stars.
- **S1 + S2:** bg_counter_back; Jayvee + Sean dialogue (docs/04 verbatim), one choice; Xue Xian runs in panicking; thought-bubble choices; "Urm... sure I can do that."; long receipt; transition to S3.
- **S4:** bg_kitchen_area; Xue Xian / Sean dialogue with 3 tone choices; ingredient montage onto the tray; transition to S5.
- **Finale:** Jayvee's bite, Joshua's inspector rating card (Hype + Stars), recap, hand-off to the group's DiningView.

## 7. Assets probably still needed (request with section 5)
jayvee_hungry, xuexian_point, xuexian_thumbs, joshua_sip, joshua_inspector, joshua_thumbs, kid_running (S5 hazard), wet_towel, salt_shaker, rating_card_frame (optional). Claude Code decides the final list from the MISSING log.

## 8. Branches and parallel threads
- `sean-part3` = integration branch. Only merges and small shared fixes land here. Never push to main.
- One branch per scene thread, each in its own folder via git worktree so threads never share a working copy:
  `git worktree add ../p3-s5 -b part3-s5 sean-part3` (likewise part3-s6, part3-s1s2, part3-s4-finale; S3 fixes go on part3-s3).
- File ownership: a scene thread edits only its own scene module(s), its own "# --- Sx ---" section in part3/config.py, its own key in part3/data/dialogue.json and its own assets. Shared engine code (core systems, loader, flow) may only get small ADDITIVE changes (new optional parameter or new function, never a rename or behaviour change), and the commit message starts with "core:" so merges are easy to review.
- Merge order into sean-part3: S5, S6, S1+S2, S4+finale. After each merge the other threads merge sean-part3 into their branch before continuing.
- Flow: until the real scenes are merged, each thread chains to the existing placeholder of the previous/next scene, so every branch runs end to end.
