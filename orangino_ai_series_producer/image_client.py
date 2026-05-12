"""
image_client.py — Scene image generation.

IMAGE_PROVIDER options (set in .env):
  pollinations → Pollinations.ai Flux (free, no key, good quality)
  gemini       → Google Gemini image models (GOOGLE_API_KEY required)
                 Free tier: gemini-2.5-flash-image (default)
                 Paid tier: imagen-4.0-generate-001 (best quality, native 9:16)
  custom       → Your own IMAGE_API_ENDPOINT + IMAGE_API_KEY
  dry          → Pillow gradient placeholder (no network, pipeline test only)

Gemini model routing (auto-detected from GEMINI_IMAGE_MODEL):
  gemini-*     → /generateContent endpoint  (free tier, good quality)
  imagen-*     → /predict endpoint          (paid plan, native 9:16, best quality)
"""
import base64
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

# Best resolution for Pollinations portrait — same 9:16 ratio, less distortion
_POLL_WIDTH  = 768
_POLL_HEIGHT = 1360


# ── Pollinations.ai ──────────────────────────────────────────────────────────

def _pollinations_url(positive: str, negative: str, seed: int) -> str:
    params = {
        "width":    _POLL_WIDTH,
        "height":   _POLL_HEIGHT,
        "nologo":   "true",
        "enhance":  "true",
        "safe":     "false",
        "seed":     seed,
        "model":    "flux",
    }
    if negative:
        params["negative"] = urllib.parse.quote(negative, safe="")
    enc = urllib.parse.quote(positive, safe="")
    qs  = "&".join(f"{k}={v}" for k, v in params.items())
    return f"https://image.pollinations.ai/prompt/{enc}?{qs}"


def generate_pollinations_image(scene: dict[str, Any], out_path: Path) -> None:
    positive, negative = build_image_prompt(scene)
    seed_str = f"{scene.get('_episode_number',0)}-{scene.get('scene_number',0)}"
    seed = int(hashlib.md5(seed_str.encode()).hexdigest(), 16) % (2**31)
    url  = _pollinations_url(positive, negative, seed)

    logger.info(
        "Pollinations → EP%s SC%s | seed=%s",
        scene.get("_episode_number"), scene.get("scene_number"), seed,
    )

    for attempt in range(1, 5):
        try:
            resp = requests.get(url, timeout=180)
            resp.raise_for_status()
            ct = resp.headers.get("Content-Type", "")
            if "image" not in ct:
                raise RuntimeError(f"Non-image response ({ct}): {resp.text[:200]}")
            if len(resp.content) < 10_000:
                raise RuntimeError(f"Image too small ({len(resp.content)} B) — likely error page")
            out_path.write_bytes(resp.content)
            logger.info("Saved image (%d KB): %s", len(resp.content)//1024, out_path)
            return
        except Exception as exc:
            if attempt == 4:
                raise RuntimeError(
                    f"Pollinations failed (EP{scene.get('_episode_number')} "
                    f"SC{scene.get('scene_number')}): {exc}"
                ) from exc
            wait = 15 * attempt
            logger.warning("Attempt %d failed: %s — retry in %ds", attempt, exc, wait)
            time.sleep(wait)


# ── Google Gemini image generation ───────────────────────────────────────────
#
# Two different API styles depending on the model:
#
#   gemini-*-image  →  /generateContent  (free tier, returns inlineData)
#   imagen-*        →  /predict          (paid plan, returns bytesBase64Encoded)
#
_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models/{model}"


def _gemini_check_key() -> None:
    if not config.GOOGLE_API_KEY:
        raise EnvironmentError(
            "GOOGLE_API_KEY not set.\n"
            "1. Go to https://aistudio.google.com/app/apikey\n"
            "2. Create an API key (free)\n"
            "3. Add GOOGLE_API_KEY=your-key to .env\n"
            "4. Set IMAGE_PROVIDER=gemini in .env"
        )


class _GeminiRateLimit(Exception):
    """429 — retryable, handled separately from RuntimeError."""


def _gemini_handle_error(resp: Any) -> None:
    """Raise a clear error for common Gemini HTTP status codes."""
    if resp.status_code == 400:
        try:
            msg = resp.json().get("error", {}).get("message", resp.text[:300])
        except Exception:
            msg = resp.text[:300]
        raise RuntimeError(f"Gemini 400 Bad Request: {msg}")
    if resp.status_code == 403:
        raise EnvironmentError(
            "Gemini API returned 403 Forbidden.\n"
            "Check your GOOGLE_API_KEY and that the model is enabled."
        )
    if resp.status_code == 429:
        raise _GeminiRateLimit("Gemini API rate limit (429) — will retry.")
    resp.raise_for_status()


# ── gemini-*-image  →  generateContent ──────────────────────────────────────

def _gemini_generate_content(scene: dict[str, Any], out_path: Path, model: str) -> None:
    """
    Uses the Gemini generateContent endpoint for image-capable Gemini models.
    Free tier. Works with: gemini-2.5-flash-image, gemini-3.1-flash-image-preview, etc.
    """
    positive, _ = build_image_prompt(scene)
    url = (
        f"{_GEMINI_BASE.format(model=model)}:generateContent"
        f"?key={config.GOOGLE_API_KEY}"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Generate a single high-quality vertical illustration "
                            f"for an animated children's series. {positive}"
                        )
                    }
                ]
            }
        ],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
        },
    }

    logger.info(
        "Gemini generateContent → EP%s SC%s | model=%s",
        scene.get("_episode_number"), scene.get("scene_number"), model,
    )

    for attempt in range(1, 4):
        try:
            resp = requests.post(url, json=payload, timeout=120)
            _gemini_handle_error(resp)

            data = resp.json()
            parts = (
                data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [])
            )
            image_bytes = None
            for part in parts:
                inline = part.get("inlineData", {})
                if inline.get("mimeType", "").startswith("image"):
                    image_bytes = base64.b64decode(inline["data"])
                    break

            if not image_bytes:
                raise RuntimeError(
                    f"No image in Gemini generateContent response.\n"
                    f"Parts: {json.dumps(parts)[:400]}"
                )
            if len(image_bytes) < 10_000:
                raise RuntimeError(
                    f"Gemini image too small ({len(image_bytes)} B)"
                )

            out_path.write_bytes(image_bytes)
            logger.info(
                "Saved Gemini image (%d KB): %s",
                len(image_bytes) // 1024, out_path,
            )
            return

        except (EnvironmentError, RuntimeError):
            raise
        except _GeminiRateLimit as exc:
            if attempt == 3:
                raise RuntimeError(
                    f"Gemini rate-limited after 3 attempts — try again in a minute."
                ) from exc
            wait = 30 * attempt
            logger.warning("Rate limit (429) — retry in %ds", wait)
            time.sleep(wait)
        except Exception as exc:
            if attempt == 3:
                raise RuntimeError(
                    f"Gemini generateContent failed after 3 attempts "
                    f"(EP{scene.get('_episode_number')} SC{scene.get('scene_number')}): {exc}"
                ) from exc
            wait = 10 * attempt
            logger.warning("Attempt %d failed: %s — retry in %ds", attempt, exc, wait)
            time.sleep(wait)


