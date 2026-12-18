import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_hotboard", ROOT / ".github" / "scripts" / "sync_hotboard.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

LABELS = ["Pub_ID", "Year", "Title", "Venue_Name", "Authors", "Spacer", *dict.fromkeys(sync.LINK_FIELDS.values())]


def material(kind, url, file_kind="pdf"):
    return {"kind": kind, "file_kind": file_kind, "version": 1, "url": url}


class SyncPosterTests(unittest.TestCase):
    def run_sync(self, rows, live, closed=()):
        def cells(values):
            return {"c": [{"v": values[name]} if name in values else None for name in LABELS]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json"
            path.write_text(json.dumps({"table": {"cols": [{"label": name} for name in LABELS], "rows": [cells(r) for r in rows]}}))
            with mock.patch.object(sync, "SNAPSHOT", str(path)), mock.patch.object(sync, "IGNORE", str(Path(folder) / "none.json")), \
                    mock.patch.object(sync, "fetch_publications", lambda: live), \
                    mock.patch.object(sync, "opens_for_everyone", lambda url: url not in closed), contextlib.redirect_stdout(io.StringIO()):
                sync.main()
            table = json.loads(path.read_text())["table"]
        return [{name: cell["v"] for name, cell in zip(LABELS, row["c"]) if cell} for row in table["rows"]]

    def test_poster_is_the_public_pdf_and_prefers_the_conference_one(self):
        self.assertEqual(sync.poster_of({"materials": [material("gtc", "https://x/g"), material("poster", "https://x/p")]}), "https://x/p")
        self.assertEqual(sync.poster_of({"materials": [material("gtc", "https://x/g")]}), "https://x/g")
        self.assertIsNone(sync.poster_of({"materials": [material("oral", "https://x/o"), material("poster", "https://x/v", "video")]}))
        self.assertIsNone(sync.poster_of({}))

    def test_fills_blank_posters_and_keeps_existing_ones(self):
        live = [{"title": "Paper A", "materials": [material("poster", "https://x/new")]}, {"title": "Paper B", "materials": [material("poster", "https://x/new-b")]}]
        rows = self.run_sync([{"Pub_ID": "PUB_001", "Title": "Paper A"}, {"Pub_ID": "PUB_002", "Title": "Paper B", "Poster_Link": "https://x/old"}], live)
        self.assertEqual([row["Poster_Link"] for row in rows], ["https://x/new", "https://x/old"])

    def test_skips_files_visitors_cannot_open(self):
        rows = self.run_sync([{"Pub_ID": "PUB_001", "Title": "Paper A"}], [{"title": "Paper A", "slides": "https://x/s", "materials": [material("poster", "https://x/p")]}], closed={"https://x/p"})
        self.assertNotIn("Poster_Link", rows[0])
        self.assertEqual(rows[0]["Slides_link"], "https://x/s")


if __name__ == "__main__":
    unittest.main()
