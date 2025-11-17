from pynput import keyboard, mouse
import threading
import time
import minescript # must be imported last to avoid errors


class BaseController:
    """
    Base class providing a structured workflow for MineScript-driven automation.

    This controller manages:
    - PLAY / PAUSE switching using a designated action key
    - TERMINATE functionality using a designated terminate key
    - Automatic cleanup of in-game key states when pausing or terminating
    - Extensible task logic by overriding `task()` in child classes
    """

    def __init__(self, *, debug: bool = True):
        self.action_key = keyboard.Key.page_up
        self.terminate_key = keyboard.Key.page_down
        self._debug = debug

        self.running = False
        self.terminated = False
        self.lock = threading.Lock()

        self.worker_thread = None

    def _start_listeners(self):
        """Start global keyboard and mouse listeners"""
        try:
            self._kb_listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
            self._kb_listener.start()
            self._mouse_listener = mouse.Listener(on_click=self._on_click)
            self._mouse_listener.start()
        except Exception:
            minescript.echo('[INIT] failed to start input listener')
            self.terminated = True

    def _on_press(self, key):
        if key == self.action_key:
            self._toggle_run_state()
        elif key == self.terminate_key:
            self._terminate_program()

    def _on_release(self, key):
        return
    
    def _on_click(self, x, y, button, pressed):
        return
    
    def _toggle_run_state(self):
        """Toggle between PLAY and PAUSE."""
        with self.lock:
            if self.running:
                minescript.echo("[STATE] Switching to PAUSE mode...")
                self.running = False
                # Wait for task to actually stop
                if self.worker_thread and self.worker_thread.is_alive():
                    self.worker_thread.join(timeout=5) # wait up to 5 seconds
            else:
                minescript.echo("[STATE] Switching to PLAY mode...")
                self.running = True
                self._start_task_thread()

    def _terminate_program(self):
        """Mark the program as terminated."""
        with self.lock:
            minescript.echo("[STATE] Program TERMINATED by user.")
            self.terminated = True
            self.running = False

    def _cleanup_actions(self):
        """Cleanup actions when pausing or terminating."""
        # Release all movement keys
        minescript.player_press_attack(False)
        minescript.player_press_forward(False)
        minescript.player_press_backward(False)
        minescript.player_press_left(False)
        minescript.player_press_right(False)
        minescript.player_press_jump(False)
        if self._debug:
            minescript.echo('[CLEANUP] All actions stopped')

    def start(self):
        """
        Entry point of the controller.

        Initializes listeners and enters a monitoring loop that keeps the
        script alive until a terminate command is received.
        """
        minescript.echo("[INIT] Controller initialized in pause mode")
        self._start_listeners()

        while not self.terminated:
            time.sleep(0.5)
        
        # Final cleanup after termination
        self._cleanup_actions()
        minescript.echo("[EXIT] Script fully terminated.")

    def task(self):
        """
        Override this method in child classes.
        Defines a single cycle of work performed during PLAY mode.
        """
        raise NotImplementedError("Child class must implement task()")

    def _start_task_thread(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return  # already running
        
        self.worker_thread = threading.Thread(target=self._task_loop, daemon=True)
        self.worker_thread.start()

    def _task_loop(self):
        if self._debug:
            minescript.echo("[TASK] Worker thread started.")
        while self.running and not self.terminated:
            self.task()

        # When task stops by itself (by setting running to False), do cleanup
        if not self.running and not self.terminated:
            self._cleanup_actions()
        
        if self._debug:
            minescript.echo("[TASK] Worker thread stopped.")

class ExampleController(BaseController):
    def task(self):
        """
        Example task implementation.
        
        Performs a simple 10-step loop with breakable points.
        """
        for i in range(10):
            minescript.echo(f"[TASK] Executing example task {i}...")
            time.sleep(1)  # Simulate work

            # Breakable point to check running/terminated state
            if not self.running or self.terminated:
                minescript.echo("[TASK] Task interrupted at breakable point.")
                return
            
        # self.running = False  # Option to pause after completing the cycle
        

if __name__ == "__main__":
    ctrl = ExampleController()
    ctrl.start()
