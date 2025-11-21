import yaml
import os
import sys
from typing import Tuple, Dict, Any

CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from lib.base_controller import BaseController

import minescript # must be imported last to avoid errors

class ReadYAMLController(BaseController):
    """
    Read a YAML configuration file and print its contents.
    Accepts coordinate in either sequence form `[x, y, z]` or mapping
    form `{x: val, y: val, z: val}`.
    """
    def __init__(self, config_path: str = "config.yaml") -> None:
        super().__init__(debug=True)
        self.config_path = os.path.join(CURRENT_DIR, config_path)

    def _read_yaml(self) -> Dict[str, Any]:
        with open(self.config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        return config

    def _parse_coord(self, node: Any) -> Tuple[float, float, float]:
        """
        Parse a coordinate from a YAML node.
        Accepts either a list/tuple [x, y, z] or a dict {x: val, y: val, z: val}.
        Returns a tuple (x, y, z) of floats.
        """
        if isinstance(node, (list, tuple)):
            x, y, z = node[:3]
            return (float(x), float(y), float(z))
        if isinstance(node, dict):
            return (float(node['x']), float(node['y']), float(node['z']))
        raise ValueError("Invalid coord format")

    def task(self) -> None:
        minescript.echo("[TASK] Reading coordinate from YAML file...")
        config = self._read_yaml()
        try:
            coord = self._parse_coord(config['coordinate'])
            minescript.echo(f"[TASK] Coordinates: x={coord[0]:.4f}, y={coord[1]:.4f}, z={coord[2]:.4f}")
        except ValueError:
            minescript.echo("[TASK] Invalid coordinate format in YAML file.")
 
        self.running = False  # Stop after one read

if __name__ == "__main__":
    ctrl = ReadYAMLController()
    ctrl.start()