# ── imagen-*  →  predict (paid plan) ────────────────────────────────────────

def _gemini_imagen_predict(scene: dict[str, Any], out_path: Path, model: str) -> None:
    """
    Uses the Imagen predict endpoint.
    Requires a paid Google AI Studio / Vertex AI plan.
    Supports native 9:16 aspect ratio — zero distortion.
    """
    positive, _ = build_image_prompt(scene)
    url = (
        f"{_GEMINI_BASE.format(model=model)}:predict"
        f"?key={config.GOOGLE_API_KEY}"
    )
    payload = {
        "instances": [{"prompt": positive}],
        "parameters": {
            "sampleCount":      1,
            "aspectRatio":      "9:16",
            "safetySetting":    "block_low_and_above",
            "personGeneration": "dont_allow",
        },
    }

    logger.info(
        "Gemini Imagen predict → EP%s SC%s | model=%s",
        scene.get("_episode_number"), scene.get("scene_number"), model,
    )

    for attempt in range(1, 4):
        try:
            resp = requests.post(url, json=payload, timeout=120)
            _gemini_handle_error(resp)

            data        = resp.json()
            predictions = data.get("predictions", [])
            if not predictions:
                raise RuntimeError(
                    f"Imagen returned no predictions. Response: {json.dumps(data)[:400]}"
                )
            b64_data = predictions[0].get("bytesBase64Encoded", "")
            if not b64_data:
                raise RuntimeError(
                    f"Imagen missing bytesBase64Encoded. Keys: {list(predictions[0].keys())}"
                )

            image_bytes = base64.b64decode(b64_data)
            if len(image_bytes) < 10_000:
                raise RuntimeError(f"Imagen image too small ({len(image_bytes)} B)")

            out_path.write_bytes(image_bytes)
            logger.info(
                "Saved Imagen image (%d KB): %s",
                len(image_bytes) // 1024, out_path,
            )
            return

        except (EnvironmentError, RuntimeError):
            raise
        except _GeminiRateLimit as exc:
            if attempt == 3:
                raise RuntimeError(
                    "Imagen rate-limited after 3 attempts — try again in a minute."
                ) from exc
            wait = 30 * attempt
            logger.warning("Rate limit (429) — retry in %ds", wait)
            time.sleep(wait)
        except Exception as exc:
            if attempt == 3:
                raise RuntimeError(
                    f"Imagen predict failed after 3 attempts "
                    f"(EP{scene.get('_episode_number')} SC{scene.get('scene_number')}): {exc}"
                ) from exc
            wait = 10 * attempt
            logger.warning("Attempt %d failed: %s — retry in %ds", attempt, exc, wait)
            time.sleep(wait)


# ── Public Gemini dispatcher ─────────────────────────────────────────────────

