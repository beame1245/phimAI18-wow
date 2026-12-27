"""Vietnamese TTS and lightweight procedural sound helpers.

Edge TTS is an online voice service; it does not require an API key, but it
does require an internet connection and can change independently of this app.
"""
from __future__ import annotations

import math
import random
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

VIETNAMESE_VOICES = {
    "male": "vi-VN-NamMinhNeural",
    "female": "vi-VN-HoaiMyNeural",
}


def generate_voice(text: str, output_mp3: str | Path, voice: str = VIETNAMESE_VOICES["male"]):
    text = (text or "").strip()
    if not text:
        raise ValueError("Chưa có lời thoại hoặc lời dẫn để đọc.")
    output_mp3 = Path(output_mp3)
    output_mp3.parent.mkdir(parents=True, exist_ok=True)
    output_srt = output_mp3.with_suffix(".srt")
    command = [
        sys.executable, "-m", "edge_tts",
        "--voice", voice,
        "--text", text,
        "--write-media", str(output_mp3),
        "--write-subtitles", str(output_srt),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=240)
    if result.returncode != 0 or not output_mp3.exists():
        detail = (result.stderr or result.stdout or "Edge TTS không trả về file âm thanh.").strip()
        raise RuntimeError(detail[-1800:])
    if not output_srt.exists():
        output_srt.write_text(build_srt(text), encoding="utf-8")
    return output_mp3, output_srt


def _stamp(seconds: float) -> str:
    milliseconds = max(0, int(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def build_srt(text: str, seconds_per_character: float = 0.055) -> str:
    """Fallback SRT with sentence-sized captions and estimated timestamps."""
    import re
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text) if s.strip()]
    if not sentences:
        sentences = [text.strip()] if text.strip() else []
    lines = []
    cursor = 0.0
    for idx, sentence in enumerate(sentences, 1):
        duration = max(1.8, min(6.5, len(sentence) * seconds_per_character))
        lines.extend([str(idx), f"{_stamp(cursor)} --> {_stamp(cursor + duration)}", sentence, ""])
        cursor += duration
    return "\n".join(lines)


def create_ambience(output_wav: str | Path, duration: float = 60.0, mood: str = "mystery"):
    """Create a quiet, original synthesized ambience bed (not a music model)."""
    output_wav = Path(output_wav)
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 22050
    duration = max(1.0, min(float(duration), 180.0))
    total = int(sample_rate * duration)
    rng = random.Random(2026)
    frequencies = {
        "mystery": (55.0, 82.4, 110.0),
        "happy": (130.8, 164.8, 196.0),
        "adventure": (73.4, 110.0, 146.8),
        "calm": (65.4, 98.0, 130.8),
        "dark": (41.2, 55.0, 82.4),
    }.get((mood or "").lower(), (55.0, 82.4, 110.0))
    with wave.open(str(output_wav), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        block = bytearray()
        phases = [rng.random() * math.tau for _ in frequencies]
        for i in range(total):
            t = i / sample_rate
            fade = min(1.0, t / 1.5, max(0.0, (duration - t) / 2.0))
            value = sum(math.sin(math.tau * f * t + phase) for f, phase in zip(frequencies, phases)) / 3
            pulse = 0.75 + 0.25 * math.sin(math.tau * 0.12 * t)
            noise = (rng.random() - 0.5) * 0.025
            sample = int(max(-1.0, min(1.0, (value * 0.035 + noise) * pulse * fade)) * 32767)
            block.extend(struct.pack("<h", sample))
            if len(block) >= 8192:
                wav.writeframesraw(block)
                block.clear()
        if block:
            wav.writeframesraw(block)
    return output_wav


def create_sfx_track(output_wav: str | Path, duration: float, markers: list[float] | None = None, mood: str = "mystery"):
    """Create original short transition chimes/swooshes using oscillators and noise."""
    output_wav = Path(output_wav)
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 22050
    duration = max(1.0, min(float(duration), 180.0))
    total = int(sample_rate * duration)
    buffer = [0.0] * total
    events = markers or [0.15]
    rng = random.Random(2027)
    base = 260.0 if mood in {"mystery", "dark", "bí ẩn"} else 420.0
    for event_index, start in enumerate(events):
        start_sample = max(0, int(float(start) * sample_rate))
        length = int(0.72 * sample_rate)
        for j in range(min(length, total - start_sample)):
            t = j / sample_rate
            progress = j / max(1, length)
            freq = base + (850.0 * progress if event_index % 2 == 0 else 420.0 * (1 - progress))
            envelope = math.exp(-5.0 * progress) * min(1.0, progress * 12.0)
            tone = math.sin(math.tau * freq * t) * 0.13
            fizz = (rng.random() - 0.5) * 0.028
            buffer[start_sample + j] += (tone + fizz) * envelope
    with wave.open(str(output_wav), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        block = bytearray()
        for value in buffer:
            sample = int(max(-1.0, min(1.0, value)) * 32767)
            block.extend(struct.pack("<h", sample))
            if len(block) >= 8192:
                wav.writeframesraw(block)
                block.clear()
        if block:
            wav.writeframesraw(block)
    return output_wav
