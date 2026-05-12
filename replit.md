# Orangino AI Series Producer

A Python pipeline that reads a structured story JSON and generates all 14 episodes of the "Orangino" Moroccan animated series — 8 scenes × 6 seconds = 48-second vertical videos (1080×1920) per episode.

## Run & Operate

```bash
# Dry-run (no API keys needed — uses Pillow + FFmpeg placeholders)
python3 orangino_ai_series_producer/main.py --episode 1 --dry-run
python3 orangino_ai_series_producer/main.py --all --dry-run

# Real mode (requires API keys in .env)
python3 orangino_ai_series_producer/main.py --episode 1
python3 orangino_ai_series_producer/main.py --all
```

## Stack

- Python 3.12
- Pillow — placeholder image generation (dry-run)
- FFmpeg — video encoding, zoom animation, subtitle burning, concat
- python-dotenv — env config
- requests — image/video/TTS API calls
- ASS subtitles — Arabic Darija burned into video

## Where things live

```
orangino_ai_series_producer/
├── orangino_full_conversational_story.json   ← SOURCE OF TRUTH (14 eps, 8 scenes each)
├── ORANGINO_FULL_CONVERSATIONAL_STORY.md      ← Human-readable story
├── main.py        ← CLI entry point
├── config.py      ← All env-based config
├── image_client.py  ← Pillow placeholder OR image API
├── video_client.py  ← FFmpeg zoom OR video API
├── tts_client.py    ← Silent OR Azure TTS
├── renderer.py      ← Subtitle burning, scene mux, episode concat
├── llm_client.py    ← Optional LLM adapter (future use)
├── utils.py         ← Logging, paths, subprocess helpers
├── requirements.txt
├── .env.example
└── outputs/         ← Generated per episode
    └── episode_01/
        ├── episode_plan.json
        ├── scene_01/ … scene_08/
        │   ├── image.png
        │   ├── raw_video.mp4
        │   ├── dialogue.mp3
        │   ├── subtitle.ass
        │   └── scene_final.mp4
        └── orangino_s1_episode_01_final.mp4
```

## Architecture decisions

- JSON is the single source of truth — scenes are never rewritten by the pipeline.
- Dry-run mode is fully self-contained: Pillow draws gradient placeholder frames, FFmpeg animates with Ken-Burns zoom, audio is silent with a printed warning.
- Real mode calls external image/video/TTS APIs via env vars — no keys hardcoded.
- Subtitles are ASS format (supports RTL Arabic) burned by FFmpeg's `subtitles=` filter.
- TTS is pluggable: `TTS_PROVIDER=none` (default) or `TTS_PROVIDER=azure`.

## Product

Automated AI video production pipeline for the Orangino animated series — 14 episodes, Moroccan Darija, anthropomorphic fruit/vegetable characters, 9:16 vertical format for TikTok/Reels.

## Gotchas

- FFmpeg must be on PATH (already installed in this environment).
- Python packages: Pillow, requests, python-dotenv (already installed).
- Copy `.env.example` to `.env` inside the project folder before running real mode.
- Azure TTS requires `pip install azure-cognitiveservices-speech` separately.
