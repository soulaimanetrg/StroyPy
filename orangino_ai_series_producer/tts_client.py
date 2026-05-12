"""
tts_client.py — Text-to-speech for scene dialogue lines.

Modes:
  none   → silent audio (ffmpeg lavfi anullsrc)
  azure  → Azure Cognitive Services Speech (ar-MA-JamalNeural or ar-SA-HamedNeural)

Every scene exports one dialogue.mp3 that is a concatenation of all spoken lines
with very short pauses between them.  The total audio is padded/trimmed to exactly
SCENE_DURATION_SECONDS.
"""
import logging
import tempfile
from pathlib import Path
from typing import Any

import config
from utils import run_cmd, ensure_dir

logger = logging.getLogger("orangino")


# ---------------------------------------------------------------------------
# Voice mapping per character (Azure neural voices, Arabic)
# ---------------------------------------------------------------------------
_AZURE_VOICES: dict[str, str] = {
    "orangino":  "ar-MA-JamalNeural",
    "lwimina":   "ar-SA-ZariyahNeural",
    "mkhiyar":   "ar-SA-HamedNeural",
    "zaazaa":    "ar-EG-ShakirNeural",
    "batatinou": "ar-MA-JamalNeural",
    "hammou":    "ar-EG-ShakirNeural",
    "frezita":   "ar-SA-ZariyahNeural",
    "kabouso":   "ar-EG-ShakirNeural",
    "felfoulou": "ar-MA-JamalNeural",
    "zitouna":   "ar-SA-ZariyahNeural",
    "romman":    "ar-SA-HamedNeural",
    "mandarino": "ar-MA-JamalNeural",
    "sour_lemon": "ar-SA-HamedNeural",
}
_DEFAULT_VOICE = "ar-MA-JamalNeural"


def _make_silent_audio(out_path: Path, duration: int) -> None:
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t", str(duration),
        "-c:a", "libmp3lame",
        "-b:a", "128k",
        str(out_path),
    ]
    run_cmd(cmd, label=f"silent audio → {out_path.name}")


def _azure_line(text: str, voice: str, out_wav: Path) -> None:
    try:
        import azure.cognitiveservices.speech as speechsdk
    except ImportError:
        raise ImportError(
            "azure-cognitiveservices-speech is required for TTS_PROVIDER=azure. "
            "Install it: pip install azure-cognitiveservices-speech"
        )

    speech_config = speechsdk.SpeechConfig(
        subscription=config.AZURE_SPEECH_KEY,
        region=config.AZURE_SPEECH_REGION,
    )
    speech_config.speech_synthesis_voice_name = voice
    audio_config = speechsdk.audio.AudioOutputConfig(filename=str(out_wav))
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=audio_config)
    result = synthesizer.speak_text_async(text).get()
    if result.reason.name != "SynthesizingAudioCompleted":
        raise RuntimeError(f"Azure TTS failed: {result.reason} — {result.cancellation_details}")


def _concat_wav_files(wav_files: list[Path], out_mp3: Path, total_duration: int) -> None:
    if not wav_files:
        _make_silent_audio(out_mp3, total_duration)
        return

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as flist:
        for w in wav_files:
            flist.write(f"file '{w.resolve()}'\n")
        list_path = Path(flist.name)

    concat_wav = out_mp3.parent / "_concat_raw.wav"
    run_cmd([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_path),
        "-c", "copy", str(concat_wav),
    ], label="concat wav files")

    # Pad or trim to target duration
    run_cmd([
        "ffmpeg", "-y",
        "-i", str(concat_wav),
        "-af", f"apad,atrim=0:{total_duration}",
        "-c:a", "libmp3lame", "-b:a", "128k",
        str(out_mp3),
    ], label="pad/trim to mp3")

    list_path.unlink(missing_ok=True)
    concat_wav.unlink(missing_ok=True)


def generate_dialogue_audio(scene: dict[str, Any], out_path: Path) -> None:
    provider = config.TTS_PROVIDER.lower()
    duration = config.SCENE_DURATION_SECONDS
    dialogues = scene.get("dialogue", [])

    if provider == "none" or not dialogues:
        if provider != "none":
            logger.warning(
                "TTS_PROVIDER=%s but no dialogue in scene %s — using silence.",
                provider, scene.get("scene_number"),
            )
        else:
            logger.warning("TTS_PROVIDER=none — generating silent audio for scene %s.", scene.get("scene_number"))
        _make_silent_audio(out_path, duration)
        return

    if provider == "azure":
        if not config.AZURE_SPEECH_KEY or not config.AZURE_SPEECH_REGION:
            raise EnvironmentError("AZURE_SPEECH_KEY and AZURE_SPEECH_REGION must be set for TTS_PROVIDER=azure.")

        tmp_dir = ensure_dir(out_path.parent / "_tts_tmp")
        wav_files: list[Path] = []

        for i, dlg in enumerate(dialogues):
            cid = dlg.get("character_id", "")
            text = dlg.get("line_darija", "")
            voice = _AZURE_VOICES.get(cid, _DEFAULT_VOICE)
            wav_out = tmp_dir / f"line_{i:02d}.wav"
            logger.info("Azure TTS: %s → %s", cid, text[:40])
            _azure_line(text, voice, wav_out)
            wav_files.append(wav_out)

        _concat_wav_files(wav_files, out_path, duration)
        for w in wav_files:
            w.unlink(missing_ok=True)
    else:
        raise ValueError(f"Unknown TTS_PROVIDER: '{provider}'. Supported values: none, azure")
