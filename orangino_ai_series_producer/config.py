"""
config.py — All environment configuration.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent / ".env", override=False)


def _int(key: str, default: int) -> int:
    try:
        return int(os.environ[key])
    except (KeyError, ValueError):
        return default


def _str(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


# ── Output ─────────────────────────────────────────────────────────────────
OUTPUT_DIR:  str = _str("OUTPUT_DIR", "outputs")
STORY_JSON:  str = _str("STORY_JSON", "orangino_full_conversational_story.json")

# ── Timing ─────────────────────────────────────────────────────────────────
SCENES_PER_EPISODE:    int = _int("SCENES_PER_EPISODE", 8)
SCENE_DURATION_SECONDS: int = _int("SCENE_DURATION_SECONDS", 6)

# ── Video output ────────────────────────────────────────────────────────────
TARGET_WIDTH:  int = _int("TARGET_WIDTH", 1080)
TARGET_HEIGHT: int = _int("TARGET_HEIGHT", 1920)
FPS:           int = _int("FPS", 30)

# ── Image generation ────────────────────────────────────────────────────────
# IMAGE_PROVIDER: pollinations (free, no key) | gemini | custom
IMAGE_PROVIDER:      str = _str("IMAGE_PROVIDER", "pollinations")
IMAGE_API_ENDPOINT:  str = _str("IMAGE_API_ENDPOINT")
IMAGE_API_KEY:       str = _str("IMAGE_API_KEY")

# Google Gemini / Imagen 3
GOOGLE_API_KEY:      str = _str("GOOGLE_API_KEY")
GEMINI_IMAGE_MODEL:  str = _str("GEMINI_IMAGE_MODEL", "imagen-3.0-generate-002")

# ── AI Video generation ─────────────────────────────────────────────────────
# VIDEO_PROVIDER controls real AI animation (characters moving):
#   none      → FFmpeg zoom only (no real animation — placeholder)
#   kling     → Kling AI image-to-video  (klingai.com  — free credits on signup)
#   runway    → Runway Gen-3 Alpha       (runwayml.com — free credits on signup)
#   minimax   → Minimax Hailuo           (minimaxi.com — free credits on signup)
#   custom    → Any OpenAI-compatible video API (set VIDEO_API_ENDPOINT)
VIDEO_PROVIDER:      str = _str("VIDEO_PROVIDER", "none")
KLING_API_KEY:       str = _str("KLING_API_KEY")       # from klingai.com developer console
RUNWAY_API_KEY:      str = _str("RUNWAY_API_KEY")       # from runwayml.com
MINIMAX_API_KEY:     str = _str("MINIMAX_API_KEY")      # from minimaxi.com
MINIMAX_GROUP_ID:    str = _str("MINIMAX_GROUP_ID")
VIDEO_API_ENDPOINT:  str = _str("VIDEO_API_ENDPOINT")   # for VIDEO_PROVIDER=custom
VIDEO_API_KEY:       str = _str("VIDEO_API_KEY")

# ── TTS ─────────────────────────────────────────────────────────────────────
TTS_PROVIDER:      str = _str("TTS_PROVIDER", "none")   # none | azure
AZURE_SPEECH_KEY:  str = _str("AZURE_SPEECH_KEY")
AZURE_SPEECH_REGION: str = _str("AZURE_SPEECH_REGION")

# ── LLM (optional future use) ───────────────────────────────────────────────
LLM_API_ENDPOINT: str = _str("LLM_API_ENDPOINT")
LLM_API_KEY:      str = _str("LLM_API_KEY")
LLM_MODEL:        str = _str("LLM_MODEL", "gpt-4o")

# ── Subtitle ────────────────────────────────────────────────────────────────
SUBTITLE_FONT_SIZE: int = _int("SUBTITLE_FONT_SIZE", 52)
