import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HeroSliderTests(unittest.TestCase):
    def setUp(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        self.page = page
        self.hero = re.search(r'<section id="hero".*?</section>', page, re.S).group(0)

    def test_one_dot_per_slide_and_one_active(self):
        self.assertEqual(6, self.hero.count("<figure"))
        self.assertEqual(6, self.hero.count('class="hs-dot"'))
        self.assertEqual(1, self.hero.count("is-active"))

    def test_assets_exist(self):
        paths = set(re.findall(r"/imsi/(static/hero/[\w-]+\.webp)", self.hero))
        self.assertEqual(12, len(paths))
        for path in [*paths, "css/hero-slider.css", "js/hero-slider.js"]:
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertIn("/imsi/js/hero-slider.js", self.page)

    def test_captions_link_to_gallery_events(self):
        gallery = (ROOT / "images/gallery/index.html").read_text(encoding="utf-8")
        for slug in re.findall(r"/imsi/images/gallery/#([\w-]+)", self.hero):
            self.assertIn(f'id="{slug}"', gallery)


if __name__ == "__main__":
    unittest.main()
