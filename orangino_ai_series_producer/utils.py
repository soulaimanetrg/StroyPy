"""
utils.py — Shared helpers: logging, path creation, subprocess runner, JSON loading.
"""
import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("orangino")


def load_story(json_path: str | Path) -> dict[str, Any]:
    path = Path(json_path)
    if not path.exists():
        raise FileNotFoundError(f"Story JSON not found: {path.resolve()}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    logger.info("Loaded story: %s", path)
    return data


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def episode_dir(output_dir: str, episode_number: int) -> Path:
    return ensure_dir(Path(output_dir) / f"episode_{episode_number:02d}")


def scene_dir(ep_dir: Path, scene_number: int) -> Path:
    return ensure_dir(ep_dir / f"scene_{scene_number:02d}")


def run_cmd(cmd: list[str], *, label: str = "", check: bool = True) -> subprocess.CompletedProcess:
    display = label or " ".join(cmd[:4])
    logger.info("Running: %s", display)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        logger.error("Command failed [%s]:\nSTDOUT: %s\nSTDERR: %s", display, result.stdout, result.stderr)
        raise RuntimeError(f"Command failed: {display}\n{result.stderr}")
    return result


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info("Wrote JSON: %s", path)


def ffmpeg_available() -> bool:
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False
