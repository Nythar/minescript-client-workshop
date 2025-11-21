from lib.base_controller import BaseController
import time
import minescript # must be imported last to avoid errors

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
