"""
video_client.py — Generates raw scene videos (no subtitles, no final audio).

Dry-run:  FFmpeg zooms the placeholder image over SCENE_DURATION seconds.
Real mode: POSTs to VIDEO_API_ENDPOINT with the scene video_prompt + image path.
           Saves the response as raw_video.mp4.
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


def generate_placeholder_video(image_path: Path, out_path: Path) -> None:
    dur = config.SCENE_DURATION_SECONDS
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    fps = config.FPS

    # Ken-Burns-style slow zoom using the zoompan filter
    zoom_expr = f"'min(zoom+0.0008,1.04)'"
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-vf", (
            f"zoompan=z={zoom_expr}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={dur * fps}:s={w}x{h}:fps={fps},"
            f"scale={w}:{h}:force_original_aspect_ratio=disable"
        ),
        "-t", str(dur),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "23",
        str(out_path),
    ]
    run_cmd(cmd, label=f"FFmpeg zoom video → {out_path.name}")
    logger.info("Saved placeholder video: %s", out_path)


def generate_real_video(scene: dict[str, Any], image_path: Path, out_path: Path) -> None:
    if not config.VIDEO_API_ENDPOINT or not config.VIDEO_API_KEY:
        raise EnvironmentError(
            "VIDEO_API_ENDPOINT and VIDEO_API_KEY must be set for real video generation."
        )

    prompt = scene.get("video_prompt", "")
    if not prompt:
        raise ValueError(f"Scene has no video_prompt: scene {scene.get('scene_number')}")

    headers = {"Authorization": f"Bearer {config.VIDEO_API_KEY}"}

    with open(image_path, "rb") as img_f:
        files = {"image": (image_path.name, img_f, "image/png")}
        data = {
            "prompt": prompt,
            "duration": str(config.SCENE_DURATION_SECONDS),
            "width": str(config.TARGET_WIDTH),
            "height": str(config.TARGET_HEIGHT),
        }
        logger.info("Calling video API for scene %s …", scene.get("scene_number"))
        resp = requests.post(config.VIDEO_API_ENDPOINT, headers=headers, files=files, data=data, timeout=300)

    resp.raise_for_status()

    content_type = resp.headers.get("Content-Type", "")
    if "application/json" in content_type:
        result = resp.json()
        # Poll if async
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
            raise RuntimeError(f"Video generation job failed: {d}")
        logger.info("Video job %s status: %s — waiting …", job_id, status)
        time.sleep(5)
    raise TimeoutError(f"Video job {job_id} did not complete within {max_wait}s")


def generate_video(scene: dict[str, Any], image_path: Path, out_path: Path, dry_run: bool) -> None:
    if dry_run:
        generate_placeholder_video(image_path, out_path)
    else:
        generate_real_video(scene, image_path, out_path)
