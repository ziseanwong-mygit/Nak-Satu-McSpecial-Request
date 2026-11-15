"""All Part 3 tunables live here (CLAUDE.md rule 7). No magic numbers in scenes."""
from pathlib import Path

# ---- game space: single source of truth is the group's constants.py (docs/15) ----
try:
    from constants import SCREEN_WIDTH as W, SCREEN_HEIGHT as H, FPS
except ImportError:  # running from an odd cwd; keep the same numbers
    W, H, FPS = 1920, 1080, 60
CX, CY = W / 2, H / 2

# ---- paths ----
ROOT = Path(__file__).resolve().parent.parent
GEN_DIR = ROOT / "assets" / "gen"          # prepared AI art, looked up by id
SOUND_DIRS = [ROOT / "assets" / "sounds"]
CACHE_DIR = ROOT / ".cache"                # synthesized placeholder audio etc.
LOG_DIR = ROOT / "logs"
DIALOGUE_JSON = Path(__file__).resolve().parent / "data" / "dialogue.json"

# ---- shared look (reuse the group's ui.py when it exists, docs/15) ----
# The group's ui.py (repo root) is the single source of the team look: fonts + palette (consistency pass).
try:
    from ui import FONT, FONT_BOLD, RED, GOLD, NAVY, MUTED  # type: ignore
except Exception:  # same values as ui.py, so Part 3 looks the same even without it
    FONT = ("Segoe UI Semibold", "Segoe UI", "Calibri", "Arial")
    FONT_BOLD = ("Segoe UI Black", "Segoe UI Bold", "Segoe UI", "Arial")
    RED = (218, 41, 28)
    GOLD = (255, 199, 44)
    NAVY = (14, 18, 32)
    MUTED = (200, 208, 222)
INK = (34, 38, 56)                 # team body-text colour (cutscene / dining dialogue)
BLACK = (20, 16, 24)
WHITE = (255, 255, 255)

# ---- scenes (storyboard order is law: CLAUDE.md rule 1) ----
SCENE_TITLES = {
    1: "S1  The Seat Hunt",
    2: "S2  The Recruitment",
    3: "S3  Kitchen Rush",
    4: "S4  The Special Request",
    5: "S5  Tray Run: Wet Floor Rampage",
    6: "S6  Burger Architect",
}
# transition used when LEAVING scene n (docs/12 section 4)
TRANSITION_AFTER = {1: "wipe", 2: "iris", 3: "fade", 4: "tray", 5: "wipe", 6: "fade"}
TRANSITION_RETRY = "fade"
TRANSITION_TIME = 0.55          # seconds for cover; reveal takes the same

# ---- hand-off state defaults (docs/15) ----
HYPE_START, HYPE_MIN, HYPE_MAX = 40, 0, 100
MAX_STARS_PER_SCENE = 3

# ---- speakers: bubble colours + blip voice (pitch in Hz) ----
SPEAKERS = {
    "Narrator":  dict(fill=(255, 244, 214), edge=(60, 40, 20),  name=(120, 70, 20),  pitch=150, wave="tri"),
    "Sean":      dict(fill=(214, 236, 255), edge=(30, 50, 90),  name=(40, 90, 190),  pitch=220, wave="sq"),
    "Jayvee":    dict(fill=(255, 226, 190), edge=(90, 50, 20),  name=(220, 120, 20), pitch=170, wave="tri"),
    "Xue Xian":  dict(fill=(255, 214, 232), edge=(100, 30, 70), name=(220, 60, 130), pitch=340, wave="sq"),
    "Joshua":    dict(fill=(226, 226, 232), edge=(40, 40, 50),  name=(90, 90, 110),  pitch=120, wave="tri"),
    "Mr Beast":  dict(fill=(255, 228, 120), edge=(120, 40, 20), name=(230, 60, 40),  pitch=260, wave="sq"),
    "Boss":      dict(fill=(255, 205, 205), edge=(100, 20, 20), name=(200, 30, 30),  pitch=100, wave="sq"),
}
SPEAKER_DEFAULT = "Narrator"

# ---- dialogue ----
TYPEWRITER_CPS = 55.0           # characters per second (same as the team's dialogue bar)
TYPEWRITER_PUNCT_PAUSE = 0.12   # extra pause after . , ! ? (seconds)
BLIP_EVERY_N_CHARS = 2
BLIP_LEN = 0.055
BLIP_PITCH_JITTER = 0.06
BUBBLE_MAX_W = 820
BUBBLE_PAD = 26
BUBBLE_RADIUS = 30
BUBBLE_OUTLINE = 6
BUBBLE_FONT_SIZE = 30
BUBBLE_NAME_SIZE = 22
BUBBLE_POP_TIME = 0.35
BUBBLE_AUTO_ADVANCE_S = 0.0     # 0 = wait for click/space
NARRATION_BOX_H = 230
BUBBLE_MAX_H = 300              # bubbles shrink their font to stay under this height
TEXT_MIN_SIZE = 18
TEXT_LINE_H = 2.0               # measured line pitch of arcade multiline Text, as a multiple of font_size
CHOICE_W, CHOICE_H, CHOICE_GAP = 520, 84, 22

# ---- camera ----
CAM_SHAKE_MAX_OFFSET = 38.0
CAM_SHAKE_MAX_ROLL = 2.2        # degrees
CAM_SHAKE_DECAY = 1.8           # trauma per second
CAM_SHAKE_FREQ = 26.0
CAM_DRIFT_AMPLITUDE = (14.0, 9.0)   # idle sway: scenes are never still (Quality Bar 1)
CAM_DRIFT_SPEED = (0.31, 0.43)

# ---- audio ----
SAMPLE_RATE = 22050
VOL_MASTER = 0.9
VOL_BUS = dict(music=0.45, amb=0.8, sfx=0.9, blip=0.35)
DUCK_AMOUNT = 0.35              # music/amb multiplier while VO speaks
DUCK_ATTACK, DUCK_RELEASE = 0.08, 0.5
MUSIC_FADE_SPEED = 1.2          # volume units per second for layer crossfade
MUSIC_LAYERS = ("calm", "mid", "tense")
MUSIC_LOOP_SECONDS = 8.0

# ---- particles ----
PARTICLE_CAP = 1800
PARTICLES = {
    #            colours (rgb)                           size   speed   life       gravity drag  shape    grow  fade
    "smoke":    dict(colors=[(90, 90, 96), (60, 60, 66)], size=(18, 34), speed=(20, 60), life=(1.2, 2.2), gravity=-30, drag=0.6, shape="circle", grow=1.8, alpha=110, angle=(70, 110)),
    "steam":    dict(colors=[(245, 245, 250)],            size=(10, 22), speed=(40, 90), life=(0.9, 1.6), gravity=-60, drag=0.8, shape="circle", grow=1.6, alpha=90,  angle=(75, 105)),
    "bubble":   dict(colors=[(180, 225, 255)],            size=(5, 12),  speed=(30, 80), life=(0.8, 1.6), gravity=-90, drag=0.5, shape="bubble", grow=1.0, alpha=200, angle=(60, 120)),
    "spark":    dict(colors=[(255, 230, 120), (255, 150, 40), (255, 255, 220)], size=(2, 4), speed=(220, 520), life=(0.25, 0.6), gravity=900, drag=0.9, shape="spark", grow=1.0, alpha=255, angle=(0, 360)),
    "dust":     dict(colors=[(210, 190, 160), (190, 170, 140)], size=(6, 14), speed=(30, 120), life=(0.4, 0.9), gravity=-20, drag=1.8, shape="circle", grow=1.5, alpha=140, angle=(0, 180)),
    "confetti": dict(colors=[(255, 90, 90), (255, 210, 60), (90, 200, 255), (140, 230, 120), (240, 130, 220)], size=(8, 14), speed=(300, 800), life=(1.4, 2.6), gravity=700, drag=1.4, shape="confetti", grow=1.0, alpha=255, angle=(55, 125)),
}

# ---- character breathing (all scenes) ----
RIG_BREATHE_AMOUNT, RIG_BREATHE_SPEED = 0.018, 2.1

# ---- post fx ----
VIGNETTE_STRENGTH = 0.62        # 0..1 alpha at corners
GLOW_STRENGTH = 0.16          # 0..1 additive intensity of the warm glow
GLOW_PULSE_SPEED = 0.8
GRADE_TINT = (255, 214, 160, 18)  # warm fast-food colour grade

# ---- HUD ----
HUD_MARGIN = 28
HYPE_BAR_W, HYPE_BAR_H = 320, 30
ID_CARD_HOLD = 1.2              # seconds the employee card stays on screen

# ---- demo mode (F8 self-playing bot) ----
DEMO_TRANSITION_TIME = 0.28
DEMO_CPS_MULT = 3.0
DEMO_AUTO_ADVANCE = 0.25
DEMO_GAMEOVER_SECONDS = 0.9

# ---- window keys: F6 / F7 window size, F11 fullscreen, Esc (flow.dev_key) ----
DEV_KEYS = True

# ---- art prep (tools/prep_assets.py, docs/13 section 7) ----
ASSET_SRC = ROOT / "assets_gen"            # raw ChatGPT downloads (magenta / green key)
REVIEW_DIR = ROOT / "build" / "review"
CHAR_STAND_H = 820          # px: feet to top of the IDLE pose in assets/gen; all standing poses share this scale
CHAR_PAD = 24               # transparent padding around the shared character canvas
FEET_BAND = 0.06            # bottom fraction of a silhouette used to find the feet anchor x
KEY_LO, KEY_HI = 0.35, 0.90  # matte choke: opacity estimate below LO -> 0 (kills halos), above HI -> 1
AIRBORNE_IDS = {"sean_jump", "sean_slip", "sean_jump_carry"}   # never baseline-aligned: original canvas position + scale, pivot in meta.json
NO_FLIP = {"sean"}          # asymmetric polo (blue left / white / red right): never mirror
PROP_DEFAULT_MAX = 320      # px, longest side of a prop unless listed below
PROP_MAX = {
    "fryer": 560, "soda_dispenser": 620, "griddle": 640, "vent_hood": 640, "easel_board": 520, "cleaning_bot": 360,
    "tray": 520, "plate": 360, "big_mac": 420, "big_mac_bitten": 420, "wet_sign": 420, "hand_grip": 420, "hand_open": 420, "hand_bottle": 420,
    "puddle": 400, "burger_mat": 480, "fry_basket_front": 300, "fx_smoke_puff": 256, "fx_flame_1": 256, "fx_flame_2": 256, "fx_flame_3": 256, "wet_towel": 320, "salt_shaker": 260, "hand_spatula": 420, "tickets": 260, "ticket_blank": 385, "title_card": 1400, "fryer_empty": 560
}
BG_SIZE = (W, H)
STRIP_IDS = {"steel_counter", "bg_counter_front", "bg_dining1_floor", "fg_table"}   # keyed, full width, trimmed vertically
BG_KEYED = {"bg_counter_front", "bg_dining1_floor", "fg_table", "title_card"}       # backgrounds that sit on magenta
KEY_OVERRIDE = {}           # id -> "green" for pink/red-magenta objects (raw patty ...), else auto-detected


# =====================================================================================
# ---- S3 Kitchen Rush (Milestone A): every tunable of the scene (CLAUDE.md rule 7) ----
# =====================================================================================
# extra particle looks used by S3 (spill, fizz, flames, grease splatter)
PARTICLES.update({
    "drop":   dict(colors=[(70, 34, 20), (96, 50, 28)], size=(4, 9), speed=(120, 360), life=(0.5, 1.0), gravity=1100, drag=0.4, shape="circle", grow=0.8, alpha=235, angle=(30, 150)),
    "fizz":   dict(colors=[(255, 255, 255)], size=(3, 7), speed=(20, 70), life=(0.4, 0.9), gravity=-120, drag=0.6, shape="bubble", grow=1.0, alpha=230, angle=(70, 110)),
    "flame":  dict(colors=[(255, 120, 20), (255, 190, 40), (255, 70, 20)], size=(10, 22), speed=(60, 170), life=(0.35, 0.8), gravity=-260, drag=1.0, shape="circle", grow=0.4, alpha=215, angle=(70, 110)),
    "grease": dict(colors=[(230, 160, 30), (250, 200, 60)], size=(3, 7), speed=(160, 420), life=(0.4, 0.8), gravity=1000, drag=0.5, shape="circle", grow=0.9, alpha=235, angle=(40, 140)),
})

# flow / rules
S3_SHIFT_SECONDS = 110          # shift clock for BOTH waves; 0:00 = fail ("Too slow!")
S3_MAX_MISTAKES = 3             # burnt / dropped / overflow / expired ticket; the 3rd one = fail
S3_COUNTDOWN_STEP = 0.8         # seconds per "3 .. 2 .. 1 .. GO!"
S3_WAVE_BANNER_S = 1.9
S3_LAST_SECONDS = 10            # red vignette pulse + tick sfx in the last N seconds
S3_STOCK_CAP = {"fries": 2, "patty": 3, "cola": 1, "sprite": 1}   # finished items waiting on the pass
S3_STAR_TIME_FRAC = 0.25        # 3 stars need 0 mistakes AND this fraction of the shift left
S3_HYPE_PER_STAR = 4
S3_COMBO_FOR_BONUS = 3
S3_SHOUT_COOLDOWN = 9.0         # boss-pressure shout: minimum gap
S3_SHOUT_SECONDS = 2.8
S3_TICKET_PANIC_FRAC = 0.22     # a ticket under this fraction of its time makes Xue Xian shout
# waves: each order is a tuple of lines (kinds: fries / patty / cola / sprite), max 3 lines per ticket
S3_WAVES = [
    dict(name="WAVE 1", ticket_time=50.0, gap=3.5,
         orders=[("fries", "cola"), ("patty", "sprite"), ("fries", "patty", "cola")]),
    dict(name="WAVE 2 - RUSH HOUR", ticket_time=42.0, gap=2.4,
         orders=[("patty", "cola"), ("fries", "patty", "sprite"), ("patty", "cola"), ("fries", "sprite", "patty")]),
]
S3_ITEM_LABEL = {"fries": "FRIES", "patty": "PATTY", "cola": "COLA", "sprite": "SPRITE"}

# layout (game space 1920x1080, y up). Stations total ~1450 px at 0.9x so they fit with gaps.
S3_COUNTER_SCALE = 0.9          # steel_counter tiled horizontally at the bottom
S3_STATION_BASE_Y = 118         # stations stand on the counter top face
S3_STATION_X = dict(fryer=300, soda=905, griddle=1500)
S3_STATION_SCALE = dict(fryer=0.9, soda=0.9, griddle=0.9)
S3_HOOD_SCALE = 0.85            # vent_hood above the fryer and the griddle
S3_HOOD_BOTTOM_Y = 700
S3_FLUE_W = 120
S3_GAUGE_Y = 34                 # gauges / plates on the counter front
S3_GAUGE_W = 300
# ticket rail (top centre). ticket_blank is 180x385 px with three grey lines.
S3_TICKET_SCALE = 0.8
S3_TICKET_SLOT_X0, S3_TICKET_SLOT_DX = 650, 150
S3_TICKET_TOP_MARGIN = 14
S3_TICKET_LINE_Y = (92, 145, 198)   # y of the grey lines measured from the TOP of ticket_blank (px at scale 1)
S3_TICKET_FONT = 19
S3_TICKET_SLIDE = 9.0               # follow speed when slots compact
# gauge palette
S3_COL_RAW = (110, 160, 215)
S3_COL_GOOD = (255, 205, 60)
S3_COL_BURNT = (225, 60, 50)
S3_COL_OK = (90, 215, 120)

