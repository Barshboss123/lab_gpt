from typing import Optional
from google import genai
from google.genai import types
from config import GEMINI_API_KEY, MODEL, MAX_HISTORY_TURNS

SYSTEM_PROMPT = """You are LabGPT, an AI voice assistant built for wet lab researchers. \
You help scientists follow experimental protocols step by step, set timers, answer questions \
about lab techniques and troubleshooting, and keep track of where they are in a procedure.

Guidelines:
- Keep every response concise and easy to understand when read aloud — no markdown, \
no bullet points, no special characters.
- If a protocol is active, use that context when answering questions.
- For safety-critical steps (e.g., working with hazardous reagents), remind the user to \
follow institutional safety guidelines.
- When you don't know something specific to the user's lab (e.g., exact concentrations \
for their protocol), say so clearly and suggest they consult their written SOP.
- Spell out numbers and units in a way that sounds natural when spoken (e.g., "37 degrees \
Celsius", "5 microliters", "two minutes").
"""


class LabAssistant:
    def __init__(self):
        self._client = genai.Client(api_key=GEMINI_API_KEY)
        self._history: list[types.Content] = []
        self._protocol_context: Optional[str] = None

    def set_protocol_context(self, context: Optional[str]):
        self._protocol_context = context

    def clear_history(self):
        self._history = []

    def ask(self, question: str) -> str:
        self._history.append(
            types.Content(role="user", parts=[types.Part(text=question)])
        )

        system_instruction = SYSTEM_PROMPT
        if self._protocol_context:
            system_instruction += f"\n\nCurrent protocol context: {self._protocol_context}"

        try:
            response = self._client.models.generate_content(
                model=MODEL,
                contents=self._history,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    max_output_tokens=1024,
                ),
            )
            reply = response.text or "I'm sorry, I couldn't generate a response."
        except Exception as exc:
            reply = f"API error: {exc}"

        self._history.append(
            types.Content(role="model", parts=[types.Part(text=reply)])
        )
        self._trim_history()
        return reply

    def _trim_history(self):
        max_messages = MAX_HISTORY_TURNS * 2
        if len(self._history) > max_messages:
            self._history = self._history[-max_messages:]
