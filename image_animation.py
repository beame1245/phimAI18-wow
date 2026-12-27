"""Image-based 2.5D animation renderer.

The visual assets are supplied as image files (typically AI-generated PNGs):
- location backgrounds: 9:16 or wide environment images
- character cut-outs: transparent PNG sprites
- optional scene prop sprites

The renderer creates many video frames by interpolating camera and sprite motion.
It does NOT synthesize a new AI image for every frame.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageEnhance, ImageFilter


def _fit_background(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    width, height = size
    image = image.convert("RGB")
    scale = max(width / image.width, height / image.height)
    resized = image.resize((int(image.width * scale), int(image.height * scale)), Image.Resampling.LANCZOS)
    left = max(0, (resized.width - width) // 2)
    top = max(0, (resized.height - height) // 2)
    return resized.crop((left, top, left + width, top + height))


def _load_rgba(path: Path) -> Image.Image:
    image = Image.open(path)
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    return image


def _ease(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def _prepare_background(image: Image.Image, size: tuple[int, int], progress: float, shot: dict[str, Any]) -> Image.Image:
    width, height = size
    zoom_start = float(shot.get("camera_zoom_start", 1.0))
    zoom_end = float(shot.get("camera_zoom_end", 1.08))
    zoom = zoom_start + (zoom_end - zoom_start) * _ease(progress)
    zoom = max(0.8, min(1.6, zoom))
    base = _fit_background(image, (width, height))
    scaled = base.resize((int(width * zoom), int(height * zoom)), Image.Resampling.LANCZOS)
    overflow_x = max(0, scaled.width - width)
    overflow_y = max(0, scaled.height - height)
    pan_x = float(shot.get("camera_pan_x", 0.0))
    pan_y = float(shot.get("camera_pan_y", 0.0))
    pan_x = max(-1.0, min(1.0, pan_x))
    pan_y = max(-1.0, min(1.0, pan_y))
    x = int(overflow_x * (0.5 + 0.5 * pan_x * (2 * progress - 1)))
    y = int(overflow_y * (0.5 + 0.5 * pan_y * (2 * progress - 1)))
    x = max(0, min(overflow_x, x))
    y = max(0, min(overflow_y, y))
    return scaled.crop((x, y, x + width, y + height)).convert("RGBA")


def _paste_sprite(canvas: Image.Image, sprite: Image.Image, progress: float, actor: dict[str, Any]) -> None:
    width, height = canvas.size
    scale = float(actor.get("scale", 0.52))
    scale = max(0.05, min(1.4, scale))
    target_h = int(height * scale)
    target_w = max(1, int(sprite.width * target_h / max(1, sprite.height)))
    frame = sprite.resize((target_w, target_h), Image.Resampling.LANCZOS)
    angle = float(actor.get("rotation", 0.0))
    bob = math.sin(progress * math.tau * float(actor.get("bob_cycles", 1.0))) * float(actor.get("bob_pixels", 8.0))
    drift = (progress - 0.5) * float(actor.get("move_x_pixels", 18.0))
    x_ratio = float(actor.get("x", 0.5))
    y_ratio = float(actor.get("y", 0.90))
    x = int(width * x_ratio - target_w / 2 + drift)
    y = int(height * y_ratio - target_h + bob)
    if angle:
        frame = frame.rotate(angle * math.sin(progress * math.pi), expand=True, resample=Image.Resampling.BICUBIC)
        x -= (frame.width - target_w) // 2
        y -= (frame.height - target_h) // 2
    canvas.alpha_composite(frame, (x, y))


_VIGNETTE_CACHE: dict[tuple[int, int, float], Image.Image] = {}


def _apply_vignette(image: Image.Image, strength: float = 0.10) -> Image.Image:
    if strength <= 0:
        return image
    width, height = image.size
    cache_key = (width, height, float(strength))
    mask = _VIGNETTE_CACHE.get(cache_key)
    if mask is None:
        mask = Image.new("L", (width, height), 0)
        pixels = mask.load()
        max_r = math.sqrt((width / 2) ** 2 + (height / 2) ** 2)
        for y in range(height):
            for x in range(width):
                r = math.sqrt((x - width / 2) ** 2 + (y - height / 2) ** 2) / max_r
                pixels[x, y] = int(255 * max(0.0, min(1.0, (r - 0.25) / 0.75)) * strength)
        _VIGNETTE_CACHE[cache_key] = mask
    dark = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    dark.putalpha(mask)
    return Image.alpha_composite(image, dark)


def render_episode_images(
    project: dict,
    episode_index: int,
    project_dir: str | Path,
    output_mp4: str | Path,
    ffmpeg: str,
    profile: str = "preview",
) -> dict:
    project_dir = Path(project_dir)
    output_mp4 = Path(output_mp4)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    assets = project.get("assets", {})
    characters = assets.get("characters", {})
    locations = assets.get("locations", {})
    shot_assets = assets.get("shots", {})
    pose_assets = assets.get("poses", {})
    if not locations and not shot_assets:
        raise RuntimeError("Chưa có ảnh bối cảnh. Vào Thế giới & nhân vật để tải ảnh nền cho từng địa điểm.")
    if not characters:
        raise RuntimeError("Chưa có ảnh nhân vật PNG nền trong suốt. Vào Thế giới & nhân vật để tải ảnh nhân vật.")

    episodes = project.get("episodes", [])
    if episode_index < 0 or episode_index >= len(episodes):
        raise ValueError("Không tìm thấy tập phim.")
    episode = episodes[episode_index]
    shots = episode.get("scenes", [])
    if not shots:
        raise RuntimeError("Tập phim chưa có storyboard.")

    if profile == "final":
        width, height, fps = 720, 1280, 15
    else:
        width, height, fps = 360, 640, 10

    root = project_dir.resolve()
    location_images: dict[str, Image.Image] = {}
    character_images: dict[str, Image.Image] = {}

    for key, rel in locations.items():
        path = (root / rel).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            continue
        location_images[key] = Image.open(path).convert("RGB")
    for key, rel in characters.items():
        path = (root / rel).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            continue
        character_images[key] = _load_rgba(path)
    shot_images: dict[str, Image.Image] = {}
    for key, rel in shot_assets.items():
        path = (root / rel).resolve()
        if path.is_relative_to(root) and path.is_file():
            shot_images[key] = Image.open(path).convert("RGB")
    pose_images: dict[str, Image.Image] = {}
    for key, rel in pose_assets.items():
        path = (root / rel).resolve()
        if path.is_relative_to(root) and path.is_file():
            pose_images[key] = _load_rgba(path)
    if not location_images and not shot_images:
        raise RuntimeError("Không đọc được ảnh bối cảnh. Tải lại PNG/JPG hợp lệ.")
    if not character_images:
        raise RuntimeError("Không đọc được ảnh nhân vật. Dùng PNG nền trong suốt.")

    command = [
        ffmpeg, "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", str(width) + "x" + str(height),
        "-r", str(fps), "-i", "-",
        "-an", "-loglevel", "error", "-c:v", "libx264", "-preset", "ultrafast",
        "-crf", "25", "-pix_fmt", "yuv420p",
        str(output_mp4),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    total_frames = 0
    try:
        for shot_index, shot in enumerate(shots):
            location_name = str(shot.get("location", ""))
            shot_key = "ep" + str(episode_index + 1).zfill(2) + "_scene" + str(shot_index + 1).zfill(2)
            background = shot_images.get(shot_key) or location_images.get(location_name)
            if background is None:
                # Fall back to the first imported environment plate, never to 3D primitives.
                available_backgrounds = list(location_images.values()) or list(shot_images.values())
                background = available_backgrounds[0]
            duration = max(2.0, min(24.0, float(shot.get("duration_seconds", 8))))
            count = max(1, int(round(duration * fps)))
            selected_actors = []
            for actor_index, ref in enumerate(shot.get("characters", [])):
                matched = None
                if ref in character_images:
                    matched = ref
                else:
                    for c in project.get("characters", []):
                        if c.get("id") == ref or c.get("name") == ref:
                            if c.get("id") in character_images:
                                matched = c.get("id")
                                break
                if matched:
                    pose_key = shot_key + "_" + matched
                    selected_actors.append({"asset_id": matched, "pose_asset_id": pose_key, "x": 0.5 if len(selected_actors) == 0 else (0.28 if len(selected_actors) == 1 else 0.72), "y": 0.93, "scale": 0.58 if len(shot.get("characters", [])) <= 1 else 0.43})
            if not selected_actors:
                first_id = next(iter(character_images.keys()))
                first_pose = shot_key + "_" + first_id
                selected_actors = [{"asset_id": first_id, "pose_asset_id": first_pose, "x": 0.5, "y": 0.93, "scale": 0.55}]
            for frame_index in range(count):
                progress = frame_index / max(1, count - 1)
                canvas = _prepare_background(background, (width, height), progress, shot)
                for actor in selected_actors:
                    sprite = pose_images.get(actor.get("pose_asset_id")) or character_images[actor["asset_id"]]
                    _paste_sprite(canvas, sprite, progress, actor)
                # Soft fade on every cut keeps edits from feeling abrupt.
                fade_frames = max(1, int(fps * 0.25))
                alpha = min(1.0, (frame_index + 1) / fade_frames, (count - frame_index) / fade_frames)
                if alpha < 1:
                    black = Image.new("RGBA", (width, height), (0, 0, 0, 255))
                    canvas = Image.blend(black, canvas, alpha)
                canvas = _apply_vignette(canvas, 0.07)
                if process.stdin is None:
                    raise RuntimeError("FFmpeg input stream closed unexpectedly.")
                process.stdin.write(canvas.convert("RGB").tobytes())
                total_frames += 1
        if process.stdin:
            process.stdin.close()
        _, stderr = process.communicate(timeout=2400)
        if process.returncode != 0:
            raise RuntimeError("FFmpeg lỗi khi mã hóa ảnh thành video: " + stderr.decode("utf-8", "replace")[-2500:])
    except Exception:
        if process.poll() is None:
            process.kill()
        process.communicate()
        raise
    if not output_mp4.exists() or output_mp4.stat().st_size < 1024:
        raise RuntimeError("Không tạo được MP4 từ ảnh.")
    return {
        "video": str(output_mp4),
        "frames": total_frames,
        "fps": fps,
        "resolution": str(width) + "x" + str(height),
        "renderer": "image-based 2.5D cutout animation",
    }


def character_art_prompt(character: dict, visual_bible: dict) -> str:
    return (
        "Create one production-ready 2D/2.5D animated-film character asset, full body, "
        "centered, front three-quarter view, isolated on a perfectly transparent background (RGBA PNG). "
        "No text, no watermark, no extra characters, feet and full silhouette visible, clean readable outline, "
        "studio soft lighting, detailed expressive face, polished stylized 3D-cartoon illustration, "
        "designed for cutout puppet animation. Keep this exact identity and silhouette across later poses. "
        "Character name: " + str(character.get("name", "")) + ". "
        "Role: " + str(character.get("role", "")) + ". "
        "Appearance: " + str(character.get("appearance", "")) + ". "
        "Personality: " + str(character.get("personality", "")) + ". "
        "Art direction: " + str(visual_bible.get("style", "stylized animated feature film")) + ". "
        "Color palette: " + str(visual_bible.get("palette", "")) + "."
    )


def background_art_prompt(location: dict, visual_bible: dict) -> str:
    return (
        "Create a beautiful clean environment background plate for a vertical 9:16 animated film. "
        "No people, no characters, no animals, no text, no watermark. Leave a clear foreground area "
        "where full-body character cut-out PNG sprites can be composited. Rich layered depth, strong "
        "readable composition, cinematic lighting, detailed storybook environment. "
        "Location: " + str(location.get("name", "")) + ". "
        "Description: " + str(location.get("description", "")) + ". "
        "Mood: " + str(location.get("mood", "")) + ". "
        "Visual style: " + str(visual_bible.get("style", "stylized animated feature film")) + ". "
        "Palette: " + str(visual_bible.get("palette", "")) + "."
    )


def shot_art_prompt(shot: dict, project: dict) -> str:
    return (
        "Create a vertical 9:16 background plate for a cinematic animated short. No people, no characters, no animals, no text, no subtitles, no watermark. Leave clear space for a separate transparent character sprite to be composited on top. Keep the series art style, color palette and lighting consistent. Scene environment and atmosphere: " + str(shot.get("action", "")) +
        ". Location: " + str(shot.get("location", "")) +
        ". Camera: " + str(shot.get("camera", "medium")) +
        ". Mood: " + str(shot.get("mood", "")) +
        ". Series art direction: " + str(project.get("visual_bible", {}).get("style", "")) +
        ". Keep the established palette and environment design language."
    )

def character_pose_prompt(character: dict, shot: dict, visual_bible: dict) -> str:
    """Ask img2img to preserve a character reference while changing its pose for one scene."""
    return (
        "Use the supplied reference image as the same exact character. Preserve identity, face, body proportions, "
        "colors, markings, clothing, accessories and silhouette. Do not redesign the character. "
        "Create a full-body production-ready animated-film character sprite, centered, feet visible, "
        "clean silhouette, isolated on a plain light neutral background for automatic background removal. "
        "No extra characters, no text, no watermark. Change only pose, expression and small gesture to match this scene. "
        "The character is performing this action: " + str(shot.get("action", "")) +
        ". Emotion: " + str(shot.get("mood", "")) +
        ". Camera framing: " + str(shot.get("camera", "medium")) +
        ". Character: " + str(character.get("name", "")) +
        ". Character identity and appearance: " + str(character.get("appearance", "")) +
        ". Clothing and accessories must remain exactly as in the reference. "
        "Series art direction: " + str(visual_bible.get("style", "")) +
        ". Palette: " + str(visual_bible.get("palette", "")) + "."
    )

