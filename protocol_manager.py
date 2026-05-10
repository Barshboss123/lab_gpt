import os
import yaml
from typing import Optional
from config import PROTOCOLS_DIR


class Step:
    def __init__(self, data: dict):
        self.number: int = data.get("step", 0)
        self.title: str = data.get("title", "")
        self.instruction: str = str(data.get("instruction", "")).strip()
        self.notes: str = str(data.get("notes", "")).strip()
        self.timer_minutes: Optional[float] = data.get("timer_minutes")

    def to_speech(self) -> str:
        parts = [f"Step {self.number}: {self.title}.", self.instruction]
        if self.notes:
            parts.append(f"Note: {self.notes}")
        if self.timer_minutes:
            parts.append(
                f"This step requires a {self.timer_minutes:.0f} minute timer."
            )
        return " ".join(parts)


class Protocol:
    def __init__(self, data: dict, fallback_name: str):
        self.name: str = data.get("name", fallback_name)
        self.description: str = data.get("description", "")
        self.steps: list[Step] = [Step(s) for s in data.get("steps", [])]
        self.current_index: int = 0

    @property
    def current_step(self) -> Optional[Step]:
        if 0 <= self.current_index < len(self.steps):
            return self.steps[self.current_index]
        return None

    @property
    def is_complete(self) -> bool:
        return self.current_index >= len(self.steps)

    @property
    def total_steps(self) -> int:
        return len(self.steps)

    def advance(self) -> Optional[Step]:
        if self.current_index < len(self.steps) - 1:
            self.current_index += 1
            return self.current_step
        return None

    def go_back(self) -> Optional[Step]:
        if self.current_index > 0:
            self.current_index -= 1
            return self.current_step
        return None

    def context_summary(self) -> str:
        step = self.current_step
        if not step:
            return f"Protocol '{self.name}' is complete."
        return (
            f"Active protocol: {self.name}. "
            f"Step {step.number} of {self.total_steps} — {step.title}. "
            f"{step.instruction}"
        )


class ProtocolManager:
    def __init__(self):
        self._protocols: dict[str, Protocol] = {}
        self.active: Optional[Protocol] = None
        self._discover()

    def _discover(self):
        if not os.path.exists(PROTOCOLS_DIR):
            return
        for fname in sorted(os.listdir(PROTOCOLS_DIR)):
            if not (fname.endswith(".yaml") or fname.endswith(".yml")):
                continue
            path = os.path.join(PROTOCOLS_DIR, fname)
            try:
                with open(path) as f:
                    data = yaml.safe_load(f)
                fallback = fname.rsplit(".", 1)[0].replace("_", " ")
                proto = Protocol(data, fallback)
                self._protocols[proto.name.lower()] = proto
            except Exception as exc:
                print(f"Warning: could not load {fname}: {exc}")

    def available_names(self) -> list[str]:
        return [p.name for p in self._protocols.values()]

    def load(self, query: str) -> Optional[Protocol]:
        q = query.lower().strip()
        # Exact match
        if q in self._protocols:
            return self._activate(self._protocols[q])
        # Substring match
        for key, proto in self._protocols.items():
            if q in key or key in q:
                return self._activate(proto)
        # Word overlap match
        query_words = set(q.split())
        best, best_score = None, 0
        for key, proto in self._protocols.items():
            score = len(query_words & set(key.split()))
            if score > best_score:
                best, best_score = proto, score
        if best and best_score > 0:
            return self._activate(best)
        return None

    def _activate(self, proto: Protocol) -> Protocol:
        proto.current_index = 0
        self.active = proto
        return proto
