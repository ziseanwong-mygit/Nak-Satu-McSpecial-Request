"""Hand-off state (docs/15): Jayvee's DiningView may read `part3.state.S`.

hype          0-100  Jayvee's hunger/excitement (final rating input)
stars         per scene, 0-3
burger_quality 0-1   set by S6, read by DiningView
"""
from dataclasses import dataclass, field
from . import config as C


@dataclass
class State:
    hype: float = C.HYPE_START
    stars: dict = field(default_factory=dict)       # scene index -> 0..3
    burger_quality: float = 0.0
    choices: dict = field(default_factory=dict)     # e.g. {"seat": "window"}
    retries: dict = field(default_factory=dict)     # scene index -> retry count
    joshua_noticed: bool = False

    def add_hype(self, amount: float) -> float:
        self.hype = max(C.HYPE_MIN, min(C.HYPE_MAX, self.hype + amount))
        return self.hype

    def set_stars(self, scene: int, n: int):
        self.stars[scene] = max(0, min(C.MAX_STARS_PER_SCENE, int(n)))

    @property
    def total_stars(self) -> int:
        return sum(self.stars.values())

    def reset(self):
        self.__init__()


S = State()   # the one shared instance
