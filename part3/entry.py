"""Group integration entry point (docs/15): InsideScene shows Part3Start; the last view hands off to DiningView.

    from part3.entry import Part3Start
    self.window.show_view(Part3Start())
"""
import arcade
from .flow import Flow


def _dining_view():
    # Import inside the function to avoid circular imports (docs/15). After Joshua's verdict (finale)
    # the game continues with Scene 4: dining scene -> QTE -> fight -> result (see s4_demo.py).
    from dining_scene import DiningView
    return DiningView()


class Part3Start(arcade.View):
    def on_show_view(self):
        flow = Flow(self.window, handoff_factory=_dining_view)
        flow.start(1)


class Part3Prologue(arcade.View):
    """S0 The Menu on its own: find the menu, pick, order. Then `next_factory()` (the ordering scene) takes over."""
    def __init__(self, next_factory):
        super().__init__()
        self.next_factory = next_factory

    def on_show_view(self):
        flow = Flow(self.window, prologue_next=self.next_factory)
        flow.start(0)
        return True
