"""Pre-render the Gallery page from data/hotboard/gallery.json.

The page ships as plain HTML (fast, no data fetch); the browser only runs
search, filters and the lightbox. Run after the gallery JSON changes:

    python3 .github/scripts/render_gallery.py

Only the text between <!-- GALLERY:START --> and <!-- GALLERY:END --> in
images/gallery/index.html is replaced.
"""
import html
import json
import os
import re
from datetime import date

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "data", "hotboard", "gallery.json")
PAGE = os.path.join(ROOT, "images", "gallery", "index.html")
START, END = "<!-- GALLERY:START -->", "<!-- GALLERY:END -->"

CATEGORIES = {
    "conference": "Conferences",
    "office_tour": "Office Tours",
    "award": "Awards",
    "media": "Media",
    "seminar": "Seminars",
    "lecture": "Lectures",
    "visit": "Visits",
    "mt": "Lab Life",
    "other": "Lab Life",
}
THUMBS_SHOWN = 5
e = lambda v: html.escape(str(v or ""), quote=True)


def fmt_range(start, end):
    a = date.fromisoformat(start)
    if not end or end == start:
        return a.strftime("%b %-d, %Y")
    b = date.fromisoformat(end)
    if a.year == b.year and a.month == b.month:
        return f"{a.strftime('%b %-d')}–{b.day}, {a.year}"
    if a.year == b.year:
        return f"{a.strftime('%b %-d')} – {b.strftime('%b %-d')}, {a.year}"
    return f"{a.strftime('%b %-d, %Y')} – {b.strftime('%b %-d, %Y')}"


def attendees_html(people):
    if not people:
        return ""
    names = [f'<a href="{e(p["url"])}">{e(p["name"])}</a>' if p.get("url") else e(p["name"]) for p in people]
    return f'<p class="gx-people"><strong>With</strong> {", ".join(names)}</p>'


def event_html(ev):
    slug = ev["slug"]
    photos = ev["photos"]
    cover = next((p for p in photos if p.get("is_highlight")), photos[0])
    cat = CATEGORIES.get(ev.get("category"), "Lab Life")
    search = " ".join(str(x) for x in [
        ev.get("title_en"), ev.get("title_ko"), ev.get("summary_en"), ev.get("summary_ko"),
        ev.get("location_en"), ev.get("location_ko"), cat, ev["date_start"][:7], " ".join(ev.get("tags", [])),
        " ".join(p.get("name", "") for p in ev.get("attendees", [])),
        " ".join((p.get("caption_en") or "") + " " + (p.get("caption_ko") or "") for p in photos),
    ]).lower()
    group = f"gx-{slug}"

    def anchor(p, inner, cls=""):
        cap = p.get("caption_en") or ev.get("title_en")
        if p.get("caption_ko"):
            cap = f"{cap} · {p['caption_ko']}"
        # fancybox renders data-caption as HTML: escape the text, then add https/mailto links
        cap_html = e(cap)
        links = list(p.get("links") or [])
        if p.get("link_url"):
            links.insert(0, {"url": p["link_url"], "label": p.get("link_label") or "Link"})
        for ln in links:  # only https pages and mailto addresses
            url = ln.get("url") or ""
            if url.startswith("https://"):
                cap_html += f' · <a href="{e(url)}" target="_blank" rel="noopener">{e(ln.get("label") or "Link")}</a>'
            elif url.startswith("mailto:") and '"' not in url:
                cap_html += f' · <a href="{e(url)}">{e(ln.get("label") or url[7:])}</a>'
        return (f'<a class="{cls}" href="{e(p["image_path"])}" data-fancybox="{group}" '
                f'data-caption="{e(cap_html)}">{inner}</a>')

    order = [cover] + [p for p in photos if p is not cover]
    thumbs = []
    for i, p in enumerate(order[1:], 1):
        if i <= THUMBS_SHOWN:
            more = len(order) - 1 - THUMBS_SHOWN
            badge = f'<span class="gx-more">+{more}</span>' if i == THUMBS_SHOWN and more > 0 else ""
            img = f'<img src="{e(p["thumb_path"])}" alt="{e(p.get("caption_en") or ev["title_en"])}" loading="lazy" width="120" height="90">'
            thumbs.append(anchor(p, img + badge, "gx-thumb"))
        else:
            thumbs.append(anchor(p, "", "gx-hidden"))
    likes = ""
    if ev.get("likes"):
        lk = ev["likes"]
        likes = (f'<button class="gx-like" type="button" data-gallery-like data-like-api="{e(lk["api"])}" '
                 f'data-like-ns="{e(lk["namespace"])}" data-like-key="{e(lk["key"])}" data-like-start="{lk["start"]}" '
                 f'aria-label="Like this gallery event">❤️ <span data-gallery-like-count>{lk["start"]:,}</span></button>')
    tags = "".join(f'<span class="gx-tag">{e(t)}</span>' for t in ev.get("tags", [])[:5])
    cover_img = (f'<img src="{e(cover["thumb_path"])}" srcset="{e(cover["thumb_path"])} 560w, {e(cover["image_path"])} 1600w" '
                 f'sizes="(max-width: 767px) 100vw, 380px" alt="{e(ev["title_en"])}" loading="lazy">')
    return f'''
      <article class="gx-event" id="{e(slug)}" data-year="{ev["date_start"][:4]}" data-cat="{e(cat)}" data-search="{e(search)}">
        {anchor(cover, cover_img + f'<span class="gx-count"><i class="fas fa-images"></i> {len(photos)}</span>', "gx-cover")}
        <div class="gx-body">
          <div class="gx-kicker"><span class="gx-cat">{e(cat)}</span><span><i class="far fa-calendar-alt"></i>{e(fmt_range(ev["date_start"], ev.get("date_end")))}</span><span><i class="fas fa-map-marker-alt"></i>{e(ev.get("location_en"))}</span></div>
          <h3>{e(ev["title_en"])}</h3>
          <p class="gx-ko">{e(ev.get("title_ko"))}</p>
          <p class="gx-summary">{e(ev.get("summary_en"))}</p>
          {attendees_html(ev.get("attendees"))}
          <div class="gx-thumbs">{"".join(thumbs)}</div>
          <div class="gx-foot">{tags}{likes}</div>
        </div>
      </article>'''


