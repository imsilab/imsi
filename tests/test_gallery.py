import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class GalleryTest(unittest.TestCase):
    def setUp(self):
        self.data = json.load(open(os.path.join(ROOT, "data", "hotboard", "gallery.json"), encoding="utf-8"))

    def test_every_photo_file_exists_and_is_small(self):
        for event in self.data["events"]:
            self.assertTrue(event["photos"], event["slug"])
            for photo in event["photos"]:
                for key, limit in (("image_path", 450_000), ("thumb_path", 80_000)):
                    path = os.path.join(ROOT, photo[key].replace("/imsi/", "", 1))
                    self.assertTrue(os.path.exists(path), path)
                    self.assertLessEqual(os.path.getsize(path), limit, path)

    def test_slugs_are_unique_and_bilingual(self):
        slugs = [e["slug"] for e in self.data["events"]]
        self.assertEqual(len(slugs), len(set(slugs)))
        for event in self.data["events"]:
            for key in ("title_ko", "title_en", "summary_ko", "summary_en", "date_start"):
                self.assertTrue(event.get(key), (event["slug"], key))

    def test_page_is_rendered_from_snapshot(self):
        page = os.path.join(ROOT, "images", "gallery", "index.html")
        before = open(page, encoding="utf-8").read()
        subprocess.run([sys.executable, os.path.join(ROOT, ".github", "scripts", "render_gallery.py")],
                       check=True, capture_output=True)
        self.assertEqual(before, open(page, encoding="utf-8").read(), "run render_gallery.py")
        self.assertEqual(before.count('class="gx-event"'), len(self.data["events"]))
        self.assertNotIn("SheetServices.js", before)


if __name__ == "__main__":
    unittest.main()
