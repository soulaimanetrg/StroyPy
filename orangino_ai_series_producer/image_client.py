"""
image_client.py — Generates scene images.

Modes:
  dry-run     → Pillow gradient placeholder (coloured rectangle, text overlaid).
                Useful only to test the pipeline without any network calls.
  free        → Pollinations.ai (https://pollinations.ai) — completely free,
                no API key required.  Sends the scene image_prompt and gets back
                a real AI-generated 1080×1920 cartoon image.
  real        → Your own image API (IMAGE_API_ENDPOINT + IMAGE_API_KEY in .env).
"""
import hashlib
import json
import logging
import time
import urllib.parse
from pathlib import Path
from typing import Any

import requests

import config

logger = logging.getLogger("orangino")

POLLINATIONS_BASE = "https://image.pollinations.ai/prompt"

try:
    from PIL import Image, ImageDraw, ImageFont
    PILLOW_OK = True
except ImportError:
    PILLOW_OK = False


# ---------------------------------------------------------------------------
# Pollinations.ai  (free, no key)
# ---------------------------------------------------------------------------

def generate_pollinations_image(scene: dict[str, Any], out_path: Path) -> None:
    prompt = scene.get("image_prompt", "")
    if not prompt:
        raise ValueError(f"Scene {scene.get('scene_number')} has no image_prompt.")

    # Use scene number + episode as deterministic seed so repeated runs are stable
    seed = int(hashlib.md5(
        f"{scene.get('_episode_number', 0)}-{scene.get('scene_number', 0)}".encode()
    ).hexdigest(), 16) % 99999

    params = {
        "width": config.TARGET_WIDTH,
        "height": config.TARGET_HEIGHT,
        "nologo": "true",
        "enhance": "false",
        "seed": seed,
        "model": "flux",
    }
    encoded_prompt = urllib.parse.quote(prompt)
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{POLLINATIONS_BASE}/{encoded_prompt}?{query}"

    logger.info(
        "Pollinations.ai → Episode %s Scene %s (seed=%s) …",
        scene.get("_episode_number"), scene.get("scene_number"), seed,
    )

    for attempt in range(1, 4):
        try:
            resp = requests.get(url, timeout=120, stream=True)
            resp.raise_for_status()
            content_type = resp.headers.get("Content-Type", "")
            if "image" not in content_type:
                raise RuntimeError(
                    f"Pollinations returned non-image content-type: {content_type}\n"
                    f"Body: {resp.text[:300]}"
                )
            out_path.write_bytes(resp.content)
            logger.info("Saved Pollinations image (%d KB): %s",
                        len(resp.content) // 1024, out_path)
            return
        except Exception as exc:
            if attempt == 3:
                raise
            logger.warning("Pollinations attempt %d failed (%s), retrying …", attempt, exc)
            time.sleep(5 * attempt)


# ---------------------------------------------------------------------------
# Pillow placeholder  (dry-run — visual debug only)
# ---------------------------------------------------------------------------

_LOCATION_COLORS: dict[str, tuple] = {
    "family_home":       ((60, 40, 30),   (120, 80, 60)),
    "market":            ((200, 140, 60),  (240, 190, 100)),
    "bakery":            ((180, 120, 50),  (230, 170, 90)),
    "hospital":          ((180, 200, 220), (210, 230, 245)),
    "school":            ((100, 140, 180), (160, 200, 230)),
    "factory":           ((220, 180, 100), (245, 220, 150)),
    "sweet_hearts_home": ((160, 100, 200), (210, 160, 240)),
    "sour_shop":         ((40, 50, 40),    (80, 90, 70)),
}
_DEFAULT_COLORS = ((80, 80, 100), (130, 130, 160))


def _gradient(w: int, h: int, top: tuple, bot: tuple) -> "Image.Image":
    img = Image.new("RGB", (w, h))
    for y in range(h):
        t = y / h
        r, g, b = (int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            img.putpixel((x, y), (r, g, b))
    return img


def _font(size: int) -> "ImageFont.FreeTypeFont | ImageFont.ImageFont":
    for name in ["DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "FreeSansBold.ttf"]:
        try:
            from PIL import ImageFont
            return ImageFont.truetype(name, size)
        except (IOError, OSError):
            pass
    from PIL import ImageFont
    return ImageFont.load_default()


def _wrap(text: str, max_chars: int = 34) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 > max_chars:
            if cur:
                lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [text]


def generate_placeholder_image(scene: dict[str, Any], out_path: Path) -> None:
    if not PILLOW_OK:
        raise ImportError("Pillow is required for dry-run mode.  Run: pip install Pillow")

    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    loc = scene.get("location_id", "")
    top, bot = _LOCATION_COLORS.get(loc, _DEFAULT_COLORS)
    img = _gradient(w, h, top, bot)
    draw = ImageDraw.Draw(img)

    fb, fm, fs = _font(52), _font(38), _font(28)

    ep = scene.get("_episode_number", "?")
    sc = scene.get("scene_number", "?")
    draw.text((40, 60),  f"EP {ep}  •  SC {sc}",             font=fb, fill=(255, 220, 100))
    draw.text((40, 140), f"📍 {loc.upper()}",                 font=fm, fill=(200, 240, 255))
    draw.text((40, 210), "CHARACTERS:",                        font=fs, fill=(180, 180, 180))
    draw.text((40, 248), " • ".join(scene.get("characters", [])), font=fs, fill=(255, 255, 255))
    draw.text((40, 320), "ACTION:",                            font=fs, fill=(180, 180, 180))
    y = 358
    for line in _wrap(scene.get("visual_action", ""), 36):
        draw.text((40, y), line, font=fs, fill=(255, 220, 180)); y += 36

    draw.text((40, y + 20), "EMOTION:", font=fs, fill=(180, 180, 180))
    draw.text((40, y + 56), scene.get("emotion", ""), font=fs, fill=(255, 160, 160))

    dy = h // 2 + 40
    draw.text((40, dy - 40), "DIALOGUE:", font=fs, fill=(180, 180, 180))
    for dlg in scene.get("dialogue", [])[:4]:
        draw.text((40, dy), f"{dlg.get('character_name', '')}:", font=fs, fill=(100, 255, 200))
        dy += 34
        for tl in _wrap(dlg.get("line_darija", ""), 38):
            draw.text((60, dy), tl, font=fs, fill=(255, 255, 255)); dy += 30
        dy += 8

    sub = scene.get("subtitle_darija", "")
    banner_y = h - 200
    draw.rectangle([(0, banner_y), (w, banner_y + 160)], fill=(0, 0, 0, 180))
    for i, sl in enumerate(_wrap(sub, 28)):
        draw.text((40, banner_y + 20 + i * 52), sl, font=fb, fill=(255, 255, 255))

    draw.text((w - 320, h - 60), "[DRY-RUN PLACEHOLDER]", font=fs, fill=(100, 100, 100))
    img.save(str(out_path), "PNG")
    logger.info("Saved placeholder image: %s", out_path)


# ---------------------------------------------------------------------------
# Real image API
# ---------------------------------------------------------------------------

def generate_real_image(scene: dict[str, Any], out_path: Path) -> None:
    if not config.IMAGE_API_ENDPOINT or not config.IMAGE_API_KEY:
        raise EnvironmentError(
            "IMAGE_API_ENDPOINT and IMAGE_API_KEY must be set in .env for real mode."
        )
    prompt = scene.get("image_prompt", "")
    headers = {
        "Authorization": f"Bearer {config.IMAGE_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "width": config.TARGET_WIDTH,
        "height": config.TARGET_HEIGHT,
    }
    logger.info("Image API → scene %s …", scene.get("scene_number"))
    resp = requests.post(config.IMAGE_API_ENDPOINT, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()

    data = resp.json()
    image_bytes: bytes | None = None

    if "url" in data:
        image_bytes = requests.get(data["url"], timeout=60).content
    elif "data" in data and isinstance(data["data"], list):
        first = data["data"][0]
        if "url" in first:
            image_bytes = requests.get(first["url"], timeout=60).content
        elif "b64_json" in first:
            import base64
            image_bytes = base64.b64decode(first["b64_json"])
    elif "image" in data:
        import base64
        image_bytes = base64.b64decode(data["image"])

    if image_bytes is None:
        raise RuntimeError(
            f"Unrecognised image API response: {json.dumps(data)[:300]}"
        )
    out_path.write_bytes(image_bytes)
    logger.info("Saved real image: %s", out_path)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def generate_image(scene: dict[str, Any], out_path: Path, mode: str) -> None:
    """
    mode:
      'dry'   → Pillow gradient placeholder (no network)
      'free'  → Pollinations.ai (free, no API key)
      'real'  → Your own IMAGE_API_ENDPOINT
    """
    if mode == "dry":
        generate_placeholder_image(scene, out_path)
    elif mode == "free":
        generate_pollinations_image(scene, out_path)
    elif mode == "real":
        generate_real_image(scene, out_path)
    else:
        raise ValueError(f"Unknown image mode: '{mode}'")
