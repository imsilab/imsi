"""Refresh data/hotboard/roster.json from HotBoard, then re-render the Teams page.

HotBoard RPC `lab_public_roster(lab_slug)` returns the lab's active and alumni
members with public fields only (no email or phone):
  id, name_en, name_ko, position, status, joined_on, org, github, avatar_url,
  teams: [{team, role, current}]
and, optionally, teams: [{key, name, icon, url}].
Photos and profile links already curated in the snapshot are kept by id.
If the RPC is missing or fails, the snapshot is left unchanged.
"""
import json
import os
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SNAPSHOT = os.path.join(ROOT, "data", "hotboard", "roster.json")
URL = os.environ.get("HOTBOARD_URL", "https://wkmbimmrkmeavmzpbmrx.supabase.co")
KEY = os.environ.get("HOTBOARD_KEY", "sb_publishable_vUQajB2j_IuE8qsZ4h8x5Q_Axbzc_uK")
LAB = os.environ.get("HOTBOARD_LAB", "imsi")
FIELDS = ("name_en", "name_ko", "position", "status", "joined_on", "org", "github")


def fetch():
    request = urllib.request.Request(
        f"{URL}/rest/v1/rpc/lab_public_roster",
        data=json.dumps({"lab_slug": LAB}).encode(),
        headers={"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main():
    with open(SNAPSHOT, encoding="utf-8") as f:
        snapshot = json.load(f)
    try:
        data = fetch()
    except Exception as error:  # RPC not deployed yet, network error, ...
        print(f"HotBoard roster unavailable ({error}); keeping snapshot.")
        data = None
    people = data.get("people") if isinstance(data, dict) else data
    if isinstance(people, list) and people:
        known = {p["id"]: p for p in snapshot["people"]}
        merged = []
        for row in people:
            pid = str(row.get("id", ""))[:8]
            if row.get("status") not in ("active", "alumni"):
                continue
            old = known.get(pid, {})
            person = {"id": pid, **{k: row.get(k) or (old.get(k) if k != "status" else "") for k in FIELDS}}
            if person["position"] == "alumni":
                person["status"] = "alumni"
            person["teams"] = [
                {"team": str(t.get("team", "")).replace("Team ", ""), "role": t.get("role", "member"),
                 "current": bool(t.get("current"))}
                for t in (row.get("teams") or [])
            ]
            photos = old.get("photos") or ([row["avatar_url"]] if row.get("avatar_url") else [])
            person["photos"] = photos
            person["profile_url"] = old.get("profile_url", "")
            merged.append(person)
        snapshot["people"] = merged
        active = {t["team"] for p in merged if p["status"] == "active" for t in p["teams"] if t["current"]}
        for team in snapshot["teams"]:
            team["active"] = team["key"] in active
        snapshot["source"] = "HotBoard lab_public_roster"
        with open(SNAPSHOT, "w", encoding="utf-8") as f:
            f.write(json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n")
        print(f"Roster refreshed: {len(merged)} people.")
    subprocess.run([sys.executable, os.path.join(HERE, "render_teams.py")], check=True)


if __name__ == "__main__":
    main()
