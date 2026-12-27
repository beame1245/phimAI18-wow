import unittest

from PIL import Image
from audio_engine import build_srt
from image_animation import (
    _paste_sprite, _prepare_background,
    background_art_prompt, character_art_prompt, character_pose_prompt
)
from server import extract_json, fallback_project, normalize_project, store_image_asset


class CoreTests(unittest.TestCase):
    def test_fallback_creates_requested_episode_count(self):
        project = fallback_project("một con lợn biết bay", 4, "3D low-poly", 60)
        self.assertEqual(len(project["episodes"]), 4)
        self.assertGreaterEqual(len(project["characters"]), 3)
        self.assertTrue(project["episodes"][0]["cliffhanger"])

    def test_every_fallback_episode_has_storyboard(self):
        project = fallback_project("củ hành thối", 2, "3D cartoon", 60)
        for episode in project["episodes"]:
            self.assertGreaterEqual(len(episode["scenes"]), 5)
            self.assertTrue(all("action" in scene for scene in episode["scenes"]))

    def test_normalize_fills_missing_episodes(self):
        raw = {"title": "Test", "episodes": [], "visual_bible": None}
        result = normalize_project(raw, "ý tưởng", "3D low-poly", 60, 3)
        self.assertEqual(len(result["episodes"]), 3)
        self.assertEqual(result["visual_bible"]["style"], "3D low-poly")

    def test_extract_json(self):
        result = extract_json('{"title":"Test"}')
        self.assertEqual(result["title"], "Test")

    def test_srt_contains_timed_captions(self):
        result = build_srt("Xin chào. Đây là tập phim đầu tiên!")
        self.assertIn(" --> ", result)
        self.assertIn("Xin chào.", result)


class ImageAnimationTests(unittest.TestCase):
    def test_background_motion_returns_portrait_canvas(self):
        background = Image.new("RGB", (900, 1600), (80, 120, 160))
        frame = _prepare_background(background, (180, 320), 0.5, {"camera_zoom_start": 1.0, "camera_zoom_end": 1.1})
        self.assertEqual(frame.size, (180, 320))
        self.assertEqual(frame.mode, "RGBA")

    def test_transparent_character_sprite_is_composited(self):
        canvas = Image.new("RGBA", (100, 200), (0, 0, 0, 255))
        sprite = Image.new("RGBA", (20, 40), (255, 0, 0, 255))
        _paste_sprite(canvas, sprite, 0.5, {"x": 0.5, "y": 0.95, "scale": 0.5})
        self.assertGreater(canvas.getpixel((50, 140))[0], 200)

    def test_prompts_use_character_identity_and_location_art_direction(self):
        character = {"name": "Củ Hành", "appearance": "purple onion with a tiny scarf", "role": "hero", "personality": "curious"}
        visual = {"style": "stylized 3D cartoon", "palette": "warm purple"}
        self.assertIn("Củ Hành", character_art_prompt(character, visual))
        location = {"name": "Khu chợ", "description": "colorful old market", "mood": "warm"}
        prompt = background_art_prompt(location, visual)
        self.assertIn("Khu chợ", prompt)
        self.assertIn("No people", prompt)

    def test_pose_prompt_preserves_reference_identity(self):
        character = {"id": "char_01", "name": "Củ Hành", "appearance": "purple onion wearing a blue scarf"}
        shot = {"action": "running through the market", "mood": "excited", "camera": "medium"}
        prompt = character_pose_prompt(character, shot, {"style": "stylized cartoon"})
        self.assertIn("same exact character", prompt)
        self.assertIn("running through the market", prompt)
        self.assertIn("blue scarf", prompt)


if __name__ == "__main__":
    unittest.main()
