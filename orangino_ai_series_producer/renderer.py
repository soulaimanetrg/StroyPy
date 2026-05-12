"""
renderer.py — Burns subtitles into raw_video + audio → scene_final.mp4
              Then concatenates all scene_final.mp4 into the episode final.

Subtitle format: ASS (Advanced SubStation Alpha) — supports right-to-left Arabic.
"""
import logging
import tempfile
from pathlib import Path
from typing import Any

import config
from utils import run_cmd, ensure_dir

logger = logging.getLogger("orangino")


# ---------------------------------------------------------------------------
# ASS subtitle generation
# ---------------------------------------------------------------------------
_ASS_HEADER = """\
[Script Info]
Title: Orangino Scene Subtitle
ScriptType: v4.00+
WrapStyle: 0
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{fontsize},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,30,30,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _hhmmsscs(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds - int(seconds)) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def write_ass(subtitle: str, duration: int, out_path: Path) -> None:
    header = _ASS_HEADER.format(
        width=config.TARGET_WIDTH,
        height=config.TARGET_HEIGHT,
        fontsize=config.SUBTITLE_FONT_SIZE,
    )
    start = _hhmmsscs(0.5)
    end = _hhmmsscs(max(duration - 0.5, 1.0))
    # ASS override tags: {\an2} = bottom-center, {\bord3} = border
    text = subtitle.replace("\n", "\\N")
    dialogue_line = f"Dialogue: 0,{start},{end},Default,,0,0,0,,{{\\an2}}{text}\n"
    out_path.write_text(header + dialogue_line, encoding="utf-8")
    logger.info("Wrote subtitle: %s", out_path)


# ---------------------------------------------------------------------------
# Scene rendering
# ---------------------------------------------------------------------------

def render_scene(
    raw_video_path: Path,
    audio_path: Path,
    subtitle_path: Path,
    out_path: Path,
) -> None:
    """Mux audio, burn subtitles, output scene_final.mp4."""
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    fps = config.FPS
    dur = config.SCENE_DURATION_SECONDS

    # Escape colons and backslashes in subtitle path for FFmpeg filter
    sub_escaped = str(subtitle_path.resolve()).replace("\\", "/").replace(":", "\\:")

    cmd = [
        "ffmpeg", "-y",
        "-i", str(raw_video_path),
        "-i", str(audio_path),
        "-vf", f"subtitles='{sub_escaped}'",
        "-map", "0:v",
        "-map", "1:a",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "22",
        "-t", str(dur),
        "-r", str(fps),
        "-s", f"{w}x{h}",
        str(out_path),
    ]
    run_cmd(cmd, label=f"render scene → {out_path.name}")
    logger.info("Rendered scene: %s", out_path)


# ---------------------------------------------------------------------------
# Episode concatenation
# ---------------------------------------------------------------------------

def concat_scenes(scene_final_paths: list[Path], out_path: Path) -> None:
    """Concatenate scene_final.mp4 files into the episode final video."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as flist:
        for sp in scene_final_paths:
            flist.write(f"file '{sp.resolve()}'\n")
        list_path = Path(flist.name)

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_path),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "22",
        str(out_path),
    ]
    run_cmd(cmd, label=f"concat → {out_path.name}")
    list_path.unlink(missing_ok=True)
    logger.info("Episode final saved: %s", out_path)