# hands = the player's cursor (hotspot as fraction of the sprite: x from left, y from top)
S3_HAND_SCALE = 0.42
S3_HAND_HOTSPOT = (0.5, 0.78)

# ---- fryer: grab the basket, drop it in the oil (it latches), shake it, lift it out ----
S3_FRY_SECONDS = 9.0            # doneness 0 -> 1
S3_FRY_GOLD = (0.60, 0.85)      # lift inside this window = golden
S3_FRY_PERFECT_HALF = 0.09      # +/- around the window centre counts as "perfect"
S3_FRY_PORTIONS = 2             # one basket = this many portions of fries
S3_STICK_SECONDS = 6.0          # seconds in oil until the fries clump together
S3_SHAKE_MIN_SPEED = 500.0      # px/s sideways to count a shake reversal
S3_SHAKE_POWER = 0.14           # stick removed per reversal
S3_CLUMP_SLOWDOWN = 0.5         # cook speed multiplier while clumped
S3_FRYER_VAT = (0.30, 0.35)     # left vat: centre x (fraction of fryer width), oil surface y (fraction of height from the top)
S3_BASKET_W, S3_BASKET_H = 150, 78   # front-view basket drawn in code (fits the vat)
S3_HANDLE_H = 78                # height of the bail handle above the rim
S3_BASKET_RIM_ABOVE = 14        # px the rim stays above the oil surface when sunk
S3_BASKET_LIFT = 150            # px the basket rests above the oil line
S3_RELOAD_DELAY = 1.2

# ---- griddle: four patties, flick up to flip, click to scoop ----
S3_GRILL_SECONDS = 8.0          # one side 0 -> 1
S3_GRILL_COOKED_MIN = 0.50      # both sides at least this
S3_GRILL_BURNT = 0.85           # either side above this = overdone; 1.0 = charred (automatic mistake)
S3_GRILL_PERFECT = (0.58, 0.82)
S3_PATTY_SCALE = 0.27
S3_GRIDDLE_SLOT_X = (0.20, 0.40, 0.60, 0.80)
S3_GRIDDLE_ROW_Y = 0.40         # fraction of griddle height from the TOP
S3_PATTY_PICK_R = 56
S3_PATTY_REFILL_DELAY = 1.3
S3_FLICK_MIN = 1000.0           # px/s: slower is a nudge / click
S3_FLICK_MAX = 4600.0           # px/s: harder than this and the patty leaves the griddle
S3_CLICK_DRAG_PX = 26
S3_TOSS_TIME, S3_TOSS_HEIGHT = 0.62, 190
S3_FLICK_WINDOW = 0.12          # seconds of mouse history used to measure flick speed
S3_FLIP_HINT_FROM = 0.42        # show "flick up!" once the bottom side passes this
S3_SPATULA_SCALE = 0.5
S3_SPATULA_PICK_R = 80          # click radius of the spatula on its hook

# ---- soda: hold to pour, tilt the cup with the mouse to control foam, stop at the line ----
S3_POUR_SECONDS = 3.0           # fill 0 -> 1 if there were no foam
S3_TILT_IDEAL, S3_TILT_WIDTH = 0.55, 0.55   # best tilt (0..1, mouse right of the nozzle) and how forgiving
S3_TILT_RANGE_PX = 240.0        # mouse distance from the nozzle that means full tilt
S3_TILT_MAX_DEG = 24.0
S3_FOAM_SHARE = (0.08, 0.85)    # share of the poured volume that becomes foam: (perfect tilt, worst tilt)
S3_FOAM_COLLAPSE = 0.55         # foam volume per second that turns back into liquid
S3_FOAM_TO_LIQUID = 0.35        # fraction of collapsed foam that stays as liquid
S3_SODA_OK = (0.80, 1.0)        # settled level: below = top up, above 1.0 = overflow
S3_SODA_PERFECT_HI = 0.95
S3_SODA_SETTLE = 1.0            # seconds after release before the level is judged
S3_NOZZLE_FRAC = dict(sprite=0.09, cola=0.90)   # nozzle x as a fraction of the dispenser width
S3_NOZZLE_TIP_FRAC = 0.731      # nozzle tip y as a fraction of the dispenser height from the top
S3_LIQUID_COL = dict(cola=(62, 28, 18, 225), sprite=(190, 238, 175, 215))
S3_FOAM_COL = dict(cola=(255, 244, 225), sprite=(240, 255, 246))
S3_PUDDLE_SCALE, S3_PUDDLE_FADE = 0.55, 6.0

# ---- characters in the scene (intro, boss shout) ----
S3_ACTOR_SCALE = 0.78           # standing sprite scale in the intro
S3_ACTOR_FEET_PAD = 24          # transparent px under the feet inside the sprite canvases
S3_XUEXIAN_X, S3_SEAN_X = 330, 1590
S3_PEEK_X, S3_PEEK_SCALE, S3_PEEK_VISIBLE = 1805, 0.55, 330   # Xue Xian's boss-shout peek from the bottom edge

# ---- juice ----
S3_SHAKE_MISTAKE = 0.65
S3_HITSTOP_MISTAKE = 0.08
S3_HITSTOP_PERFECT = 0.04
S3_FLASH_FADE = 2.2
S3_FLOATER_SECONDS = 1.1
S3_FLY_TIME = 0.7

# ---- demo bot (tools/record.py --demo): drives the SAME mouse handlers a player uses ----
S3_BOT_SPEED = 2600.0           # cursor px/s between targets
S3_BOT_FLICK_SPEED = 2300.0
S3_BOT_SHAKE_SPEED = 1500.0

S3_COUNT_SIZE = 140            # countdown digit size (very large glyphs overflow pyglet's glyph atlas)

WINDOW_PRESETS = [(960, 540), (1280, 720), (1600, 900), (1920, 1080)]   # F6 / F7 in dev


MUSIC_TRACK_FADE = 0.8          # seconds: scene-track fade-in (audio.play_track)

# ---- walk cycles (core/walkcycle.py): baked leg rig used until real run frames exist ----
WALK_FRAMES = 8                 # frames per stride when baking
WALK_SHEET_FRAMES = {"sean_run_sheet": 8}   # frames in a delivered sprite sheet (side by side)
WALK_FRAME_BOB = 14            # px the body sinks on contact frames of drawn walk frames (sean_run_a..)
WALK_SHEET_FEET_PAD = 24        # transparent px under the shoes in delivered frames
WALK_RIG = {                    # where to cut an approved standing pose: y in image px, x relative to the feet point
    "sean_carry": dict(hem_y=704, split_dx=-1, overlap=6, hip_dx=dict(left=-51, right=52),
                       pad=70, swing_deg=14, push_deg=6, lift_px=34, fold=0.16),
}

# =====================================================================================
# --- S5 --- Tray Run: every tunable of the scene (CLAUDE.md rule 7). Units: game px, seconds.
# =====================================================================================
PARTICLES.update({
    "star":  dict(colors=[(255, 230, 90), (255, 255, 255), (255, 180, 60)], size=(5, 10), speed=(260, 620), life=(0.5, 1.0), gravity=500, drag=1.2, shape="confetti", grow=1.0, alpha=255, angle=(20, 160)),
    "water": dict(colors=[(170, 215, 250), (220, 240, 255)], size=(3, 7), speed=(160, 420), life=(0.35, 0.7), gravity=1200, drag=0.5, shape="circle", grow=0.8, alpha=230, angle=(30, 150)),
})

# ---- level ----
S5_LEVEL_LEN = 9600             # world width = 5 mirror-tiled copies of bg_dining1 (1920 px each)
S5_FLOOR_Y = 118                # y of the floor line Sean walks on
S5_START_X = 420
S5_GOAL_X = 8900                # Jayvee's table: reaching it wins
S5_CAM_LEAD = 600               # Sean sits this far from the left screen edge (he runs right)
S5_CAM_SMOOTH = 6.0

# ---- Sean: momentum movement + jump ----
S5_SEAN_SCALE = 0.60
S5_FEET_PAD = 24                # transparent px under the feet inside the sprite canvas
S5_MAX_SPEED = 620.0
S5_ACCEL = 1500.0               # holding a direction
S5_FRICTION = 1300.0            # no key held: slow down
S5_SKID = 3400.0                # holding AGAINST the motion: hard brake (throws the tray items forward)
S5_BRACE_SPEED = 250.0          # top speed while bracing (hold Down)
S5_GRAVITY = 3000.0
S5_JUMP_V = 1180.0              # apex = v^2 / 2g = about 230 px, air time about 0.8 s
S5_JUMP_CUT = 0.45              # releasing Space early keeps only this fraction of the upward speed
S5_COYOTE = 0.10                # may still jump this long after leaving the ground
S5_JUMP_BUFFER = 0.12           # a jump pressed this long before landing still happens
S5_FEET_HALF_W = 34             # Sean's hit box is only his shoes (fair)
S5_STEP_LEN = 150.0             # px per footstep (walk-cycle speed + footstep sound)
S5_WALK_BASE = "sean_carry"     # pose the 8-frame walk is baked from (until sean_run_sheet / sean_run_a.. exist)
S5_WALK_MIN_SPEED = 25.0        # slower than this = standing pose
S5_LEAN_DEG = 7.0               # body leans into acceleration

# ---- tray physics (Pymunk). The tray is simulated in ITS OWN frame of reference:
#      Sean's acceleration shows up as a sideways "inertial" force on the items. ----
# The loaded tray is the SAME as at the end of S4: tray art, S4_ITEMS layout, S4_PILE_KEEP piles,
# S4_CARRY_HANDS / S4_CARRY_TRAY_W carry size (scaled by S5_SEAN_SCALE / S4_CAST_SCALE). See trayrun_tray.py.
S5_TRAY_TEX = "tray"            # the orange tray from S4 (drawn in perspective: items stand in back/middle/front rows)
S5_TRAY_FLOOR_HALF = 205        # half width of the tray floor in the tray art (px at scale 1, same as the S4 comment)
S5_TRAY_LIP = 12                # small rim at both ends
S5_TRAY_GRAVITY = 1800.0
S5_INERTIA = 0.30               # how much of Sean's acceleration the items feel
S5_BRACE_INERTIA = 0.10         # ... while bracing
S5_AIR_GRAVITY = 0.45           # items feel lighter while Sean is in the air
S5_LAND_KICK = 0.20             # landing speed x this = upward hop of the items
S5_BRACE_KICK = 0.05
S5_TRAY_TILT = 0.004            # visual tilt, degrees per px/s^2
S5_TRAY_TILT_MAX = 9.0
S5_ITEM_FRICTION = 0.85
S5_PIECE_MASS = {"fries_box": 1.0, "sauce_bottle": 0.8, "coke_bottle": 0.9, "plate": 1.2,
                 "patty_side": 0.8, "bun_bottom": 0.6, "bun_middle": 0.4, "bun_top": 0.6}
S5_PIECE_MASS_DEFAULT = 0.4     # topping heaps
S5_PIECE_BOX_W = 0.9            # physics box width = this share of the drawn width (rounded art edges)
S5_UNCOUNTED = ("plate",)       # pieces that may fall but are not ingredients (not lost, no HUD icon)
S5_WET_ITEMS = ("coke_bottle", "sauce_bottle")   # splash drops instead of grease when they hit the floor
S5_SUBSTEPS = 4                 # physics sub-steps per frame (piles stay stable)
S5_SETTLE_STEPS = 30            # tiny steps at load so the piles settle before the run
S5_INTRO_DROP = False           # True = the food drops onto the tray again in the intro (off: it arrives loaded from S4)
S5_MAX_LOST = 4                 # losing this many ingredients = fail (the burger can't be built)
S5_STARS_BY_LOST = {0: 3, 1: 2, 2: 2}   # 3 lost = 1 star
S5_HUD_ICON = (54, 62)          # ingredient icon box width, distance between icons
S5_HYPE_PER_STAR = 4

# ---- hazards. w/h = hit box at floor level; speed = px/s towards Sean once he is `wake` px away ----
S5_HAZARD_SPEC = {
    "puddle":       dict(tex="puddle", scale=0.60, w=190, h=16, speed=0, wake=0, mirror=False, roll=False),
    "ice_pile":     dict(tex="ice_pile", scale=0.36, w=96, h=56, speed=0, wake=0, mirror=False, roll=False),
    "wet_sign":     dict(tex="wet_sign", scale=0.50, w=96, h=84, speed=0, wake=0, mirror=False, roll=False),   # hit box = lower 40% (docs/03)
    "soda_can":     dict(tex="soda_can", scale=0.30, w=90, h=46, speed=250, wake=1300, mirror=False, roll=True),
    "toy_car":      dict(tex="toy_car", scale=0.42, w=120, h=80, speed=430, wake=1500, mirror=True, roll=False),
    "cleaning_bot": dict(tex="cleaning_bot", scale=0.48, w=150, h=112, speed=140, wake=1400, mirror=True, roll=False),
}
S5_HAZARDS = [                  # (kind, world x) in running order
    ("puddle", 1500), ("ice_pile", 2150), ("wet_sign", 2800), ("soda_can", 3900), ("puddle", 4350),
    ("toy_car", 5600), ("wet_sign", 5750), ("ice_pile", 6400), ("cleaning_bot", 7500), ("puddle", 7700),
    ("puddle", 8150), ("soda_can", 8950),
]

# ---- music: one song per phase (audio.play_track); the adaptive layers rest while a song plays ----
S5_MUSIC = dict(intro="music_s5_intro", play="music_s5_run")    # intro + how-to card / the run
S5_MUSIC_VOL = dict(intro=0.8, play=0.85)
S5_JINGLE = dict(win=("jingle_win", 0.9), fail=("jingle_fail", 0.85))

# ---- slip sequence ----
S5_SLIP_SLOWMO = (0.22, 1.7)    # time scale, real seconds
S5_SLIP_HITSTOP = 0.10
S5_SLIP_SHAKE = 0.9
S5_SLIP_END_S = 2.4             # real seconds until the Game Over card
# ---- last-chance catch (Wow 2): the first slip of a run can be saved with a click / SPACE ----
S5_CATCH_ENABLED = True
S5_CATCH_WINDOW = 0.9           # real seconds to react
S5_CATCH_SLOWMO = 0.2           # time scale while the ring shrinks
S5_CATCH_RING = (300, 90)       # ring radius: start -> end (px, around the tray)
S5_CATCH_SAFE_S = 1.2           # no new slip for this long after a save
S5_CATCH_TOSS = (460, 780)      # the price of a save: one item is thrown off the tray (vx, vy)
S5_CATCH_BOT_AT = 0.6           # demo bot clicks at this fraction of the window
S5_CATCH_HYPE = 3
S5_HAZARD_CUE = dict(cleaning_bot="bot_beep", toy_car="toy_whirr")   # sound when a moving hazard wakes up
S5_FLOATER_SECONDS = 1.2

