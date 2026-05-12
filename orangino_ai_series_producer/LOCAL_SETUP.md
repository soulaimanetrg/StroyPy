# Orangino AI Series Producer — Local Setup Guide

This guide shows you how to install and run the pipeline on your own computer (Windows, macOS, or Linux).

---

## What you need before you start

| Tool | Minimum version | How to check |
|---|---|---|
| Python | 3.10 or newer | `python3 --version` |
| pip | any recent | `pip3 --version` |
| FFmpeg | 5.x or newer | `ffmpeg -version` |
| Git | any | `git --version` |

---

## Step 1 — Get the project files

Download or clone the project to your computer:

```bash
git clone <your-repo-url>
cd <project-folder>
```

Or download the ZIP from Replit → **⋮ menu → Download as ZIP** → unzip it on your computer.

---

## Step 2 — Install FFmpeg

FFmpeg does all the video work. Install it once for your system.

### macOS
```bash
brew install ffmpeg
```
> Don't have Homebrew? Install it first: https://brew.sh

### Ubuntu / Debian Linux
```bash
sudo apt update && sudo apt install -y ffmpeg
```

### Windows
1. Download the latest build from https://ffmpeg.org/download.html → Windows → **ffmpeg-release-essentials.zip**
2. Unzip it somewhere (e.g. `C:\ffmpeg`)
3. Add `C:\ffmpeg\bin` to your **System PATH**
   - Search → "Environment Variables" → Path → Edit → New → paste the path → OK
4. Open a new terminal and check: `ffmpeg -version`

---

## Step 3 — Install Python

### macOS / Linux
Most systems already have Python 3. Check with:
```bash
python3 --version
```
If it's below 3.10, install a newer version:
- macOS: `brew install python@3.12`
- Ubuntu: `sudo apt install python3.12 python3.12-pip`

### Windows
Download from https://www.python.org/downloads/ — choose **Python 3.12**
During install, check the box **"Add Python to PATH"**.

---

## Step 4 — Install Python dependencies

Go into the project folder and run:

```bash
cd orangino_ai_series_producer
pip3 install -r requirements.txt
```

On Windows with Python Launcher:
```bash
py -m pip install -r requirements.txt
```

This installs:
- **Pillow** — for dry-run placeholder images
- **requests** — for real API calls
- **python-dotenv** — for reading your `.env` config file

> If you plan to use Azure text-to-speech, also run:
> ```bash
> pip3 install azure-cognitiveservices-speech
> ```

---

## Step 5 — Create your `.env` file

Copy the example config file:

```bash
# macOS / Linux
cp .env.example .env

# Windows (Command Prompt)
copy .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

Open `.env` in any text editor. The defaults work for dry-run with no changes:

```env
OUTPUT_DIR=outputs
SCENES_PER_EPISODE=8
SCENE_DURATION_SECONDS=6
TARGET_WIDTH=1080
TARGET_HEIGHT=1920
FPS=30

# Leave these blank for dry-run:
IMAGE_API_ENDPOINT=
IMAGE_API_KEY=
VIDEO_API_ENDPOINT=
VIDEO_API_KEY=

TTS_PROVIDER=none
AZURE_SPEECH_KEY=
AZURE_SPEECH_REGION=
```

---

## Step 6 — Run in dry-run mode (no API keys needed)

Dry-run uses Pillow placeholder images and FFmpeg zoom animations.
No internet connection or API keys required.

```bash
# Make sure you are inside the project folder
cd orangino_ai_series_producer

# Produce episode 1 only
python3 main.py --episode 1 --dry-run

# Produce all 14 episodes
python3 main.py --all --dry-run
```

On Windows:
```bash
py main.py --episode 1 --dry-run
```

You will see logs like:
```
[INFO] Loaded story: orangino_full_conversational_story.json
[INFO] DRY-RUN MODE — placeholder images and FFmpeg zoom videos will be used.
[WARNING] TTS_PROVIDER=none — all audio will be silent.
[INFO] ══ Episode 01: الهروب من الدار ══════════════════
[INFO] Saved placeholder image: outputs/episode_01/scene_01/image.png
...
[INFO] ✓ Episode 01 complete → outputs/episode_01/orangino_s1_episode_01_final.mp4
```

---

## Where are the output files?

After running, find everything inside the `outputs/` folder:

```
orangino_ai_series_producer/
└── outputs/
    └── episode_01/
        ├── episode_plan.json          ← scene metadata
        ├── scene_01/
        │   ├── image.png              ← placeholder frame (1080×1920)
        │   ├── raw_video.mp4          ← 6-second zoom video
        │   ├── dialogue.mp3           ← audio (silent in dry-run)
        │   ├── subtitle.ass           ← Arabic Darija subtitle file
        │   └── scene_final.mp4        ← final scene with subtitles + audio
        ├── scene_02/ … scene_08/
        └── orangino_s1_episode_01_final.mp4   ← 48-second full episode
```

---

## Step 7 — Run in real mode (requires API keys)

Fill in your `.env` file with real API credentials:

```env
IMAGE_API_ENDPOINT=https://your-image-api.com/generate
IMAGE_API_KEY=your-image-api-key

VIDEO_API_ENDPOINT=https://your-video-api.com/animate
VIDEO_API_KEY=your-video-api-key

TTS_PROVIDER=azure
AZURE_SPEECH_KEY=your-azure-speech-key
AZURE_SPEECH_REGION=eastus
```

Then run without `--dry-run`:
```bash
python3 main.py --episode 1
python3 main.py --all
```

---

## Command reference

| Command | What it does |
|---|---|
| `python3 main.py --episode 1 --dry-run` | Produce episode 1 with placeholder media |
| `python3 main.py --episode 5 --dry-run` | Produce episode 5 with placeholder media |
| `python3 main.py --all --dry-run` | Produce all 14 episodes with placeholder media |
| `python3 main.py --episode 1` | Produce episode 1 with real APIs |
| `python3 main.py --all` | Produce all 14 episodes with real APIs |
| `python3 main.py --help` | Show all available options |

---

## Troubleshooting

### `ffmpeg: command not found`
FFmpeg is not on your PATH. Reinstall it and make sure the `bin` folder is in your system PATH, then open a new terminal window.

### `pip3: command not found`
Try `pip` instead of `pip3`, or use `python3 -m pip install -r requirements.txt`.

### `ModuleNotFoundError: No module named 'PIL'`
Run: `pip3 install Pillow`

### `ModuleNotFoundError: No module named 'dotenv'`
Run: `pip3 install python-dotenv`

### `FileNotFoundError: Story JSON not found`
Make sure you are running `python3 main.py` from inside the `orangino_ai_series_producer/` folder, or that `orangino_full_conversational_story.json` exists in that folder.

### Output video has no sound
This is expected in dry-run mode with `TTS_PROVIDER=none`. To get real voice audio, set `TTS_PROVIDER=azure` and provide your Azure Speech keys.

### `EnvironmentError: IMAGE_API_ENDPOINT and IMAGE_API_KEY must be set`
You forgot to use `--dry-run`, or your `.env` file has no API keys set. Add `--dry-run` to your command or fill in the API credentials.

---

## Quick-start summary (copy-paste)

```bash
# 1. Enter the project folder
cd orangino_ai_series_producer

# 2. Install dependencies
pip3 install -r requirements.txt

# 3. Create config file
cp .env.example .env

# 4. Run episode 1 in dry-run (no API keys needed)
python3 main.py --episode 1 --dry-run

# 5. Watch the output appear in:
#    outputs/episode_01/orangino_s1_episode_01_final.mp4
```
