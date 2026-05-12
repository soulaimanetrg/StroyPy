"""
main.py — CLI entry point for the Orangino AI Series Producer.

Usage:
  python main.py --episode 1 --dry-run          # gradient placeholders, no network
  python main.py --episode 1 --scene 1 --free   # single scene test (save quota)
  python main.py --episode 1 --free             # full episode, free AI images
  python main.py --all --free                   # all 14 episodes, free AI images
  python main.py --episode 1                    # real APIs (keys required)
  python main.py --all                          # all episodes, real APIs
"""
import argparse
import logging
import sys
from pathlib import Path
from typing import Any

import config
from utils import load_story, episode_dir, scene_dir, write_json, ffmpeg_available, logger
from image_client import generate_image
from video_client import generate_video
from tts_client import generate_dialogue_audio
from renderer import write_ass, render_scene, concat_scenes


# ---------------------------------------------------------------------------
# Episode plan
# ---------------------------------------------------------------------------

def build_episode_plan(episode: dict[str, Any]) -> dict[str, Any]:
    return {
        "series_id": "orangino_s1",
        "episode_number": episode["episode_number"],
        "episode_title": episode["episode_title"],
        "duration_seconds": episode["duration_seconds"],
        "episode_summary_darija": episode.get("episode_summary_darija", ""),
        "episode_hook": episode.get("episode_hook", ""),
        "scenes": episode["scenes"],
    }


# ---------------------------------------------------------------------------
# Single scene
# ---------------------------------------------------------------------------

def process_scene(
    scene: dict[str, Any],
    ep_num: int,
    ep_out_dir: Path,
    mode: str,
) -> Path:
    sc_num = scene["scene_number"]
    sc_dir = scene_dir(ep_out_dir, sc_num)
    scene = dict(scene, _episode_number=ep_num)

    image_path      = sc_dir / "image.png"
    raw_video_path  = sc_dir / "raw_video.mp4"
    audio_path      = sc_dir / "dialogue.mp3"
    subtitle_path   = sc_dir / "subtitle.ass"
    scene_final     = sc_dir / "scene_final.mp4"

    logger.info("── Scene %s/%s ──────────────────────────────", ep_num, sc_num)

    generate_image(scene, image_path, mode=mode)
    generate_video(scene, image_path, raw_video_path, mode=mode)
    generate_dialogue_audio(scene, audio_path)

    subtitle = scene.get("subtitle_darija", "")
    write_ass(subtitle, config.SCENE_DURATION_SECONDS, subtitle_path)

    render_scene(raw_video_path, audio_path, subtitle_path, scene_final)
    return scene_final


# ---------------------------------------------------------------------------
# Single episode (optionally filtered to one scene)
# ---------------------------------------------------------------------------

def process_episode(
    episode: dict[str, Any],
    output_dir: str,
    mode: str,
    scene_filter: int | None = None,
) -> Path | None:
    ep_num = episode["episode_number"]
    ep_out = episode_dir(output_dir, ep_num)
    logger.info("══ Episode %02d: %s ══════════════════════════", ep_num, episode.get("episode_title", ""))

    write_json(ep_out / "episode_plan.json", build_episode_plan(episode))

    scenes = episode["scenes"]

    # ── Single-scene mode ────────────────────────────────────────────────────
    if scene_filter is not None:
        matched = [s for s in scenes if s["scene_number"] == scene_filter]
        if not matched:
            avail = [s["scene_number"] for s in scenes]
            logger.error(
                "Scene %d not found in episode %d. Available scenes: %s",
                scene_filter, ep_num, avail,
            )
            sys.exit(1)
        sf = process_scene(matched[0], ep_num, ep_out, mode=mode)
        logger.info("✓ Scene %02d complete → %s", scene_filter, sf)
        return sf

    # ── Full episode ─────────────────────────────────────────────────────────
    scene_finals: list[Path] = []
    for scene in scenes:
        sf = process_scene(scene, ep_num, ep_out, mode=mode)
        scene_finals.append(sf)

    ep_final = ep_out / f"orangino_s1_episode_{ep_num:02d}_final.mp4"
    concat_scenes(scene_finals, ep_final)
    logger.info("✓ Episode %02d complete → %s", ep_num, ep_final)
    return ep_final


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Orangino AI Series Producer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Modes (pick one):
  --dry-run   No network calls. Coloured gradient placeholders + silent audio.
              Use to verify the full pipeline works before spending API quota.

  --free      Real AI images via IMAGE_PROVIDER in .env (default: Pollinations,
              no key; or set IMAGE_PROVIDER=gemini with GOOGLE_API_KEY).
              FFmpeg Ken-Burns zoom animation. Silent audio unless Azure TTS set.

  (neither)   REAL mode. Calls IMAGE_API_ENDPOINT, VIDEO_API_ENDPOINT, and
              optionally Azure TTS. Requires API keys in .env.

