"""
prompt_builder.py — Builds clean English-only image prompts optimized for
Pollinations.ai Flux model.

The JSON image_prompt contains embedded Arabic text (location descriptions)
which confuses image generators.  This module builds a focused, clean English
prompt from structured scene data instead.
"""
from typing import Any

# ---------------------------------------------------------------------------
# Character visual anchors — English only, matches the JSON
# ---------------------------------------------------------------------------
_CHAR_ANCHORS: dict[str, str] = {
    "orangino":  "young anthropomorphic orange boy, small round orange fruit head, human child body, big expressive brown eyes, tired innocent face, worn beige Moroccan child clothes",
    "lwimina":   "anthropomorphic orange woman, mature round orange fruit face, Moroccan traditional house dress, tense expressive eyes",
    "mkhiyar":   "tall anthropomorphic cucumber man, green elongated cucumber head and body, stern thick eyebrows, traditional Moroccan jellaba",
    "zaazaa":    "old anthropomorphic seed vendor, warm wrinkled face, Moroccan market clothes, small wooden cart with seeds and peanuts",
    "batatinou": "anthropomorphic potato boy, round bumpy potato head, street clothes, mischievous grin, big lively eyes",
    "hammou":    "kind elderly Moroccan baker, round warm human face, flour-dusted apron, soft smile",
    "frezita":   "anthropomorphic strawberry girl, red strawberry-shaped head with tiny yellow seeds, pink Moroccan dress, warm kind eyes",
    "kabouso":   "jealous anthropomorphic baker character, sour pinched expression, dark flour-stained apron, bitter look",
    "felfoulou": "anthropomorphic pepper boy, school uniform, smug bully expression, cocky posture",
    "zitouna":   "anthropomorphic olive woman, green oval olive face, round glasses, Moroccan teacher outfit, calm expression",
    "romman":    "wealthy anthropomorphic pomegranate man, elegant dark suit, mysterious calm eyes, dignified posture",
    "mandarino": "small anthropomorphic mandarin orange boy, smaller than Orangino, scared wide eyes, simple worn clothes",
    "sour_lemon": "anthropomorphic lemon man, yellow sharp-featured lemon face, expensive but dirty shop-owner clothes, shifty eyes",
}

# ---------------------------------------------------------------------------
# Location descriptions — English only
# ---------------------------------------------------------------------------
_LOCATION_EN: dict[str, str] = {
    "family_home":       "simple Moroccan riad interior, old hand-painted zellige tiles, wooden carved door, dim warm lantern light, cramped suffocating atmosphere",
    "market":            "busy Moroccan souk marketplace, colorful fruit and vegetable stalls, warm afternoon sunlight, wooden crates, crowd of people passing",
    "bakery":            "old traditional Moroccan bakery, large stone bread oven, flour sacks stacked against wall, warm golden glowing light",
    "hospital":          "simple Moroccan hospital room, white metal bed, pale blue curtain, soft cold light, quiet sad atmosphere",
    "school":            "Moroccan classroom, old wooden desks, green chalkboard, morning light through window, children watching attentively",
    "factory":           "bright modern candy factory, clean production line conveyor belts, warm orange color scheme, Orangino brand logo on wall",
    "sweet_hearts_home": "warm Moroccan children's community center, open courtyard, colorful zellige mosaic, cheerful light, hopeful joyful atmosphere",
    "sour_shop":         "narrow dim candy shop, heavy cardboard boxes stacked high, dusty old shelves, cold suspicious atmosphere",
}

_DEFAULT_LOCATION = "Moroccan urban setting, warm afternoon light"

# ---------------------------------------------------------------------------
# Style suffix — always appended
# ---------------------------------------------------------------------------
_STYLE = (
    "glossy 3D Pixar-style cartoon render, anthropomorphic fruit and vegetable characters, "
    "Moroccan setting, big highly expressive eyes, dramatic cinematic lighting, "
    "vivid saturated colors, 4K sharp detail, vertical 9:16 composition. "
    "No text, no watermark, no realistic humans, no extra limbs, no distorted faces."
)

_NEGATIVE = (
    "realistic, photographic, blurry, low quality, distorted anatomy, extra fingers, "
    "text, watermark, logo, human faces, western setting, flat 2D, sketch"
)


def build_image_prompt(scene: dict[str, Any]) -> tuple[str, str]:
    """
    Returns (positive_prompt, negative_prompt) — both English-only strings.
    """
    char_ids: list[str] = scene.get("characters", [])
    char_descs = []
    for cid in char_ids:
        anchor = _CHAR_ANCHORS.get(cid)
        if anchor:
            char_descs.append(anchor)

    loc_id = scene.get("location_id", "")
    location = _LOCATION_EN.get(loc_id, _DEFAULT_LOCATION)

    action = scene.get("visual_action", "")
    emotion = scene.get("emotion", "")

    parts = []
    if char_descs:
        parts.append("Characters: " + "; ".join(char_descs))
    parts.append(f"Setting: {location}")
    if action:
        parts.append(f"Scene action: {action}")
    if emotion:
        parts.append(f"Emotional mood: {emotion}")
    parts.append(_STYLE)

    positive = " | ".join(parts)
    return positive, _NEGATIVE
