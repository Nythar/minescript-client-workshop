import time
import os
import sys

CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from lib.base_controller import BaseController

import minescript # must be imported last to avoid errors

class GUIInterruptController(BaseController):
    """
    Pause the controller's worker when an in-game GUI is detected.

    This implementation uses `minescript.screen_name()` to detect
    inventory/chest/other GUI screens and sets `self.running = False` so
    that the task will return early and the task loop stops.
    """
    def _check_interrupt(self) -> bool:
        """
        Check for GUI interrupts and handle them.
        This method can be called at breakable points in the task.
        """
        if not self.running or self.terminated:
            minescript.echo("[TASK] Detected pause or termination signal.")
            return True
        gui_name = minescript.screen_name()
        if gui_name is not None:
            minescript.echo(f"[TASK] GUI {gui_name} is open, pausing task...")
            self.running = False
            return True
        return False
    
    def _sleep_until_complete(self, duration: float) -> bool:
        """
        Sleep in small increments, checking for interrupts.
        Returns True if the full duration elapsed without interruption,
        or False if an interrupt was detected before the timer expired.
        """
        end_time = time.perf_counter() + float(duration)
        while time.perf_counter() < end_time:
            if self._check_interrupt():
                return False
            time.sleep(0.02) # Minimum sleep slice on Windows is around 15-20ms
        return True
    
    def task(self) -> None:
        """
        Task that runs a loop with breakable points to handle GUI interrupts.
        """
        for i in range(10):
            minescript.echo(f"[TASK] Executing example task {i}...")
            # Sleep in an interruptible way
            # If the sleep was interrupted, exit the task early.
            if not self._sleep_until_complete(1):
                return
        
        # self.running = False  # Stop after completing the cycle

if __name__ == "__main__":
    ctrl = GUIInterruptController()
    ctrl.start()
