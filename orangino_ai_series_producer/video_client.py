"""
video_client.py — Generates raw scene videos (before subtitle burn).

Modes:
  dry / free  → FFmpeg Ken-Burns zoom on the image.
                With a real AI image (free mode) this looks cinematic.
  real        → Your own VIDEO_API_ENDPOINT.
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


def generate_zoom_video(image_path: Path, out_path: Path) -> None:
    """Ken-Burns slow zoom — works great with real AI images."""
    dur = config.SCENE_DURATION_SECONDS
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    fps = config.FPS

    zoom_expr = "'min(zoom+0.0008,1.05)'"
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-vf", (
            f"zoompan=z={zoom_expr}"
            f":x='iw/2-(iw/zoom/2)'"
            f":y='ih/2-(ih/zoom/2)'"
            f":d={dur * fps}:s={w}x{h}:fps={fps},"
            f"scale={w}:{h}:force_original_aspect_ratio=disable"
        ),
        "-t", str(dur),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "22",
        str(out_path),
    ]
    run_cmd(cmd, label=f"FFmpeg zoom → {out_path.name}")
    logger.info("Saved zoom video: %s", out_path)


def generate_real_video(scene: dict[str, Any], image_path: Path, out_path: Path) -> None:
    if not config.VIDEO_API_ENDPOINT or not config.VIDEO_API_KEY:
        raise EnvironmentError(
            "VIDEO_API_ENDPOINT and VIDEO_API_KEY must be set in .env for real mode."
        )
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
        logger.info("Video API → scene %s …", scene.get("scene_number"))
        resp = requests.post(
            config.VIDEO_API_ENDPOINT, headers=headers,
            files=files, data=data, timeout=300,
        )

    resp.raise_for_status()
    content_type = resp.headers.get("Content-Type", "")
    if "application/json" in content_type:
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
        logger.info("Video job %s: %s — waiting …", job_id, status)
        time.sleep(5)
    raise TimeoutError(f"Video job {job_id} timed out after {max_wait}s")


def generate_video(scene: dict[str, Any], image_path: Path, out_path: Path, mode: str) -> None:
    """
    mode:
      'dry'  → FFmpeg zoom on placeholder image
      'free' → FFmpeg zoom on real Pollinations AI image (looks much better)
      'real' → Your own VIDEO_API_ENDPOINT
    """
    if mode in ("dry", "free"):
        generate_zoom_video(image_path, out_path)
    elif mode == "real":
        generate_real_video(scene, image_path, out_path)
    else:
        raise ValueError(f"Unknown video mode: '{mode}'")
