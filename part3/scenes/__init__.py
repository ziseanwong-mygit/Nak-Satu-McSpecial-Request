"""Scene registry. Replace a placeholder with the real scene by editing ONE line here.
Each factory is called as factory(flow, n) -> arcade.View."""
from .placeholder import PlaceholderScene
from .kitchen import KitchenScene
from .trayrun import TrayRunScene
from .burger import BurgerScene
from .seat_hunt import SeatHuntScene
from .recruitment import RecruitmentScene

SCENES = {n: PlaceholderScene for n in range(1, 7)}   # S1..S6 (storyboard order, never reorder)
SCENES[3] = KitchenScene                               # S3 Kitchen Rush (real scene, Milestone A)
SCENES[5] = TrayRunScene                              # S5 Tray Run (alpha)
SCENES[6] = BurgerScene                               # S6 Burger Architect (alpha)
SCENES[1] = SeatHuntScene                             # S1 Seat Hunt (alpha)
SCENES[2] = RecruitmentScene                          # S2 Recruitment (alpha)
from .special import SpecialRequestScene
from .finale import FinaleScene
SCENES[4] = SpecialRequestScene                       # S4 Special Request (alpha)
SCENES[7] = FinaleScene                               # Finale: Jayvee's bite + Joshua's verdict (alpha), then hand-off
def _menu_scene(flow, n):   # the S0 menu scene now lives in part1/ (lazy import avoids a circular import)
    from part1.menu_pick import MenuScene
    return MenuScene(flow, n)
SCENES[0] = _menu_scene                                # S0 The Menu (prologue): find the menu, decide, order -> S1
