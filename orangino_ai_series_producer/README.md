# Orangino AI Series Producer

Automated pipeline that reads `orangino_full_conversational_story.json` and generates a fully rendered animated episode video for each of the 14 episodes.

## What it produces

For each episode (`episode_01` … `episode_14`):

```
outputs/
└── episode_01/
    ├── episode_plan.json          ← episode metadata from JSON
    ├── scene_01/
    │   ├── image.png              ← scene image (placeholder or real)
    │   ├── raw_video.mp4          ← animated video (zoom or real)
    │   ├── dialogue.mp3           ← spoken dialogue (silent or Azure TTS)
    │   ├── subtitle.ass           ← ASS subtitle file (Arabic Darija)
    │   └── scene_final.mp4        ← video + audio + burned subtitles
    ├── scene_02/ … scene_08/
    └── orangino_s1_episode_01_final.mp4   ← 48-second episode (1080×1920)
```

## Quick start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

FFmpeg must be installed and on PATH:
```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt install ffmpeg

# Windows — download from https://ffmpeg.org/download.html
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env — at minimum set OUTPUT_DIR (defaults to "outputs")
```

### 3. Run in dry-run mode (no API keys required)

```bash
# Single episode
python main.py --episode 1 --dry-run

# All 14 episodes
python main.py --all --dry-run
```

Dry-run produces:
- **Images** — Pillow-generated 1080×1920 gradient placeholders with scene info
- **Videos** — FFmpeg Ken-Burns zoom from the placeholder image
- **Audio** — Silent MP3 (with a printed warning)
- **Subtitles** — Real ASS subtitle file with Darija Arabic text

### 4. Run in real mode (requires API keys)

Fill in your `.env`:

```env
IMAGE_API_ENDPOINT=https://your-image-api/generate
IMAGE_API_KEY=sk-...

VIDEO_API_ENDPOINT=https://your-video-api/animate
VIDEO_API_KEY=sk-...

TTS_PROVIDER=azure
AZURE_SPEECH_KEY=your-azure-key
AZURE_SPEECH_REGION=eastus
```

Then run:

```bash
python main.py --episode 1
python main.py --all
```

## Commands

| Command | Description |
|---|---|
| `python main.py --episode 1 --dry-run` | Episode 1, placeholder media |
| `python main.py --all --dry-run` | All 14 episodes, placeholder media |
| `python main.py --episode 1` | Episode 1, real APIs |
| `python main.py --all` | All 14 episodes, real APIs |

## Architecture

| File | Role |
|---|---|
| `main.py` | CLI entry point, orchestrates the pipeline |
| `config.py` | Loads `.env`, exposes typed config constants |
| `image_client.py` | Generates scene images (Pillow DRY / API REAL) |
| `video_client.py` | Generates raw scene videos (FFmpeg zoom DRY / API REAL) |
| `tts_client.py` | Generates dialogue audio (silent DRY / Azure REAL) |
| `renderer.py` | Burns ASS subtitles, muxes audio, concatenates episode |
| `llm_client.py` | Optional LLM adapter for future prompt enrichment |
| `utils.py` | Logging, path helpers, subprocess runner |

## Series format

- **14 episodes**, each 48 seconds
- **8 scenes per episode**, each 6 seconds
- **1080×1920** vertical (TikTok/Reels format)
- **H.264 + AAC**, MP4 container
- **Arabic Darija subtitles** burned into video (ASS format)
- No narrator — every scene is character dialogue only

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `OUTPUT_DIR` | `outputs` | Root output directory |
| `STORY_JSON` | `orangino_full_conversational_story.json` | Source story file |
| `SCENES_PER_EPISODE` | `8` | Scenes per episode |
| `SCENE_DURATION_SECONDS` | `6` | Duration of each scene |
| `TARGET_WIDTH` | `1080` | Video width (px) |
| `TARGET_HEIGHT` | `1920` | Video height (px) |
| `FPS` | `30` | Frames per second |
| `IMAGE_API_ENDPOINT` | — | Image generation API URL |
| `IMAGE_API_KEY` | — | Image API key |
| `VIDEO_API_ENDPOINT` | — | Video generation API URL |
| `VIDEO_API_KEY` | — | Video API key |
| `TTS_PROVIDER` | `none` | `none` or `azure` |
| `AZURE_SPEECH_KEY` | — | Azure Speech key |
| `AZURE_SPEECH_REGION` | — | Azure Speech region |

## Notes

- The story JSON is the **single source of truth**. Scenes are not rewritten by the pipeline.
- In dry-run mode, no API calls are made — Pillow and FFmpeg do all the work locally.
- If TTS is missing or `TTS_PROVIDER=none`, a silent audio track is used and a warning is printed.
- Errors are never silently hidden — any failure raises an exception with a clear message.
