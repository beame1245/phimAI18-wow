import unittest

from audio_engine import build_srt
from server import extract_json, fallback_project, normalize_project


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


if __name__ == "__main__":
    unittest.main()
