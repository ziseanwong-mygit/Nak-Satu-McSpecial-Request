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
SOUND_DIRS = [ROOT / "assets" / "sounds", ROOT / "assets" / "vo"]
CACHE_DIR = ROOT / ".cache"                # synthesized placeholder audio etc.
LOG_DIR = ROOT / "logs"
DIALOGUE_JSON = Path(__file__).resolve().parent / "data" / "dialogue.json"

# ---- shared look (reuse the group's ui.py when it exists, docs/15) ----
try:
    from ui import FONT, RED, GOLD  # type: ignore
except Exception:
    FONT = ("Comic Sans MS", "Arial")
    RED = (214, 40, 40)
    GOLD = (255, 200, 40)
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
SCENE_BG = {  # placeholder background colours
    1: (232, 178, 96), 2: (96, 168, 200), 3: (172, 176, 190),
    4: (214, 150, 120), 5: (120, 190, 140), 6: (190, 140, 200),
}
# transition used when LEAVING scene n (docs/12 section 4)
TRANSITION_AFTER = {1: "wipe", 2: "iris", 3: "fade", 4: "tray", 5: "wipe", 6: "fade"}
TRANSITION_RETRY = "fade"
TRANSITION_TIME = 0.55          # seconds for cover; reveal takes the same

# ---- hand-off state defaults (docs/15) ----
HYPE_START, HYPE_MIN, HYPE_MAX = 40, 0, 100
MAX_STARS_PER_SCENE = 3
MAX_RETRIES_BEFORE_SKIP_OFFER = 3

# ---- speakers: bubble colours + blip voice (pitch in Hz) ----
SPEAKERS = {
    "Narrator":  dict(fill=(255, 244, 214), edge=(60, 40, 20),  name=(120, 70, 20),  pitch=150, wave="tri"),
    "Sean":      dict(fill=(214, 236, 255), edge=(30, 50, 90),  name=(40, 90, 190),  pitch=220, wave="sq"),
    "Jayvee":    dict(fill=(255, 226, 190), edge=(90, 50, 20),  name=(220, 120, 20), pitch=170, wave="tri"),
    "Xue Xian":  dict(fill=(255, 214, 232), edge=(100, 30, 70), name=(220, 60, 130), pitch=340, wave="sq"),
    "Joshua":    dict(fill=(226, 226, 232), edge=(40, 40, 50),  name=(90, 90, 110),  pitch=120, wave="tri"),
    "Boss":      dict(fill=(255, 205, 205), edge=(100, 20, 20), name=(200, 30, 30),  pitch=100, wave="sq"),
}
SPEAKER_DEFAULT = "Narrator"

# ---- dialogue ----
TYPEWRITER_CPS = 38.0           # characters per second
TYPEWRITER_PUNCT_PAUSE = 0.12   # extra pause after . , ! ? (seconds)
BLIP_EVERY_N_CHARS = 2
BLIP_LEN = 0.055
BLIP_PITCH_JITTER = 0.06
BUBBLE_MAX_W = 760
BUBBLE_PAD = 26
BUBBLE_RADIUS = 30
BUBBLE_OUTLINE = 6
BUBBLE_FONT_SIZE = 30
BUBBLE_NAME_SIZE = 22
BUBBLE_POP_TIME = 0.35
BUBBLE_AUTO_ADVANCE_S = 0.0     # 0 = wait for click/space
NARRATION_BOX_H = 150
CHOICE_W, CHOICE_H, CHOICE_GAP = 520, 84, 22

# ---- camera ----
CAM_SHAKE_MAX_OFFSET = 38.0
CAM_SHAKE_MAX_ROLL = 2.2        # degrees
CAM_SHAKE_DECAY = 1.8           # trauma per second
CAM_SHAKE_FREQ = 26.0
CAM_DRIFT_AMPLITUDE = (14.0, 9.0)   # idle sway: scenes are never still (Quality Bar 1)
CAM_DRIFT_SPEED = (0.31, 0.43)

# ---- audio ----
AUDIO_ORDER = ("directsound", "openal", "silent")   # pyglet driver preference on Windows
SAMPLE_RATE = 22050
VOL_MASTER = 0.9
VOL_BUS = dict(music=0.45, amb=0.5, sfx=0.9, vo=1.0, blip=0.35)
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

# ---- rig ----
RIG_BREATHE_AMOUNT, RIG_BREATHE_SPEED = 0.018, 2.1
RIG_BLINK_EVERY = (2.0, 5.0)
RIG_LEG_SWING_DEG = 28.0
RIG_STEP_RATE = 2.4             # steps per second at speed 1.0

# ---- post fx ----
VIGNETTE_STRENGTH = 0.62        # 0..1 alpha at corners
GLOW_STRENGTH = 0.16          # 0..1 additive intensity of the warm glow
GLOW_PULSE_SPEED = 0.8
GRADE_TINT = (255, 214, 160, 18)  # warm fast-food colour grade

# ---- HUD ----
HUD_MARGIN = 28
HYPE_BAR_W, HYPE_BAR_H = 320, 30
HUD_POP_TIME = 0.4
ID_CARD_HOLD = 1.2              # seconds the employee card stays on screen

# ---- demo mode (placeholder flow / recorder) ----
DEMO_SCENE_SECONDS = 0.8
DEMO_TRANSITION_TIME = 0.28
DEMO_CPS_MULT = 3.0
DEMO_AUTO_ADVANCE = 0.25
DEMO_FAIL_SCENE = 5             # demo fails this scene once to show game over -> retry
DEMO_GAMEOVER_SECONDS = 0.9

# ---- dev keys ----
DEV_KEYS = True

# ---- art prep (tools/prep_assets.py, docs/13 section 7) ----
ASSET_SRC = ROOT / "assets_gen"            # raw ChatGPT downloads (magenta / green key)
REVIEW_DIR = ROOT / "build" / "review"
CHAR_STAND_H = 820          # px: feet to top of the IDLE pose in assets/gen; all standing poses share this scale
CHAR_PAD = 24               # transparent padding around the shared character canvas
FEET_BAND = 0.06            # bottom fraction of a silhouette used to find the feet anchor x
KEY_LO, KEY_HI = 0.35, 0.90  # matte choke: opacity estimate below LO -> 0 (kills halos), above HI -> 1
AIRBORNE_IDS = {"sean_jump", "sean_slip"}   # never baseline-aligned: original canvas position + scale, pivot in meta.json
NO_FLIP = {"sean"}          # asymmetric polo (blue left / white / red right): never mirror
PROP_DEFAULT_MAX = 320      # px, longest side of a prop unless listed below
PROP_MAX = {
    "fryer": 560, "soda_dispenser": 620, "griddle": 640, "vent_hood": 640, "easel_board": 520, "cleaning_bot": 360,
    "tray": 520, "plate": 360, "big_mac": 420, "wet_sign": 420, "hand_grip": 420, "hand_open": 420, "hand_bottle": 420,
    "puddle": 400, "burger_mat": 480, "tickets": 260, "ticket_blank": 260, "title_card": 1400,
}
BG_SIZE = (W, H)
STRIP_IDS = {"steel_counter", "bg_counter_front", "bg_dining1_floor", "fg_table"}   # keyed, full width, trimmed vertically
BG_KEYED = {"bg_counter_front", "bg_dining1_floor", "fg_table", "title_card"}       # backgrounds that sit on magenta
KEY_OVERRIDE = {}           # id -> "green" for pink/red-magenta objects (raw patty ...), else auto-detected
