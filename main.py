#!/usr/bin/env python3
import argparse
import re
import signal
import sys
from typing import Optional

from assistant import LabAssistant
from protocol_manager import ProtocolManager
from timer_manager import TimerManager
from voice_io import VoiceIO


HELP_TEXT = (
    "Commands you can say: "
    "start protocol [name], list protocols, next step, previous step, "
    "repeat step, start timer for X minutes, timer status, cancel timer, "
    "clear history, help, exit."
)


class LabVoiceAssistant:
    def __init__(self, text_mode: bool = False):
        self._io = VoiceIO(text_mode=text_mode)
        self._assistant = LabAssistant()
        self._protocols = ProtocolManager()
        self._timers = TimerManager(on_complete=self._on_timer_complete)
        self._pending_alerts: list[str] = []
        self._running = False

        signal.signal(signal.SIGINT, self._handle_sigint)

    def run(self):
        self._running = True
        self._io.speak(
            "LabGPT ready. Say 'help' for available commands, or ask me anything."
        )
        while self._running:
            self._check_timer_alerts()
            user_input = self._io.listen()
            if user_input is None:
                continue
            if not self._handle_command(user_input.lower().strip()):
                response = self._assistant.ask(user_input)
                self._io.speak(response)

    # ------------------------------------------------------------------ #
    # Command dispatcher                                                   #
    # ------------------------------------------------------------------ #

    def _handle_command(self, text: str) -> bool:
        if _matches(text, r"\b(exit|quit|stop|goodbye)\b"):
            self._io.speak("Goodbye. Good luck with your experiment!")
            self._timers.cancel_all()
            self._running = False
            return True

        if _matches(text, r"\bhelp\b"):
            self._io.speak(HELP_TEXT)
            return True

        if _matches(text, r"\blist protocols\b"):
            names = self._protocols.available_names()
            if names:
                self._io.speak("Available protocols: " + ", ".join(names) + ".")
            else:
                self._io.speak("No protocols found in the protocols directory.")
            return True

        if m := re.search(r"start(?:ing)? protocol (.+)", text):
            return self._cmd_load_protocol(m.group(1).strip())

        if _matches(text, r"\b(next step|proceed|continue)\b"):
            return self._cmd_next_step()

        if _matches(text, r"\b(previous step|go back|last step)\b"):
            return self._cmd_prev_step()

        if _matches(text, r"\b(repeat|current step|what('?s| is) (the )?step)\b"):
            return self._cmd_current_step()

        if m := re.search(
            r"(?:set |start )?timer\s+(?:for\s+)?(\d+(?:\.\d+)?)\s*(minute|min|second|sec|hour|hr)s?",
            text,
        ):
            return self._cmd_set_timer(float(m.group(1)), m.group(2))

        if _matches(text, r"\b(timer status|time left|how (much time|long))\b"):
            return self._cmd_timer_status()

        if _matches(text, r"\bcancel timer\b"):
            return self._cmd_cancel_timer(text)

        if _matches(text, r"\bclear history\b"):
            self._assistant.clear_history()
            self._io.speak("Conversation history cleared.")
            return True

        return False

    # ------------------------------------------------------------------ #
    # Command implementations                                              #
    # ------------------------------------------------------------------ #

    def _cmd_load_protocol(self, query: str) -> bool:
        proto = self._protocols.load(query)
        if not proto:
            self._io.speak(
                f"I couldn't find a protocol matching '{query}'. "
                "Say 'list protocols' to see what's available."
            )
            return True
        self._assistant.set_protocol_context(proto.context_summary())
        step = proto.current_step
        self._io.speak(
            f"Loaded {proto.name}. {proto.total_steps} steps total. "
            + (step.to_speech() if step else "Protocol is empty.")
        )
        if step and step.timer_minutes:
            self._start_step_timer(step)
        return True

    def _cmd_next_step(self) -> bool:
        proto = self._protocols.active
        if not proto:
            self._io.speak("No protocol is active. Say 'start protocol' followed by the name.")
            return True
        step = proto.advance()
        if step is None:
            if proto.is_complete:
                self._io.speak(f"You have completed all steps of {proto.name}. Well done!")
                self._assistant.set_protocol_context(None)
            else:
                self._io.speak("You are already on the last step.")
            return True
        self._assistant.set_protocol_context(proto.context_summary())
        self._io.speak(step.to_speech())
        if step.timer_minutes:
            self._start_step_timer(step)
        return True

    def _cmd_prev_step(self) -> bool:
        proto = self._protocols.active
        if not proto:
            self._io.speak("No protocol is active.")
            return True
        step = proto.go_back()
        if step is None:
            self._io.speak("You are already on the first step.")
            return True
        self._assistant.set_protocol_context(proto.context_summary())
        self._io.speak(step.to_speech())
        return True

    def _cmd_current_step(self) -> bool:
        proto = self._protocols.active
        if not proto:
            self._io.speak("No protocol is active.")
            return True
        step = proto.current_step
        if step:
            self._io.speak(step.to_speech())
        else:
            self._io.speak(f"{proto.name} is complete.")
        return True

    def _cmd_set_timer(self, amount: float, unit: str) -> bool:
        if unit.startswith("sec"):
            minutes = amount / 60
            label = f"{amount:.0f} second"
        elif unit.startswith("hour") or unit.startswith("hr"):
            minutes = amount * 60
            label = f"{amount:.0f} hour"
        else:
            minutes = amount
            label = f"{amount:.0f} minute"

        name = "manual"
        self._timers.start(name, minutes)
        self._io.speak(f"Timer set for {label}{'s' if amount != 1 else ''}.")
        return True

    def _cmd_timer_status(self) -> bool:
        active = self._timers.list_active()
        if not active:
            self._io.speak("No active timers.")
            return True
        parts = []
        for name, secs in active.items():
            mins, rem_secs = divmod(int(secs), 60)
            if mins > 0:
                parts.append(f"{name}: {mins} minute{'s' if mins != 1 else ''} {rem_secs} seconds remaining")
            else:
                parts.append(f"{name}: {rem_secs} seconds remaining")
        self._io.speak(". ".join(parts) + ".")
        return True

    def _cmd_cancel_timer(self, text: str) -> bool:
        # Try to extract a specific timer name from the utterance
        active = self._timers.list_active()
        cancelled_any = False
        for name in list(active.keys()):
            if name.lower() in text or len(active) == 1:
                self._timers.cancel(name)
                self._io.speak(f"Timer '{name}' cancelled.")
                cancelled_any = True
                break
        if not cancelled_any:
            self._io.speak("No active timer found to cancel.")
        return True

    # ------------------------------------------------------------------ #
    # Timer helpers                                                        #
    # ------------------------------------------------------------------ #

    def _start_step_timer(self, step):
        name = f"Step {step.number}"
        self._timers.start(name, step.timer_minutes)
        self._io.speak(
            f"Timer started: {step.timer_minutes:.0f} minute{'s' if step.timer_minutes != 1 else ''} for {name}."
        )

    def _on_timer_complete(self, name: str):
        self._pending_alerts.append(name)

    def _check_timer_alerts(self):
        while self._pending_alerts:
            name = self._pending_alerts.pop(0)
            self._io.speak(f"Timer complete: {name}. Please check your sample.")

    # ------------------------------------------------------------------ #
    # Signal handling                                                      #
    # ------------------------------------------------------------------ #

    def _handle_sigint(self, _sig, _frame):
        print("\nInterrupted.")
        self._timers.cancel_all()
        sys.exit(0)


def _matches(text: str, pattern: str) -> bool:
    return bool(re.search(pattern, text))


def main():
    parser = argparse.ArgumentParser(description="LabGPT — voice assistant for wet lab researchers")
    parser.add_argument(
        "--text", "-t",
        action="store_true",
        help="Use keyboard text input instead of microphone",
    )
    args = parser.parse_args()

    assistant = LabVoiceAssistant(text_mode=args.text)
    assistant.run()


if __name__ == "__main__":
    main()
