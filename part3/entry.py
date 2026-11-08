"""Group integration entry point (docs/15): InsideScene shows Part3Start; the last view hands off to DiningView.

    from part3.entry import Part3Start
    self.window.show_view(Part3Start())
"""
import arcade
from .flow import Flow


def _dining_view():
    # Import inside the function to avoid circular imports (docs/15). Module name is the teammate's;
    # adjust here once confirmed (branch jv-fight).
    from dining import DiningView  # type: ignore
    return DiningView()


class Part3Start(arcade.View):
    def on_show_view(self):
        flow = Flow(self.window, handoff_factory=_dining_view)
        flow.start(1)