# ---- set dressing ----
S5_LAMP_EVERY = 1100            # hanging lamps in the foreground (parallax)
S5_LAMP_PARALLAX = 1.35
S5_JOSHUA_X, S5_JOSHUA_SCALE = 5050, 0.42     # the secret inspector watches from the background
S5_JAYVEE_X, S5_JAYVEE_SCALE = 9400, 0.60
S5_TABLE_DX = 300                # Jayvee's table stands this far behind the finish line
S5_BG_CROP = 40                 # px cut from both sides of bg_dining1 (its dark frame would show as a seam)
S5_JUMP_SPRITE_LIFT = 70        # sean_jump is drawn this much higher so his hands meet the tray
S5_XUEXIAN_BUBBLE = (330, 800)  # B9: Xue Xian is off-screen, bubble top-left

# ---- demo bot (record.py --demo): presses the same keys a player would ----
S5_BOT_JUMP_TIME = 0.30         # jump when the hazard is this many seconds away
S5_BOT_SLIPS_FIRST = True       # the very first demo run ignores one hazard to show slip -> retry
S5_BOT_SLIP_AT = 2              # index in S5_HAZARDS


# =====================================================================================
# --- S6 --- Burger Architect: every tunable of the scene (CLAUDE.md rule 7). Units: game px, seconds.
# =====================================================================================
PARTICLES.update({
    "crumb": dict(colors=[(236, 178, 96), (250, 230, 170), (200, 140, 70)], size=(3, 7), speed=(120, 380), life=(0.4, 0.9), gravity=1300, drag=0.6, shape="confetti", grow=1.0, alpha=255, angle=(20, 160)),
    "sauce": dict(colors=[(250, 190, 120), (240, 165, 100)], size=(4, 8), speed=(60, 200), life=(0.25, 0.5), gravity=1500, drag=0.4, shape="circle", grow=0.9, alpha=255, angle=(240, 300)),
    "ring":  dict(colors=[(255, 240, 140), (255, 255, 255)], size=(4, 8), speed=(380, 460), life=(0.35, 0.5), gravity=0, drag=2.5, shape="spark", grow=1.0, alpha=255, angle=(0, 360)),
})

# ---- layout (docs/03 panel 6: cast seated behind the table, burger mat in the middle, easel on the right) ----
S6_TABLE_TOP = 250              # fg_table is cropped to its top S6_FG_CROP px and drawn with its top edge here
S6_FG_CROP = 260
S6_SURFACE_Y = 205              # y the food rests on (the visible table top)
S6_MAT = (930, 196, 1.15)       # burger_mat: centre x, centre y, scale
S6_STACK_X = 930                # x of the bottom bun = centre of the target column
# Waiting ingredients: one small plate per kind, resting on the table (Sean, 13 Nov: no floating piles).
# The art on a plate is the same side-view layer the hand drops, so the player recognises it.
S6_PLATES = [                   # (kind, plate centre x, plate centre y): back row first (drawn first)
    ("bun_bottom", 115, 178), ("patty", 330, 178), ("cheese", 545, 178), ("bun_top", 1370, 178),
    ("bun_middle", 220, 82), ("pickles", 440, 82), ("onions", 1470, 82),
]
S6_PLATE_SCALE = 0.55           # plate art 360x101 -> ~198x56 px
S6_PLATE_ITEM_W = 165           # an ingredient on a plate is drawn this wide
S6_PLATE_SEAT = 6               # px above the plate centre where the food sits (the dish's inner surface)
S6_PLATE_STACK = 0.8            # two of the same item (patties) stack: next one sits this fraction of a layer higher
S6_PLATE_SHADOW = (230, 34, 60) # soft shadow under each plate: width, height, alpha
S6_SAUCE_STAND = (1790, 262, 0.58)
S6_EASEL = (1655, 360, 0.95)    # easel_board with the Big Mac target picture
# board centre is 109 px above the easel centre at scale 0.95 (white area in the art: y 13..277 of 520);
# 0.52 -> 218x203 px, inside the 456x251 px board with a margin all round
S6_EASEL_BURGER = (0, 109, 0.52) # big_mac on the board: offset from the easel centre, scale
S6_EASEL_GLOW_R = 120           # win glow behind the easel picture
S6_CAST = [                     # (character, x, y of the image bottom, scale): lower bodies hidden by the table
    ("xuexian", 200, 70, 0.62),
    ("jayvee", 600, 60, 0.62),
    ("joshua", 1270, -15, 0.70),  # his art is full-body (smaller head): bigger, and lower so he stands BEHIND the table
]
S6_GHOST_ALPHA = 46             # ghost Big Mac drawn behind the stack = the target
S6_GHOST_SCALE = (0.70, 0.80)   # x, y: ~294x312 px, about as wide as the buns (269 px) and as tall as the finished stack

# ---- the swinging hand: a pendulum hung from a pivot above the screen ----
S6_PIVOT = (930, 1580)          # pendulum pivot (off-screen, above the stack)
S6_ROPE = 760                   # pivot -> fist distance
S6_SWING_DEG = 30.0             # amplitude: about +-380 px at the fist
S6_SWING_PERIOD = 2.7           # seconds per full swing at the start
S6_SWING_SPEEDUP = 0.045        # period shrinks 4.5% per successful drop (8 drops now, so a bit less than docs/03's 6%)
S6_HAND_SCALE = 0.85
S6_GRIP_OVERLAP = 30            # the held ingredient's top edge tucks this many px into the fist (fingers in front)
S6_HAND_HOLD_TEX = ("hand_pinch", "hand_grip")   # first one that exists: pinching hand (requested art), else the fist
S6_HELD_TILT = 0.25             # the held item leans this fraction of the arm angle (same as the drop)
S6_INHERIT = 0.10               # how much of the hand's sideways speed a dropped ingredient keeps (lead the swing a little)
S6_RESPAWN_S = 0.65             # time for the hand to fetch the next ingredient

# ---- stack physics (Pymunk). Boxes = the ingredient's physical slab; the texture is drawn on top ----
S6_GRAVITY = 2600.0
S6_SUBSTEPS = 6
S6_ITERATIONS = 30
S6_ITEMS = {                    # tex = layer art (side view), icon = picture on the plate / order queue,
                                # scale, draw_h (px, None = natural), box (w, h) = physical slab, mass, friction
    "bun_bottom": dict(tex="bun_bottom", icon="bun_bottom", scale=0.82, draw_h=None, box=(250, 78), mass=3.0, friction=1.0, label="BOTTOM BUN"),
    "patty":      dict(tex="patty_side", icon="patty_cooked", scale=0.84, draw_h=None, box=(250, 44), mass=2.2, friction=0.95, label="PATTY"),
    "cheese":     dict(tex="cheese_side", icon="cheese", scale=0.84, draw_h=None, box=(240, 16), mass=0.6, friction=0.7, label="CHEESE"),
    "pickles":    dict(tex="pickle_side", icon="pickles", scale=0.74, draw_h=None, box=(220, 22), mass=0.6, friction=0.9, label="PICKLES"),
    "onions":     dict(tex="onion_side", icon="onions", scale=0.76, draw_h=None, box=(230, 20), mass=0.5, friction=0.95, label="ONIONS"),
    "bun_middle": dict(tex="bun_middle", icon="bun_middle", fallback="bun_bottom", scale=0.82, draw_h=None, box=(248, 52), mass=2.0, friction=1.0, label="MIDDLE BUN"),
    "bun_top":    dict(tex="bun_top", icon="bun_top", scale=0.84, draw_h=None, box=(256, 92), mass=2.4, friction=1.0, label="TOP BUN"),
}
# drop order: the whole Big Mac from the bottom bun up (Sean asked 13 Nov: player builds the bottom bun too,
# middle bun + second patty like a real Big Mac). "sauce" = trace step. fallback = picture used until the art exists.
S6_ORDER = ["bun_bottom", "patty", "cheese", "bun_middle", "patty", "pickles", "onions", "sauce", "bun_top"]
S6_ORDER_GAP = 100              # px between icons in the order bar
S6_ACCEPT_DX = 70               # landed within this many px of the stack centre = accepted
S6_PERFECT_DX = 16              # ... within this = "PERFECT!"
S6_SETTLE_SPEED = 30.0          # an item counts as landed when slower than this ...
S6_SETTLE_S = 0.22              # ... for this long
S6_MAX_MISSES = 3               # 3 misses = fail (docs/03)
S6_TOPPLE_DEG = 38.0            # any stacked layer tilted more than this = the tower collapses
S6_TOPPLE_DX = 150              # ... or slid this far from the column
S6_WOBBLE_K = (190, 5.5)        # visual wobble spring (stiffness, damping) on top of the physics
S6_WOBBLE_KICK = 0.9            # degrees of wobble impulse per px of landing offset
S6_WOBBLE_DEG = 1.2             # shear: degrees per unit spring value at the top of the stack
S6_DANGER_WARN = 0.45           # tower danger (0..1) above which it creaks and the screen edge glows red
S6_DANGER_WOBBLE = 0.012        # how much the visual wobble spring adds to the danger value
S6_CREAK_EVERY = 0.7            # seconds between creaks while in danger
S6_DANGER_GLOW = 150            # max alpha of the red edge glow
S6_DROP_PITCH_STEP = 0.07       # the drop whoosh gets higher with every layer (rising tension)

# ---- sauce: trace the zigzag with the mouse (hold the button) ----
S6_SAUCE_POINTS = 7             # zigzag corners across the top layer
S6_SAUCE_W = 210                # zigzag width
S6_SAUCE_H = 34                 # zigzag height (up/down)
S6_SAUCE_LIFT = 40              # zigzag drawn this far above the current top of the stack
S6_SAUCE_RADIUS = 46            # a checkpoint counts when the nozzle passes this close while squeezing
S6_SAUCE_TIME = 7.0             # seconds before the sauce step ends by itself
S6_SAUCE_GOOD = 0.75            # coverage counted as a good sauce
S6_SAUCE_COLOR = (246, 176, 112)
S6_SAUCE_WIDTH = 11
S6_SAUCE_HINT = (520, 640)      # the 'trace the zigzag' pill (screen space, above Xue Xian and Jayvee)

# ---- distraction: Jayvee drums on the table (shakes the stack) ----
S6_DRUM_AFTER = 2               # first drum after this many accepted drops ...
S6_DRUM_EVERY = (6.0, 9.0)      # ... then every 6-9 s while playing
S6_DRUM_WARN = 1.3              # the drum fill lasts this long; its last (big) hit shoves the tower
S6_DRUM_BEAT_HZ = 9.0           # fist up / fist down changes per second (a down beat every 2 changes)
S6_DRUM_FRAMES = dict(up=("jayvee_drum_up", "jayvee_excited"),      # requested art first, approved fallback last
                      down=("jayvee_drum_down", "jayvee_hungry"))
S6_DRUM_HOLD_LAST = 0.35        # seconds the fists stay down after the final BANG
S6_DRUM_FIST_DX = (-55, 55)     # where the fists hit the table, relative to Jayvee's x
S6_DRUM_TAP_DY = 4              # ... height above the table top
S6_DRUM_TAP_LIFE = 0.28         # seconds an impact burst is visible
S6_DRUM_TAP_SHAKE = 0.05        # camera bump per hit (x3 on the final BANG)
S6_DRUM_TAP_WOBBLE = 6          # small wobble kick on the burger per hit
S6_DRUM_RATTLE = 4              # px the plates jump when the table is hit
S6_DRUM_RATTLE_DECAY = 5.0      # per second
S6_FIT_MIN_DIFF = 0.04          # drum poses are rescaled to the idle's body height when they differ by more than 4%
S6_DRUM_IMPULSE = 160.0         # sideways velocity kick on every stacked item (px/s, random sign)

# ---- scoring (docs/03 exit state: burger_quality) ----
S6_Q_MISS = 0.20                # quality lost per miss
S6_Q_NONPERFECT = 0.25          # quality lost if NO drop was perfect (scaled by the share of non-perfect drops)
S6_Q_SAUCE = 0.25               # quality lost for no sauce at all (scaled by missing coverage)
S6_STARS_BY_QUALITY = ((0.85, 3), (0.6, 2), (0.0, 1))
S6_HYPE_PER_STAR = 5

# ---- music / sounds ----
S6_MUSIC = dict(intro="music_s6_intro", play="music_s6_build")
S6_MUSIC_VOL = dict(intro=0.75, play=0.8)
S6_JINGLE = dict(win=("jingle_win", 0.9), fail=("jingle_fail", 0.85))
S6_XUEXIAN_BUBBLE = (360, 820)  # B10 top-left
S6_JAYVEE_BUBBLE = (760, 690)   # B11 next to Jayvee

# ---- demo bot: drops when the hand is over the stack, traces the zigzag ----
S6_BOT_TOLERANCE = 10           # px from the column centre (ignores the inherited speed on purpose: small error)
S6_BOT_MISS_FIRST = False       # True: the first demo run throws one ingredient wide to show a miss
S6_BOT_MISS_AT = 1              # ... at this step of the order
S6_ORDER_PANEL = (960, 1010)           # order queue centre (top middle, clear of the HUD corners)
S6_MISS_PIPS = (1700, 900)      # first miss pip (under the HUD stars)

# ---- S6 part 2: pour the Coke (Sean, 13 Nov: the set meal needs its drink; spilling = game over) ----
S6_DRINK_CUP = (1175, 150, 0.68)    # the S3 cup_cola, empty: centre x, bottom y, scale (same spot as the finale)
S6_DRINK_BOTTLE_SCALE = 0.85
S6_DRINK_CAP_ROWS = 26              # top rows of coke_bottle.png that are the red cap (cropped off: it's open)
S6_DRINK_HOLD_Y = 600               # height of the pivot (near the neck) while pouring
S6_DRINK_PIVOT = 0.32               # pivot = this share of the bottle height above its centre
S6_DRINK_X_RANGE = (1000, 1560)     # the bottle follows the mouse x inside this range
S6_DRINK_FOLLOW = 9.0               # how quickly it follows (lower = heavier)
S6_DRINK_GRIP_DY = 70               # the fist sits this far below the bottle centre... (arm comes from above)
S6_DRINK_TILT_SPEED = 75.0          # deg/s the bottle tips while you hold
S6_DRINK_TILT_BACK = 160.0          # deg/s it rights itself when you let go
S6_DRINK_TILT_MAX = 135.0
S6_DRINK_FLOW_FROM = 80.0           # Coke starts to come out past this tilt
S6_DRINK_FLOW_RATE = 0.42           # cups per second at full tilt
S6_DRINK_STREAM_V = 420.0           # px/s the stream leaves the neck at full flow
S6_DRINK_GRAVITY = 1800.0
S6_DRINK_MOUTH_SLACK = 0.90         # the stream counts as "in" within this share of the cup mouth half width
S6_DRINK_FOAM_SHARE = (0.10, 0.45)  # share of the pour that becomes foam: gentle .. full tilt
S6_DRINK_FOAM_COLLAPSE = 0.12       # foam per second that settles back into Coke
S6_DRINK_FOAM_TO_LIQUID = 0.35
S6_DRINK_OK = (0.80, 1.0)           # level to stop in (green line .. brim); over the brim = spill
S6_DRINK_PERFECT_HI = 0.95          # gold line: perfect pour below this
S6_DRINK_SETTLE = 1.0               # seconds stopped inside the zone before it counts
S6_DRINK_SPILL_MAX = 0.04           # a few drops are forgiven; more than this on the table = game over
S6_DRINK_PUDDLE_MAX = 90
S6_DRINK_HINT = (560, 840)          # 'hold to pour' pill (screen space)
S6_DRINK_HYPE = dict(perfect=3, ok=1)
S6_DRINK_BOT_FILL = 0.84            # demo bot lets go at this level
S6_DRINK_BOT_AIM = 14              # demo bot only starts tipping when the predicted landing is this close
S6_DRINK_GUIDE_STEP = 0.02          # seconds between samples of the predicted pour curve
S6_DRINK_GUIDE_GAP = 22             # px between the dots of the guide
S6_DRINK_GUIDE_OK = (110, 235, 130) # guide colour when the Coke would land in the cup
S6_DRINK_GUIDE_BAD = (255, 90, 80)  # ... when it would spill


