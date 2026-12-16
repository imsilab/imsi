import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROSTER = ROOT / "data/hotboard/roster.json"
PAGE = ROOT / "alumni/index.html"


class TeamsPageTests(unittest.TestCase):
    def setUp(self):
        self.roster = json.loads(ROSTER.read_text(encoding="utf-8"))

    def test_roster_holds_public_fields_only(self):
        allowed = {"id", "name_en", "name_ko", "position", "status", "joined_on", "org",
                   "github", "teams", "photos", "profile_url"}
        text = ROSTER.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"[\w.+-]+@[\w-]+\.[\w.]+", "no email addresses")
        for person in self.roster["people"]:
            self.assertLessEqual(set(person), allowed, person["id"])
            self.assertIn(person["status"], ("active", "alumni"))

    def test_every_photo_is_a_small_local_webp(self):
        for person in self.roster["people"]:
            for photo in person["photos"]:
                path = ROOT / photo.removeprefix("/imsi/")
                self.assertTrue(path.is_file(), photo)
                self.assertEqual(".webp", path.suffix)
                self.assertLess(path.stat().st_size, 80_000, photo)

    def test_no_png_or_jpg_avatars_remain(self):
        leftovers = [p for p in ROOT.glob("authors/*/*/*avatar.*") if p.suffix != ".webp"]
        self.assertEqual([], leftovers)

    def test_page_is_prerendered_and_idempotent(self):
        before = PAGE.read_text(encoding="utf-8")
        subprocess.run([sys.executable, str(ROOT / ".github/scripts/render_teams.py")],
                       check=True, capture_output=True)
        self.assertEqual(before, PAGE.read_text(encoding="utf-8"))
        self.assertNotIn("SheetServices.js", before)
        self.assertNotIn("loadTeams", before)
        active_teams = [t for t in self.roster["teams"] if t["active"]]
        self.assertEqual(len(active_teams), before.count('class="tm-team"'))
        alumni = [p for p in self.roster["people"] if p["status"] == "alumni"]
        self.assertEqual(len(alumni), len(re.findall(r'class="tm-al"', before)))


if __name__ == "__main__":
    unittest.main()
