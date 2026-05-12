# Orangino AI Series Producer — Local Setup Guide

This guide shows you how to install and run the pipeline on your own computer (Windows, macOS, or Linux).

---

## The three run modes

| Mode | Command flag | Images | Video | Audio | API key needed? |
|---|---|---|---|---|---|
| **Dry-run** | `--dry-run` | Coloured gradient rectangles | Zoom | Silent | No |
| **Free** | `--free` | Real AI cartoon images (Pollinations.ai) | Ken-Burns zoom | Silent | **No** |
| **Real** | *(no flag)* | Your image API | Your video API | Azure TTS | Yes |

> **Recommendation: use `--free`.**  
> It uses [Pollinations.ai](https://pollinations.ai) — a completely free, no-account AI image service.  
> You get real AI-generated Moroccan cartoon scenes. No credit card, no signup.

---

## What you need before you start

| Tool | Minimum version | How to check |
|---|---|---|
| Python | 3.10 or newer | `python3 --version` |
| pip | any | `pip3 --version` |
| FFmpeg | 5.x or newer | `ffmpeg -version` |
| Internet connection | — | Required for `--free` mode |

---

## Step 1 — Get the project files

```bash
git clone <your-repo-url>
cd orangino_ai_series_producer
```

Or download the ZIP from Replit → **⋮ → Download as ZIP** → unzip → open the `orangino_ai_series_producer` folder.

---

## Step 2 — Install FFmpeg

### macOS
```bash
brew install ffmpeg
```
*(Don't have Homebrew? → https://brew.sh)*

### Ubuntu / Debian
```bash
sudo apt update && sudo apt install -y ffmpeg
```

### Windows
1. Go to https://ffmpeg.org/download.html → Windows → **ffmpeg-release-essentials.zip**
2. Unzip to `C:\ffmpeg`
3. Add `C:\ffmpeg\bin` to your **System PATH**  
   *(Search → "Environment Variables" → Path → Edit → New → paste path → OK)*
4. Open a new terminal and verify: `ffmpeg -version`

---

## Step 3 — Install Python 3.10+

### macOS
```bash
brew install python@3.12
```

### Ubuntu / Debian
```bash
sudo apt install python3.12 python3-pip
```

### Windows
Download from https://www.python.org/downloads/ — Python 3.12.  
During install, check **"Add Python to PATH"**.

---

## Step 4 — Install Python packages

```bash
pip3 install -r requirements.txt
```

On Windows:
```bash
py -m pip install -r requirements.txt
```

This installs:
- **Pillow** — used only for `--dry-run` mode
- **requests** — used for Pollinations.ai and real API calls
- **python-dotenv** — reads `.env` config

---

## Step 5 — Create your `.env` file

```bash
# macOS / Linux
cp .env.example .env

# Windows
copy .env.example .env
```

For `--free` and `--dry-run` modes, **you don't need to change anything** in the `.env` file.  
The defaults work out of the box.

---

## Step 6 — Run the pipeline

### Option A — Free mode (recommended)

Real AI-generated cartoon images, cinematic Ken-Burns zoom, no API key needed.  
Each image takes **30–90 seconds** to generate (Pollinations.ai is a free shared service).  
One full episode (8 scenes) takes roughly **5–12 minutes**.

```bash
# One episode
python3 main.py --episode 1 --free

# All 14 episodes
python3 main.py --all --free
```

### Option B — Dry-run (pipeline test only)

Instant. No network. Produces coloured gradient rectangles — not real images.  
Use this only to check the pipeline is installed correctly.

```bash
python3 main.py --episode 1 --dry-run
```

### Option C — Real APIs (requires paid API keys)

Fill in `.env` with your API credentials, then:

```bash
python3 main.py --episode 1
python3 main.py --all
```

---

## Where are the output files?

```
outputs/
└── episode_01/
    ├── episode_plan.json               ← scene metadata from the JSON
    ├── scene_01/
    │   ├── image.png                   ← AI-generated scene image (1080×1920)
    │   ├── raw_video.mp4               ← 6-second animated video
    │   ├── dialogue.mp3                ← audio (silent unless Azure TTS is set)
    │   ├── subtitle.ass                ← Arabic Darija subtitle file
    │   └── scene_final.mp4             ← final: video + audio + burned subtitles
    ├── scene_02/ … scene_08/
    └── orangino_s1_episode_01_final.mp4   ← complete 48-second episode
```

Open `orangino_s1_episode_01_final.mp4` in any video player (VLC, QuickTime, Windows Media Player).

---

## Adding voice audio (Azure TTS)

The pipeline supports Arabic Darija voice-over via Azure Speech.

1. Create a free Azure account → https://azure.microsoft.com/free
2. Create a **Speech** resource in the Azure portal
3. Copy your **Key** and **Region** (e.g. `eastus`)
4. Add to your `.env`:

```env
TTS_PROVIDER=azure
AZURE_SPEECH_KEY=your-key-here
AZURE_SPEECH_REGION=eastus
```

5. Install the Azure SDK:

```bash
pip3 install azure-cognitiveservices-speech
```

6. Run normally — voice-over will be generated automatically per character.

---

## Command reference

| Command | What it does |
|---|---|
| `python3 main.py --episode 1 --free` | Episode 1, real AI images (free) |
| `python3 main.py --all --free` | All 14 episodes, real AI images (free) |
| `python3 main.py --episode 1 --dry-run` | Episode 1, gradient placeholders (instant, no network) |
| `python3 main.py --all --dry-run` | All 14 episodes, gradient placeholders |
| `python3 main.py --episode 1` | Episode 1, real paid APIs |
| `python3 main.py --all` | All 14 episodes, real paid APIs |
| `python3 main.py --help` | Show all options |

---

## Timing expectations (`--free` mode)

| Scope | Approximate time |
|---|---|
| 1 scene (image + video + render) | 1–3 minutes |
| 1 episode (8 scenes) | 5–15 minutes |
| All 14 episodes | 1.5–3 hours |

Times vary because Pollinations.ai is a shared free service — busy periods are slower.

---

## Troubleshooting

**`ffmpeg: command not found`**  
FFmpeg is not on PATH. Reinstall it, then open a fresh terminal window.

**`pip3: command not found`**  
Try `pip` instead, or `python3 -m pip install -r requirements.txt`.

**`ModuleNotFoundError: No module named 'PIL'`**  
Run: `pip3 install Pillow`

**`ModuleNotFoundError: No module named 'dotenv'`**  
Run: `pip3 install python-dotenv`

**`FileNotFoundError: Story JSON not found`**  
Make sure you run `python3 main.py` from inside the `orangino_ai_series_producer/` folder.

**Pollinations image request is slow**  
Normal — Pollinations.ai is a free shared service. Each image can take up to 2 minutes during busy periods. The pipeline will wait automatically.

**No sound in the output video**  
Expected unless `TTS_PROVIDER=azure` is configured. See the Azure TTS section above.

---

## Quick-start (copy-paste)

```bash
# 1. Enter the project folder
cd orangino_ai_series_producer

# 2. Install dependencies
pip3 install -r requirements.txt

# 3. Create config (no changes needed for free mode)
cp .env.example .env

# 4. Generate episode 1 with real AI images (free, ~5-15 min)
python3 main.py --episode 1 --free

# 5. Open the result
#    outputs/episode_01/orangino_s1_episode_01_final.mp4
```
