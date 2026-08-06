import os

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = "gemini-2.5-flash"

# Speech settings
TTS_RATE = 155          # words per minute
TTS_VOLUME = 0.9
LISTEN_TIMEOUT = 8      # seconds to wait for speech to start
PHRASE_TIME_LIMIT = 25  # max seconds per spoken phrase

# Conversation
MAX_HISTORY_TURNS = 8   # number of back-and-forth exchanges to keep

# Paths
PROTOCOLS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "protocols")
