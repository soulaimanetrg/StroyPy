"""
image_client.py — Generates scene images.

Modes:
  dry   → Pillow gradient placeholder (no network, pipeline test only)
  free  → Pollinations.ai Flux — free, no API key, real AI cartoon images
  real  → Your own IMAGE_API_ENDPOINT + IMAGE_API_KEY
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
from prompt_builder import build_image_prompt

logger = logging.getLogger("orangino")

POLLINATIONS_BASE = "https://image.pollinations.ai/prompt"

try:
    from PIL import Image, ImageDraw, ImageFont
    PILLOW_OK = True
except ImportError:
    PILLOW_OK = False


# ---------------------------------------------------------------------------
# Pollinations.ai  (free, no key, clean English prompts)
# ---------------------------------------------------------------------------

def generate_pollinations_image(scene: dict[str, Any], out_path: Path) -> None:
    positive, negative = build_image_prompt(scene)

    # Deterministic seed so rerunning produces the same image
    seed_str = f"{scene.get('_episode_number', 0)}-{scene.get('scene_number', 0)}"
    seed = int(hashlib.md5(seed_str.encode()).hexdigest(), 16) % 2**31

    params = {
        "width":    config.TARGET_WIDTH,
        "height":   config.TARGET_HEIGHT,
        "nologo":   "true",
        "enhance":  "true",       # Pollinations auto-enhance for better quality
        "seed":     seed,
        "model":    "flux",
        "negative": urllib.parse.quote(negative),
    }
    encoded_prompt = urllib.parse.quote(positive)
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{POLLINATIONS_BASE}/{encoded_prompt}?{query}"

    logger.info(
        "Pollinations → EP%s SC%s | seed=%s | %d chars prompt",
        scene.get("_episode_number"), scene.get("scene_number"),
        seed, len(positive),
    )

    for attempt in range(1, 4):
        try:
            resp = requests.get(url, timeout=180, stream=True)
            resp.raise_for_status()
            ct = resp.headers.get("Content-Type", "")
            if "image" not in ct:
                raise RuntimeError(
                    f"Pollinations returned non-image ({ct}): {resp.text[:200]}"
                )
            data = resp.content
            if len(data) < 5000:
                raise RuntimeError(
                    f"Pollinations image too small ({len(data)} bytes) — likely an error response"
                )
            out_path.write_bytes(data)
            logger.info("Saved image (%d KB): %s", len(data) // 1024, out_path)
            return
        except Exception as exc:
            if attempt == 3:
                raise RuntimeError(
                    f"Pollinations failed after 3 attempts for "
                    f"EP{scene.get('_episode_number')} SC{scene.get('scene_number')}: {exc}"
                ) from exc
            wait = 10 * attempt
            logger.warning("Attempt %d failed (%s) — retrying in %ds …", attempt, exc, wait)
            time.sleep(wait)


# ---------------------------------------------------------------------------
# Pillow placeholder  (dry-run only — coloured debug overlay)
# ---------------------------------------------------------------------------

_LOCATION_COLORS = {
    "family_home":       ((50, 35, 25),   (110, 70, 50)),
    "market":            ((190, 130, 50),  (235, 185, 90)),
    "bakery":            ((170, 110, 40),  (220, 160, 80)),
    "hospital":          ((170, 190, 210), (200, 220, 240)),
    "school":            (( 90, 130, 170), (150, 190, 220)),
    "factory":           ((210, 170,  90), (240, 210, 140)),
    "sweet_hearts_home": ((150,  90, 190), (200, 150, 230)),
    "sour_shop":         (( 35,  45,  35), ( 70,  80,  60)),
}
_DEFAULT_COLORS = ((75, 75, 95), (125, 125, 155))


def _gradient(w, h, top, bot):
    img = Image.new("RGB", (w, h))
    for y in range(h):
        t = y / h
        r, g, b = (int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            img.putpixel((x, y), (r, g, b))
    return img


def _font(size):
    for name in ["DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "FreeSansBold.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except (IOError, OSError):
            pass
    return ImageFont.load_default()


def _wrap(text, max_chars=34):
    words = text.split()
    lines, cur = [], ""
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
        raise ImportError("Pillow required for dry-run.  pip install Pillow")
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    top, bot = _LOCATION_COLORS.get(scene.get("location_id", ""), _DEFAULT_COLORS)
    img = _gradient(w, h, top, bot)
    draw = ImageDraw.Draw(img)
    fb, fm, fs = _font(52), _font(38), _font(28)
    ep, sc = scene.get("_episode_number", "?"), scene.get("scene_number", "?")
    draw.text((40, 60),  f"EP {ep}  •  SC {sc}", font=fb, fill=(255, 220, 100))
    draw.text((40, 140), scene.get("location_id", "").upper(), font=fm, fill=(200, 240, 255))
    draw.text((40, 240), "CHARS: " + ", ".join(scene.get("characters", [])), font=fs, fill=(255, 255, 255))
    draw.text((40, 310), scene.get("visual_action", ""), font=fs, fill=(255, 220, 180))
    draw.text((40, 380), scene.get("emotion", ""), font=fs, fill=(255, 160, 160))
    sub = scene.get("subtitle_darija", "")
    draw.rectangle([(0, h - 200), (w, h - 40)], fill=(0, 0, 0, 160))
    for i, sl in enumerate(_wrap(sub, 28)):
        draw.text((40, h - 190 + i * 56), sl, font=fb, fill=(255, 255, 255))
    draw.text((w - 340, h - 55), "[DRY-RUN PLACEHOLDER]", font=fs, fill=(120, 120, 120))
    img.save(str(out_path), "PNG")
    logger.info("Saved placeholder: %s", out_path)


# ---------------------------------------------------------------------------
# Real image API
# ---------------------------------------------------------------------------

def generate_real_image(scene: dict[str, Any], out_path: Path) -> None:
    if not config.IMAGE_API_ENDPOINT or not config.IMAGE_API_KEY:
        raise EnvironmentError("Set IMAGE_API_ENDPOINT and IMAGE_API_KEY in .env")
    prompt = scene.get("image_prompt", "")
    headers = {"Authorization": f"Bearer {config.IMAGE_API_KEY}", "Content-Type": "application/json"}
    payload = {"prompt": prompt, "width": config.TARGET_WIDTH, "height": config.TARGET_HEIGHT}
    resp = requests.post(config.IMAGE_API_ENDPOINT, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    image_bytes = None
    if "url" in data:
        image_bytes = requests.get(data["url"], timeout=60).content
    elif "data" in data and isinstance(data["data"], list):
        first = data["data"][0]
        image_bytes = (requests.get(first["url"], timeout=60).content if "url" in first
                       else __import__("base64").b64decode(first.get("b64_json", "")))
    elif "image" in data:
        image_bytes = __import__("base64").b64decode(data["image"])
    if not image_bytes:
        raise RuntimeError(f"Unrecognised image API response: {json.dumps(data)[:300]}")
    out_path.write_bytes(image_bytes)
    logger.info("Saved real image: %s", out_path)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def generate_image(scene: dict[str, Any], out_path: Path, mode: str) -> None:
    if mode == "dry":
        generate_placeholder_image(scene, out_path)
    elif mode == "free":
        generate_pollinations_image(scene, out_path)
    elif mode == "real":
        generate_real_image(scene, out_path)
    else:
        raise ValueError(f"Unknown image mode: '{mode}'")
