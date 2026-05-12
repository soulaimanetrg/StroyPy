"""
video_client.py — Generates animated scene videos.

For --dry-run and --free modes: uses FFmpeg with emotion-driven camera movements,
cinematic fade in/out, and vignette.  Each emotion maps to a different camera move
so scenes feel varied instead of all being the same zoom.

Real mode: calls VIDEO_API_ENDPOINT.
"""
import json
import logging
import time
from pathlib import Path
from typing import Any

import requests

import config
from utils import run_cmd

logger = logging.getLogger("orangino")


# ---------------------------------------------------------------------------
# Emotion → camera movement presets
# ---------------------------------------------------------------------------
# Each preset is an FFmpeg zoompan expression set: (zoom_expr, x_expr, y_expr, label)
# The zoompan filter outputs d=total_frames frames from a still image.
# All expressions are evaluated per-frame; 'on' is the current output frame number.

def _camera_preset(emotion: str, dur: int, fps: int, w: int, h: int) -> dict:
    """
    Returns an ffmpeg filter-graph string for a 6-second animated clip.
    Includes: animated camera move + fade-in + fade-out + vignette.
    """
    total = dur * fps
    em = emotion.lower()

    # ── Slow push-in (zoom toward center) ─────────────────────────────────
    if any(k in em for k in ("anger", "intimidation", "control", "tension")):
        move = (
            f"zoompan=z='min(1+0.0012*on,1.08)'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "push-in"

    # ── Slow pull-back (zoom out — character feels small, alone) ──────────
    elif any(k in em for k in ("humiliation", "shame", "fear", "lonely", "loneliness", "cold")):
        move = (
            f"zoompan=z='max(1.08-0.0012*on,1.0)'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "pull-back"

    # ── Pan left → right (journey, movement, longing) ─────────────────────
    elif any(k in em for k in ("tired", "tiredness", "exhaustion", "longing", "walk")):
        move = (
            f"zoompan=z='1.06'"
            f":x='iw*0.05 + iw*0.08*(on/{total})'"
            f":y='ih/2-(ih/zoom/2)'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "pan-left-right"

    # ── Pan right → left (retreat, memory, looking back) ──────────────────
    elif any(k in em for k in ("regret", "guilt", "hidden", "memory")):
        move = (
            f"zoompan=z='1.06'"
            f":x='iw*0.13 - iw*0.08*(on/{total})'"
            f":y='ih/2-(ih/zoom/2)'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "pan-right-left"

    # ── Diagonal drift — bottom-left → top-right (hope, courage, escape) ──
    elif any(k in em for k in ("hope", "courage", "escape", "terror", "determina")):
        move = (
            f"zoompan=z='min(1+0.0008*on,1.05)'"
            f":x='iw*0.04 + iw*0.06*(on/{total})'"
            f":y='ih*0.04 - ih*0.06*(on/{total})'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "diagonal-drift"

    # ── Shock — fast zoom-in then hold (panic, surprise) ──────────────────
    elif any(k in em for k in ("shock", "panic", "surprise")):
        # zoom in fast first 1 second, then hold
        fast = fps  # frames in 1 second
        move = (
            f"zoompan=z='if(lte(on,{fast}),1+0.0060*on,min(1+0.006*{fast},1.10))'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "shock-zoom"

    # ── Compassion / warmth — gentle float up (tenderness) ────────────────
    elif any(k in em for k in ("compassion", "trust", "warm", "kind", "love", "hope")):
        move = (
            f"zoompan=z='min(1+0.0006*on,1.04)'"
            f":x='iw/2-(iw/zoom/2)'"
            f":y='ih*0.52 - ih*0.04*(on/{total})'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "float-up"

    # ── Default — slow subtle push-in ─────────────────────────────────────
    else:
        move = (
            f"zoompan=z='min(1+0.0007*on,1.05)'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={total}:s={w}x{h}:fps={fps}"
        )
        label = "default-push"

    return {"move": move, "label": label}


def generate_animated_video(image_path: Path, out_path: Path, emotion: str = "") -> None:
    dur = config.SCENE_DURATION_SECONDS
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    fps = config.FPS

    preset = _camera_preset(emotion, dur, fps, w, h)
    logger.info("Camera move: %s  (emotion: %s)", preset["label"], emotion or "default")

    fade_d = 0.4  # seconds for fade in/out

    # Full filter chain:
    #  1. zoompan  — camera animation
    #  2. scale    — ensure exact pixel dimensions
    #  3. fade in  — cinematic open
    #  4. fade out — cinematic close
    #  5. vignette — dark corners, cinematic feel
    vf = (
        f"{preset['move']},"
        f"scale={w}:{h}:force_original_aspect_ratio=disable,"
        f"fade=t=in:st=0:d={fade_d},"
        f"fade=t=out:st={dur - fade_d}:d={fade_d},"
        f"vignette=angle=PI/5:mode=forward"
    )

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-vf", vf,
        "-t", str(dur),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "20",
        str(out_path),
    ]
    run_cmd(cmd, label=f"FFmpeg [{preset['label']}] → {out_path.name}")
    logger.info("Saved animated video: %s", out_path)


# ---------------------------------------------------------------------------
# Real video API
# ---------------------------------------------------------------------------

def generate_real_video(scene: dict[str, Any], image_path: Path, out_path: Path) -> None:
    if not config.VIDEO_API_ENDPOINT or not config.VIDEO_API_KEY:
        raise EnvironmentError("Set VIDEO_API_ENDPOINT and VIDEO_API_KEY in .env")
    prompt = scene.get("video_prompt", "")
    headers = {"Authorization": f"Bearer {config.VIDEO_API_KEY}"}
    with open(image_path, "rb") as img_f:
        files = {"image": (image_path.name, img_f, "image/png")}
        data = {
            "prompt": prompt,
            "duration": str(config.SCENE_DURATION_SECONDS),
            "width": str(config.TARGET_WIDTH),
            "height": str(config.TARGET_HEIGHT),
        }
        resp = requests.post(config.VIDEO_API_ENDPOINT, headers=headers,
                             files=files, data=data, timeout=300)
    resp.raise_for_status()
    ct = resp.headers.get("Content-Type", "")
    if "application/json" in ct:
        result = resp.json()
        video_url = result.get("video_url") or result.get("url")
        if not video_url and result.get("id"):
            video_url = _poll_video(result["id"], headers)
        if not video_url:
            raise RuntimeError(f"No video URL in response: {json.dumps(result)[:300]}")
        video_bytes = requests.get(video_url, timeout=120).content
    else:
        video_bytes = resp.content
    out_path.write_bytes(video_bytes)
    logger.info("Saved real video: %s", out_path)


def _poll_video(job_id: str, headers: dict, max_wait: int = 300) -> str:
    poll_url = f"{config.VIDEO_API_ENDPOINT}/{job_id}"
    deadline = time.time() + max_wait
    while time.time() < deadline:
        r = requests.get(poll_url, headers=headers, timeout=30)
        r.raise_for_status()
        d = r.json()
        status = d.get("status", "")
        if status == "completed":
            return d.get("video_url") or d.get("url", "")
        if status in ("failed", "error"):
            raise RuntimeError(f"Video job failed: {d}")
        logger.info("Video job %s: %s", job_id, status)
        time.sleep(5)
    raise TimeoutError(f"Video job timed out after {max_wait}s")


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def generate_video(scene: dict[str, Any], image_path: Path, out_path: Path, mode: str) -> None:
    if mode in ("dry", "free"):
        emotion = scene.get("emotion", "")
        generate_animated_video(image_path, out_path, emotion=emotion)
    elif mode == "real":
        generate_real_video(scene, image_path, out_path)
    else:
        raise ValueError(f"Unknown video mode: '{mode}'")