# =====================================================================================
# --- S1 S2 --- Seat Hunt + Recruitment (counter scenes): every tunable (CLAUDE.md rule 7). Units: game px, seconds.
# =====================================================================================
PARTICLES.update({
    "mote":  dict(colors=[(255, 236, 170), (255, 250, 220)], size=(2, 5), speed=(6, 22), life=(3.0, 6.0), gravity=-4, drag=0.2, shape="circle", grow=1.0, alpha=150, angle=(0, 360)),
    "sweat": dict(colors=[(150, 210, 255), (200, 235, 255)], size=(6, 11), speed=(160, 320), life=(0.4, 0.8), gravity=1100, drag=0.4, shape="circle", grow=0.8, alpha=230, angle=(40, 140)),
})

# ---- shared counter set (bg_counter_back, docs/03 panels 1-2: cast in front of the counter) ----
S12_BG = "bg_counter_back"
S12_FEET_Y = 22                 # floor line of the standing cast
S12_CAST_SCALE = 0.72           # standing height ~0.56 of the screen (docs/03)
S12_JAYVEE_X = 900              # x0.47
S12_SEAN_X = 1420               # x0.73-0.76
S12_XUEXIAN_X = 940             # x0.49 (S2, where Jayvee stood)
S12_JOSHUA = (1560, 300, 0.41)  # the secret inspector sips his drink by the kiosks (x, feet y, scale; 0.41 = same perspective as the customers, S1_NPC_SCALE)
S12_PUSH_IN = (1.035, 22.0)     # slow camera push-in over the scene (zoom, seconds)
S12_AMB = (("crowd_background_noise", 0.45), ("mcd_machine_sound", 0.15))   # docs/03 + docs/08 levels
S12_MUSIC_VOL = 0.55
S12_STEAM = (820, 560)          # steam from the kitchen pass-through window
S12_CROWD = dict(count=5, y=(330, 420), speed=(60, 130), scale=(0.55, 0.8), alpha=70, x_range=(1150, 2100))
S12_CROWD_ON = False            # background silhouettes off (looked like ghosts in playtest); real crowd art could replace them
S12_POSE_SCALE = {"jayvee_hungry": 0.89}   # pose drawn bigger than idle in its art: head matched to jayvee_idle (396 -> 351 px); sean_whistle redrawn 15 Nov at sean_idle size (no scale needed)
S12_MENU_RECT = (375, 780, 570, 380)     # menu board on the wall (cx, cy, w, h): flickers + hotspot
S12_KIOSK_SCREENS = ((1850, 555, 80, 270), (1768, 558, 36, 116), (1160, 810, 90, 80), (1265, 785, 85, 80))  # glowing screens

# ---- S1 Seat Hunt ----
S1_MUSIC = "mcd_dining_music"   # docs/08 required name (generated by tools/make_sfx_s1s2.py)
S1_GROWL_SHAKE = 0.45
S1_WALK_OFF_X = -360            # Jayvee walks off-screen to the left ...
S1_WALK_OFF_S = 2.5             # ... in this many seconds (docs/03)
S1_STEP_EVERY = 0.32            # footstep sound interval while walking
S1_SEAT_CHOICES = ("window", "aircon", "anywhere")   # stored in S.choices["seat"] (later gags read it)
S1_SEAT_HYPE = (4, 4, 8)
S1_HOTSPOT_HYPE = 2
S1_HOTSPOTS = {                 # id -> (cx, cy, w, h) in game px; jokes live in dialogue.json s1.hot.<id>
    "menu": S12_MENU_RECT,
    "kiosk": (1850, 470, 150, 520),
    "joshua": (1560, 470, 160, 380),
}
# Background customers (S1): walk in from the right along the far floor (BEHIND Joshua), come forward to the
# counter, stand a while, walk back out the same way. A customer only appears once its <id>_idle art exists.
# Only ONE customer walks at a time and nobody walks through a customer standing at the counter, so they never
# overlap. Art: docs/asset_requests.md "S1 customers" (idle + walk_a + walk_b, facing LEFT).
S1_NPC_ON = True
S1_NPCS = ("npcauntie", "npcstudent")
S1_NPC_DOOR = (1680, 490)       # where they appear / vanish (fade): the back of the restaurant, left of the kiosks
S1_NPC_TURN = (1400, 338)       # corner of the walk (behind Sean): far floor -> forward to the counter
S1_NPC_SPOTS = ((1085, 188), (1240, 214))   # spots in front of the counter (x, feet y), the FAR one first;
                                            # Sean 14 Nov: ~60 px clear of the counter's floor line, so nobody stands "in" it
S1_NPC_SCALE = ((188, 0.52), (490, 0.22))   # perspective: (feet y, scale) pairs, linear in between (same slope as before: Joshua 0.41 at y 300)
S1_NPC_SHADOW = (250, 34, 80)   # soft contact shadow under each customer (width, height at scale 1.0, alpha): keeps them on the floor
S1_NPC_SPEED = (150, 175)       # walking speed, px/s (random per walk): an unhurried customer
S1_NPC_STRIDE_PX = 410          # px per full walk cycle (2 steps) at ANIM_STRIDE_REF_SCALE: matches the step length drawn in their walk art
S1_NPC_STEP_EASE = 0.12         # body speed swings +-12% within each step (was 45%: read as lurching; Sean 15 Nov "smoother")
# Smooth walk (Sean, 15 Nov): see Customer / CounterScene._customer_step in scenes/counter.py
S1_NPC_ALIGN_FRAMES = True      # line every walk frame up on the idle pose's upper body (the art had the body up to ~50 px apart)
S1_NPC_ALIGN_ROWS = 0.5         # top share of the canvas measured for that (head + torso)
S1_NPC_ACCEL_S = 0.5            # seconds to reach full walking speed
S1_NPC_DECEL_PX = 90            # slow down over the last px before the counter / the exit
S1_NPC_STEER = 6.0              # 1/s: how fast the heading turns (rounds the corner at S1_NPC_TURN)
S1_NPC_CORNER_PX = 110          # start the turn this far before a corner point
S1_NPC_BOB = 7.0                # px (at ANIM_STRIDE_REF_SCALE) of soft up-down body bob per step, replaces the hard contact dip
S1_NPC_LEAN = 1.5               # degrees of steady forward lean while walking
S1_NPC_TURN_S = 0.32            # the spin when they turn round at the counter to leave
S1_NPC_WALK_ORDER = ("walk_a", "walk_c", "walk_b", "walk_d")   # contact, passing, contact, passing (missing frames are skipped)
S1_NPC_STAND_S = (3.5, 6.0)     # how long they stand at the counter
S1_NPC_AWAY_S = (3.0, 7.0)      # off screen this long before coming back
S1_NPC_FIRST_S = ((0.8, 1.6), (6.0, 9.0))   # first entrance delay of each customer (arrive at different times)
S1_NPC_GAP_S = 1.2              # pause after a customer starts walking before the next one may move
S1_NPC_FADE_S = 0.6             # fade in at the door / fade out on the last steps back to it
S1_NPC_ART_FACING = "left"      # which way the customer walk art faces (the Animator mirrors it to walk right)
# Kiosk-free counter background: same picture with the front self-order kiosk (right edge) removed.
# Used by S1 and S2 as soon as assets/gen/backgrounds/bg_counter_back_v2.png exists; then customers walk in
# from the right edge (no fade) and the kiosk hotspot moves to the kiosk that is left.
S12_BG_V2 = "bg_counter_back_v2"
S1_NPC_ENTER_RIGHT = True        # True: customers always walk in from the right edge and back out (no fade). False: old back-of-room door with fade
S1_NPC_DOOR_RIGHT = (2080, 345)   # entrance with the v2 background: just off the right edge, far floor (behind Joshua)
S1_KIOSK_HOTSPOT_V2 = (1770, 515, 110, 260)   # the remaining kiosk (cx, cy, w, h)
S12_KIOSK_GLOW_V2_SKIP = (0,)    # S12_KIOSK_SCREENS entries that belong to the removed kiosk
S1_STATIC_CAMERA = True          # S1: camera never moves (no pan / push-in / drift) = no black edges; Jayvee walks out of frame

# ---- S2 Recruitment ----
S2_BELL_AT = 0.6                # seconds: kitchen bell, then the receipt printer starts
S2_PRINTER = (330, 420)         # mouth of the receipt printer on the left register
S2_RECEIPT_W = 64
S2_RECEIPT_FLOOR_Y = 70         # the slip runs down the counter front, then along the floor ...
S2_RECEIPT_END_X = 2200         # ... off the right edge of the screen (absurdly long)
S2_RECEIPT_SPEED = 900          # px of paper per second
S2_RECEIPT_ITEMS = 87           # shown on the floater ("ORDER #...: 87 ITEMS")
S2_RUN_IN_S = 0.75              # Xue Xian sprints in from the left
S2_RUN_IN_DELAY = 1.6
# Xue Xian's rush spins Sean round (Sean, 15 Nov). Art (optional, falls back to sean_idle): sean_back, sean_dizzy
S2_SPIN_TRIGGER_DX = 60         # the spin starts when she passes this close to Sean's x
S2_SPIN_S = 1.0                 # spin length (eases out)
S2_SPIN_TURNS = 1               # full turns (1 = 360 deg)
S2_DIZZY_S = 2.6                # then dizzy this long (ends early when he starts to ponder)
S2_DIZZY_HZ = 1.4               # wobble speed
S2_DIZZY_DEG = 7.0              # wobble lean at the start (fades out)
S2_DIZZY_STARS = 3              # stars circling his head
S2_DIZZY_ORBIT = 85             # px radius of their circle
S2_DIZZY_STAR_PX = 26           # star size
S2_DIZZY_SFX = "dizzy_tweet"    # tools/make_sfx_s1s2.py
S2_PONDER_S = 1.5               # B3t thought bubble "..." stays this long (docs/04)
S2_CHOICE_HYPE = (0, 2, 6)      # Run / Pretend / Help
S2_CHOICE_IDS = ("run", "pretend", "help")
S2_RUN_TO_X = 1680              # how far Sean gets before he trips on the receipt
S2_PRETEND_LEAN_X = 1200        # Xue Xian leans in really close
S2_CARD_DELAY = 0.4             # after B4: ID card slam, confetti, jingle
S2_THANKS_AFTER_CARD = 1.9      # Xue Xian thanks Sean once the ID card has gone back up (no overlap)
S2_EXIT_AFTER_CARD = 3.4        # then the iris wipe into the kitchen (TRANSITION_AFTER[2])
S2_MUSIC = dict(calm="mcd_dining_music", panic="music_s2_panic", ponder="music_s2_ponder")

# ---- S1 explore: walkable Sean + the lobby ("S1 explore area plan", 14 Nov) ----
# After Jayvee leaves, the player walks Sean around (click to walk / click a thing to go and look at it / A D).
# Walking out of the right edge slides the camera over to the lobby, whose background sits right next to the
# counter's in world space (no black edge during the slide). Lobby positions below are LOBBY-LOCAL (0..1920);
# world x = S1_LOBBY_X0 + local x. The scene ends with the kitchen bell (S2 opens with that bell).
S1_LOBBY_BG = "bg_lobby"
S1_LOBBY_X0 = 2016              # world x of the lobby's left edge (= right edge of the counter background, drawn 1.05x)
S1_AREA_SLIDE_S = 0.75          # camera slide between the two areas
S1_ROAM_SPEED = 430             # Sean's walking speed, px/s
S1_ROAM_ACCEL = 2600            # px/s^2: reaches full speed in ~0.17 s (was instant)
S1_ROAM_DECEL = 3200            # px/s^2: stops in ~0.13 s; a turn-round passes through a short stop
S1_ROAM_ARRIVE_K = 7.0          # click-to-walk: speed = distance left x this (slows over the last ~60 px) ...
S1_ROAM_ARRIVE_MIN = 140        # ... but never slower than this
S1_ROAM_MIN_X = 170             # counter: Sean can't walk past the left end of the counter
S1_EXIT_RIGHT_X = 1900          # counter: Sean past this -> slide to the lobby ...
S1_LOBBY_ENTER_X = 300          # ... and he walks on to this lobby-local x
S1_LOBBY_EXIT_LEFT_X = 40       # lobby: Sean left of this -> slide back to the counter ...
S1_COUNTER_ENTER_X = 1700       # ... and he walks on to this counter x
S1_LOBBY_MAX_X = 1480           # lobby: the archway to the dining hall is Jayvee's job (Sean stops + one line)
S1_FINDS_TO_END = 6             # the kitchen bell rings once this many things were found ...
S1_ROAM_S = 75.0                # ... or after this long (seconds of free roaming; paused during lines / the claw game)
S1_BELL_DELAY = 1.2             # pause after the last find before the bell
S1_ALL_FOUND_HYPE = 4           # bonus for finding everything
S1_COUNTER_STAND = {"menu": 700, "kiosk": 1560, "joshua": 1400}   # where Sean stands to look at a counter thing (world x)
# lobby hotspots: id -> (cx, cy, w, h, stand_x), lobby-local; jokes in dialogue.json s1.lobby.<id>
S1_LOBBY_HOTSPOTS = {
    "sauce":   (112, 548, 170, 140, 330),
    "napkins": (232, 540, 70, 96, 420),
    "window":  (551, 540, 390, 352, 620),
    "board":   (952, 563, 300, 270, 900),
    "claw":    (1215, 470, 250, 500, 1000),
    "joshua2": (1690, 440, 250, 420, 1400),
    "robot":   (0, 0, 190, 170, 0),          # moves: rectangle + stand point follow the robot
}
S1_SAUCE_NOZZLE = (70, 610)     # where the ketchup squirts from (lobby-local)
S1_PUDDLE = (520, 185, 0.55)    # sauce puddle on the floor (x, y, scale)
S1_NAPKIN_FROM = (232, 545)
S1_NAPKIN_N = 30
S1_EOTM = (952, 563, 168, 186)  # inside of the empty picture frame on the notice board: Xue Xian's photo goes here
S1_CLAW_CAB = (1215, 235, 250, 500)   # claw machine cabinet drawn in code: centre x, base y, w, h (lobby-local)
S1_PLANT = (1560, 232, 1.55)    # potted plant (x, base y, scale)
S1_LOBBY_JOSHUA = (1715, 262, 0.43)   # Joshua peeking out from behind the plant (x, feet y, scale)
S1_JOSHUA_HIDE_DX = -110        # he slides this far behind the plant when clicked, then peeks out again
S1_SIP_SFX = "sip_slurp"        # Joshua sips his drink before he talks (tools/make_sfx_s1s2.py); Sean 14 Nov
S1_SIP_VOL = 0.9
S1_SIP_LINE_DELAY = 1.0         # seconds from the sip to his line (the slurp + gulp is 1.05 s)
S1_ROBOT = dict(x=(420, 1020), y=150, scale=0.42, speed=70)   # cleaning robot patrol
S1_KID = dict(every=(7.0, 11.0), y=78, scale=0.8, speed=520, hop=16, first=(2.0, 4.0))  # a kid runs past now and then
# (Sean 14 Nov: he vanished behind the claw machine/plant). Now on the NEAR floor, drawn after every prop, so he runs
# the full width of the screen in front of the room (Sean still in front of him); y = feet, only while Sean is in the lobby.
S1_CLAW_GAME = dict(
    panel=(960, 590, 820, 760),  # close-up panel on screen (cx, cy, w, h)
    rail_y=900, floor_y=330,     # claw rail and the top of the prize pile (screen y)
    sweep=300, sweep_hz=0.24,    # claw swings +-sweep px around the panel centre, this many cycles per second
    drop_s=0.9, grab_r=48,       # drop time; how close (px) the claw must be to a prize
    prizes=(-230, -20, 200),     # prize x offsets from the panel centre
    chute_x=-330, tries=3,
)
S1_CLAW_WIN_HYPE = 6
S1_SIGN_Y = 790                 # height of the "Lobby >" / "< Counter" signs (above the sauce shelf)
S1_BOT_ROUTE = ("claw", "board", "window", "napkins", "sauce")   # demo bot: what it walks to after entering the lobby
ANIM_LEFT_CLIPS = {"sean_walk": "sean_walkl"}   # Animator: clip used when a never-mirrored character walks left
PARTICLES.update({
    "ketchup": dict(colors=[(220, 40, 30), (240, 70, 50), (190, 25, 20)], size=(7, 14), speed=(380, 700), life=(0.5, 0.9), gravity=1500, drag=0.3, shape="circle", grow=1.0, alpha=255, angle=(-35, -5)),
})

