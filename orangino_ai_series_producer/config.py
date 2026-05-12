"""
config.py — Loads environment variables from .env and exposes typed config values.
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


# Output
OUTPUT_DIR: str = _str("OUTPUT_DIR", "outputs")
STORY_JSON: str = _str("STORY_JSON", "orangino_full_conversational_story.json")

# Timing
SCENES_PER_EPISODE: int = _int("SCENES_PER_EPISODE", 8)
SCENE_DURATION_SECONDS: int = _int("SCENE_DURATION_SECONDS", 6)
EPISODE_DURATION_SECONDS: int = SCENES_PER_EPISODE * SCENE_DURATION_SECONDS

# Video
TARGET_WIDTH: int = _int("TARGET_WIDTH", 1080)
TARGET_HEIGHT: int = _int("TARGET_HEIGHT", 1920)
FPS: int = _int("FPS", 30)

# Image API
IMAGE_API_ENDPOINT: str = _str("IMAGE_API_ENDPOINT")
IMAGE_API_KEY: str = _str("IMAGE_API_KEY")

# Video API
VIDEO_API_ENDPOINT: str = _str("VIDEO_API_ENDPOINT")
VIDEO_API_KEY: str = _str("VIDEO_API_KEY")

# TTS
TTS_PROVIDER: str = _str("TTS_PROVIDER", "none")  # none | azure
AZURE_SPEECH_KEY: str = _str("AZURE_SPEECH_KEY")
AZURE_SPEECH_REGION: str = _str("AZURE_SPEECH_REGION")

# LLM (optional, for future enrichment)
LLM_API_ENDPOINT: str = _str("LLM_API_ENDPOINT")
LLM_API_KEY: str = _str("LLM_API_KEY")
LLM_MODEL: str = _str("LLM_MODEL", "gpt-4o")

# Subtitle style
SUBTITLE_FONT_SIZE: int = _int("SUBTITLE_FONT_SIZE", 48)
SUBTITLE_FONT_COLOR: str = _str("SUBTITLE_FONT_COLOR", "&H00FFFFFF&")
SUBTITLE_OUTLINE_COLOR: str = _str("SUBTITLE_OUTLINE_COLOR", "&H00000000&")
