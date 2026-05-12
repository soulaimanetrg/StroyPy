"""
renderer.py — Burns subtitles, muxes audio → scene_final.mp4
              Concatenates scene finals → episode final.

Subtitle format: ASS — supports right-to-left Arabic text.
"""
import logging
import tempfile
from pathlib import Path

import config
from utils import run_cmd

logger = logging.getLogger("orangino")


# ---------------------------------------------------------------------------
# ASS subtitle
# ---------------------------------------------------------------------------

_ASS_HEADER = """\
[Script Info]
Title: Orangino
ScriptType: v4.00+
WrapStyle: 2
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{fontsize},&H00FFFFFF,&H000000FF,&H00000000,&HAA000000,-1,0,0,0,100,100,2,0,3,4,2,2,40,40,80,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ts(seconds: float) -> str:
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
    start = _ts(0.3)
    end = _ts(max(duration - 0.3, 1.0))
    # \an2 = bottom-centre alignment; \blur2 = soft edge; \bord4 = thick outline for readability
    text = subtitle.strip().replace("\n", "\\N")
    line = f"Dialogue: 0,{start},{end},Default,,0,0,0,,{{\\an2\\blur1\\bord4}}{text}\n"
    out_path.write_text(header + line, encoding="utf-8")
    logger.info("Wrote subtitle: %s", out_path)


# ---------------------------------------------------------------------------
# Scene render
# ---------------------------------------------------------------------------

def render_scene(
    raw_video_path: Path,
    audio_path: Path,
    subtitle_path: Path,
    out_path: Path,
) -> None:
    w, h = config.TARGET_WIDTH, config.TARGET_HEIGHT
    fps = config.FPS
    dur = config.SCENE_DURATION_SECONDS

    # FFmpeg needs colons escaped on all platforms for the subtitles filter
    sub_str = str(subtitle_path.resolve()).replace("\\", "/").replace(":", "\\:")

    cmd = [
        "ffmpeg", "-y",
        "-i", str(raw_video_path),
        "-i", str(audio_path),
        "-vf", f"subtitles='{sub_str}'",
        "-map", "0:v",
        "-map", "1:a",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "21",
        "-t", str(dur),
        "-r", str(fps),
        "-s", f"{w}x{h}",
        str(out_path),
    ]
    run_cmd(cmd, label=f"render scene → {out_path.name}")
    logger.info("Rendered: %s", out_path)


# ---------------------------------------------------------------------------
# Episode concat
# ---------------------------------------------------------------------------

def concat_scenes(scene_final_paths: list[Path], out_path: Path) -> None:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        for sp in scene_final_paths:
            f.write(f"file '{sp.resolve()}'\n")
        list_path = Path(f.name)

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(list_path),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "21",
        str(out_path),
    ]
    run_cmd(cmd, label=f"concat → {out_path.name}")
    list_path.unlink(missing_ok=True)
    logger.info("Episode final: %s", out_path)