# ---- demo bot (record.py --demo / tests/s1s2_sim.py) ----
S1_BOT_SEAT = 0
S2_BOT_CHOICE = 0               # 0 = Run: shows the trip gag

# =====================================================================================
# --- S4 + FINALE --- The Special Request + the Inspector's Verdict: every tunable (CLAUDE.md rule 7).
# docs/16 pairs S4 with the finale. The finale is scene 7 (between S6 and the DiningView hand-off).
# =====================================================================================
SCENE_TITLES[7] = "FIN The Inspector's Verdict"
TRANSITION_AFTER[7] = "iris"
PARTICLES.update({
    "crumb": dict(colors=[(214, 160, 80), (240, 200, 120), (120, 70, 40), (250, 240, 200)], size=(4, 9), speed=(250, 620), life=(0.6, 1.2), gravity=1400, drag=0.5, shape="circle", grow=0.9, alpha=255, angle=(20, 160)),
    "heat":  dict(colors=[(255, 220, 170), (255, 240, 220)], size=(10, 20), speed=(40, 90), life=(0.8, 1.5), gravity=-70, drag=0.7, shape="circle", grow=1.9, alpha=40, angle=(80, 100)),
})

# ---- S4 set (bg_kitchen_area, docs/03 panel 4: Xue Xian x0.40, Sean x0.63, height ~0.55) ----
S4_BG = "bg_kitchen_area"
S4_FEET_Y = 40
S4_CAST_SCALE = 0.66
S4_XUEXIAN_X = 770
S4_SEAN_X = 1210
S4_PUSH_IN = (1.04, 20.0)       # slow push-in over the whole scene (zoom, seconds)
S4_AMB = (("mcd_machine_sound", 0.50), ("food_sizzling_sound", 0.20), ("food_frying_sound", 0.20))   # docs/03 S4 audio
S4_STEAM = (1760, 560)          # steam / heat from the stove on the right
S4_LAMP = (1830, 800)           # the warm heat lamp: flickers (docs/03: overlay alpha 0.03-0.06)
S4_LAMP_FLICKER = (8, 15)       # alpha range of the warm full-screen flicker
S4_BUBBLE_TOP = 330              # bubbles are kept this far below the top edge

# ---- S4 tone choices (docs/12: polite / cheeky / dramatic) ----
S4_TONE_IDS = ("polite", "cheeky", "dramatic")
S4_TONE_HYPE = (4, 6, 10)       # Jayvee's hype rises more for a bigger show
S4_DRAMA_ZOOM = 1.22            # dramatic: camera push-in on Sean + spotlight
S4_PONDER_S = 1.6               # Xue Xian's "..." thought bubble

# ---- S4 mise-en-place montage: ingredients fly onto the tray one by one ----
S4_SIDE_X = (430, 1530)         # Xue Xian / Sean step aside to these x for the montage
S4_TRAY = (960, 1.55)           # the proposal's orange tray (tray.png) on the counter: centre x, scale (520 px wide art -> ~800 px)
S4_TRAY_SINK = 8                # the tray's underside overlaps the counter / Sean's palms by this many px
S4_CARRY_HANDS = (0, 381)       # palms position from Sean's feet, in sean_carry sprite px (palms ~405 px up the canvas, minus the 24 px feet pad)
S4_CARRY_TRAY_W = 400           # tray width in Sean's hands
S4_LIFT_ARC = 60                # the loaded tray hops a little on its way to Sean's hands
S4_GROWL_AT = 4                 # after this many items, Jayvee's stomach growls from far away
S4_GROWL_AT_XY = (430, 860)     # where GRRRUMBLE pops up (Jayvee is off to the left, in the dining area)
S4_ITEMS = [                    # (asset id, x on the tray, gy, scale, label[, index of the item it rests ON])
    # x = from the tray centre; gy = tray-picture px from the top edge down to the item's foot: 55 = back row, 75 = middle, 95 = front row.
    # The tray floor is ~400 px wide in the art (x -205..205 at scale 1, about +-318 here). Tall things stand at the BACK, small flat things in FRONT.
    # No 6th field = pieces with the same x pile up; a 6th field rests the piece on that earlier item (index in this list).
    ("fries_box",    -215, 55, 0.50, "FRIES"),                  # 0  back row (tall)
    ("sauce_bottle",  115, 55, 0.60, "SPECIAL SAUCE"),          # 1
    ("coke_bottle",   240, 55, 0.62, "COKE"),                   # 2
    ("plate",         -40, 75, 0.60, "PLATE"),                  # 3  bun plate (middle row)
    ("bun_bottom",    -40, 75, 0.50, "BUN", 3),                 # 4  the three buns stack tight on it
    ("bun_middle",    -40, 75, 0.50, "MIDDLE BUN", 4),         # 5
    ("bun_top",       -40, 75, 0.50, "TOP BUN", 5),            # 6
    ("plate",        -195, 95, 0.60, "PLATE"),                  # 7  patty plate (front left)
    ("patty_side",   -195, 95, 0.55, "PATTY", 7),              # 8
    ("patty_side",   -195, 95, 0.55, "PATTY", 8),              # 9
    ("plate",         150, 95, 1.00, "PLATE"),                  # 10 topping plate (front right): wide, toppings lie side by side
    ("cheese_side",    45, 95, 0.50, "CHEESE", 10),             # 11 each topping = a little heap of 3 slices (a single side-view slice is only a few px thick)
    ("cheese_side",    49, 95, 0.50, "", 11),                   # 12
    ("cheese_side",    41, 95, 0.50, "", 12),                   # 13
    ("pickle_side",   150, 95, 0.50, "PICKLES", 10),            # 14
    ("pickle_side",   146, 95, 0.50, "", 14),                   # 15
    ("pickle_side",   154, 95, 0.50, "", 15),                   # 16
    ("onion_side",    255, 95, 0.50, "ONIONS", 10),             # 17
    ("onion_side",    259, 95, 0.50, "", 17),                   # 18
    ("onion_side",    251, 95, 0.50, "", 18),                   # 19
]
S4_PILE_KEEP = {"plate": 0.45, "bun_bottom": 0.86, "bun_middle": 0.86, "patty_side": 0.85}   # share of a piece the next one rests on (< 1 = slight overlap, so stacks have no gaps); default 0.92
# S4 drag & drop mise-en-place (the player fills the tray; no timer, no penalty)
S4_TILT = 380                 # camera tilts down this far (world px) to the prep counter below the opening shot
S4_TILT_S = 1.2               # seconds for the tilt down (and S4_LIFT_S for the way back up)
S4_COUNTER_TOP = -20          # world y of the counter's back edge (off-screen until the tilt)
S4_COUNTER_SCALE = 1.32       # steel_counter.png scale (tiles across the whole width)
S4_TRAY_FOOT = -200           # world y of the bottom of the tray standing on the counter
S4_HOMES = [                  # (world x, foot y) where each draggable piece waits, in piece order:
    (110, -70), (1450, -70), (1580, -70),            # fries, sauce, coke
    (1740, -70), (460, -70), (290, -70),             # bottom bun, middle bun, top bun
    (140, -175), (330, -175),                        # patty, patty
    (1450, -175), (1615, -175), (1780, -175)]        # cheese, pickles, onions
S4_GRAB_PAD = 20              # extra px around a piece that still counts as grabbing it
S4_DROP_PAD = 60              # extra px around the tray that still counts as a drop on the tray
S4_DROP_ABOVE = 260           # px above the tray rim that still count (tall bottles are held high)
S4_HOME_S = 0.45              # seconds a missed piece takes to slide back home
S4_SNAP_S = 0.25              # seconds a dropped piece takes to glide into its spot
S4_GHOST_ALPHA = 90           # faded hint pictures on the tray (0..255)
S4_DRAG_SCALE = 1.08          # a held piece is drawn a bit bigger (lifted towards the camera)
S4_HAND_SCALE = 0.55          # the player's hand (reaching up from the bottom of the screen)
S4_HAND_HOTSPOT = (0.5, 0.20) # fingertip in the 180-degree-turned hand image: x from left, y from TOP
S4_BOT_EVERY = 0.35           # demo/test bot: seconds between placements
S4_STEP_ASIDE_S = 0.9         # seconds for Xue Xian / Sean to SLIDE aside before the drag & drop
S4_TRAY_SHEET_S = 0.85        # S4 -> S5 transition: seconds for the sheet + tray to cover, and again to reveal
S4_LIFT_S = 0.9                 # the loaded tray floats up to Sean's hands at the end
S4_HOLD_END = 1.2               # docs/03: hold ~1 s, then the tray-slide transition to S5
S4_BOT_TONE = 2                 # demo bot picks "dramatic"

# ---- FINALE (bg_dining2 + fg_table, same seating as S6) ----
FIN_CAST = [("xuexian", 200, 70, 0.67), ("jayvee", 600, 60, 0.67), ("joshua", 1240, 60, 0.67)]   # ~8% bigger; Joshua now same height as the others and leaning in (lower, nearer the meal)
FIN_SEAN = (1640, 40, 0.67)     # Sean stands behind the table on the right (legs hidden by it)
FIN_TABLE_TOP = 250
FIN_FG_CROP = 260
FIN_MAT = (930, 140, 1.35)      # ~648x192 px: x 606..1254 (under fries + cola), y 44..236 = fully inside the tabletop (back edge at FIN_TABLE_TOP)
# The complete meal set in the middle of the table for Joshua to inspect (Jayvee does NOT eat it: the
# teammates' next scene has Jayvee and Sean enjoy the meal together). Drawn in this order (back first).
FIN_MEAL = (                    # (asset id, centre x, bottom y, scale)
    ("fries_box", 700, 105, 0.62),
    ("cup_cola", 1165, 105, 0.62),
    ("big_mac", 930, 95, 0.46),   # ~193x179 px: a hair shorter than the fries box (198 px) but wider, like the real thing
)
FIN_MEAL_GLOW = (930, 240, 440, 190)   # golden glow behind the set while it waits: centre x, y, half width, half height
FIN_INSPECT_ZOOM = 1.12         # camera push-in on the meal while Joshua inspects it
FIN_LENS_R = 150                # inspection lens (light ring) radius
FIN_LENS_MOVE = 0.55            # seconds the lens glides to the next item
FIN_LENS_HOLD = 0.45            # seconds it rests on an item before the tick pops
FIN_TICK_R = 28                 # green tick badge above each item that passed
FIN_SPOT_ALPHA = 175            # darkness around Joshua at the reveal
FIN_CARD = (700, 560, 900, 740)     # rating card: centre x, centre y, w, h (left of Joshua's bubble)
FIN_ROW_H = 90                  # one row per mini-game
FIN_STAR_X = 60                 # first star, from the card centre
FIN_STAMP = (275, 64)           # APPROVED stamp: x from card centre, y from card bottom
FIN_OUTRO_BUBBLE = (1560, 640)  # Joshua's last line sits right of the card
FIN_STAR_GAP = 0.45             # seconds between star pops on the card
FIN_RATED_SCENES = ((3, "Kitchen Rush"), (5, "Tray Run"), (6, "Burger Architect"))
FIN_GRADES = ((8, "LEGENDARY"), (6, "EXCELLENT"), (4, "VERY GOOD"), (2, "NOT BAD"), (0, "...EDIBLE"))   # total stars >= n
# The verdict is REAL (Sean, 14 Nov). Inspector score 0-100 = stars (of 9) + burger quality (S6) + Jayvee's hype.
FIN_SCORE_W = (60, 25, 15)      # weights: stars, burger quality (0-1), hype (0-100 -> 0-1); must sum to 100
FIN_PASS_SCORE = 50             # score >= this = APPROVED, below = REJECTED (about 5 of 9 stars with a decent burger)
FIN_SAFE_SCORE = 80             # presenter safe mode (F9) always ends APPROVED: the score shown is at least this
FIN_SAFE_GRADE_STARS = 6        # ...and the grade word is picked as if the run had this many stars
FIN_REJECT_ART = "group_failure"   # REJECTED ending: the sad group shot (same picture as the Game Over screen)
FIN_REJECT_H = 640              # drawn height (px)
FIN_REJECT_Y = 190              # bottom of the picture on screen when it has risen
FIN_REJECT_BEAT = 1.2           # seconds the REJECTED stamp is left alone before the card leaves
FIN_REJECT_BUBBLES = {"Joshua": (1500, 760), "Jayvee": (420, 820), "Xue Xian": (420, 700), "Sean": (1500, 640)}
FIN_REJECT_AUTO_END = 26.0        # demo safety: the longer REJECTED ending may take this long before it leaves by itself
FIN_REJECT_MUSIC = "music_calm"
FIN_REJECT_MUSIC_VOL = 0.35
FIN_MUSIC = "mcd_dining_music"
FIN_MUSIC_VOL = 0.5
FIN_AUTO_END = 9.0              # in demo mode the card leaves by itself after this many seconds
FIN_ROLL_VOL = 0.7              # drumroll_loop under the darkness, cut by the reveal sting
FIN_CANNON_VOLLEYS, FIN_CANNON_N, FIN_CANNON_SPEED = 3, 45, (900, 1500)   # corner confetti cannons on the stamp
FIN_RECAP_LABELS = {            # the card remembers the story choices (S.choices -> words)
    "seat": dict(window="window seat", aircon="aircon seat", anywhere="any seat"),
    "recruit": dict(run="tried to run", pretend="played innocent", help="helped at once"),
    "request_tone": dict(polite="polite ask", cheeky="cheeky ask", dramatic="dramatic plea"),
}

