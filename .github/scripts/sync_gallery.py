"""Merge HotBoard's public gallery into data/hotboard/gallery.json, then re-render the page.

HotBoard RPC `lab_public_gallery(lab_slug)` returns events with photo metadata;
the photo files themselves live in this repository under static/gallery/.
An event from HotBoard replaces the local event with the same slug; local
events HotBoard does not know yet are kept. If the RPC is missing or fails,
the snapshot is left unchanged.
"""
import json
import os
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SNAPSHOT = os.path.join(ROOT, "data", "hotboard", "gallery.json")
URL = os.environ.get("HOTBOARD_URL", "https://wkmbimmrkmeavmzpbmrx.supabase.co")
KEY = os.environ.get("HOTBOARD_KEY", "sb_publishable_vUQajB2j_IuE8qsZ4h8x5Q_Axbzc_uK")
LAB = os.environ.get("HOTBOARD_LAB", "imsi")
PHOTO_KEYS = ("image_path", "thumb_path", "width", "height", "caption_ko", "caption_en", "is_highlight")


def site_path(path):
    path = str(path or "").strip()
    if not path or path.startswith(("http://", "https://", "/imsi/")):
        return path
    return "/imsi/" + path.lstrip("/")


def fetch():
    request = urllib.request.Request(
        f"{URL}/rest/v1/rpc/lab_public_gallery",
        data=json.dumps({"lab_slug": LAB}).encode(),
        headers={"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if isinstance(data, dict):
        data = data.get("events", [])
    return data if isinstance(data, list) else []


def normalize(event):
    photos = []
    for p in sorted(event.get("photos") or [], key=lambda p: p.get("sort_order") or 0):
        item = {k: p.get(k) for k in PHOTO_KEYS}
        item["image_path"] = site_path(item["image_path"])
        thumb = item.get("thumb_path") or item["image_path"].replace(".webp", "_t.webp")
        item["thumb_path"] = site_path(thumb)
        photos.append(item)
    keep = ("slug", "title_ko", "title_en", "date_start", "date_end", "location_ko", "location_en",
            "category", "summary_ko", "summary_en", "tags", "attendees", "likes")
    out = {k: event.get(k) for k in keep if event.get(k) is not None}
    out["photos"] = photos
    return out


def main():
    snapshot = json.load(open(SNAPSHOT, encoding="utf-8"))
    try:
        live = [normalize(e) for e in fetch() if e.get("slug") and e.get("photos")]
    except Exception as error:  # RPC not deployed yet, network, etc.
        print(f"HotBoard gallery sync skipped: {error}")
        return
    by_slug = {e["slug"]: e for e in snapshot["events"]}
    changed = 0
    for event in live:
        old = by_slug.get(event["slug"], {})
        merged = {**old, **event}
        if merged != old:
            by_slug[event["slug"]] = merged
            changed += 1
    if changed:
        snapshot["events"] = sorted(by_slug.values(), key=lambda e: e["date_start"], reverse=True)
        with open(SNAPSHOT, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=1)
    print(f"HotBoard gallery: {len(live)} public events; {changed} updated.")
    subprocess.run([sys.executable, os.path.join(HERE, "render_gallery.py")], check=True)


if __name__ == "__main__":
    main()
