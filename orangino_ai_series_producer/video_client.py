"""
video_client.py — AI video generation (characters actually moving).

VIDEO_PROVIDER controls what engine is used:

  none     → FFmpeg zoom on still image — NOT real animation.
             Use only for testing the pipeline. Output looks bad.

  kling    → Kling AI image-to-video (RECOMMENDED)
             Sign up: https://klingai.com → Developer → API Keys
             Free credits on signup. Best quality for cartoon drama.

  runway   → Runway Gen-3 Alpha image-to-video
             Sign up: https://app.runwayml.com
             Free credits on signup.

  minimax  → Minimax Hailuo video generation
             Sign up: https://intl.minimaxi.com
             Free credits on signup.

  custom   → Any API that accepts image + prompt and returns MP4
             Set VIDEO_API_ENDPOINT and VIDEO_API_KEY in .env

Without a real VIDEO_PROVIDER, the pipeline falls back to FFmpeg zoom
and prints a clear warning so you know what you're getting.
"""
import base64
import json
import logging
import time
from pathlib import Path
from typing import Any

import requests

import config
from utils import run_cmd

logger = logging.getLogger("orangino")


# ── FFmpeg fallback (zoom only — not real animation) ────────────────────────

_EMOTION_CAMERA = {
    # emotion keyword → (zoom_expr, x_expr, y_expr)
    "anger":        ("min(1+0.0014*on,1.10)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "intimidation": ("min(1+0.0014*on,1.10)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "control":      ("min(1+0.0014*on,1.10)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "humiliation":  ("max(1.10-0.0014*on,1.0)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "shame":        ("max(1.10-0.0014*on,1.0)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "loneliness":   ("max(1.08-0.0010*on,1.0)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "cold":         ("max(1.08-0.0010*on,1.0)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "tired":        ("1.06", f"iw*0.05+iw*0.08*(on/180)", "ih/2-(ih/zoom/2)"),
    "shock":        (f"if(lte(on,30),1+0.006*on,1.18)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "panic":        (f"if(lte(on,30),1+0.006*on,1.18)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    "courage":      ("min(1+0.0008*on,1.05)", "iw*0.04+iw*0.06*(on/180)", "ih*0.04-ih*0.04*(on/180)"),
    "compassion":   ("min(1+0.0006*on,1.04)", "iw/2-(iw/zoom/2)", "ih*0.52-ih*0.04*(on/180)"),
}
_DEFAULT_CAMERA = ("min(1+0.0008*on,1.05)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)")


def _pick_camera(emotion: str):
    em = emotion.lower()
    for key, preset in _EMOTION_CAMERA.items():
        if key in em:
            return preset, key
    return _DEFAULT_CAMERA, "default"


def generate_ffmpeg_zoom(image_path: Path, out_path: Path, emotion: str = "") -> None:
    """FFmpeg zoom — NOT real AI animation. Fallback only."""
    logger.warning(
        "VIDEO_PROVIDER=none — generating FFmpeg zoom (NOT real AI animation). "
        "Set VIDEO_PROVIDER=kling in .env for real moving characters."
    )
    dur = config.SCENE_DURATION_SECONDS
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    fps = config.FPS
    total = dur * fps
    fade = 0.4

    (z, x, y), label = _pick_camera(emotion)
    logger.info("Camera: %s (emotion: %s)", label, emotion or "default")

    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=disable,"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={total}:s={w}x{h}:fps={fps},"
        f"scale={w}:{h}:force_original_aspect_ratio=disable,"
        f"fade=t=in:st=0:d={fade},"
        f"fade=t=out:st={dur-fade}:d={fade},"
        f"vignette=angle=PI/5"
    )
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(image_path),
        "-vf", vf, "-t", str(dur),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-preset", "fast", "-crf", "20",
        str(out_path),
    ]
    run_cmd(cmd, label=f"FFmpeg zoom [{label}] → {out_path.name}")


# ── Kling AI image-to-video ──────────────────────────────────────────────────

_KLING_BASE = "https://api.klingai.com/v1"


def generate_kling_video(scene: dict[str, Any], image_path: Path, out_path: Path) -> None:
    """
    Kling AI image-to-video.
    Docs: https://klingai.com/developer/docs
    Get free credits: https://klingai.com → sign up → Developer Console
    """
    if not config.KLING_API_KEY:
        raise EnvironmentError(
            "KLING_API_KEY not set.\n"
            "1. Sign up at https://klingai.com\n"
            "2. Go to Developer → API Keys\n"
            "3. Add KLING_API_KEY=your-key to .env"
        )

    image_b64 = base64.b64encode(image_path.read_bytes()).decode()
    prompt = scene.get("video_prompt", scene.get("visual_action", ""))

    headers = {
        "Authorization": f"Bearer {config.KLING_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model_name":      "kling-v1",
        "image":           image_b64,
        "prompt":          prompt,
        "negative_prompt": "text, watermark, logo, blur, distortion, extra limbs",
        "cfg_scale":       0.5,
        "mode":            "std",
        "duration":        "5",
    }

    logger.info("Kling AI → creating video task for SC%s …", scene.get("scene_number"))
    resp = requests.post(
        f"{_KLING_BASE}/videos/image2video",
        headers=headers, json=payload, timeout=60,
    )
    resp.raise_for_status()
    result = resp.json()
    if result.get("code", 0) != 0:
        raise RuntimeError(f"Kling API error: {result}")

    task_id = result["data"]["task_id"]
    logger.info("Kling task created: %s — polling …", task_id)

    video_url = _kling_poll(task_id, headers)
    video_bytes = requests.get(video_url, timeout=120).content
    out_path.write_bytes(video_bytes)
    logger.info("Saved Kling video (%d KB): %s", len(video_bytes)//1024, out_path)


def _kling_poll(task_id: str, headers: dict, max_wait: int = 600) -> str:
    deadline = time.time() + max_wait
    while time.time() < deadline:
        r = requests.get(
            f"{_KLING_BASE}/videos/image2video/{task_id}",
            headers=headers, timeout=30,
        )
        r.raise_for_status()
        d = r.json()
        status = d.get("data", {}).get("task_status", "")
        logger.info("Kling task %s: %s", task_id, status)
        if status == "succeed":
            videos = d["data"]["task_result"]["videos"]
            if not videos:
                raise RuntimeError("Kling returned no videos in result")
            return videos[0]["url"]
        if status in ("failed", "error"):
            raise RuntimeError(f"Kling video generation failed: {d}")
        time.sleep(8)
    raise TimeoutError(f"Kling task {task_id} timed out after {max_wait}s")


# ── Runway Gen-3 Alpha ───────────────────────────────────────────────────────

_RUNWAY_BASE = "https://api.dev.runwayml.com/v1"


def generate_runway_video(scene: dict[str, Any], image_path: Path, out_path: Path) -> None:
    """
    Runway Gen-3 Alpha image-to-video.
    Docs: https://docs.runwayml.com
    Get free credits: https://app.runwayml.com (sign up → Settings → API)
    """
    if not config.RUNWAY_API_KEY:
        raise EnvironmentError(
            "RUNWAY_API_KEY not set.\n"
            "1. Sign up at https://app.runwayml.com\n"
            "2. Settings → API Keys\n"
            "3. Add RUNWAY_API_KEY=your-key to .env"
        )

    image_b64 = base64.b64encode(image_path.read_bytes()).decode()
    image_data_url = f"data:image/png;base64,{image_b64}"
    prompt = scene.get("video_prompt", scene.get("visual_action", ""))

    headers = {
        "Authorization": f"Bearer {config.RUNWAY_API_KEY}",
        "Content-Type": "application/json",
        "X-Runway-Version": "2024-11-06",
    }
    payload = {
        "model":        "gen3a_turbo",
        "promptImage":  image_data_url,
        "promptText":   prompt,
        "duration":     5,
        "ratio":        "9:16",
    }

    logger.info("Runway → creating task for SC%s …", scene.get("scene_number"))
    resp = requests.post(
        f"{_RUNWAY_BASE}/image_to_video",
        headers=headers, json=payload, timeout=60,
    )
    resp.raise_for_status()
    result = resp.json()
    task_id = result.get("id")
    if not task_id:
        raise RuntimeError(f"Runway no task id: {result}")

    logger.info("Runway task: %s — polling …", task_id)
    video_url = _runway_poll(task_id, headers)
    video_bytes = requests.get(video_url, timeout=120).content
    out_path.write_bytes(video_bytes)
    logger.info("Saved Runway video (%d KB): %s", len(video_bytes)//1024, out_path)


def _runway_poll(task_id: str, headers: dict, max_wait: int = 600) -> str:
    deadline = time.time() + max_wait
    while time.time() < deadline:
        r = requests.get(f"{_RUNWAY_BASE}/tasks/{task_id}", headers=headers, timeout=30)
        r.raise_for_status()
        d = r.json()
        status = d.get("status", "")
        logger.info("Runway task %s: %s", task_id, status)
        if status == "SUCCEEDED":
            outputs = d.get("output", [])
            if not outputs:
                raise RuntimeError("Runway returned no output")
            return outputs[0]
        if status in ("FAILED", "CANCELLED"):
            raise RuntimeError(f"Runway task failed: {d}")
        time.sleep(8)
    raise TimeoutError(f"Runway task {task_id} timed out after {max_wait}s")


# ── Minimax Hailuo ───────────────────────────────────────────────────────────

_MINIMAX_BASE = "https://api.minimaxi.chat/v1"


def generate_minimax_video(scene: dict[str, Any], image_path: Path, out_path: Path) -> None:
    """
    Minimax Hailuo image-to-video.
    Docs: https://intl.minimaxi.com/document/video-generation
    Get free credits: https://intl.minimaxi.com (sign up)
    """
    if not config.MINIMAX_API_KEY:
        raise EnvironmentError(
            "MINIMAX_API_KEY not set.\n"
            "1. Sign up at https://intl.minimaxi.com\n"
            "2. API Keys section\n"
            "3. Add MINIMAX_API_KEY and MINIMAX_GROUP_ID to .env"
        )

    image_b64 = base64.b64encode(image_path.read_bytes()).decode()
    prompt = scene.get("video_prompt", scene.get("visual_action", ""))

    headers = {
        "Authorization": f"Bearer {config.MINIMAX_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model":          "video-01",
        "prompt":         prompt,
        "first_frame_image": f"data:image/png;base64,{image_b64}",
    }

    logger.info("Minimax → creating task for SC%s …", scene.get("scene_number"))
    resp = requests.post(
        f"{_MINIMAX_BASE}/video_generation",
        headers=headers, json=payload, timeout=60,
    )
    resp.raise_for_status()
    result = resp.json()
    task_id = result.get("task_id")
    if not task_id:
        raise RuntimeError(f"Minimax no task_id: {result}")

    logger.info("Minimax task: %s — polling …", task_id)
    video_url = _minimax_poll(task_id, headers)
    video_bytes = requests.get(video_url, timeout=120).content
    out_path.write_bytes(video_bytes)
    logger.info("Saved Minimax video (%d KB): %s", len(video_bytes)//1024, out_path)


def _minimax_poll(task_id: str, headers: dict, max_wait: int = 600) -> str:
    deadline = time.time() + max_wait
    while time.time() < deadline:
        r = requests.get(
            f"{_MINIMAX_BASE}/query/video_generation?task_id={task_id}",
            headers=headers, timeout=30,
        )
        r.raise_for_status()
        d = r.json()
        status = d.get("status", "")
        logger.info("Minimax task %s: %s", task_id, status)
        if status == "Success":
            url = d.get("file_id") or d.get("video_url", "")
            if not url:
                raise RuntimeError(f"Minimax no video URL: {d}")
            return url
        if status in ("Fail", "Failed"):
            raise RuntimeError(f"Minimax task failed: {d}")
        time.sleep(8)
    raise TimeoutError(f"Minimax task {task_id} timed out after {max_wait}s")


# ── Custom API ───────────────────────────────────────────────────────────────

def generate_custom_video(scene: dict[str, Any], image_path: Path, out_path: Path) -> None:
    if not config.VIDEO_API_ENDPOINT or not config.VIDEO_API_KEY:
        raise EnvironmentError("Set VIDEO_API_ENDPOINT and VIDEO_API_KEY in .env")
    prompt = scene.get("video_prompt", "")
    headers = {"Authorization": f"Bearer {config.VIDEO_API_KEY}"}
    with open(image_path, "rb") as f:
        files = {"image": (image_path.name, f, "image/png")}
        data  = {"prompt": prompt, "duration": str(config.SCENE_DURATION_SECONDS)}
        resp  = requests.post(config.VIDEO_API_ENDPOINT, headers=headers,
                              files=files, data=data, timeout=300)
    resp.raise_for_status()
    ct = resp.headers.get("Content-Type", "")
    if "application/json" in ct:
        result = resp.json()
        url = result.get("video_url") or result.get("url", "")
        if not url:
            raise RuntimeError(f"No video URL in response: {json.dumps(result)[:300]}")
        out_path.write_bytes(requests.get(url, timeout=120).content)
    else:
        out_path.write_bytes(resp.content)
    logger.info("Saved custom video: %s", out_path)


# ── Public entry ─────────────────────────────────────────────────────────────

def generate_video(scene: dict[str, Any], image_path: Path, out_path: Path, mode: str) -> None:
    """
    Routes to the correct video backend based on config.VIDEO_PROVIDER.

    mode = 'dry'  → always FFmpeg zoom regardless of VIDEO_PROVIDER
    mode = 'free' → uses VIDEO_PROVIDER (defaults to FFmpeg zoom with warning)
    mode = 'real' → uses VIDEO_PROVIDER (fails if none is set)
    """
    if mode == "dry":
        emotion = scene.get("emotion", "")
        generate_ffmpeg_zoom(image_path, out_path, emotion=emotion)
        return

    provider = config.VIDEO_PROVIDER.lower()

    if provider == "none":
        if mode == "real":
            raise EnvironmentError(
                "VIDEO_PROVIDER=none but running in real mode.\n"
                "Set VIDEO_PROVIDER=kling (or runway/minimax) in .env "
                "to get real AI animation.\n"
                "See LOCAL_SETUP.md for setup instructions."
            )
        emotion = scene.get("emotion", "")
        generate_ffmpeg_zoom(image_path, out_path, emotion=emotion)

    elif provider == "kling":
        generate_kling_video(scene, image_path, out_path)

    elif provider == "runway":
        generate_runway_video(scene, image_path, out_path)

    elif provider == "minimax":
        generate_minimax_video(scene, image_path, out_path)

    elif provider == "custom":
        generate_custom_video(scene, image_path, out_path)

    else:
        raise ValueError(
            f"Unknown VIDEO_PROVIDER='{provider}'. "
            "Valid options: none | kling | runway | minimax | custom"
        )