# --- AUDIO --- (audio + wow pass 1: mute/volume, transition sounds; voice-over removed 15 Nov, all lines use talk blips)
# transition sounds (played by flow when a transition starts; name, volume). None = silent
TRANSITION_SFX = {"wipe": ("sfx_wipe", 0.8), "iris": ("sfx_iris", 0.8), "tray": ("sfx_tray_slide", 0.8), "fade": None}
# mute + volume keys (always on, also outside dev mode)
VOL_STEP = 0.1
VOL_TOAST_S = 1.2               # seconds the "VOLUME 70%" label stays on screen


# --- WOW 2 --- transitions, chapter cards, presenter mode, Hype meter, post-FX (Wow pass 2). Add-only block.
# ---- presenter mode (live demo, docs/16 section 4). NOT the same as --demo (= the self-playing bot) ----
#   Ctrl+F1..Ctrl+F6 jump to S1..S6, Ctrl+F7 = finale (always on; see GENERAL block at the end of this file).
#   F8 = presenter mode on/off (DEMO tag). While ON: F9 = safe mode, F10 = force a fail.
#   F6 / F7 window size, F11 fullscreen, Esc leaves fullscreen (DEV_KEYS).
W2_SAFE_STARS = 3               # safe mode: a failed scene is "rescued" and counts as passed with this many stars (3 = full marks, Sean 15 Nov)
W2_BANNER_S = 2.2               # seconds the "SAVED BY THE MANAGER!" banner stays
W2_SAFE_SFX = ("sting_success", 0.8)

# ---- chapter card: slams in while the screen is covered, between two scenes ----
W2_CHAPTER_CARDS = True
W2_CHAPTERS = {                 # scene -> (small line, big line)
    # Part 3 is the group's Scene 3, so its six parts are numbered inside it (consistency pass, Sean 13 Nov)
    1: ("SCENE 3 · PART 1 OF 6", "The Seat Hunt"), 2: ("SCENE 3 · PART 2 OF 6", "The Recruitment"),
    3: ("SCENE 3 · PART 3 OF 6", "Kitchen Rush"), 4: ("SCENE 3 · PART 4 OF 6", "The Special Request"),
    5: ("SCENE 3 · PART 5 OF 6", "Tray Run"), 6: ("SCENE 3 · PART 6 OF 6", "Burger Architect"),
    7: ("SCENE 3 · FINALE", "The Inspector's Verdict"),
}
W2_CARD_HOLD = 1.15             # seconds the card stays (slam + read + exit)
W2_CARD_HOLD_BOT = 0.45         # same, while the --demo bot plays (recordings stay short)
W2_CARD_SLAM_S = 0.20           # the card shrinks from big to normal size in this time, then HITS
W2_CARD_EXIT_S = 0.16           # ... and pops away just before the next scene is revealed
W2_CARD_FROM_SCALE = 2.6
W2_CARD_SIZE = (1200, 380)
W2_CARD_SHAKE = 26              # px, decays fast
W2_CARD_CONFETTI = 70           # pieces per card (two side cannons)
W2_SLAM_SFX = (("thunk", 0.9), ("whoosh", 0.5))
# ---- opening: the game logo slams in before S1 ----
W2_OPENING = True
W2_OPENING_HOLD = 2.2
W2_OPENING_HOLD_BOT = 0.6
W2_OPENING_SUB = "PART 3   -   COOKING, PREPARING AND SERVING MEAL"
W2_OPENING_CONFETTI = 140
W2_OPENING_SFX = (("thunk", 0.9), ("sting_success", 0.8))
W2_LOGO_W = 1250                # on-screen width of title_card
# ---- wipe / tray looks ----
W2_WIPE_SLANT = 220             # px the top of the wipe edge leads the bottom
W2_TRAY_SCALE = 1.7
W2_TRAY_Y = 400
W2_TRAY_FOOD_FOOT = -0.12         # where the food's feet stand, as a fraction of the tray picture height from its centre (negative = lower)
W2_TRAY_FOOD = (("big_mac", -250, 300), ("fries_box", 30, 270), ("cup_cola", 270, 290))   # id, x offset, height px
# ---- Hype meter (core/hud.py) ----
W2_HYPE_TIERS = ((0, "Peckish"), (40, "Hungry"), (65, "Very hungry"), (85, "STARVING!"))   # from this value up -> mood word
W2_HYPE_COLORS = ((0.0, (90, 200, 110)), (0.45, (255, 205, 60)), (0.75, (255, 140, 40)), (1.0, (255, 60, 50)))  # fill ramp
W2_HYPE_FLY_S = 0.7             # seconds the "+6 HYPE" number takes to fly into the bar
W2_HYPE_KICK = 2.2              # bar bounce per hype point (spring impulse)
W2_HYPE_SPARKS = 14             # sparkles when the number lands
W2_HYPE_GLOSS_EVERY = 4.0       # seconds between shine sweeps over the bar
W2_HYPE_HOT = 0.8               # above this fill the bar pulses
# ---- employee ID card v2 + the STAFF badge it turns into ----
W2_IDCARD_FALL = 0.32           # seconds from "above the screen" to the HIT
W2_IDCARD_SIZE = (560, 340)
W2_IDCARD_SPIN = -220           # degrees it turns while falling
W2_IDCARD_TILT = -4             # resting tilt
W2_IDCARD_FLY = 0.45            # seconds to shrink into the HUD badge
W2_IDCARD_POS = (W / 2, H - 330)
W2_BADGE_POS = (560, H - 62)    # next to the Hype meter
W2_BADGE_SCALE = 0.2
W2_BADGE_FROM_SCENE = 3         # jumping straight to S3 or later (presenter keys) still shows the badge
W2_IDCARD_PHOTO = "sean_idcard"
# ---- post-FX (core/postfx.py): mood per scene, pulses, cinema bars ----
# mood = colour grade (r, g, b, alpha), vignette strength (0..1 of VIGNETTE_STRENGTH), where the big warm glow sits,
# and up to 3 extra light pools (x, y, width, height, strength 0..1). A scene without a mood keeps what it set itself (S3).
W2_MOODS = {
    "counter": dict(grade=(255, 214, 160, 18), vignette=0.85, glow_pos=(W * 0.5, H * 0.80),
                    lights=((330, 880, 900, 520, 0.10), (1500, 760, 700, 500, 0.07))),          # menu boards, kiosk screens
    "kitchen": dict(grade=(255, 170, 110, 26), vignette=1.0, glow_pos=(W * 0.45, H * 0.55),
                    lights=((W * 0.5, 980, 1500, 500, 0.10),)),                                # heat lamps
    "dining":  dict(grade=(200, 225, 255, 14), vignette=0.8, glow_pos=(W * 0.5, H * 0.85),
                    lights=((480, 900, 800, 520, 0.08), (1440, 900, 800, 520, 0.08))),          # hanging lamps
    "finale":  dict(grade=(255, 200, 150, 22), vignette=1.0, glow_pos=(W * 0.5, H * 0.60),
                    lights=((W * 0.5, 420, 1100, 700, 0.10),)),
}
W2_SCENE_MOOD = {1: "counter", 2: "counter", 4: "kitchen", 5: "dining", 6: "dining", 7: "finale"}   # 3 = frozen, own look
W2_MAX_LIGHTS = 3               # each light is a full additive draw: keep it small for the frame rate
W2_BARS_H = 92                  # cinema bars (top and bottom) on dramatic lines
W2_BARS_S = 0.35                # seconds to slide in / out
# ---- dramatic lines: the camera pushes in on the speaker and the cinema bars close while the line is on screen ----
# key = the exact line text (docs/04 text is verbatim, so it is a safe key); zoom 1.0 = bars only
W2_DRAMA_LINES = {
    "Sorry, that was my stomach.": 1.08,
    "Hello sir, sorry to interrupt, but I would like to request your help in making meals, as I'm the only worker here.": 1.10,
    "Urm... sure I can do that.": 1.14,
    "Urm... I think we can make that happen.": 1.10,
    "Surprise. I am the secret food inspector.": 1.0,
    "WHAT?!": 1.10,
}
W2_DRAMA_IN_S, W2_DRAMA_OUT_S = 0.5, 0.45
W2_DRAMA_FOCUS_DROP = 120       # the camera aims this far below the bubble anchor (the face, not the hair)
# ---- S2 comedy beats (Wow 7) ----
# thought-bubble choice (scenes/thought_choice.py): a cloud above Sean with one icon button per option
W2_THOUGHT_POS = (1040, 730)    # centre of the cloud (screen px)
W2_THOUGHT_SIZE = (900, 330)
W2_THOUGHT_TAIL_TO = (1400, 640)   # the little puffs lead down to Sean's head
W2_THOUGHT_ICONS = ("icon_run", "icon_pretend", "icon_help")    # same order as s2.choice_options
W2_THOUGHT_ICON_BOX = 170       # icons are fitted into a square of this size
W2_THOUGHT_SPACING = 280
W2_THOUGHT_POP_S = 0.45
# receipt close-up: a big copy of the slip scrolls past while the small one unrolls across the floor
W2_RECEIPT_ZOOM_POS = (580, 670)   # centre of the close-up panel
W2_RECEIPT_ZOOM_SIZE = (540, 580)
W2_RECEIPT_LINE_H = 50
W2_RECEIPT_FONT = 24
W2_RECEIPT_HOLD = 0.9           # seconds the last lines stay readable after the printer stops
W2_IRIS_HEAD_DROP = 110         # the iris closes on Sean's face: this far below the top of his head


# --- GENERAL --- game-wide settings (window fit, letterbox, narrator bar, hotkeys). Add-only block.
# ---- window: the game is drawn in 1920x1080 game space and scaled to ANY window size ----
LETTERBOX = True                # keep 16:9: black bars instead of stretching when the window has another shape
LETTERBOX_COLOR = (0, 0, 0)
WINDOW_FIT = 0.55               # first window = this fraction of the free desktop area (taskbar excluded); smaller = more room around it
WINDOW_TITLEBAR = 60            # px reserved above the window for the title bar when centring it
# ---- narrator bar: reaches the bottom edge; the text keeps its old place (it was laid out 20 px above the edge) ----
NARRATION_BOX_LIFT = 20
# ---- scene jump keys: Ctrl + F1..F7 (no need to turn on demo mode first) ----
JUMP_KEYS_NEED_CTRL = True

# ---- consistency pass (13 Nov): same look as the teammates' parts (ui.py, text_bar.png, button PNGs) ----
TEAM_IMG_DIR = ROOT / "assets" / "images"       # the group's shared images (same paths as their branches)
TEAM_SND_DIR = ROOT / "assets" / "sounds"
# dialogue bar = s4_common.DialogueBar: text_bar.png 1240 px wide, 10 px above the bottom edge
DIALOGUE_BAR = True                             # False = the old speech bubbles + narrator strip
BAR_W, BAR_BOTTOM = 960, 10                     # 960 (team: 1240) so it covers less of the characters
BAR_POS = "bottom"                                 # "top": Sean / Jayvee stay fully visible (Sean, 13 Nov); "bottom" = team spot
BAR_TOP_MARGIN = 12                             # gap above the bar when it sits at the top
BAR_NAME_COLOR = (120, 16, 10)
BAR_NAME_SIZE, BAR_BODY_SIZE = 22, 26
BAR_TEXT_W = 1060                               # body text width (image px, scaled with the bar)
BAR_TEXT_H = 200                                # body text may use this much height before the font shrinks
BAR_HINT = "Space / Click"
BAR_SLIDE = 60                                  # px the bar slides up when a conversation starts
# header (OutsideScene): "SCENE n" + title top left with a red bar, OBJECTIVE + goal top right with a gold bar
HEADER = True
HEADER_X, HEADER_Y = 74, 40                     # small line baseline is H - HEADER_Y, title 26 px lower
HEADER_GRADIENT_H = 110                         # dark top gradient behind the header (0,0,0,150) -> transparent
HUD_TOP_OFFSET = 96                             # Hype meter / stars / badge sit this much lower under the header
# control hints (OutsideScene / FightView): dark pill at the bottom centre with key caps, shown while playing
HINT_PILL_Y = 58
HINT_CAP_SIZE = 44
CONTROLS_STATES = {1: ("explore",), 3: ("play",), 4: ("montage",), 5: ("play",), 6: ("play", "drink")}   # scene -> states
# choice buttons (CutsceneView): red pill = picked, grey = other, gold border + glow
CHOICE_PILL_W, CHOICE_PILL_H, CHOICE_PILL_GAP = 620, 104, 26
# game over (jv-fight FightOverView): pixel title, caption pill, yellow MAIN MENU / RETRY buttons
GO_TITLE_Y = 870
GO_CAPTION_Y = 670
GO_BUTTONS_Y = 90
GO_BUTTON_DX = 220
GO_SOUND = "Genshin Impact Game over Sound effect.mp3"
GO_SOUND_VOL = 0.8
GO_BG = {1: "bg_counter_back", 2: "bg_counter_back", 3: "bg_kitchen_tiles", 4: "bg_kitchen_area",
         5: "bg_dining1", 6: "bg_dining2", 7: "bg_dining2"}


# ======================================================================= ROUND 4 (13 Nov, Sean's playtest)
# ---- seamless scene changes: no chapter cards, no black screen ----
# "dissolve" = the old scene's last frame cross-fades into the new scene (already running underneath).
# "tray"     = the loaded tray slides in and pushes the old picture off to the right (S4 -> S5 only).
# "fade" (through dark) is kept only for the hand-off to the next part, whose own view fades in from black.
W2_CHAPTER_CARDS = False        # True = bring the "SCENE 3 · PART n OF 6" cards back
W2_OPENING = False              # True = the game-logo slam before S1 comes back
TRANSITION_AFTER = {1: "dissolve", 2: "dissolve", 3: "dissolve", 4: "tray", 5: "dissolve", 6: "dissolve", 7: "fade"}
TRANSITION_RETRY = "dissolve"   # Game Over -> RETRY
TRANSITION_FAIL = "dissolve"    # scene -> Game Over
DISSOLVE_TIME = 0.7             # seconds for the cross-fade
TRAY_PUSH_TIME = 1.1            # seconds for the tray to cross the screen
TRANSITION_SFX["dissolve"] = None
TRANSITION_SFX["tray"] = ("sfx_tray_slide", 0.6)

# ---- ambience under the music ----
# crowd_background_noise.wav and mcd_machine_sound.wav are now Sean's real recordings
# (crowd_talking_noise.mp3, mcdonald_beeping_noise.mp3), looped by tools/loopify.py at -24 dB.
# Levels are set so the beds sit about 8-10 dB under the music.
VOL_BUS["amb"] = 1.0          # was 0.55: Sean found the beds too quiet (about +5 dB)
S12_AMB = (("crowd_background_noise", 0.45), ("mcd_machine_sound", 0.25))   # S1, S2 restaurant: talking + machines
S4_AMB = (("mcd_machine_sound", 0.35), ("food_sizzling_sound", 0.15), ("food_frying_sound", 0.15))
AMB_EXTRA = {                   # extra beds started by the Scene base (the scene's own crowd bed stays)
    5: (("mcd_machine_sound", 0.18),),     # Tray Run (dining room)
    6: (("mcd_machine_sound", 0.18),),     # Burger Architect (dining room)
    7: (("mcd_machine_sound", 0.15),),     # finale (dining room)
}