def render(manifest):
    events = sorted(manifest["events"], key=lambda ev: ev["date_start"], reverse=True)
    years = sorted({ev["date_start"][:4] for ev in events}, reverse=True)
    cats = []
    for ev in events:
        c = CATEGORIES.get(ev.get("category"), "Lab Life")
        if c not in cats:
            cats.append(c)
    n_photos = sum(len(ev["photos"]) for ev in events)
    year_tabs = "".join(f'<button type="button" class="gx-chip" data-year="{y}">{y}</button>' for y in years)
    cat_tabs = "".join(f'<button type="button" class="gx-chip" data-cat="{e(c)}">{e(c)}</button>' for c in cats)
    sections = []
    for y in years:
        body = "".join(event_html(ev) for ev in events if ev["date_start"].startswith(y))
        sections.append(f'<section class="gx-year" data-year="{y}"><h2>{y}</h2>{body}\n    </section>')
    return f'''{START}
<div class="universal-wrapper gx-page">
  <header class="gx-header">
    <h1>Gallery</h1>
    <p>Conferences, office tours and everyday lab life at IMSI Lab: {len(events)} events and {n_photos} photos.</p>
    <div class="gx-tools">
      <label class="gx-search"><i class="fas fa-search" aria-hidden="true"></i>
        <input type="search" id="gx-q" placeholder="Search events, places, people (e.g. NeurIPS, 하롱베이, Canva)" aria-label="Search the gallery"></label>
      <div class="gx-chips" role="group" aria-label="Year"><button type="button" class="gx-chip is-on" data-year="">All years</button>{year_tabs}</div>
      <div class="gx-chips" role="group" aria-label="Category"><button type="button" class="gx-chip is-on" data-cat="">All</button>{cat_tabs}</div>
    </div>
    <p class="gx-status" id="gx-status" aria-live="polite"></p>
  </header>
  {"".join(sections)}
  <p class="gx-empty" id="gx-empty" hidden>No events match your search.</p>
  <section class="gx-identity" id="lab-identity">
    <h2>Lab Identity</h2>
    <p>Logos are kept apart from event photos. Use these files for slides and posters.</p>
    <div class="gx-logos">
      <figure><img src="/imsi/images/logo/main-logo.png" alt="IMSI Lab logo" loading="lazy"><figcaption>IMSI Lab logo · <a href="/imsi/images/logo/main-logo.png" download>PNG</a></figcaption></figure>
      <figure><img src="/imsi/images/logo/imsi-executive-team.png" alt="SNU IMSI Lab Executive Team emblem" loading="lazy"><figcaption>Executive Team emblem · <a href="/imsi/images/logo/imsi-executive-team.png" download>PNG</a></figcaption></figure>
    </div>
  </section>
</div>
{END}'''


def main():
    manifest = json.load(open(DATA, encoding="utf-8"))
    page = open(PAGE, encoding="utf-8").read()
    block = render(manifest)
    new, n = re.subn(re.escape(START) + r".*?" + re.escape(END), lambda _: block, page, flags=re.S)
    if n != 1:
        raise SystemExit("gallery markers not found in images/gallery/index.html")
    if new != page:
        open(PAGE, "w", encoding="utf-8").write(new)
    print(f"Gallery: {len(manifest['events'])} events rendered.")


if __name__ == "__main__":
    main()
