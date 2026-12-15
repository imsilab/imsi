#!/usr/bin/env python3
"""Refresh the static publication snapshot from the HotBoard DB.

Pages read data/hotboard/*.json (same origin, cached), so visitors never wait
on the database. This script pulls the publications IMSI Lab marks public in
HotBoard and folds them into data/hotboard/WEB_Publications.json:

* a paper already in the snapshot (matched by title) gets any missing links;
* a published paper that is not in the snapshot is appended with a new Pub_ID;
* nothing is ever deleted, and existing text is never overwritten.

Only the public RPC `lab_public_publications` is used, with the publishable
key, so no secret is needed. Run it locally or from the scheduled workflow:

    python .github/scripts/sync_hotboard.py
"""

import json
import os
import re
import sys
import urllib.request

HOTBOARD_URL = os.environ.get("HOTBOARD_URL", "https://wkmbimmrkmeavmzpbmrx.supabase.co")
HOTBOARD_KEY = os.environ.get("HOTBOARD_KEY", "sb_publishable_vUQajB2j_IuE8qsZ4h8x5Q_Axbzc_uK")
LAB_SLUG = os.environ.get("HOTBOARD_LAB", "imsi")
SNAPSHOT = os.environ.get("SNAPSHOT_PATH", "data/hotboard/WEB_Publications.json")

LINK_FIELDS = {
    "arxiv": "arXiv_Link",
    "code": "Code",
    "project": "Project_Link",
    "pdf": "GDrive_Link",
    "paper": "Paper_Link",
    "venue_url": "Venue_Link",
    "video": "Presentation_Video",
}
SKIP_STATUS = {"submitted", "under_review", "draft", "rejected", "withdrawn"}


def title_key(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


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

    live = fetch_publications()
    filled = added = 0
    for item in live:
        if not item.get("title") or item.get("status") in SKIP_STATUS:
            continue
        row = by_title.get(title_key(item["title"]))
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
        for source, field in LINK_FIELDS.items():
            value = item.get(source)
            if source == "paper" and not value and item.get("doi"):
                value = f"https://doi.org/{item['doi']}"
            if value and not cell(row, field):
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
