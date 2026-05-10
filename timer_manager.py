import threading
import time
from datetime import datetime, timedelta
from typing import Callable, Optional


class TimerManager:
    def __init__(self, on_complete: Optional[Callable[[str], None]] = None):
        self._timers: dict[str, dict] = {}
        self._default_callback = on_complete
        self._lock = threading.Lock()

    def start(self, name: str, minutes: float, on_complete: Optional[Callable] = None):
        """Start a named timer. Replaces any existing timer with the same name."""
        with self._lock:
            if name in self._timers:
                self._timers[name]["cancelled"] = True

            end_time = datetime.now() + timedelta(minutes=minutes)
            timer_info = {
                "end_time": end_time,
                "minutes": minutes,
                "cancelled": False,
                "completed": False,
                "callback": on_complete or self._default_callback,
            }
            self._timers[name] = timer_info

        thread = threading.Thread(
            target=self._run_timer,
            args=(name, timer_info),
            daemon=True,
        )
        thread.start()

    def _run_timer(self, name: str, timer_info: dict):
        while True:
            remaining = (timer_info["end_time"] - datetime.now()).total_seconds()
            if remaining <= 0 or timer_info["cancelled"]:
                break
            time.sleep(min(1.0, remaining))

        if not timer_info["cancelled"]:
            timer_info["completed"] = True
            if timer_info["callback"]:
                timer_info["callback"](name)

    def cancel(self, name: str) -> bool:
        with self._lock:
            if name in self._timers:
                self._timers[name]["cancelled"] = True
                return True
            return False

    def cancel_all(self):
        with self._lock:
            for t in self._timers.values():
                t["cancelled"] = True
            self._timers.clear()

    def get_remaining_seconds(self, name: str) -> Optional[float]:
        with self._lock:
            timer = self._timers.get(name)
            if not timer or timer["cancelled"] or timer["completed"]:
                return None
            remaining = (timer["end_time"] - datetime.now()).total_seconds()
            return max(0.0, remaining)

    def list_active(self) -> dict[str, float]:
        """Return {name: remaining_seconds} for all running timers."""
        with self._lock:
            result = {}
            for name, timer in self._timers.items():
                if timer["cancelled"] or timer["completed"]:
                    continue
                remaining = (timer["end_time"] - datetime.now()).total_seconds()
                if remaining > 0:
                    result[name] = remaining
            return result