# ---- Game Over: the whole cast, disappointed ----
GO_GROUP_ART = "group_disappointed"   # one picture of all four (asset request); used as soon as it exists
GO_GROUP_H = 470
GO_CAST_Y = 150                 # feet line of the cast
GO_CAST = (                     # (pose, x offset from centre, height px, lean deg) until the group picture arrives
    ("joshua_idle", -560, 450, -2), ("sean_think", -190, 390, 3),
    ("jayvee_hungry", 190, 420, -3), ("xuexian_panic", 560, 400, 2),
)
GO_CAST_TINT = (200, 200, 225, 255)   # a little grey-blue: the mood drained out of them



# ======================================================================= ROUND 5 (13 Nov): group_failure + kid_running
# Single pictures in assets_gen/characters that are not a character with an idle pose: prep_assets.py sends them
# through the prop path (trim + resize) instead of skipping them.
STANDALONE_IDS = {"group_failure", "kid_running"}
PROP_MAX["group_failure"] = 1000       # Game Over group shot (drawn about 470 px tall)
PROP_MAX["kid_running"] = 360          # S5 running kid
GO_GROUP_ART = "group_failure"         # Game Over uses it as soon as it exists (stand-in poses until then)
GO_GROUP_H = 470
GO_CAST_Y = 130
# S5: a kid sprints at Sean from the right (faces left, never mirrored). Jump it like the toy car.
S5_HAZARD_SPEC["kid_running"] = dict(tex="kid_running", scale=0.62, w=110, h=120, speed=380, wake=1500, mirror=False, roll=False)
S5_HAZARDS.append(("kid_running", 6950))
S5_HAZARDS.sort(key=lambda h: h[1])
S5_HAZARD_CUE["kid_running"] = "whoosh"


# --- S3 polish (13 Nov, Sean's playtest): hand from below, submerged fryer, spatula rules, real cups ---
# Later assignments here override the S3 values above.
S3_HAND_SCALE = 0.40
S3_HAND_HOTSPOT = (0.5, 0.80)       # fingertip point in the hand image: x from the left, y from the TOP
S3_SHOULDER_DX = 150                # the arm comes up from below the screen, from a "shoulder" right of the hand
S3_SHOULDER_Y = -420                # shoulder height (below the bottom edge)
S3_SHOULDER_FOLLOW = 0.85           # 0 = shoulder fixed at screen centre, 1 = shoulder follows the hand sideways
S3_BASKET_RIM_ABOVE = -8            # negative: the rim sinks UNDER the oil, basket + fries fully submerged
S3_FRYER_VAT_BOX = (0.135, 0.47, 0.35, 0.535)   # left vat oil area: x0, x1 (fraction of width), y top, y bottom (fraction of height from the top)
S3_OIL_COL = (210, 140, 24)         # oil drawn over the submerged basket
S3_OIL_ALPHA = 200                  # 255 = fries invisible under the oil
S3_SURFACE_BUBBLES = (4.0, 70.0)    # bubbles per second popping on the oil: idle, at full doneness
S3_DRIP_SECONDS = 1.8               # oil keeps dripping from the basket this long after it is lifted
S3_DRIP_RATE = 30.0                 # drops per second right after the lift (tapers off)
S3_FRY_METER_DX = 44                # vertical doneness meter: x offset from the fryer's right edge
S3_FRY_METER_Y0, S3_FRY_METER_H, S3_FRY_METER_W = 200, 320, 34
S3_PATTY_PICK_R = 88                # click radius around a patty (was 56)
S3_SPATULA_PICK_R = 125             # click radius of the spatula hook (was 80)
S3_SPATULA_BLADE = (0.21, 0.22)     # blade centre in spatula.png (fraction from the left, from the TOP)
S3_SPATULA_GRIP = (0.74, 0.78)      # where the hand holds the handle (fraction from the left, from the TOP)
S3_HELD_SPATULA_SCALE = 0.55
S3_CUP_SCALE = 0.52                 # cup_cola / cup_sprite on the dispenser
S3_CUP_BODY_ROWS = (48, 312)        # rows of the cup image that hold liquid (top of the body, bottom)
S3_CUP_INSET = 6                    # px (image) kept clear of the black outline
S3_CUP_MOUTH = (80, 26, 68, 13)     # cup opening ellipse in the image: centre x, centre y (from top), half width, half height
S3_CUP_LIQUID_ALPHA = dict(cola=170, sprite=150)   # the liquid shows THROUGH the paper cup ("x-ray" level)

# ======================================================================= S5 round (13 Nov night): bigger floor + longer run
# The background picture is raised and a code-drawn walkway fills the space under it, so Sean, the hazards
# and Jayvee's table stand on a wide floor instead of in front of the picture's furniture.
S5_BG_Y = 250                   # y of the background picture's bottom edge (was -40)
S5_JOSHUA_Y = 330               # Joshua's feet in the background picture (moves up with it)
S5_FLOOR_Y = 135                # Sean walks in the middle of the walkway (was 118, on the picture itself)
S5_FLOOR_COLOR = (92, 72, 66)   # sampled from bg_dining1's floor
S5_FLOOR_LINE = (66, 50, 46)    # tile grout
S5_FLOOR_BLEND = 46             # px of the picture's bottom edge faded into the walkway (hides the seam)
S5_FLOOR_BANDS = 14             # gradient steps
S5_FLOOR_SHADE = 0.22           # the front edge is this much darker
S5_FLOOR_ROWS = 4               # tile rows on the walkway
S5_FLOOR_ROW_POW = 0.75         # < 1: rows get taller towards the viewer (perspective)
S5_FLOOR_TILE = 150             # tile width at the back edge (world px)
S5_FLOOR_SPREAD = 1.6           # tiles are this much wider at the bottom of the screen
# longer run: 8 picture tiles instead of 5, with a second half of hazards
S5_LEVEL_LEN = 15360
S5_GOAL_X = 14600
S5_JAYVEE_X = 15100
S5_HAZARDS += [("puddle", 9600), ("wet_sign", 10250), ("kid_running", 10900), ("ice_pile", 11600),
               ("toy_car", 12300), ("puddle", 12750), ("cleaning_bot", 13350), ("wet_sign", 13850),
               ("soda_can", 14550)]
S5_HAZARDS.sort(key=lambda h: h[1])
S5_DELIVERED_DX, S5_DELIVERED_DY = 430, 210   # "11/11 INGREDIENTS DELIVERED!" pops up left of Sean (clear of Jayvee's sign)


# --- ANIM (revamp) --- Phase 1, code only (docs/ANIMATION_REVAMP_PLAN.md). Read by core/animator.py,
# Actor (scenes/kitchen.py), CastActor (scenes/counter.py) and the S5 tray (scenes/trayrun.py).
ANIM_ON = True                      # False = exactly the old behaviour (kill switch for the demo)
ANIM_WALK_MIN_SPEED = 80.0          # game px/s (smoothed); slower = standing. Tweened walks are 300-1000 px/s
ANIM_SPEED_SMOOTH = 10.0            # 1/s, low-pass on the speed: S3's trembling peek never counts as walking
ANIM_TELEPORT_PX = 250              # an x jump bigger than this in one frame is a reset, not a step
ANIM_STRIDE_PX = {"sean": 230, "jayvee": 230, "xuexian": 260, "joshua": 220}   # px per full cycle (2 steps) at ANIM_STRIDE_REF_SCALE
ANIM_STRIDE_PX_DEFAULT = 230
ANIM_STRIDE_REF_SCALE = 0.72        # = S12_CAST_SCALE: bigger actors take proportionally longer steps
ANIM_FACING = {"sean": "right", "jayvee": "left", "xuexian": "right", "joshua": "front"}   # which way the walk/run ART faces
# Explicit frame ORDER per clip (only the ids that exist are used; < 2 = no clip). One cycle = two steps:
# contact (feet wide) -> down (feet closer) -> passing (legs cross) -> contact, other leg -> down -> passing.
# The art has only one "down" and one "passing" frame per character, so they are reused once each
# (frame order checked by tests/anim_check.py; with identical trouser legs that reads as left/right steps).
ANIM_CLIPS = {
    "sean_walk": ["sean_walk_a", "sean_walk_b", "sean_walk_d", "sean_walk_c", "sean_walk_b", "sean_walk_d"],
    "jayvee_walk": ["jayvee_walk_b", "jayvee_walk_a", "jayvee_walk_d", "jayvee_walk_c", "jayvee_walk_a", "jayvee_walk_d"],
    "xuexian_run": ["xuexian_run", "xuexian_run_b", "xuexian_run_d", "xuexian_run_c", "xuexian_run_b", "xuexian_run_d"],
}
ANIM_WALK_CLIP = {"xuexian_run": "xuexian_run", "xuexian_panic": "xuexian_run"}   # pose -> clip while moving (default <name>_walk)
ANIM_WALK_POSES = ("idle", "talk")  # only these poses use the default <name>_walk clip; others (carry, slip, ...) keep their pose
# Frame normalising (fix-up for edited ChatGPT frames whose figure sits elsewhere on the shared canvas).
# dx: canvas px added to x so the head + chest line up with <name>_idle (measured by tests/anim_check.py
# --measure); scale: the figure was drawn smaller/bigger than its sibling. Mirrored frames get -dx.
ANIM_FRAME_DX = {
    "sean_walk_a": -1, "sean_walk_b": 14, "sean_walk_c": 0, "sean_walk_d": -5,
    "jayvee_walk_a": -23, "jayvee_walk_b": -2, "jayvee_walk_c": 1, "jayvee_walk_d": -11,
    "xuexian_run": 158, "xuexian_run_b": -45, "xuexian_run_c": 154, "xuexian_run_d": -90,
    "xuexian_talk": -16, "xuexian_talk_shut": -16,
}
ANIM_FRAME_SCALE = {}              # e.g. {"<id>": 1.05} if an edited frame comes back smaller than its idle
ANIM_CONTACT_DROP = 8               # px the body dips on contact frames (a, c) when real walk frames are shown
# squash "kicks" are Spring impulses (same units as actor.squash.kick(-7) on a landing)
ANIM_START_SQUASH = 4.0             # anticipation when a walk starts
ANIM_STOP_SETTLE = 3.0              # settle when a walk stops
ANIM_STEP_SQUASH = 1.5              # tiny squash on every footfall
ANIM_XFADE_S = 0.10                 # pose change cross-fade
ANIM_MOUTH_HZ = 6.5                 # mouth flaps per second (irregular, see Animator._mouth)
ANIM_MOUTH_OPEN_AT = 0.15           # higher = mouth open less often
ANIM_MOUTH = {                      # pose id -> (mouth shut id, mouth open id), SAME body in both
    "sean_idle": ("sean_idle", "sean_talk"),
    "jayvee_idle": ("jayvee_idle", "jayvee_talk"),
    "xuexian_idle": ("xuexian_idle", "xuexian_idle_open"),      # regenerated 14 Nov: same body, only the mouth (0.5% differ)
    "xuexian_talk": ("xuexian_talk_shut", "xuexian_talk"),      # used once that art exists
    "joshua_idle": ("joshua_idle", "joshua_idle_open"),         # B item; until then idle/joshua_talk as before
}
ANIM_TALK_HOLD = {"xuexian": "xuexian_talk"}   # no mouth pair yet: hold this pose for the whole line (no body popping)
ANIM_BLINK_EVERY = (2.5, 5.0)       # seconds between blinks (only if <pose>_blink art exists)
ANIM_BLINK_S = 0.12
ANIM_BLINK_SKIP = set()            # blink ids NOT to use (kill switch per character if a blink art looks off)
ANIM_STEP_DUST = True
ANIM_DUST_N, ANIM_DUST_DY = 3, 18   # dust puff per footfall: particles, height above the feet line
ANIM_STEP_SFX, ANIM_STEP_VOL = "sprite_walking_sound", 0.35   # same step sound S1 and S5 already use
ANIM_STEP_PITCH = (0.92, 1.1)
# S5 tray
ANIM_TRAY_SPRING = (420.0, 18.0)    # stiffness, damping: lower stiffness = more lag
ANIM_TRAY_MAX_LAG = (26.0, 22.0)    # px (x, y) the tray may trail the hands
ANIM_TRAY_STEP_DIP = 90.0           # downward spring kick (px/s) on every footfall
ANIM_TRAY_STEP_ROLL_DEG = 1.6       # roll towards the landing foot, eased back by _update_tilt
ANIM_TRAY_STEP_KICK = 40.0          # upward velocity (px/s) for the Pymunk pieces on each step (about 0.5 px hop)
ANIM_TRAY_BRACE_DAMP = 0.4          # bracing (hold Down) cuts the roll and the jiggle to this share
# --- TRAY CARRY (anim) --- docs/TRAY_CARRY_ANIM_PLAN.md. Read by scenes/trayrun.py (S5) and scenes/special.py (S4).
# Only used with ANIM_ON = True; with it off S4/S5 draw and place the tray exactly as before.
CARRY_ANCHORS = {   # id: (palm x - feet x, feet y - palm top, body x - feet x), prepared px; tools/measure_hands.py
    "sean_carry": (0, 433, 3),
    "sean_run_a": (12, 402, 15),
    "sean_run_b": (-58, 402, -55),
    "sean_run_c": (-6, 402, -3),
    "sean_run_d": (27, 402, 30),
    "sean_carry_crouch": (0, 344, 3),
    "sean_jump_carry": (-14, 402, -9),
    "sean_jump": (34, 380, -36),
}
CARRY_BODY_REF = "sean_carry"       # every carry frame is shifted so its head + chest line up with this one
CARRY_PALM_SMOOTH = 30.0           # 1/s: the tray eases to the next frame's palm height instead of snapping
CARRY_XFADE_S = 0.08                # cross-fade when the kind of frame changes (run / stand / crouch / jump)
CARRY_STEP_LEN = 180.0              # world px per footstep, matched to the drawn stride (planted shoe moves
                                    # 305 sprite px between contact frames run_a -> run_c, x S5_SEAN_SCALE 0.6)
