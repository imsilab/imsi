#!/usr/bin/env python3
"""Pre-render the Teams / Alumni page from data/hotboard/roster.json.

The page (alumni/index.html) keeps its header, navigation and footer; this
script rewrites only the block between <!-- TEAMS:START --> and
<!-- TEAMS:END -->, so the page needs no data fetch at load time.
Run it after the roster snapshot changes (the daily HotBoard sync does).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/hotboard/roster.json"
PAGE = ROOT / "alumni/index.html"
START, END = "<!-- TEAMS:START -->", "<!-- TEAMS:END -->"

ROLE_LABEL = {"leader": "Leader", "co_leader": "Co-leader", "member": "Member"}
POSITION_LABEL = {
    "pi": "Principal Investigator", "researcher": "Research Assistant",
    "undergrad_intern": "Undergraduate Intern", "advisor": "Advisor",
    "visitor": "Visitor", "alumni": "Alumni",
}
ROLE_RANK = {"leader": 0, "co_leader": 1, "member": 2}
POSITION_RANK = {"pi": 0, "researcher": 1, "undergrad_intern": 2, "visitor": 3, "advisor": 4, "alumni": 5}
PALETTE = ["#2962ff", "#00897b", "#8e24aa", "#ef6c00", "#3949ab", "#c2185b", "#5d4037", "#00838f"]

e = lambda value: html.escape(str(value or ""), quote=True)


def display_name(person):
    return person["name_en"] or person["name_ko"] or "IMSI member"


def initials(person):
    name = person["name_en"]
    if name:
        parts = [p for p in re.split(r"[\s-]+", name) if p]
        return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()
    return (person["name_ko"] or "?")[-2:]


def color(person):
    return PALETTE[sum(map(ord, person["id"])) % len(PALETTE)]


def photo(person, size="md"):
    """Initials disc, with up to two photos layered on top (hover swaps them)."""
    imgs = "".join(
        f'<img class="tm-img tm-img-{i}" src="{e(src)}" alt="" loading="lazy">'
        for i, src in enumerate(person["photos"][:2])
    )
    extra = " tm-has-alt" if len(person["photos"]) > 1 else ""
    return (f'<span class="tm-ph tm-ph-{size}{extra}" style="--tm-c:{color(person)}" aria-hidden="true">'
            f'<span class="tm-ini">{e(initials(person))}</span>{imgs}</span>')


def person_link(person):
    return person["profile_url"] or person["github"]


def person_card(person, subtitle, extra_class=""):
    href = person_link(person)
    tag_open = (f'<a class="tm-person{extra_class}" href="{e(href)}"'
                + ('' if href.startswith("/imsi/") else ' target="_blank" rel="noopener"') + ">"
                if href else f'<div class="tm-person{extra_class}">')
    tag_close = "</a>" if href else "</div>"
    ko = person["name_ko"] if person["name_en"] else ""
    return (f'{tag_open}{photo(person)}<span class="tm-name">{e(display_name(person))}</span>'
            + (f'<span class="tm-ko">{e(ko)}</span>' if ko else "")
            + f'<span class="tm-sub">{e(subtitle)}</span>{tag_close}')


def search_text(person, extra=""):
    teams = " ".join(t["team"] for t in person["teams"])
    return " ".join([person["name_en"], person["name_ko"], person["org"], teams, extra]).lower()


def render(data):
    people = data["people"]
    teams = data["teams"]
    active = [p for p in people if p["status"] == "active"]
    alumni = [p for p in people if p["status"] == "alumni"]

    # ---------- Teams ----------
    cards = []
    for team in [t for t in teams if t["active"]]:
        members = [
            (p, next(t for t in p["teams"] if t["team"] == team["key"]))
            for p in active
            if any(t["team"] == team["key"] and t["current"] for t in p["teams"])
        ]
        members.sort(key=lambda pm: (ROLE_RANK.get(pm[1]["role"], 9),
                                     POSITION_RANK.get(pm[0]["position"], 9), display_name(pm[0])))
        leaders = [p for p, m in members if m["role"] in ("leader", "co_leader")]
        if team["cover"]:
            cover = f'<img class="tm-cover-img" src="{e(team["cover"])}" alt="{e(team["name"])}" loading="lazy">'
        else:
            tiles = "".join(photo(p, "tile") for p, _ in members[:6])
            cover = f'<div class="tm-mosaic">{tiles}</div>'
        stack = "".join(photo(p, "sm") for p, _ in members[:7])
        more = f'<span class="tm-more">+{len(members) - 7}</span>' if len(members) > 7 else ""
        lead_txt = ", ".join(display_name(p) for p in leaders)
        member_cards = "".join(
            person_card(p, ROLE_LABEL.get(m["role"], "Member") if m["role"] != "member"
                        else POSITION_LABEL.get(p["position"], ""),
                        " tm-lead" if m["role"] != "member" else "")
            for p, m in members
        )
        link = (f'<a class="tm-team-link" href="{e(team["url"])}" target="_blank" rel="noopener">Team page ↗</a>'
                if team["url"] else "")
        cards.append(f'''
      <article class="tm-team" id="team-{e(team["key"].lower())}" data-search="{e(' '.join(search_text(p) for p, _ in members) + ' ' + team['name'].lower())}">
        <div class="tm-cover">{cover}<span class="tm-count">{len(members)} members</span></div>
        <div class="tm-team-body">
          <h3><span class="tm-icon">{e(team["icon"])}</span>{e(team["name"])}</h3>
          {f'<p class="tm-leads">Led by {e(lead_txt)}</p>' if lead_txt else ''}
          <div class="tm-stack">{stack}{more}</div>
          <details class="tm-details"><summary>View members</summary>
            <div class="tm-grid">{member_cards}</div>
          </details>
          {link}
        </div>
      </article>''')

    def role_section(title, rows, note=""):
        if not rows:
            return ""
        rows = sorted(rows, key=lambda p: (POSITION_RANK.get(p["position"], 9), not p["photos"], display_name(p)))
        body = "".join(person_card(p, p["org"] or POSITION_LABEL.get(p["position"], "")) for p in rows)
        return (f'<section class="tm-role"><h3>{e(title)} <span>({len(rows)})</span></h3>'
                + (f'<p class="tm-note">{e(note)}</p>' if note else "")
                + f'<div class="tm-grid">{body}</div></section>')

    researchers = [p for p in active if p["position"] == "researcher"]
    interns = [p for p in active if p["position"] == "undergrad_intern"]
    visitors = [p for p in active if p["position"] == "visitor"]
    advisors = [p for p in active if p["position"] == "advisor" and p["name_en"]]

    # ---------- Alumni ----------
    past_teams = sorted({t["team"] for p in alumni for t in p["teams"]},
                        key=lambda k: [t["key"] for t in teams].index(k) if k in [t["key"] for t in teams] else 99)
    team_icon = {t["key"]: t["icon"] for t in teams}
    alumni.sort(key=lambda p: (not p["photos"], not p["name_en"], display_name(p)))
    alumni_cards = []
    for p in alumni:
        former = ", ".join(f'Team {t["team"]}' + (f' ({ROLE_LABEL[t["role"]]})' if t["role"] != "member" else "")
                           for t in p["teams"])
        sub = " · ".join(x for x in [p["org"], former] if x)
        card = person_card(p, sub or "IMSI alumni")
        alumni_cards.append(
            f'<div class="tm-al" data-teams="{e(" ".join(t["team"] for t in p["teams"]))}" '
            f'data-search="{e(search_text(p))}">{card}</div>')
    chips = "".join(
        f'<button type="button" class="tm-chip" data-team="{e(k)}">{e(team_icon.get(k, ""))} {e(k)}</button>'
        for k in past_teams)

    return f'''{START}
    <div class="tm-toolbar">
      <div class="tab-row" role="tablist">
        <button id="tab-teams" class="tab-btn active" type="button" data-tab="teams">Teams <span>{len(active)}</span></button>
        <button id="tab-alumni" class="tab-btn" type="button" data-tab="alumni">Alumni <span>{len(alumni)}</span></button>
      </div>
      <label class="tm-search"><i class="fas fa-search" aria-hidden="true"></i>
        <input type="search" id="tm-q" placeholder="Search people, teams, schools (e.g. PNI, 김경훈, Stanford)" aria-label="Search members"></label>
    </div>

    <div id="panel-teams" class="tm-panel">
      <p class="tm-lead-text">{sum(1 for t in teams if t["active"])} research teams, {len(active)} current members. Hover a profile with two photos to flip it.</p>
      <div class="tm-teams">{''.join(cards)}
      </div>
      {role_section("Research Assistants", researchers)}
      {role_section("Undergraduate Interns", interns, "All current interns, including those not yet placed on a team.")}
      {role_section("Visiting Researchers", visitors)}
      {role_section("Advisors & Collaborators", advisors)}
      <p class="tm-empty" hidden>No current members match your search.</p>
    </div>

    <div id="panel-alumni" class="tm-panel" hidden>
      <p class="tm-lead-text">{len(alumni)} alumni across {len(past_teams)} teams. Filter by the team they worked in.</p>
      <div class="tm-chips"><button type="button" class="tm-chip active" data-team="">All</button>{chips}</div>
      <div class="tm-grid tm-alumni">{''.join(alumni_cards)}</div>
      <p class="tm-empty" hidden>No alumni match your search.</p>
    </div>
    <p class="tm-source">Source: HotBoard lab roster (public fields only), exported {e(data.get("exported_on", ""))}.</p>
    {END}'''


STYLE = '''<style id="tm-style">
    .tm-toolbar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:1rem; margin:1rem 0 1.5rem; }
    .tm-toolbar .tab-row { margin:0; }
    .tab-btn span { font-size:.8rem; opacity:.7; margin-left:.2rem; }
    .tm-search { display:flex; align-items:center; gap:.5rem; flex:1 1 280px; max-width:420px; border:1px solid #dfe3ea; border-radius:999px; padding:.45rem .9rem; background:#fff; margin:0; }
    .tm-search input { border:0; outline:0; width:100%; font-size:.95rem; background:transparent; }
    .tm-lead-text { color:#667; margin-bottom:1.2rem; }
    .tm-teams { display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:1.4rem; margin-bottom:2.5rem; }
    .tm-team { border:1px solid #e6e9f0; border-radius:16px; overflow:hidden; background:#fff; box-shadow:0 2px 10px rgba(20,30,60,.04); transition:box-shadow .2s, transform .2s; }
    .tm-team:hover { box-shadow:0 10px 28px rgba(20,30,60,.10); transform:translateY(-2px); }
    .tm-cover { position:relative; aspect-ratio:16/9; background:#eef1f7; overflow:hidden; }
    .tm-cover-img { width:100%; height:100%; object-fit:cover; }
    .tm-mosaic { display:grid; grid-template-columns:repeat(3,1fr); grid-auto-rows:1fr; height:100%; gap:2px; }
    .tm-count { position:absolute; right:.6rem; bottom:.6rem; background:rgba(0,0,0,.6); color:#fff; font-size:.75rem; padding:.15rem .55rem; border-radius:999px; }
    .tm-team-body { padding:1rem 1.1rem 1.1rem; }
    .tm-team-body h3 { font-size:1.2rem; margin:0 0 .25rem; }
    .tm-icon { margin-right:.4rem; }
    .tm-leads { font-size:.85rem; color:#556; margin:0 0 .6rem; }
    .tm-stack { display:flex; align-items:center; margin-bottom:.6rem; }
    .tm-stack .tm-ph { margin-left:-8px; border:2px solid #fff; }
    .tm-stack .tm-ph:first-child { margin-left:0; }
    .tm-more { margin-left:.4rem; font-size:.8rem; color:#667; }
    .tm-details summary { cursor:pointer; font-weight:600; font-size:.9rem; color:#2962ff; }
    .tm-details[open] summary { margin-bottom:.7rem; }
    .tm-team-link { display:inline-block; margin-top:.6rem; font-size:.85rem; }
    .tm-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(130px,1fr)); gap:.9rem .6rem; }
    .tm-details .tm-grid { grid-template-columns:repeat(auto-fill,minmax(88px,1fr)); gap:.7rem .3rem; }
    .tm-details .tm-ph-md { width:60px; height:60px; font-size:1.1rem; }
    .tm-details .tm-name { font-size:.8rem; }
    .tm-role { margin:2.2rem 0; }
    .tm-role h3 { font-size:1.25rem; border-bottom:2px solid #eef1f7; padding-bottom:.4rem; margin-bottom:1rem; }
    .tm-role h3 span, .tm-note { color:#889; font-size:.85rem; font-weight:400; }
    .tm-person { display:flex; flex-direction:column; align-items:center; text-align:center; color:inherit; text-decoration:none; gap:.15rem; padding:.3rem; border-radius:12px; }
    a.tm-person:hover { background:#f4f6fb; text-decoration:none; }
    .tm-person.tm-lead .tm-ph { box-shadow:0 0 0 3px #ffb300; }
    .tm-name { font-weight:600; font-size:.9rem; line-height:1.2; margin-top:.35rem; }
    .tm-ko { font-size:.78rem; color:#778; }
    .tm-sub { font-size:.74rem; color:#8a8f9c; line-height:1.25; }
    .tm-ph { position:relative; display:inline-flex; align-items:center; justify-content:center; border-radius:50%; overflow:hidden; background:var(--tm-c,#2962ff); color:#fff; font-weight:700; flex:none; }
    .tm-ph-md { width:84px; height:84px; font-size:1.6rem; }
    .tm-ph-sm { width:34px; height:34px; font-size:.75rem; }
    .tm-ph-tile { width:100%; height:100%; border-radius:0; font-size:1.4rem; }
    .tm-ini { position:relative; z-index:0; }
    .tm-img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:1; transition:opacity .35s; }
    .tm-img-1 { opacity:0; z-index:2; }
    .tm-has-alt:hover .tm-img-1, a.tm-person:hover .tm-has-alt .tm-img-1 { opacity:1; }
    .tm-chips { display:flex; flex-wrap:wrap; gap:.45rem; margin-bottom:1.3rem; }
    .tm-chip { border:1px solid #d6dbe6; background:#fff; border-radius:999px; padding:.3rem .85rem; font-size:.85rem; cursor:pointer; }
    .tm-chip.active { background:#1f2a44; color:#fff; border-color:#1f2a44; }
    .tm-alumni { grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); }
    .tm-empty { color:#889; text-align:center; margin:2rem 0; }
    .tm-source { color:#aab; font-size:.75rem; text-align:right; margin-top:2rem; }
  </style>'''

SCRIPT = '''<script id="tm-script">
  (function () {
    var q = document.getElementById('tm-q');
    var tabs = document.querySelectorAll('.tab-btn[data-tab]');
    var teamFilter = '';
    function current() { return document.querySelector('.tab-btn.active').dataset.tab; }
    function apply() {
      var term = (q.value || '').trim().toLowerCase();
      if (current() === 'teams') {
        var shown = 0;
        document.querySelectorAll('#panel-teams .tm-team').forEach(function (card) {
          var hit = !term || card.dataset.search.indexOf(term) > -1;
          card.hidden = !hit; if (hit) shown++;
        });
        document.querySelectorAll('#panel-teams .tm-role .tm-person').forEach(function (p) {
          var hit = !term || p.innerText.toLowerCase().indexOf(term) > -1;
          p.hidden = !hit; if (hit) shown++;
        });
        document.querySelector('#panel-teams .tm-empty').hidden = shown > 0;
      } else {
        var count = 0;
        document.querySelectorAll('#panel-alumni .tm-al').forEach(function (card) {
          var hit = (!term || card.dataset.search.indexOf(term) > -1) &&
                    (!teamFilter || (' ' + card.dataset.teams + ' ').indexOf(' ' + teamFilter + ' ') > -1);
          card.hidden = !hit; if (hit) count++;
        });
        document.querySelector('#panel-alumni .tm-empty').hidden = count > 0;
      }
    }
    function show(tab) {
      tabs.forEach(function (b) { b.classList.toggle('active', b.dataset.tab === tab); });
      document.getElementById('panel-teams').hidden = tab !== 'teams';
      document.getElementById('panel-alumni').hidden = tab !== 'alumni';
      if (location.hash.slice(1) !== tab) history.replaceState(null, '', '#' + tab);
      apply();
    }
    tabs.forEach(function (b) { b.addEventListener('click', function () { show(b.dataset.tab); }); });
    document.querySelectorAll('.tm-chip').forEach(function (chip) {
      chip.addEventListener('click', function () {
        teamFilter = chip.dataset.team;
        document.querySelectorAll('.tm-chip').forEach(function (c) { c.classList.toggle('active', c === chip); });
        apply();
      });
    });
    q.addEventListener('input', apply);
    show(location.hash === '#alumni' ? 'alumni' : 'teams');
  })();
  </script>'''


def main():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    page = PAGE.read_text(encoding="utf-8")
    if START not in page:
        # First run: replace the spreadsheet-driven tabs, panels and script.
        a = page.index("    <!-- Primary tabs: Teams | Alumni -->")
        b = page.index("  </div>\n\n  <!-- Scripts -->")
        page = page[:a] + START + "\n    " + END + "\n" + page[b:]
        s = page.rindex("<script>", 0, page.index("const TEAM_COL"))
        t = page.index("</script>", page.index("loadTeams();", s)) + len("</script>")
        page = page[:s] + SCRIPT + page[t:]
        page = page.replace('  <script src="/imsi/js/publication-data.js"></script>\n', "")
        page = page.replace('  <script src="/imsi/js/SheetServices.js"></script>\n', "")
        page = page.replace("  </style>", "  </style>\n  " + STYLE, 1)
    else:
        page = re.sub(r'<style id="tm-style">.*?</style>', lambda _: STYLE, page, flags=re.S)
        page = re.sub(r'<script id="tm-script">.*?</script>', lambda _: SCRIPT, page, flags=re.S)
    page = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: render(data), page, flags=re.S)
    PAGE.write_text(page, encoding="utf-8")
    print(f"rendered {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
