#!/usr/bin/env python3
"""Refresh the static publication snapshot from the HotBoard DB.

Pages read data/hotboard/*.json (same origin, cached), so visitors never wait
on the database. This script pulls the publications IMSI Lab marks public in
HotBoard and folds them into data/hotboard/WEB_Publications.json:

* a paper already in the snapshot (matched by title) gets any missing links;
* a published or accepted paper that is not in the snapshot is appended with a new Pub_ID
  (in-preparation and under-review papers only fill links of rows already listed);
* nothing is ever deleted, and existing text is never overwritten.

Only the public RPC `lab_public_publications` is used, with the publishable
key, so no secret is needed. Run it locally or from the scheduled workflow:

    python .github/scripts/sync_hotboard.py
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request

HOTBOARD_URL = os.environ.get("HOTBOARD_URL", "https://wkmbimmrkmeavmzpbmrx.supabase.co")
HOTBOARD_KEY = os.environ.get("HOTBOARD_KEY", "sb_publishable_vUQajB2j_IuE8qsZ4h8x5Q_Axbzc_uK")
LAB_SLUG = os.environ.get("HOTBOARD_LAB", "imsi")
SNAPSHOT = os.environ.get("SNAPSHOT_PATH", "data/hotboard/WEB_Publications.json")
IGNORE = os.environ.get("IGNORE_PATH", "data/hotboard/sync-ignore.json")

LINK_FIELDS = {
    "arxiv": "arXiv_Link",
    "code": "Code",
    "project": "Project_Link",
    "pdf": "GDrive_Link",
    "paper": "Paper_Link",
    "venue_url": "Venue_Link",
    "video": "Presentation_Video",
    "slides": "Slides_link",
    "poster": "Poster_Link",  # from `materials`, see poster_of
}
CHECKED_FIELDS = {"Slides_link", "Poster_Link"}  # Drive files that must open without signing in
NEW_ROW_STATUS = {"published", "accepted"}  # only these may add a new paper


def title_key(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def find_row(by_title, title):
    """Exact normalized match, else one title contained in the other
    (handles prefixes such as "RIET: <full title>")."""
    key = title_key(title)
    if key in by_title:
        return by_title[key]
    if len(key) < 25:
        return None
    for other, row in by_title.items():
        if len(other) >= 25 and (key in other or other in key):
            return row
    return None


def poster_of(item):
    """The public poster PDF of a paper: the conference poster, else the GTC one."""
    posters = {m.get("kind"): m.get("url") for m in item.get("materials") or []
               if m.get("file_kind") == "pdf" and str(m.get("url") or "").startswith("https://")}
    return posters.get("poster") or posters.get("gtc")


def opens_for_everyone(url):
    """False for a Google Drive file that is missing or asks visitors to sign in.
    It is tried again on the next run, so fixing the sharing is enough."""
    if not url.startswith("https://drive.google.com/"):
        return True
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            return "accounts.google.com" not in response.geturl()
    except urllib.error.HTTPError as error:
        return error.code not in (401, 403, 404)
    except OSError:
        return False


def fetch_publications():
    request = urllib.request.Request(
        f"{HOTBOARD_URL}/rest/v1/rpc/lab_public_publications",
        data=json.dumps({"lab_slug": LAB_SLUG}).encode(),
        headers={
            "apikey": HOTBOARD_KEY,
            "Authorization": f"Bearer {HOTBOARD_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        rows = json.load(response)
    return rows if isinstance(rows, list) else []


def main():
    snapshot = json.load(open(SNAPSHOT, encoding="utf-8"))
    table = snapshot["table"]
    labels = [column["label"] for column in table["cols"]]
    index = {label: i for i, label in enumerate(labels)}

    def cell(row, field):
        i = index[field]
        cells = row["c"]
        return (cells[i] or {}).get("v") if i < len(cells) and cells[i] else None

    def set_cell(row, field, value):
        i = index[field]
        while len(row["c"]) <= i:
            row["c"].append(None)
        row["c"][i] = {"v": value}

    by_title = {title_key(cell(row, "Title")): row for row in table["rows"]}
    numbers = [int(m.group(1)) for row in table["rows"]
               if (m := re.match(r"PUB_(\d+)$", str(cell(row, "Pub_ID") or "")))]
    next_number = max(numbers, default=0) + 1

    try:
        ignore = json.load(open(IGNORE, encoding="utf-8"))
    except FileNotFoundError:
        ignore = {}

    live = fetch_publications()
    filled = added = 0
    for item in live:
        if not item.get("title"):
            continue
        row = find_row(by_title, item["title"])
        if row is None and item.get("status") not in NEW_ROW_STATUS:
            continue
        if row is None:
            authors = item.get("authors") or ", ".join(a["name"] for a in item.get("authors_list") or [])
            venue = item.get("venue") or ""
            if item.get("presentation") and "oral" in str(item["presentation"]).lower():
                venue = f"{venue}, Oral Presentation"
            row = {"c": [None] * len(labels)}
            set_cell(row, "Pub_ID", f"PUB_{next_number:03d}")
            set_cell(row, "Year", item.get("year"))
            set_cell(row, "Title", item["title"])
            set_cell(row, "Venue_Name", venue)
            set_cell(row, "Authors", authors)
            set_cell(row, "Spacer", "-")
            table["rows"].append(row)
            by_title[title_key(item["title"])] = row
            next_number += 1
            added += 1
        skipped = set(ignore.get(str(cell(row, "Pub_ID")), []))
        for source, field in LINK_FIELDS.items():
            value = poster_of(item) if source == "poster" else item.get(source)
            if source == "paper" and not value and item.get("doi"):
                value = f"https://doi.org/{item['doi']}"
            if not value or field in skipped or cell(row, field):
                continue
            # Do not repeat a URL the row already shows under another label.
            existing = {str(cell(row, f) or "").split("?")[0].rstrip("/") for f in LINK_FIELDS.values()}
            if value.split("?")[0].rstrip("/") in existing:
                continue
            if field == "Paper_Link" and (cell(row, "arXiv_Link") or cell(row, "GDrive_Link")):
                continue
            if field in CHECKED_FIELDS and not opens_for_everyone(value):
                print(f"Skipped {cell(row, 'Pub_ID')} {field}: the Drive file is not shared with everyone.")
                continue
            set_cell(row, field, value)
            filled += 1

    with open(SNAPSHOT, "w", encoding="utf-8") as handle:
        json.dump(snapshot, handle, ensure_ascii=False, separators=(",", ":"))
    print(f"HotBoard: {len(live)} public publications; {added} added, {filled} links filled.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # keep the current snapshot on any failure
        print(f"HotBoard sync skipped: {error}", file=sys.stderr)
