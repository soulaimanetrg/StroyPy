# Orangino AI Series Producer — Local Setup Guide

---

## Honest overview — what each mode actually produces

| Mode | Images | Video animation | Audio | Cost |
|---|---|---|---|---|
| `--dry-run` | Coloured rectangle | FFmpeg zoom (NOT animation) | Silent | Free |
| `--free` | Real AI image (Pollinations.ai) | FFmpeg zoom (NOT animation) | Silent | Free |
| `--free` + `VIDEO_PROVIDER=kling` | Real AI image | **Characters actually move (AI)** | Silent | Free credits |
| `--free` + `VIDEO_PROVIDER=kling` + Azure TTS | Real AI image | **Characters actually move (AI)** | **Real voice** | Credits + Azure |

**To get real animated video where characters move, you need an AI video API key.**  
All three providers below give you free credits on signup — no card required on trial tier.

---

## Step 1 — Prerequisites

| Tool | Minimum | Check |
|---|---|---|
| Python | 3.10+ | `python3 --version` |
| FFmpeg | 5.x+ | `ffmpeg -version` |
| pip | any | `pip3 --version` |

### Install FFmpeg

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu / Debian:**
```bash
sudo apt update && sudo apt install -y ffmpeg
```

**Windows:**
1. Download from https://ffmpeg.org/download.html → Windows → ffmpeg-release-essentials.zip
2. Unzip to `C:\ffmpeg`
3. Add `C:\ffmpeg\bin` to System PATH → restart terminal
4. Verify: `ffmpeg -version`

---

## Step 2 — Install the project

```bash
git clone <your-repo-url>
cd orangino_ai_series_producer
pip3 install -r requirements.txt
cp .env.example .env
```

Windows:
```bash
py -m pip install -r requirements.txt
copy .env.example .env
```

---

## Step 3 — Get AI video animation (characters moving)

You need ONE of these services. All have free credits on signup:

### Option A — Kling AI (recommended, best quality)

1. Go to **https://klingai.com** → Sign Up (free)
2. Go to **Developer Console → API Keys**
3. Create a key, copy it
4. In your `.env` file set:

```env
VIDEO_PROVIDER=kling
KLING_API_KEY=your-key-here
```

### Option B — Runway Gen-3

1. Go to **https://app.runwayml.com** → Sign Up (free)
2. **Settings → API Keys** → Create key
3. In your `.env`:

```env
VIDEO_PROVIDER=runway
RUNWAY_API_KEY=your-key-here
```

### Option C — Minimax Hailuo

1. Go to **https://intl.minimaxi.com** → Sign Up (free)
2. Create an API key, copy your Group ID too
3. In your `.env`:

```env
VIDEO_PROVIDER=minimax
MINIMAX_API_KEY=your-key-here
MINIMAX_GROUP_ID=your-group-id
```

---

## Step 4 — Run the pipeline

### With real AI animation (after setting VIDEO_PROVIDER above):

```bash
python3 main.py --episode 1 --free
```

This generates for each scene:
- A real AI image from Pollinations.ai
- A real AI video from Kling/Runway/Minimax (characters move!)
- Arabic Darija subtitles burned in
- Concatenated into a 48-second final episode video

### Without animation (free, no API key — just to see the pipeline work):

```bash
python3 main.py --episode 1 --dry-run
```

### All 14 episodes:

```bash
python3 main.py --all --free
```

---

## Step 5 — Add voice-over (optional)

Sign up for Azure Speech (free tier available):

1. https://azure.microsoft.com/free → Create account
2. Create a **Speech** resource
3. Copy Key and Region (e.g. `eastus`)
4. Install SDK: `pip3 install azure-cognitiveservices-speech`
5. Add to `.env`:

```env
TTS_PROVIDER=azure
AZURE_SPEECH_KEY=your-key
AZURE_SPEECH_REGION=eastus
```

---

## What the output looks like

```
outputs/
└── episode_01/
    ├── episode_plan.json
    ├── scene_01/
    │   ├── image.png              ← AI-generated cartoon scene (1080×1920)
    │   ├── raw_video.mp4          ← AI-animated video (characters moving)
    │   ├── dialogue.mp3           ← voice audio (silent unless Azure TTS)
    │   ├── subtitle.ass           ← Arabic Darija subtitles
    │   └── scene_final.mp4        ← final: animation + audio + burned subtitles
    ├── scene_02/ … scene_08/
    └── orangino_s1_episode_01_final.mp4   ← complete 48-second episode
```

Open the final `.mp4` in VLC, QuickTime, or Windows Media Player.

---

## .env reference

```env
# Required for any run
OUTPUT_DIR=outputs

# AI video animation — SET THIS for real moving characters
VIDEO_PROVIDER=kling          # kling | runway | minimax | none
KLING_API_KEY=                # from klingai.com/developer

# Images — Pollinations.ai is free, no key needed
IMAGE_PROVIDER=pollinations

# Voice-over (optional)
TTS_PROVIDER=none             # none | azure
AZURE_SPEECH_KEY=
AZURE_SPEECH_REGION=
```

---

## Timing estimates

| Scope | Time (with Kling AI) |
|---|---|
| 1 image (Pollinations) | 5–30 seconds |
| 1 video (Kling AI) | 2–5 minutes |
| 1 scene complete | 3–6 minutes |
| 1 episode (8 scenes) | 25–50 minutes |
| All 14 episodes | 6–12 hours |

> Tip: run `--episode 1 --free` first to test one episode end-to-end before running `--all`.

---

## Troubleshooting

**`ffmpeg: command not found`**
Reinstall FFmpeg and open a new terminal window.

**`KLING_API_KEY not set`**
Set `KLING_API_KEY=your-key` in your `.env` file, or use `--dry-run` to skip AI video.

**Image looks distorted**
Pollinations.ai can sometimes return low-quality images. Rerun the same scene — the seed is fixed so re-running uses a fresh request with the same seed. If quality is consistently bad, try a different scene or episode.

**`ModuleNotFoundError`**
Run `pip3 install -r requirements.txt` again from inside the `orangino_ai_series_producer/` folder.

**No sound in video**
Expected unless `TTS_PROVIDER=azure` is configured with valid keys.

---

## Quick start (copy-paste)

```bash
# 1. Enter project folder
cd orangino_ai_series_producer

# 2. Install
pip3 install -r requirements.txt
cp .env.example .env

# 3. Add your Kling API key to .env
#    VIDEO_PROVIDER=kling
#    KLING_API_KEY=your-key

# 4. Run episode 1 with real AI animation
python3 main.py --episode 1 --free

# 5. Open the result:
#    outputs/episode_01/orangino_s1_episode_01_final.mp4
```
