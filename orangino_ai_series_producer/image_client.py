"""
image_client.py — Generates scene images.

Dry-run:  Creates a 1080x1920 Pillow placeholder with gradient background,
          character names, location, visual action, and emotion labels.
Real mode: POSTs to IMAGE_API_ENDPOINT with the scene image_prompt.
           Saves the response as image.png.
"""
import io
import json
import logging
import time
from pathlib import Path
from typing import Any

import requests

import config

logger = logging.getLogger("orangino")

# Pillow is optional (needed only for dry-run)
try:
    from PIL import Image, ImageDraw, ImageFont
    PILLOW_OK = True
except ImportError:
    PILLOW_OK = False


# ---------------------------------------------------------------------------
# Colour palette per location (for dry-run placeholder)
# ---------------------------------------------------------------------------
_LOCATION_COLORS: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    "family_home":    ((60, 40, 30), (120, 80, 60)),
    "market":         ((200, 140, 60), (240, 190, 100)),
    "bakery":         ((180, 120, 50), (230, 170, 90)),
    "hospital":       ((180, 200, 220), (210, 230, 245)),
    "school":         ((100, 140, 180), (160, 200, 230)),
    "factory":        ((220, 180, 100), (245, 220, 150)),
    "sweet_hearts_home": ((160, 100, 200), (210, 160, 240)),
    "sour_shop":      ((40, 50, 40), (80, 90, 70)),
}
_DEFAULT_COLORS = ((80, 80, 100), (130, 130, 160))


def _gradient_image(width: int, height: int, top: tuple, bottom: tuple) -> "Image.Image":
    img = Image.new("RGB", (width, height))
    for y in range(height):
        t = y / height
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        for x in range(width):
            img.putpixel((x, y), (r, g, b))
    return img


def _try_font(size: int) -> "ImageFont.FreeTypeFont | ImageFont.ImageFont":
    for name in ["DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "FreeSansBold.ttf", "FreeSans.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except (IOError, OSError):
            pass
    return ImageFont.load_default()


def _wrap(text: str, max_chars: int = 30) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for w in words:
        if len(current) + len(w) + 1 > max_chars:
            if current:
                lines.append(current)
            current = w
        else:
            current = (current + " " + w).strip()
    if current:
        lines.append(current)
    return lines or [text]


def generate_placeholder_image(scene: dict[str, Any], out_path: Path) -> None:
    if not PILLOW_OK:
        raise ImportError("Pillow is required for dry-run image generation. Run: pip install Pillow")

    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    loc_id = scene.get("location_id", "")
    top_col, bot_col = _LOCATION_COLORS.get(loc_id, _DEFAULT_COLORS)
    img = _gradient_image(w, h, top_col, bot_col)
    draw = ImageDraw.Draw(img)

    font_big = _try_font(52)
    font_med = _try_font(38)
    font_sml = _try_font(28)

    # Episode / scene badge
    ep_num = scene.get("_episode_number", "?")
    sc_num = scene.get("scene_number", "?")
    badge = f"EP {ep_num}  •  SC {sc_num}"
    draw.text((40, 60), badge, font=font_big, fill=(255, 220, 100))

    # Location
    draw.text((40, 140), f"📍 {loc_id.upper()}", font=font_med, fill=(200, 240, 255))

    # Characters
    chars = scene.get("characters", [])
    draw.text((40, 210), "CHARACTERS:", font=font_sml, fill=(180, 180, 180))
    draw.text((40, 248), " • ".join(chars), font=font_sml, fill=(255, 255, 255))

    # Visual action
    action = scene.get("visual_action", "")
    draw.text((40, 320), "ACTION:", font=font_sml, fill=(180, 180, 180))
    y = 358
    for line in _wrap(action, 36):
        draw.text((40, y), line, font=font_sml, fill=(255, 220, 180))
        y += 36

    # Emotion
    emotion = scene.get("emotion", "")
    draw.text((40, y + 20), "EMOTION:", font=font_sml, fill=(180, 180, 180))
    draw.text((40, y + 58), emotion, font=font_sml, fill=(255, 160, 160))

    # Dialogue
    dialogues = scene.get("dialogue", [])
    dy = h // 2 + 60
    draw.text((40, dy - 50), "DIALOGUE:", font=font_sml, fill=(180, 180, 180))
    for dlg in dialogues[:4]:
        speaker = dlg.get("character_name", dlg.get("character_id", ""))
        line = dlg.get("line_darija", "")
        draw.text((40, dy), f"{speaker}:", font=font_sml, fill=(100, 255, 200))
        dy += 34
        for tl in _wrap(line, 38):
            draw.text((60, dy), tl, font=font_sml, fill=(255, 255, 255))
            dy += 30
        dy += 10

    # Subtitle banner at bottom
    subtitle = scene.get("subtitle_darija", "")
    banner_y = h - 200
    draw.rectangle([(0, banner_y), (w, banner_y + 160)], fill=(0, 0, 0, 180))
    for si, sl in enumerate(_wrap(subtitle, 28)):
        draw.text((40, banner_y + 20 + si * 52), sl, font=font_big, fill=(255, 255, 255))

    # Watermark
    draw.text((w - 300, h - 60), "[DRY-RUN PLACEHOLDER]", font=font_sml, fill=(100, 100, 100))

    img.save(str(out_path), "PNG")
    logger.info("Saved placeholder image: %s", out_path)


def generate_real_image(scene: dict[str, Any], out_path: Path) -> None:
    if not config.IMAGE_API_ENDPOINT or not config.IMAGE_API_KEY:
        raise EnvironmentError(
            "IMAGE_API_ENDPOINT and IMAGE_API_KEY must be set for real image generation."
        )

    prompt = scene.get("image_prompt", "")
    if not prompt:
        raise ValueError(f"Scene has no image_prompt: scene {scene.get('scene_number')}")

    headers = {
        "Authorization": f"Bearer {config.IMAGE_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "width": config.TARGET_WIDTH,
        "height": config.TARGET_HEIGHT,
    }

    logger.info("Calling image API for scene %s …", scene.get("scene_number"))
    resp = requests.post(config.IMAGE_API_ENDPOINT, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()

    data = resp.json()
    # Support common response shapes: {url:...}, {image:...base64}, {data:[{url:...}]}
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
        raise RuntimeError(f"Unrecognised image API response shape: {json.dumps(data)[:300]}")

    out_path.write_bytes(image_bytes)
    logger.info("Saved real image: %s", out_path)


def generate_image(scene: dict[str, Any], out_path: Path, dry_run: bool) -> None:
    if dry_run:
        generate_placeholder_image(scene, out_path)
    else:
        generate_real_image(scene, out_path)
