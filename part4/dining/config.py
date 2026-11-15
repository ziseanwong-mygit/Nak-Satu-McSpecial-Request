"""
Scene 4 Dining Scene Configuration, Tuning & Script Data.
"""

import arcade
from constants import SCREEN_WIDTH, SCREEN_HEIGHT

W, H = SCREEN_WIDTH, SCREEN_HEIGHT

# --- layout ---
SEAN_X, JAY_X, SEAT_Y = 590.0, 1290.0, 150.0     # SEAT_Y = floor line the chair legs / shoes stand on
SIT_SCALE = 1.55
TABLE_X = 930.0                           # table is a pre-drawn PNG (assets/images/s4/table_toon.png), centred here
TABLE_SCALE = 0.92
FLOOR_Y = SEAT_Y + 10                     # where the pedestal base touches the floor
SURF_FRONT = FLOOR_Y + 193                # top surface: front edge height ...
SURF_BACK = FLOOR_Y + 299                 # ... and back edge height (measured from table_toon.png)
SEAN_MEAL_X, JAY_MEAL_X = 750.0, 1120.0
TRAY_X = TABLE_X                          # tray: dead centre, near the front edge
TRAY_D = 0.12
PILE_LIFT = 14.0                          # pixels the fries pile sits above the tray base
FRY_LIE_ANGLE, FRY_LIE_DX, FRY_LIE_Y = 40.0, 0.0, 26.0   # last fry: angle, x offset, height
NUGGET_X, NUGGET_D = 795.0, 0.45          # nugget box: Sean's side
TRAY_SCALE = 0.70
SEAN_CARTON_X, JAY_CARTON_X = 835.0, 1005.0
SEAN_DRINK_X, JAY_DRINK_X = 760.0, 1080.0
TOSS_VX, TOSS_VY, TOSS_G, TOSS_T = 1250.0, 900.0, 1800.0, 0.85     # empty cartons flying off screen
STAND_SCALE, STAND_DX = 1.35, 10.0            # Jayvee standing with the nugget
ANGRY_OFFSET = (140.0, 500.0)             # angry mark offset from Jayvee's head
ANGRY_SCALE = 0.9

SEAN_POSE = {"idle": 0, "fry": 1, "shield": 2, "surprised": 3, "fist": 4, "burger": 5, "eat": 5}
JAY_POSE = {"idle": 0, "angry": 1, "reach": 2, "grin": 3, "eat": 4, "burger": 5, "nugget": 6}

# --- QTE close-up ---
QTE_ZOOM_IN, QTE_WINDOW, QTE_ZOOM_OUT = 0.8, 2.0, 0.8     # seconds
QTE_STEP_WINDOWS = (1.4, 1.2, 1.0)                         # reaction windows: A (1.4s), D (1.2s), SPACE (1.0s)
QTE_PASS_T, QTE_FAIL_T = 1.3, 1.25                        # length of slap / grab animation
QTE_ZOOM = 3.4                                            # camera zoom on table
QTE_FOCUS = (920.0, 385.0)                                # world point the zoomed camera is centred on
NUG_LIFT = 50.0                                           # nugget height above table surface
HAND_SCALE = 0.50                                         # world scale of hand PNGs
JAY_HAND_ANCHOR = (180, 255)
SEAN_HAND_ANCHOR = (500, 215)
JAY_FINGER_DX = 105
HAND_START_DX = 450.0
SEAN_WAIT_DX = -110.0
QTE_SEQUENCE = [arcade.key.A, arcade.key.D, arcade.key.SPACE]
QTE_LABELS = ["A", "D", "SPACEBAR"]

SCRIPT = [
    dict(kind="say", who="Sean", text="Whew, kitchen shift is finally over!", sean="idle", jay="idle"),
    dict(kind="say", who="Jayvee", text="Awesome! Let's eat, I'm starving!", sean="idle", jay="grin"),
    dict(kind="pour"),
    dict(kind="eat"),
    # The Snatch: Jayvee reaches, Sean snatches it!
    dict(kind="say", who="Jayvee", text="The last fry! Mine!", sean="idle", jay="reach"),
    dict(kind="say", who="Sean", text="Too slow!", sean="fry", jay="angry", take_fry=True),
    # Storyboard Panel 2:
    dict(kind="say", who="Jayvee", text="Did you just eat MY last fry?!", sean="fry", jay="angry"),
    dict(kind="say", who="Sean", text="Noo~ That's my last fry~", sean="fry", jay="angry"),
    dict(kind="say", who="Jayvee", text="Then that last nugget is MINE!", sean="surprised", jay="reach"),
    dict(kind="say", who="Sean", text="DON'T TOUCH IT!", sean="fist", jay="grin"),
    dict(kind="qte"),
]

PASS_LINES = [
    dict(kind="say", who="Sean", text="Not today! Hands off my nugget!", sean="shield", jay="angry", end=True),
]

FAIL_LINES = [
    dict(kind="say", who="Sean", text="Give it BACK! You're in big trouble!", sean="shield", jay="nugget", end=True),
]