def generate_gemini_image(scene: dict[str, Any], out_path: Path) -> None:
    """
    Auto-routes to the correct Gemini API based on model name:
      gemini-*   →  generateContent (free tier)
      imagen-*   →  predict         (paid plan, native 9:16)
    """
    _gemini_check_key()
    model = config.GEMINI_IMAGE_MODEL.strip()
    if model.startswith("imagen"):
        _gemini_imagen_predict(scene, out_path, model)
    else:
        _gemini_generate_content(scene, out_path, model)


# ── Custom image API ─────────────────────────────────────────────────────────

def generate_custom_image(scene: dict[str, Any], out_path: Path) -> None:
    if not config.IMAGE_API_ENDPOINT or not config.IMAGE_API_KEY:
        raise EnvironmentError(
            "Set IMAGE_API_ENDPOINT and IMAGE_API_KEY in .env for IMAGE_PROVIDER=custom"
        )
    positive, _ = build_image_prompt(scene)
    headers = {
        "Authorization": f"Bearer {config.IMAGE_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": positive,
        "width":  config.TARGET_WIDTH,
        "height": config.TARGET_HEIGHT,
    }
    resp = requests.post(config.IMAGE_API_ENDPOINT, headers=headers,
                         json=payload, timeout=120)
    resp.raise_for_status()
    data = resp.json()

    image_bytes = None
    if "url" in data:
        image_bytes = requests.get(data["url"], timeout=60).content
    elif "data" in data and isinstance(data["data"], list):
        first = data["data"][0]
        image_bytes = (requests.get(first["url"], timeout=60).content if "url" in first
                       else base64.b64decode(first.get("b64_json", "")))
    elif "image" in data:
        image_bytes = base64.b64decode(data["image"])

    if not image_bytes:
        raise RuntimeError(f"Unrecognised image API response: {json.dumps(data)[:300]}")
    out_path.write_bytes(image_bytes)
    logger.info("Saved image: %s", out_path)


# ── Dry-run placeholder ──────────────────────────────────────────────────────

try:
    from PIL import Image, ImageDraw, ImageFont
    _PILLOW = True
except ImportError:
    _PILLOW = False

_LOC_COLORS = {
    "family_home":       ((50,35,25),   (110,70,50)),
    "market":            ((190,130,50), (235,185,90)),
    "bakery":            ((170,110,40), (220,160,80)),
    "hospital":          ((170,190,210),(200,220,240)),
    "school":            ((90,130,170), (150,190,220)),
    "factory":           ((210,170,90), (240,210,140)),
    "sweet_hearts_home": ((150,90,190), (200,150,230)),
    "sour_shop":         ((35,45,35),   (70,80,60)),
}


def generate_placeholder_image(scene: dict[str, Any], out_path: Path) -> None:
    if not _PILLOW:
        raise ImportError("pip install Pillow")
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    top, bot = _LOC_COLORS.get(scene.get("location_id",""), ((75,75,95),(125,125,155)))
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y/h
        r,g,b = (int(top[i]+(bot[i]-top[i])*t) for i in range(3))
        draw.line([(0,y),(w,y)], fill=(r,g,b))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 52)
        fsm  = ImageFont.truetype("DejaVuSans.ttf", 32)
    except:
        font = fsm = ImageFont.load_default()
    ep,sc = scene.get("_episode_number","?"), scene.get("scene_number","?")
    draw.text((40,60),  f"[DRY-RUN] EP{ep} SC{sc}", font=font, fill=(255,220,100))
    draw.text((40,140), scene.get("location_id","").upper(), font=fsm, fill=(200,240,255))
    draw.text((40,210), ", ".join(scene.get("characters",[])), font=fsm, fill=(255,255,255))
    draw.text((40,280), scene.get("visual_action","")[:80], font=fsm, fill=(255,220,180))
    sub = scene.get("subtitle_darija","")
    draw.rectangle([(0,h-180),(w,h-20)], fill=(0,0,0))
    draw.text((40,h-170), sub[:60], font=font, fill=(255,255,255))
    img.save(str(out_path), "PNG")
    logger.info("Placeholder image: %s", out_path)


# ── Public entry ─────────────────────────────────────────────────────────────

def generate_image(scene: dict[str, Any], out_path: Path, mode: str) -> None:
    """
    mode: 'dry' | 'free' | 'real'
    Image provider comes from config.IMAGE_PROVIDER for free/real modes.
    """
    if mode == "dry":
        generate_placeholder_image(scene, out_path)
    elif mode in ("free", "real"):
        provider = config.IMAGE_PROVIDER.lower()
        if provider == "pollinations":
            generate_pollinations_image(scene, out_path)
        elif provider == "gemini":
            generate_gemini_image(scene, out_path)
        elif provider == "custom":
            generate_custom_image(scene, out_path)
        else:
            raise ValueError(
                f"Unknown IMAGE_PROVIDER='{provider}'. "
                "Valid options: pollinations | gemini | custom"
            )
    else:
        raise ValueError(f"Unknown mode: '{mode}'")
