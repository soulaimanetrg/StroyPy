"""
main.py — CLI entry point for the Orangino AI Series Producer.

Usage:
  python main.py --episode 1 --dry-run
  python main.py --all --dry-run
  python main.py --episode 1
  python main.py --all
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
# Episode plan builder
# ---------------------------------------------------------------------------

def build_episode_plan(episode: dict[str, Any]) -> dict[str, Any]:
    """Return a clean episode_plan dict that mirrors the JSON structure."""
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
# Single scene pipeline
# ---------------------------------------------------------------------------

def process_scene(
    scene: dict[str, Any],
    ep_num: int,
    ep_out_dir: Path,
    dry_run: bool,
) -> Path:
    sc_num = scene["scene_number"]
    sc_dir = scene_dir(ep_out_dir, sc_num)

    # Inject episode number so image_client can display it
    scene = dict(scene, _episode_number=ep_num)

    image_path = sc_dir / "image.png"
    raw_video_path = sc_dir / "raw_video.mp4"
    audio_path = sc_dir / "dialogue.mp3"
    subtitle_path = sc_dir / "subtitle.ass"
    scene_final_path = sc_dir / "scene_final.mp4"

    logger.info("── Scene %s/%s ──────────────────────", ep_num, sc_num)

    # 1. Generate image
    generate_image(scene, image_path, dry_run=dry_run)

    # 2. Generate raw video from image
    generate_video(scene, image_path, raw_video_path, dry_run=dry_run)

    # 3. Generate dialogue audio
    generate_dialogue_audio(scene, audio_path)

    # 4. Write ASS subtitle
    subtitle = scene.get("subtitle_darija", "")
    write_ass(subtitle, config.SCENE_DURATION_SECONDS, subtitle_path)

    # 5. Render scene final (burn subs + mux audio)
    render_scene(raw_video_path, audio_path, subtitle_path, scene_final_path)

    return scene_final_path


# ---------------------------------------------------------------------------
# Single episode pipeline
# ---------------------------------------------------------------------------

def process_episode(
    episode: dict[str, Any],
    story: dict[str, Any],
    output_dir: str,
    dry_run: bool,
) -> Path:
    ep_num = episode["episode_number"]
    ep_out = episode_dir(output_dir, ep_num)

    logger.info("══ Episode %02d: %s ══════════════════", ep_num, episode.get("episode_title", ""))

    # Write episode_plan.json
    plan = build_episode_plan(episode)
    write_json(ep_out / "episode_plan.json", plan)

    scenes = episode["scenes"]
    if len(scenes) != config.SCENES_PER_EPISODE:
        logger.warning(
            "Episode %s has %d scenes, expected %d.",
            ep_num, len(scenes), config.SCENES_PER_EPISODE,
        )

    scene_finals: list[Path] = []
    for scene in scenes:
        sf = process_scene(scene, ep_num, ep_out, dry_run=dry_run)
        scene_finals.append(sf)

    # Concatenate into episode final
    ep_final = ep_out / f"orangino_s1_episode_{ep_num:02d}_final.mp4"
    concat_scenes(scene_finals, ep_final)

    logger.info("✓ Episode %02d complete → %s", ep_num, ep_final)
    return ep_final


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Orangino AI Series Producer — generates animated episodes from the story JSON.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --episode 1 --dry-run   # Produce episode 1 with placeholder media
  python main.py --all --dry-run          # Produce all 14 episodes with placeholder media
  python main.py --episode 3              # Produce episode 3 with real APIs
  python main.py --all                    # Produce all episodes with real APIs
        """,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--episode", "-e",
        type=int,
        metavar="N",
        help="Episode number to produce (1-based).",
    )
    group.add_argument(
        "--all", "-a",
        action="store_true",
        help="Produce all episodes.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Use Pillow placeholder images and FFmpeg zoom videos instead of real APIs.",
    )
    parser.add_argument(
        "--story",
        default=config.STORY_JSON,
        help=f"Path to the story JSON file (default: {config.STORY_JSON})",
    )
    parser.add_argument(
        "--output-dir",
        default=config.OUTPUT_DIR,
        help=f"Root output directory (default: {config.OUTPUT_DIR})",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not ffmpeg_available():
        logger.error("FFmpeg is not installed or not on PATH. Please install FFmpeg and retry.")
        sys.exit(1)

    # Load story JSON (use script directory as base if path is relative)
    story_path = Path(args.story)
    if not story_path.is_absolute():
        story_path = Path(__file__).parent / story_path

    story = load_story(story_path)
    episodes: list[dict[str, Any]] = story["episodes"]

    if args.dry_run:
        logger.info("DRY-RUN MODE — placeholder images and FFmpeg zoom videos will be used.")
        if config.TTS_PROVIDER == "none":
            logger.warning("TTS_PROVIDER=none — all audio will be silent.")
    else:
        logger.info("REAL MODE — image/video/TTS APIs will be called if configured.")
        missing = []
        if not config.IMAGE_API_ENDPOINT:
            missing.append("IMAGE_API_ENDPOINT")
        if not config.IMAGE_API_KEY:
            missing.append("IMAGE_API_KEY")
        if not config.VIDEO_API_ENDPOINT:
            missing.append("VIDEO_API_ENDPOINT")
        if not config.VIDEO_API_KEY:
            missing.append("VIDEO_API_KEY")
        if missing:
            logger.error(
                "Real mode requires these env vars to be set: %s\n"
                "Copy .env.example to .env and fill them in, or use --dry-run.",
                ", ".join(missing),
            )
            sys.exit(1)

    output_dir = args.output_dir

    if args.all:
        logger.info("Producing ALL %d episodes → %s", len(episodes), output_dir)
        finals: list[Path] = []
        for ep in episodes:
            fp = process_episode(ep, story, output_dir, dry_run=args.dry_run)
            finals.append(fp)
        logger.info("All episodes complete:")
        for f in finals:
            logger.info("  %s", f)
    else:
        ep_num = args.episode
        matched = [ep for ep in episodes if ep["episode_number"] == ep_num]
        if not matched:
            available = [ep["episode_number"] for ep in episodes]
            logger.error(
                "Episode %d not found. Available episodes: %s", ep_num, available
            )
            sys.exit(1)
        process_episode(matched[0], story, output_dir, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
