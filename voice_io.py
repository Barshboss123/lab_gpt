import sys
import threading

try:
    import pyttsx3
    _PYTTSX3_AVAILABLE = True
except ImportError:
    _PYTTSX3_AVAILABLE = False

try:
    import speech_recognition as sr
    _SR_AVAILABLE = True
except ImportError:
    _SR_AVAILABLE = False

from config import TTS_RATE, TTS_VOLUME, LISTEN_TIMEOUT, PHRASE_TIME_LIMIT


class VoiceIO:
    def __init__(self, text_mode: bool = False):
        self.text_mode = text_mode
        self._tts_engine = None
        self._recognizer = None
        self._microphone = None
        self._tts_lock = threading.Lock()

        if not self.text_mode:
            self._init_tts()
            self._init_mic()

    def _init_tts(self):
        if not _PYTTSX3_AVAILABLE:
            print("[TTS unavailable — output will be text only]")
            return
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", TTS_RATE)
            engine.setProperty("volume", TTS_VOLUME)
            self._tts_engine = engine
        except Exception as exc:
            print(f"[TTS init failed: {exc} — output will be text only]")

    def _init_mic(self):
        if not _SR_AVAILABLE:
            print("[SpeechRecognition unavailable — switching to text input]")
            self.text_mode = True
            return
        try:
            self._recognizer = sr.Recognizer()
            self._microphone = sr.Microphone()
            # Quick test open to detect missing hardware early
            with self._microphone:
                pass
        except (OSError, AttributeError, Exception) as exc:
            print(f"[Microphone unavailable: {exc} — switching to text input]")
            self.text_mode = True
            self._recognizer = None
            self._microphone = None

    def speak(self, text: str):
        print(f"Assistant: {text}")
        if self._tts_engine is None:
            return
        with self._tts_lock:
            try:
                self._tts_engine.say(text)
                self._tts_engine.runAndWait()
            except Exception as exc:
                print(f"[TTS error: {exc}]")

    def listen(self) -> str | None:
        if self.text_mode:
            return self._listen_text()
        return self._listen_voice()

    def _listen_text(self) -> str | None:
        try:
            raw = input("You: ").strip()
            return raw if raw else None
        except (EOFError, KeyboardInterrupt):
            return None

    def _listen_voice(self) -> str | None:
        print("Listening…")
        try:
            with self._microphone as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=0.3)
                audio = self._recognizer.listen(
                    source,
                    timeout=LISTEN_TIMEOUT,
                    phrase_time_limit=PHRASE_TIME_LIMIT,
                )
            text = self._recognizer.recognize_google(audio)
            print(f"You: {text}")
            return text
        except sr.WaitTimeoutError:
            return None
        except sr.UnknownValueError:
            self.speak("Sorry, I didn't catch that.")
            return None
        except sr.RequestError as exc:
            print(f"[STT service error: {exc}]")
            self.speak("Speech recognition is unavailable right now.")
            return None
        except Exception as exc:
            print(f"[Listen error: {exc}]")
            return None