Examples:
  python main.py --episode 1 --dry-run          # test pipeline, no network
  python main.py --episode 1 --scene 1 --free   # one scene only (save quota!)
  python main.py --episode 1 --free             # full episode, free AI images
  python main.py --all --free                   # all 14 episodes, free AI images
  python main.py --episode 1                    # real APIs
        """,
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--episode", "-e", type=int, metavar="N",
                        help="Episode number to produce (1-14).")
    target.add_argument("--all", "-a", action="store_true",
                        help="Produce all 14 episodes.")

    parser.add_argument(
        "--scene", "-s", type=int, metavar="N", default=None,
        help=(
            "Process only scene N of the chosen episode (1-8). "
            "Skips concat — outputs scene_final.mp4 only. "
            "Cannot be used with --all. Great for quota-limited testing."
        ),
    )

    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--dry-run", action="store_true",
                          help="Gradient placeholder images, no network calls.")
    mode_grp.add_argument("--free", action="store_true",
                          help="Real AI images via IMAGE_PROVIDER (default: Pollinations, free).")

    parser.add_argument("--story", default=config.STORY_JSON,
                        help=f"Path to story JSON (default: {config.STORY_JSON})")
    parser.add_argument("--output-dir", default=config.OUTPUT_DIR,
                        help=f"Output root directory (default: {config.OUTPUT_DIR})")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.scene is not None and args.all:
        logger.error("--scene cannot be combined with --all. Pick a specific --episode.")
        sys.exit(1)

    if not ffmpeg_available():
        logger.error("FFmpeg not found. Install FFmpeg and make sure it is on PATH.")
        sys.exit(1)

    story_path = Path(args.story)
    if not story_path.is_absolute():
        story_path = Path(__file__).parent / story_path
    story = load_story(story_path)
    episodes: list[dict[str, Any]] = story["episodes"]

    # Determine mode
    if args.dry_run:
        mode = "dry"
        logger.info("MODE: dry-run — gradient placeholders, no network calls.")
        if config.TTS_PROVIDER == "none":
            logger.warning("TTS_PROVIDER=none — audio will be silent.")
    elif args.free:
        mode = "free"
        provider = config.IMAGE_PROVIDER
        if provider == "gemini":
            model = config.GEMINI_IMAGE_MODEL
            logger.info("MODE: free — real AI images via Gemini (%s).", model)
        else:
            logger.info("MODE: free — real AI images via %s.", provider)
        logger.info("      Videos: FFmpeg Ken-Burns zoom on AI images.")
        if config.TTS_PROVIDER == "none":
            logger.warning("TTS_PROVIDER=none — audio will be silent. "
                           "Set TTS_PROVIDER=azure in .env for voice-over.")
    else:
        mode = "real"
        logger.info("MODE: real — calling image/video/TTS APIs from .env")
        missing = [k for k in ("IMAGE_API_ENDPOINT", "IMAGE_API_KEY",
                               "VIDEO_API_ENDPOINT", "VIDEO_API_KEY")
                   if not getattr(config, k)]
        if missing:
            logger.error(
                "Real mode requires these env vars: %s\n"
                "Use --free for free AI images or --dry-run to test the pipeline.",
                ", ".join(missing),
            )
            sys.exit(1)

    output_dir = args.output_dir

    if args.all:
        logger.info("Producing ALL %d episodes → %s", len(episodes), output_dir)
        finals = []
        for ep in episodes:
            fp = process_episode(ep, output_dir, mode=mode)
            finals.append(fp)
        logger.info("All episodes complete:")
        for f in finals:
            logger.info("  %s", f)
    else:
        ep_num = args.episode
        matched = [ep for ep in episodes if ep["episode_number"] == ep_num]
        if not matched:
            avail = [ep["episode_number"] for ep in episodes]
            logger.error("Episode %d not found. Available: %s", ep_num, avail)
            sys.exit(1)
        process_episode(matched[0], output_dir, mode=mode, scene_filter=args.scene)


if __name__ == "__main__":
    main()
