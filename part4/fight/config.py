"""
Scene 4 Fight Scene Configuration & Tuning Parameters.
"""

from constants import SCREEN_WIDTH, SCREEN_HEIGHT

W, H = SCREEN_WIDTH, SCREEN_HEIGHT

# ------------------------------------------------------------------ tuning
FIGHT_SECONDS = 60.0         # round timer
SEAN_MAX_HP = 100.0
HANDICAP_HP = 65.0           # Sean's health when the QTE was failed
HIT_DAMAGE = 10.0            # health lost when an item gets through
METER_MAX = 100.0
BLOCK_METER = 6.0            # normal tray block
PARRY_METER = 11.0           # well-timed tray bash
HIT_METER_LOSS = 10.0        # meter lost when Sean is hit
METER_DECAY = 3.0            # per second ...
METER_DECAY_DELAY = 2.0      # ... once this many seconds pass without a block / parry
JAY_REFLECT_DAMAGE = 8.0     # damage to Jayvee from a reflected item
JAY_FLOOR = 20.0             # reflected items cannot take Jayvee below this %, only the ultimate can
THROW_GAP_START = 1.15       # seconds between throws at the start of the round ...
THROW_GAP_END = 0.60         # ... and at the end
ITEM_SPEED = (900.0, 1160.0) # px/s (fast, because the fighters are far apart); ramps up by +45% over the round
SPEED_RAMP = 0.45
WIND_UP = 0.20               # Jayvee's throw telegraph (seconds)
WIND_UP_HEAVY = 0.38         # extended telegraph window for heavy unblockable items (danger tell)
LANE_COOLDOWN = 0.13         # seconds before the tray can change height again
DOUBLE_FROM = 0.45           # round progress after which Jayvee may throw two items in a row ...
DOUBLE_CHANCE = 0.5          # ... with this chance, the second one in a different lane
DOUBLE_DELAY = 0.40          # seconds between the two items of a double throw
TRICK_FROM = 0.30            # round progress after which Jayvee may throw trick items (curve / arc)
TRICK_CHANCE = 0.40          # chance that a throw is a trick throw after TRICK_FROM
ARC_HEIGHT = 140.0           # vertical apex height offset for high lob throws
HEAVY_CHIP = 5.0             # heavy (red-ringed) items punch through a plain block for this much damage;
                             # only a PARRY stops them cleanly
PARRY_WINDOW = 0.18          # how long a tray bash can parry
PARRY_REACH = 260.0          # an item this close (px) to the tray can be parried
BASH_COOLDOWN = 0.55         # tray is lowered (can't block) after a whiffed bash
LANE_REPEAT = 0.0            # (taps only)
EXHAUST_DUR = 2.5            # Jayvee finish window duration (seconds)
RECOVER_HP = 30.0            # Jayvee health restored if kill window missed / QTE failed
PENALTY_METER = 50.0         # Sean's meter level after QTE failure
LIFT_TIME = 2.2              # Time limit for space-spam chair lift QTE
LIFT_TAP_GAIN = 0.16         # Progress gain per space tap
LIFT_DECAY = 0.28            # Progress decay per second during lift QTE
SEAN_EXHAUST_DUR = 2.6       # Sean exhausted recovery duration after failed QTE

# ------------------------------------------------------------------ layout
SEAN_X, JAY_X, GROUND_Y = 260.0, 1660.0, 120.0      # fighters stand almost at the screen edges
CHAIR_FLIGHT = 0.55                                # seconds the thrown chair takes to reach Jayvee
FIGHT_SCALE = 1.75
LANE_Y = (GROUND_Y + 125, GROUND_Y + 235, GROUND_Y + 365)        # tray centre: low, middle, high
HIT_X = SEAN_X + 150.0
JAY_HIT_X = JAY_X - 130.0

INTRO, PLAY, INTERMISSION, ULT, LOSE = range(5)

# items Jayvee throws: (image, scale, spin deg/s, heavy)
ITEMS = (("soda_pixel", 1.05, 380.0, True), ("trash_burger", 0.62, -300.0, False), ("trash_bottle", 0.42, 520.0, False))