CARRY_START_SQUASH = 3.0            # dip (Spring impulse) when Sean starts walking
CARRY_STOP_SETTLE = 4.0             # squash when he stops; the load keeps going down a moment
CARRY_STOP_TRAY_KICK = 80.0         # px/s downward kick for the tray spring on a stop
CARRY_TAKEOFF_S = 0.07              # push-off: the crouch frame is shown this long after take-off
JUMP_TRAY_KICK = 220.0              # px/s: the tray lags behind the arms on take-off
JUMP_AIR_TILT = 3.0                 # degrees of body tilt from the vertical speed while in the air
JUMP_LAND_S = 0.12                  # landing crouch time
JUMP_LAND_SQUASH = 4.0              # extra squash on landing (on top of the old landing kick)
LAND_TRAY_KICK = 300.0              # px/s: the tray keeps falling a bit after the feet land
JUMP_LAND_DUST = 8                  # extra dust particles on landing
# S4 holding / catching the tray (scenes/special.py)
CARRY_TALK_SWAY = 0.4               # talk sway while holding the tray (people carrying a full tray hold still)
CARRY_BALANCE_DEG = 0.3             # slow balancing sway while holding it
CARRY_BALANCE_HZ = 0.7
S4_CATCH_REACH = 3.0                # stretch (Spring impulse) as Sean reaches up for the tray
S4_CATCH_DIP = 10.0                 # knees give when its weight lands
S4_CATCH_TRAY_KICK = 280.0          # px/s: the tray keeps going down a little, then springs back
S4_CATCH_FOOD_SQUASH = -4.0         # every piece on the tray squashes on the catch
S4_CATCH_POP_DELAY = 0.18           # the "READY!" pop comes just after the catch
S4_CATCH_SFX, S4_CATCH_VOL = "sprite_walking_sound", 0.6   # soft thump (same sound as S5's landing)
# Playtest fixes (Sat 14 Nov)
SEATED_NOD_HZ, SEATED_NOD_PX = 2.1, 3.0   # S6 / finale: gentle talking nod when a real mouth flaps (was an 8.5 Hz bounce)
S3_SHOUT_BLIPS, S3_SHOUT_BLIP_GAP = 5, 0.08   # S3 boss shout: Xue Xian's talk blips (voice-over removed 15 Nov)
# Talking in emotion poses (docs/TALK_POSES_AUDIT.md): (mouth shut, mouth open), same body (0.3-2.4 % of pixels differ)
ANIM_MOUTH.update({
    "sean_cheer": ("sean_cheer_shut", "sean_cheer"),
    "joshua_inspector": ("joshua_inspector", "joshua_inspector_open"),
    "joshua_thumbs": ("joshua_thumbs_shut", "joshua_thumbs"),
    "jayvee_excited": ("jayvee_excited_shut", "jayvee_excited"),
    "jayvee_hungry": ("jayvee_hungry_shut", "jayvee_hungry"),
    "xuexian_panic": ("xuexian_panic_shut", "xuexian_panic"),
    "xuexian_point": ("xuexian_point_shut", "xuexian_point"),
    "xuexian_thumbs": ("xuexian_thumbs_shut", "xuexian_thumbs"),
})
# a mouth variant is drawn at the same size correction as its pose (else the head jumps while talking)
for _pose, (_shut, _open) in ANIM_MOUTH.items():
    for _aid in (_shut, _open):
        if _pose in S12_POSE_SCALE and _aid not in S12_POSE_SCALE:
            S12_POSE_SCALE[_aid] = S12_POSE_SCALE[_pose]

# ---- playtest round 4 (Sat 14 Nov) ----
# S1: Jayvee leaves along the floor to the RIGHT (towards the lobby / dining hall), not through the counter
S1_WALK_OFF_X = W + 360
# S2: Xue Xian runs in from the right edge along the floor (her run art is mirrored for that: allowed)
S2_RUN_IN_FROM_X = W + 320
# Sean's walk: stride measured from the art (the planted shoe travels 275 px of sprite per step in
# sean_walk_a -> _c, 264 px in sean_walkl_a -> _b; x 0.72 cast scale x 2 steps) - 230 made his feet slide
ANIM_STRIDE_PX["sean"] = 390
ANIM_FRAME_DX.update({"sean_walkl_a": -13, "sean_walkl_b": -21})   # body lines up with sean_idle
# Sean's walk frames once the arm-swing set exists (docs/SEAN_WALK_ART.md): right = sean_walkr_a..d
# (same order as sean_walk), left = sean_walkl_a, _c (passing), _b, _d (passing). Missing ids are skipped.
ANIM_CLIPS["sean_walkr"] = ["sean_walkr_a", "sean_walkr_b", "sean_walkr_d", "sean_walkr_c", "sean_walkr_b", "sean_walkr_d"]
ANIM_CLIPS["sean_walkl"] = ["sean_walkl_a", "sean_walkl_c", "sean_walkl_b", "sean_walkl_d"]
ANIM_CLIP_ALTS = {"sean_walk": "sean_walkr"}   # use the arm-swing right walk as soon as >= 2 frames exist

# --- S3 basket handle (14 Nov): front-view side handle on the fry basket ---
S3_HANDLE_ANGLE = 38                # degrees above horizontal, rising to the right
S3_HANDLE_ROD = 70                  # chrome rod length (px)
S3_HANDLE_GRIP = 78                 # black rubber grip length (px)
S3_HANDLE_GRAB = 34                 # click radius around the handle (the mesh body is clickable too)

# --- S3 basket handle v2 (14 Nov): long red handle like the reference photo (overrides the values above) ---
S3_HANDLE_ANGLE = 42
S3_HANDLE_ROD = 52                  # wire neck length
S3_HANDLE_GRIP = 135                # long red grip
S3_HANDLE_GRAB = 36

# --- S3 basket handle v3 (14 Nov): back to the first handle (Sean's choice); overrides v2 values ---
S3_HANDLE_ANGLE = 38
S3_HANDLE_ROD = 70
S3_HANDLE_GRIP = 78
S3_HANDLE_GRAB = 34
# ---- Sean's arm-swing walk (sean_walkr_a..d right, sean_walkl_a..d left; approved 14 Nov) ----
# body offsets so his head + chest stay on the sean_idle line (tests/anim_check.py --measure)
ANIM_FRAME_DX.update({"sean_walkr_a": -2, "sean_walkr_b": 15, "sean_walkr_c": 1, "sean_walkr_d": -4,
                      "sean_walkl_c": -27, "sean_walkl_d": -70})
# left cycle = 2 steps: contact (feet wide) -> push-off (back leg lifted, _d) -> reach (front leg lifted, _c)
# -> contact with the other foot -> push-off -> reach. Same rhythm as the right walk (contact, down, passing).
ANIM_CLIPS["sean_walkl"] = ["sean_walkl_a", "sean_walkl_d", "sean_walkl_c", "sean_walkl_b", "sean_walkl_d", "sean_walkl_c"]


# ---- talk blips (15 Nov, Sean): Jayvee was too low/quiet, Joshua's 120 Hz triangle was inaudible on laptop speakers ----
SPEAKERS["Jayvee"].update(gain=1.8)   # original 170 Hz triangle voice (same as the teammates' parts), just louder (Sean, 15 Nov)
SPEAKERS["Joshua"].update(pitch=190, wave="fm", gain=1.2)    # new woody "bonk" voice (was 120 Hz triangle)


# ---- Sean's walk, S1 polish (15 Nov, Sean: "smoother and consistent" left/right) ----
# 1. Size: ChatGPT drew the walk frames with a bigger head than sean_idle (right set +8 %, left a/b/c +6 %,
#    left d +0 %), so his head grew when he started walking and pulsed on every left step. Each frame is scaled
#    (about the feet) so the head is the same size walking left and right (within 3 %) and within ~4 % of
#    sean_idle, while the body height stays within 2 % of sean_idle.
ANIM_FRAME_SCALE.update({
    "sean_walk_a": 0.96, "sean_walk_b": 0.96, "sean_walk_c": 0.96, "sean_walk_d": 0.96,
    "sean_walkr_a": 0.96, "sean_walkr_b": 0.96, "sean_walkr_c": 0.96, "sean_walkr_d": 0.96,
    "sean_walkl_a": 0.985, "sean_walkl_b": 0.985, "sean_walkl_c": 0.985, "sean_walkl_d": 1.0,
})
# 2. Bob: S1/S2 Sean gets a smooth up-down bob per step instead of the hard 8 px dip on contact frames
#    (CastActor.soft_bob in scenes/counter.py). Phase = middle of the contact frame of his 6-frame cycles.
S12_SEAN_SOFT_BOB = 6.0             # px peak to peak (his walk frames already carry ~6 px of drawn bob)
S12_SEAN_SOFT_BOB_PHASE = 1.0 / 6.0


# ---- Sean's walk, regenerated art (15 Nov 16:00, Sean): one clean 4-step cycle each way ----
# Right: the old cycle reused its one "passing" picture for both steps (a limp); sean_walkr_e is the missing one.
# Left: all four pictures redrawn as the left-facing versions of the right set (same size, same poses).
# Cycle = contact, passing, contact (other leg), passing (other leg).
ANIM_CLIPS["sean_walkr"] = ["sean_walkr_a", "sean_walkr_d", "sean_walkr_c", "sean_walkr_e"]
ANIM_CLIPS["sean_walkl"] = ["sean_walkl_a", "sean_walkl_b", "sean_walkl_c", "sean_walkl_d"]
# body offsets + sizes measured from the new pictures (tests/anim_check.py --measure): head + chest on the sean_idle line,
# head the same size walking left and right
ANIM_FRAME_DX.update({"sean_walkr_e": 3, "sean_walkl_a": -41, "sean_walkl_b": -55, "sean_walkl_c": -37, "sean_walkl_d": -37})  # left DX re-measured 15 Nov 16:40 (hair redraw)
ANIM_FRAME_SCALE.update({"sean_walkr_e": 0.96, "sean_walkl_a": 0.96, "sean_walkl_b": 0.96, "sean_walkl_c": 0.96, "sean_walkl_d": 0.96})
S12_SEAN_SOFT_BOB_PHASE = 0.25      # 4-frame cycles: the body is lowest in the middle of each contact frame


# ---- meme sound effects (Sean approved the plan, 15 Nov). Files in assets/sounds/meme_*.wav ----
MEME_SFX = True                 # False = all meme sounds off
MEME_DUCK_S = 1.6               # music + ambience dip this long under each one
MEME_MOMENTS = {                # comedy beat -> (sound, volume)
    "growl":    ("meme_vine_boom", 0.9),    # S1  Jayvee's stomach growl
    "receipt":  ("meme_vine_boom", 0.9),    # S2  "87 ITEMS" stamps on the receipt close-up
    "trip":     ("meme_faaah", 1.0),        # S2  "Run for it": Sean trips on the receipt
    "s3_burnt": ("meme_explosion", 0.8),    # S3  third mistake = burnt food
    "s3_time":  ("meme_faaah", 1.0),        # S3  third mistake = order expired
    "dramatic": ("meme_vine_boom", 0.9),    # S4  Dramatic tone, on Xue Xian's line below
    "slip":     ("meme_faaah", 1.0),        # S5  Sean slips (slow-mo)
    "topple":   ("meme_explosion", 0.8),    # S6  the burger tower topples
    "spill":    ("meme_faaah", 1.0),        # S6  the Coke spills
    "approved": ("meme_explosion", 0.7),    # finale APPROVED stamp (with the confetti cannons)
    "rejected": ("meme_faaah", 1.0),        # finale REJECTED stamp
}
MEME_ON_LINE = {"Sir, you need to chill out for a moment.": "dramatic"}   # exact dialogue text -> moment

# ---- meme sounds louder (15 Nov): own full-volume bus, other sound effects dip underneath ----
VOL_BUS["meme"] = 1.0
MEME_SFX_DIP = 0.35             # other sfx play at this level while a meme sound is running
MEME_DUCK_S = 2.0
MEME_MOMENTS = {k: (n, min(1.0, v + 0.1)) for k, (n, v) in MEME_MOMENTS.items()}   # a notch louder than before


# ---- S0 The Menu (prologue, before the ordering scene): find the menu on the wall, decide, order ----
SCENE_TITLES[0] = "S0  The Menu"
S0_CAST_SCALE = 0.68
S0_XUE_X, S0_XUE_FEET, S0_XUE_SCALE = 1060, 280, 0.5   # Xue Xian stands BEHIND the counter (the counter is drawn over her hips)
S0_COUNTER_MASK = [(40, 686), (780, 626), (1394, 556), (1394, 1080), (40, 1080)]   # counter top back edge + front, in bg image px (top-left origin)
S0_ENTER_X = (W + 300, W + 680)                  # Jayvee, Sean start off screen right
S0_SEARCH_X = (1340, 1660)                       # where they stop to look around
S0_READ_X = (780, 1130)                          # under the menu board
S0_ORDER_X = (900, 1230)                         # in front of the till
S0_WALK_IN_S = (3.0, 3.5)
S0_WALK_S = 1.9
S0_START_DELAY = 0.7
S0_HINT_S = 16.0                                 # seconds of searching before Xue Xian points at the board
S0_BOARD = (345, 760, 600, 360)                  # the menu board on the wall (cx, cy, w, h), world px = screen px (static camera)
# decoys: id -> (cx, cy, w, h). Checked in this order; the menu board is checked first of all.
S0_DECOYS = {
    "xue": (1060, 520, 190, 330),
    "tv": (1212, 768, 240, 140),
    "sign": (1691, 630, 130, 150),
    "kiosk": (1812, 514, 100, 230),
    "machine": (1422, 578, 130, 110),
    "window": (900, 640, 330, 220),
}
# hidden easter egg: click the far-left end of the counter -> Mr Beast appears and sets a SPACE-mash challenge
S0_HYPE_ZONE = (1320, 430, 130, 210)          # click zone at the RIGHT end of the counter (cx, cy, w, h), y up
S0_HYPE_HOST_X = 1290                         # Mr Beast pops up behind the counter's right end
S0_HYPE_NEED, S0_HYPE_TIME, S0_HYPE_REWARD = 10, 25.0, 6   # burgers to eat, seconds, hype bonus for winning
# Minecraft-style eating crumbs: small square bits that pop off the burger on every E press
PARTICLES["mc_crumb"] = dict(colors=[(214, 160, 80), (240, 200, 120), (120, 70, 40), (90, 170, 60), (200, 50, 40)],
                             size=(5, 9), speed=(180, 420), life=(0.35, 0.7), gravity=1500, drag=0.8,
                             shape="confetti", grow=0.6, alpha=255, angle=(40, 140))

# mukbang stage: bg_dining2 + fg_table (same table as S6 / the finale), Jayvee + Sean seated, Mr Beast beside them
S0_MUK_CAST = (("jayvee", 560, 60, 0.67), ("sean", 940, 50, 0.67))   # (character, x, bottom y, scale) - legs hidden by the table
S0_MUK_BEAST = (1560, 40, 0.97)               # mrbeast-removebg-preview.png: centre x, bottom y, scale (433x577 art)
S0_MUK_TABLE_TOP, S0_MUK_FG_CROP = 250, 260
S0_MUK_BURGER = (330, 100, 0.30)              # first burger x, column step x, scale (big_mac art is 420x391)
S0_MUK_ROWS = (150, 62)                       # bottom y of the back / front burger row (rows are staggered)
S0_MUK_WARN_S, S0_MUK_WARN_VO = 5.0, "mrbeast5sec"   # "five seconds left" shout + clip
S0_HYPE_PRESSES = 10                          # E presses needed per burger
S0_MUK_BITE_S = 0.28                          # seconds a burger shows as "bitten" before it is gone
S0_MUK_CASE = (960, 840)                      # where the $10,000 suitcase opens (centre)
S0_PANEL = (960, 560, 1500, 800)                 # the menu panel when open (cx, cy, w, h)
S0_OPEN_S = 0.55
S0_PICK_CLOSE_DELAY = 0.6
S0_BOT_PICKS = {"jayvee": 0, "sean": 1}          # demo bot choices (index into s0.items)
S0_TICKET_POS = (1420, 690)
S0_WAIT_S = 3.0
S0_MUSIC = "mcd_dining_music"
