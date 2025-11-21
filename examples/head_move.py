import math
import time
from typing import Callable, List, Tuple
import os
import sys

CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from lib.base_controller import BaseController

import minescript # must be imported last to avoid errors

class HeadMoveController(BaseController):
    """
    Try move the player head to face a specific coordinate.
    """
    def __init__(self):
        super().__init__(debug=True)
        self.target_coord = (100.0, 64.0, 100.0)  # Example target coordinate

    def _normalize_yaw(self, yaw: float) -> float:
        """Normalize yaw to (-180, 180] degrees."""
        return ((yaw + 180.0) % 360.0) - 180.0
    
    def _normalize_pitch(self, pitch: float) -> float:
        """Normalize pitch to [-90, 90] degrees."""
        return max(-90.0, min(90.0, pitch))
    
    def _shortest_angle_diff(self, target: float, current: float) -> float:
        """Return signed shortest difference (deg) from current to target in (-180,180]."""
        return ((target - current + 180.0) % 360.0) - 180.0
    
    def _directional_angle_diff(self, target: float, current: float, direction: int) -> float:
        """Return signed difference (deg) from current to target in specified direction.

        - `direction` is -1 for counter-clockwise, +1 for clockwise.
        """
        diff = self._shortest_angle_diff(target, current)
        if direction == 0:
            return 0.0
        if direction > 0:
            # clockwise
            return diff if diff >= 0 else diff + 360.0
        else:
            # counter-clockwise
            return diff if diff <= 0 else diff - 360.0

    def _lerp_angle(self, current: float, target: float, alpha: float) -> float:
        """Interpolate current toward target by fraction alpha using shortest path."""
        diff = self._shortest_angle_diff(target, current)
        return current + diff * alpha
    
    def _lerp_directional(self, current: float, target: float, alpha: float, direction: int) -> float:
        """Interpolate current toward target by fraction alpha in specified direction.
        """
        diff = self._directional_angle_diff(target, current, direction)
        return current + diff * alpha

    def _cal_require_angles(self, player_pos, target_pos, keep_pitch=True, ignore_eye_height=True) -> tuple[float, float]:
        """
        Calculate the required yaw and pitch to look at target_pos from player_pos.
        If keep_pitch is True, only yaw is calculated.
        Returns (yaw, pitch) in degrees.
        """
        dx = target_pos[0] - player_pos[0]
        dy = target_pos[1] - player_pos[1] if ignore_eye_height else target_pos[1] - (player_pos[1] + 1.62)
        dz = target_pos[2] - player_pos[2]

        yaw = math.degrees(math.atan2(-dx, dz))

        horizontal_distance = math.sqrt(dx * dx + dz * dz)
        if keep_pitch:
            _, pitch = minescript.player_orientation()
        else:
            pitch = -math.degrees(math.atan2(dy, horizontal_distance))
            pitch = max(-90.0, min(90.0, pitch))
        return self._normalize_yaw(yaw), pitch
    
    def _plan_endpoints(self, current_yaw: float, current_pitch: float, target_yaw: float, target_pitch: float,
                        overshoot_count: int = 2, overshoot_decay: float = 0.5,
                        yaw_overshoot_ratio: float = 0.20, yaw_max_overshoot: float = 35.0,
                        pitch_overshoot_ratio: float = 0.10, pitch_max_overshoot: float = 15.0) -> Tuple[List[Tuple[float,int]], List[Tuple[float,int]]]:
        """
        Produces two lists: `yaw_endpoints` and `pitch_endpoints`. 
        Each list item is a tuple `(angle: float, dir: int)` 
        where `dir` is -1, 0, or +1 and indicates the intended motion direction.
        The planner encodes intended direction to preserve human-like bounce behavior

        - `overshoot_count` controls how many overshoot/rebound points are.
        - `overshoot_decay` controls how quickly overshoot amplitudes decay.
        """

        def _plan_yaw(original: float, target: float, overshoot_ratio: float, max_overshoot: float) -> List[Tuple[float,int]]:
            """Plan yaw endpoints (circular) and return (angle, direction) tuples."""
            delta = self._shortest_angle_diff(target, original)
            if abs(delta) < 1e-4:
                return [(self._normalize_yaw(target), 0)]
            if overshoot_count <= 0:
                return [(self._normalize_yaw(target), 1 if delta > 0 else -1)]
            
            # Build overshoot points
            points: List[Tuple[float,int]] = []
            current_direction = 1 if delta > 0 else -1
            current_overshoot = min(max_overshoot, abs(delta) * overshoot_ratio)
            points.append((self._normalize_yaw(target + current_direction * current_overshoot), current_direction))
            for turn in range(1, overshoot_count):
                current_overshoot *= overshoot_decay
                current_direction *= -1
                points.append((self._normalize_yaw(target + current_direction * current_overshoot), current_direction))
            # final settle at exact target
            current_direction *= -1
            points.append((self._normalize_yaw(target), current_direction))
            return points
            
        def _plan_pitch(current: float, target: float, overshoot_ratio: float, max_overshoot: float) -> List[Tuple[float,int]]:
            """Plan pitch endpoints (clamped) and return (angle, direction) tuples."""
            delta = target - current
            if abs(delta) < 1e-4:
                return [(self._normalize_pitch(target), 0)]
            elif overshoot_count <= 0:
                return [(self._normalize_pitch(target), 1 if delta > 0 else -1)]
            
            # Build overshoot points 
            points: List[Tuple[float,int]] = []
            current_direction = 1 if delta > 0 else -1
            current_overshoot = min(max_overshoot, abs(delta) * overshoot_ratio)
            points.append((self._normalize_pitch(target + current_direction * current_overshoot), current_direction))
            for turn in range(1, overshoot_count):
                current_overshoot *= overshoot_decay
                current_direction *= -1
                points.append((self._normalize_pitch(target + current_direction * current_overshoot), current_direction))
            # final settle at exact target
            current_direction *= -1
            points.append((self._normalize_pitch(target), current_direction))
            return points

        yaw_list = _plan_yaw(current_yaw, target_yaw, yaw_overshoot_ratio, yaw_max_overshoot)
        pitch_list = _plan_pitch(current_pitch, target_pitch, pitch_overshoot_ratio, pitch_max_overshoot)

        return yaw_list, pitch_list

    def _ease_in_out(self, t: float) -> float:
        # Smoothstep (3t^2 - 2t^3)
        return t * t * (3.0 - 2.0 * t)

    def _ease_in_out_logistic(self, t: float, k: float = 7.5, shift: float = 0.59) -> float:
        """Parametric logistic ease-in/out normalized to [0,1].

        - `k` controls steepness (higher = sharper transition).
        - `shift` moves the sigmoid center (0..1). The fitted values from
          recorded human data are roughly `k=7.5, shift=0.59`.

        """
        t = max(0.0, min(1.0, t))
        sig = lambda x: 1.0 / (1.0 + math.exp(-x))
        s0 = sig(-k * shift)
        s1 = sig(k * (1.0 - shift))
        denom = s1 - s0
        if abs(denom) < 1e-12:
            # Degenerate case (very small k) — fallback to linear progress
            return t
        return (sig(k * (t - shift)) - s0) / denom
        
    def _animate_sequence(self, current_yaw: float, current_pitch: float, 
                          yaw_seq: List[Tuple[float,int]], pitch_seq: List[Tuple[float,int]],
                          average_deg_sec: float = 900.0) -> None:
        """
        Animate through sequences of yaw/pitch endpoints tuple (angle, dirction) 
        
        - 'yaw_seq' / 'pitch_seq' are lists of (angle: float, dir: int) tuples.
        - `average_deg_sec` controls the typical angular speed (degrees / second).
        - Recommended range: `90` (slowest) to `1800` (fast) degrees/second.
        - Durations are clamped to [0.02, 2.0] seconds per segment.
        - Minimum time between orientation updates is 0.02s (20 ms).

        """
        # Ensure both sequences have the same number of endpoints
        # by extending the shorter one with its last value.
        max_len = max(len(yaw_seq), len(pitch_seq))
        if len(yaw_seq) < max_len:
            yaw_seq = yaw_seq + [yaw_seq[-1]] * (max_len - len(yaw_seq))
        if len(pitch_seq) < max_len:
            pitch_seq = pitch_seq + [pitch_seq[-1]] * (max_len - len(pitch_seq))

        # Iterate through each segment
        for i in range(max_len):
            target_yaw, yaw_direction = yaw_seq[i]
            target_pitch, pitch_direction = pitch_seq[i]

            # compute duration and steps
            yaw_delta = self._directional_angle_diff(target_yaw, current_yaw, yaw_direction)
            pitch_delta = target_pitch - current_pitch
            duration_yaw = abs(yaw_delta) / average_deg_sec if average_deg_sec > 0 else 2.0
            duration_pitch = abs(pitch_delta) / average_deg_sec if average_deg_sec > 0 else 2.0
            segment_duration = max(0.02, min(2.0, max(duration_yaw, duration_pitch)))
            steps = int(math.ceil(segment_duration / 0.02))
            step_dt = segment_duration / steps

            # animate
            start_yaw = current_yaw
            start_pitch = current_pitch

            for s in range(1, steps + 1):
                if not self.running:
                    return

                t = s / steps
                e = self._ease_in_out_logistic(t)
                # yaw uses directional interpolation
                yaw = self._lerp_directional(start_yaw, target_yaw, e, yaw_direction)
                pitch = start_pitch + pitch_delta * e

                minescript.player_set_orientation(self._normalize_yaw(yaw), self._normalize_pitch(pitch))

                # sleep at least 20ms between updates
                time.sleep(max(0.02, step_dt))

            # ensure exact final orientation for this segment
            minescript.player_set_orientation(self._normalize_yaw(target_yaw), self._normalize_pitch(target_pitch))

            # update current values for next segment
            current_yaw = self._normalize_yaw(target_yaw)
            current_pitch = self._normalize_pitch(target_pitch)

    def task(self) -> None:
        minescript.echo(f"[TASK] Moving head to target coordinate {self.target_coord}")
        player_pos = minescript.player_position()
        current_yaw, current_pitch = minescript.player_orientation()
        target_yaw, target_pitch = self._cal_require_angles(player_pos, self.target_coord,
                                                            keep_pitch=False,
                                                            ignore_eye_height=False)
        yaw_seq, pitch_seq = self._plan_endpoints(current_yaw, current_pitch, 
                                                  target_yaw, target_pitch, overshoot_count=0)
        self._animate_sequence(current_yaw, current_pitch, 
                               yaw_seq, pitch_seq, average_deg_sec=350.0)
        
        self.running = False  # Stop after one move


if __name__ == "__main__":
    ctrl = HeadMoveController()
    ctrl.start()
