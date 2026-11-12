"""Scene registry. Replace a placeholder with the real scene by editing ONE line here.
Each factory is called as factory(flow, n) -> arcade.View."""
from .placeholder import PlaceholderScene
from .kitchen import KitchenScene
from .trayrun import TrayRunScene

SCENES = {n: PlaceholderScene for n in range(1, 7)}   # S1..S6 (storyboard order, never reorder)
SCENES[3] = KitchenScene                               # S3 Kitchen Rush (real scene, Milestone A)
SCENES[5] = TrayRunScene                              # S5 Tray Run (alpha)
