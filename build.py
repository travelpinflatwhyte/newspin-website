#!/usr/bin/env python3
"""Build the Newspin static site.

Reads data/site.json and data/stories/*.json and writes a complete static site
to dist/. No dependencies beyond Python 3 (Pillow is optional, for share images).

    python3 build.py            # build into dist/
"""
import datetime as dt
import html
import json
import math
import re
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DIST = ROOT / "dist"
STATIC = ROOT / "static"
# short content hashes so browsers fetch fresh CSS/JS as soon as either changes
import hashlib
ASSET_V = {n: hashlib.sha1((STATIC / n).read_bytes()).hexdigest()[:8] for n in ("styles.css", "app.js")}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
INDEXNOW_KEY = "349e4f552b1754194d477536f9d257ce"  # served at /<key>.txt; used by indexnow.py after each deploy


def git_times(path):
    """(first, last) commit times of a file in IST, from git history; (None, None) if unavailable."""
    import subprocess
    try:
        out = subprocess.run(["git", "log", "--follow", "--format=%cI", "--", str(path)], cwd=ROOT,
                             capture_output=True, text=True, timeout=20).stdout.split()
    except Exception:
        return None, None
    if not out:
        return None, None
    conv = lambda s: dt.datetime.fromisoformat(s).astimezone(IST)
    return conv(out[-1]), conv(out[0])


def stamp(day, when=None):
    """Full IST timestamp for a YYYY-MM-DD date: the real commit time if it falls on that day, else 09:00 IST."""
    if when is not None and when.date().isoformat() == day:
        return when.replace(microsecond=0).isoformat()
    return f"{day}T09:00:00+05:30"

e = lambda s: html.escape(str(s), quote=True)

PHASES = {
    "cut": ("Rate cut", "#1D4ED8", "#E8EEFD", "#1D4ED8"),
    "hold": ("Hold", "#3F444E", "#EEEEEA", "#9CA3AF"),
    "hike": ("Rate hike", "#9A3412", "#FCEBDD", "#C2410C"),
    "data": ("Data", "#0F5B4E", "#E3F2EE", "#0F6B5C"),
    "forecast": ("Forecast", "#5B3A9A", "#F3EEFB", None),
    "policy": ("Policy", "#3F444E", "#EEEEEA", None),
    "market": ("Markets", "#0F5B4E", "#E3F2EE", None),
    "world": ("World", "#5B3A9A", "#F3EEFB", None),
    "trade": ("Trade", "#9A3412", "#FCEBDD", None),
    "law": ("Law", "#3F444E", "#EEEEEA", None),
    "tech": ("Tech", "#0B5A8A", "#E6F1FA", None),
    "ai": ("AI", "#7A2E8E", "#F6EAF8", None),
    "travel": ("Travel", "#0E7490", "#E0F4F8", None),
    "leadership": ("Leadership", "#5B3A9A", "#F3EEFB", None),
    "life": ("Life", "#9F1239", "#FDE8EE", None),
}
CAT_INK = {"Economy": "#1D4ED8", "Markets": "#0F5B4E", "World": "#5B3A9A", "Trade": "#9A3412", "Policy": "#3F444E", "Tech": "#0B5A8A", "AI": "#7A2E8E", "Travel": "#0E7490", "People": "#9F1239"}

ICON_PLAY = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H2v6h4l5 4V5z"></path><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path><path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path></svg>'
ICON_BELL = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"></path><path d="M13.73 21a2 2 0 0 1-3.46 0"></path></svg>'
ICON_SHARE = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="3"></circle><circle cx="6" cy="12" r="3"></circle><circle cx="18" cy="19" r="3"></circle><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"></line><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"></line></svg>'
ICON_SHARE_SM = ICON_SHARE.replace('width="18" height="18"', 'width="15" height="15"')
ICON_CHEV = '<svg class="chev" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline></svg>'
ICON_CHECK = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>'
ICON_WARN = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9A3412" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>'
LOGO_SVG = '<svg width="30" height="30" viewBox="0 0 64 64" aria-hidden="true"><path d="M16 50V14L48 50V14" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"></path><circle cx="16" cy="50" r="5" fill="currentColor"></circle><circle cx="16" cy="14" r="5" fill="currentColor"></circle><circle cx="48" cy="50" r="5" fill="currentColor"></circle><circle cx="48" cy="14" r="8" fill="var(--pin,#4B9C78)" stroke="var(--surface,#fff)" stroke-width="3"></circle></svg>'
FAVICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="15" fill="#15171C"/><path d="M18 48V18L44 48V18" fill="none" stroke="#FFFFFF" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/><circle cx="18" cy="48" r="5.5" fill="#FFFFFF"/><circle cx="18" cy="18" r="5.5" fill="#FFFFFF"/><circle cx="44" cy="48" r="5.5" fill="#FFFFFF"/><circle cx="44" cy="18" r="9" fill="#6FC39C" stroke="#15171C" stroke-width="3"/></svg>'


def src_link(src):
    cls = ' class="primary"' if src.get("primary") else ""
    tag = " · primary" if src.get("primary") else ""
    return f'<a href="{e(src["url"])}" rel="noopener" target="_blank"{cls}>{e(src["name"])}{tag}</a>'


def first_sentence(text, limit=220):
    """The first sentence of a summary, for share text (falls back to a word-boundary cut)."""
    m = re.search(r"^(.{40,}?[.!?])(?=\s+[A-Z\"“(])", text)
    out = m.group(1) if m else text
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return out


ICON_WA = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path></svg>'


def share_row(site, s, ev):
    """Share buttons for one update: native share (or copy link) and WhatsApp."""
    from urllib.parse import quote
    url = f'{site["domain"].rstrip("/")}/stories/{s["slug"]}/#{ev["aid"]}'
    text = f'{ev["title"]} ({ev["dateLabel"]})\n{first_sentence(ev["summary"])}'
    wa = "https://wa.me/?text=" + quote(f"{text}\n{url}")
    return (f'<div class="ev-share"><button type="button" class="ev-sh" data-share="{e(url)}" data-share-text="{e(text)}" aria-label="Share this update">{ICON_SHARE_SM}<span>Share</span></button>'
            f'<a class="ev-sh" href="{e(wa)}" target="_blank" rel="noopener" aria-label="Send this update on WhatsApp">{ICON_WA}<span>WhatsApp</span></a></div>')


# ---------- glossary: tap a term for a plain-English definition ----------
def load_glossary():
    p = DATA / "glossary.json"
    if not p.exists():
        return [], {}
    g = json.loads(p.read_text())
    pats, defs = [], {}
    for i, t in enumerate(g.get("terms", [])):
        key = f"g{i}"
        defs[key] = {"t": t["term"], "d": t["def"]}
        for form in [t["term"]] + t.get("also", []):
            pats.append((form, key, t.get("case", False)))
    pats.sort(key=lambda x: -len(x[0]))  # longest first, so "India VIX" wins over "VIX"
    return pats, defs


GLOSS_PATS, GLOSS_DEFS = [], {}


def gloss(text, used=None, limit=2):
    """Escape text and mark the first use of up to `limit` glossary terms not already in `used`."""
    out = e(text)
    if not GLOSS_PATS:
        return out
    used = used if used is not None else set()
    hits, taken = [], []
    for form, key, case in GLOSS_PATS:
        if key in used or any(k == key for _, _, k in hits):
            continue
        m = re.search(r"(?<![\w-])" + re.escape(e(form)) + r"(?![\w-])", out, 0 if case else re.I)
        if not m or any(a < m.end() and m.start() < b for a, b in taken):
            continue
        hits.append((m.start(), m.end(), key))
        taken.append((m.start(), m.end()))
        if len(hits) >= limit:
            break
    for a, z, key in sorted(hits, reverse=True):
        used.add(key)
        out = (out[:a] + f'<button type="button" class="gl" data-gl="{key}" aria-expanded="false" title="{e(GLOSS_DEFS[key]["d"])}">'
               + out[a:z] + "</button>" + out[z:])
    return out


def cat_class(cat):
    return "cat-" + cat.split(" ")[0]


def d(s):
    return dt.date.fromisoformat(s)


def nice_date(s):
    x = d(s)
    return f"{x.day} {x.strftime('%b %Y')}"


# ---------- data ----------
def load():
    site = json.loads((DATA / "site.json").read_text())
    BIG_NAMES.update(site.get("bigNames", []))
    stories = {}
    for p in sorted((DATA / "stories").glob("*.json")):
        s = json.loads(p.read_text())
        s["events"].sort(key=lambda ev: ev["date"])
        per_day = {}
        for ev in s["events"]:
            ev.setdefault("added", ev["date"])
            # stable anchor for sharing one update: date plus its place among that day's events
            # (positional #eN ids shift when an older event is inserted; these don't)
            per_day[ev["date"]] = per_day.get(ev["date"], 0) + 1
            ev["aid"] = f'u-{ev["date"]}' + (f'-{per_day[ev["date"]]}' if per_day[ev["date"]] > 1 else "")
        stories[s["slug"]] = s
    order = [x for x in site["order"] if x in stories] + [x for x in stories if x not in site["order"]]
    return site, stories, order


# ---------- timeline track ----------
class Axis:
    def __init__(self, stories, today):
        first = min(d(ev["date"]) for s in stories.values() for ev in s["events"])
        self.start = dt.date(first.year, 1, 1)
        self.end = dt.date(today.year, 12, 31)
        self.today = today
        self.years = list(range(self.start.year, self.end.year + 1))

    def pos(self, date):
        x = d(date) if isinstance(date, str) else date
        span = (self.end - self.start).days
        return max(0.5, min(99.0, (x - self.start).days / span * 100))


class LocalAxis:
    """Zoomed axis for short stories, so a two-week story isn't a single blob."""
    def __init__(self, s, today):
        first = d(s["events"][0]["date"])
        ends = [d(s["events"][-1]["date"]), today] + [d(u["date"]) for u in s.get("upcoming", []) if d(u["date"]) >= today]
        self.start = first - dt.timedelta(days=3)
        self.end = max(ends) + dt.timedelta(days=4)
        self.today = today
        self.marks = []
        m = dt.date(self.start.year, self.start.month, 1)
        while m <= self.end:
            if m >= self.start:
                self.marks.append((m, m.strftime("%b")))
            m = dt.date(m.year + (m.month // 12), m.month % 12 + 1, 1)
        self.first_label = self.start.strftime("%-d %b")

    def pos(self, date):
        x = d(date) if isinstance(date, str) else date
        span = (self.end - self.start).days
        return max(0.5, min(99.0, (x - self.start).days / span * 100))


def short_date(x, today):
    return f"{x.day} {x.strftime('%b')}" if x.year == today.year else f"{x.day} {x.strftime('%b %Y')}"


def track_html(s, axis, dark=False, link_prefix="", recent=False):
    """Horizontal timeline: zoomed to the story's own dates, nearby events grouped with a count,
    past drawn solid, future dashed, labels for the start, the latest event, now and what's next."""
    today = axis.today
    evs = s["events"]
    ink = CAT_INK.get(s["category"], "#3F444E")
    first = d(evs[0]["date"])
    hidden = 0
    if recent:  # small tracks: skip old background events cut off by a long gap, so recent news isn't squeezed
        ds = [d(ev["date"]) for ev in evs]
        span_all = (max([today] + ds) - first).days or 1
        gaps = [((ds[k + 1] - ds[k]).days, k + 1) for k in range(len(ds) - 1)]
        if gaps:
            gap, cut = max(gaps)
            if gap > span_all * 0.5 and len(evs) - cut >= 2:
                hidden, first = cut, ds[cut]
    ups = sorted(d(u["date"]) for u in s.get("upcoming", []) if d(u["date"]) >= today)
    end = max([today] + ups + [d(ev["date"]) for ev in evs])
    start = first - dt.timedelta(days=max(2, int((end - first).days * 0.03)))
    span = max((end - start).days, 1)
    pos = lambda x: 3 + ((x - start).days / span) * 94
    latest = latest_event(s)
    now_p = pos(today)

    parts = [f'<div class="track" role="img" aria-label="{e(track_label(s))}">']
    parts.append(f'<div class="past" style="width:{now_p:.2f}%;background:{ink}"></div>')
    if ups:
        parts.append(f'<div class="future" style="left:{now_p:.2f}%;width:{pos(ups[-1]) - now_p:.2f}%;border-color:{ink}"></div>')
    parts.append(f'<div class="now" style="left:{now_p:.2f}%"></div>')

    # group events that would overlap
    GAP = 7  # % of the track width below which two markers would touch on a phone
    groups = []
    for i, ev in enumerate(evs):
        if i < hidden:
            continue
        p = pos(d(ev["date"]))
        groups.append({"items": [(i, ev)], "p_first": p, "p_last": p})
    merged = True
    while merged:  # merge neighbours until every marker has room
        merged = False
        for k in range(len(groups) - 1):
            a, c = groups[k], groups[k + 1]
            if (c["p_first"] + c["p_last"]) / 2 - (a["p_first"] + a["p_last"]) / 2 < GAP:
                a["items"] += c["items"]; a["p_last"] = c["p_last"]; del groups[k + 1]; merged = True
                break
    for g in groups:
        items = g["items"]
        p = (g["p_first"] + g["p_last"]) / 2
        idx, ev = items[-1]
        has_latest = any(x is latest for _, x in items)
        if has_latest:
            idx, ev = next((i, x) for i, x in items if x is latest)
        ph = PHASES.get(ev["phase"], PHASES["policy"])
        color = ph[3] or ink
        tip = " · ".join(f'{x["dateLabel"]}: {x["title"]}' for _, x in items)
        href = f'{link_prefix}#e{idx + 1}'
        if len(items) > 1:
            size = 22 if has_latest else 20
            ring = f"box-shadow:0 0 0 3px var(--surface),0 0 0 6px {color}33;" if has_latest else "box-shadow:0 0 0 3px var(--surface);"
            parts.append(f'<a class="dot cl" href="{e(href)}" title="{e(tip)}" style="left:{p:.2f}%;width:{size}px;height:{size}px;background:{color};{ring}">{len(items)}</a>')
        elif ev["phase"] == "forecast":
            parts.append(f'<a class="dot" href="{e(href)}" title="{e(tip)}" style="left:{p:.2f}%;width:12px;height:12px;background:var(--surface);border:2px dashed #5B3A9A"></a>')
        elif has_latest:
            parts.append(f'<a class="dot latest" href="{e(href)}" title="{e(tip)}" style="left:{p:.2f}%;width:16px;height:16px;background:{color};box-shadow:0 0 0 3px var(--surface),0 0 0 7px {color}33"></a>')
        else:
            parts.append(f'<a class="dot" href="{e(href)}" title="{e(tip)}" style="left:{p:.2f}%;width:11px;height:11px;background:{color};box-shadow:0 0 0 2.5px var(--surface)"></a>')
    if ups:  # only the next scheduled event gets a dot; the dashed line shows anything later
        parts.append(f'<span class="dot" style="left:{pos(ups[0]):.2f}%;width:13px;height:13px;background:var(--surface);border:2px dashed {ink}"></span>')

    # labels: latest above its dot; start, now and next below
    lp = pos(d(latest["date"]))
    anchor = "right:0;left:auto;transform:none" if lp > 78 else ("left:0;transform:none" if lp < 22 else f"left:{lp:.2f}%")
    parts.append(f'<span class="tl-top" style="{anchor}">Latest · {e(short_date(d(latest["date"]), today))}</span>')
    start_l = short_date(first, today) if (today - first).days < 300 else first.strftime("%b %Y")
    if hidden:
        start_l = f"{start_l} · +{hidden} earlier"
    parts.append(f'<span class="tl-bot" style="left:0;transform:none">{e(start_l)}</span>')
    if ups:
        up_p = pos(ups[0])
        if up_p - now_p > 14:
            parts.append(f'<span class="tl-bot now-l" style="left:{now_p:.2f}%">Now</span>')
        nxt = ups[1] if ups[0] == today and len(ups) > 1 else ups[0]
        nxt_label = next((u["label"] for u in s.get("upcoming", []) if d(u["date"]) == nxt), short_date(nxt, today))
        parts.append(f'<span class="tl-bot next-l" style="right:0;left:auto;transform:none">Next · {e(nxt_label)}</span>')
    else:
        parts.append(f'<span class="tl-bot now-l" style="right:0;left:auto;transform:none">Now</span>')
    parts.append("</div>")
    return "".join(parts)


def latest_event(s):
    done = [ev for ev in s["events"] if ev["phase"] != "forecast"]
    return (done or s["events"])[-1]


def track_label(s):
    n = len(s["events"])
    first = s["events"][0]["dateLabel"]
    last = s["events"][-1]["dateLabel"]
    return f"Timeline of {n} events from {first} to {last}"


# ---------- layout ----------
N_STORIES = 0


YEAR_LINKS = []  # published year pages, linked from the footer (set in main)
YEAR_BANNER = None  # (year, title) for the home-page banner: a published year page, shown until 15 Jan of the next year


def page(site, *, title, desc, path, body, story_slug=None, og_image="/og/home.png", jsonld=None, nav="home", noindex=False, og_alt="Newspin", published=None, modified=None):
    url = site["domain"].rstrip("/") + path
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    robots = '<meta name="robots" content="noindex">' if noindex else '<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">'
    dom = site["domain"].rstrip("/")
    times = (f'<meta property="article:published_time" content="{published}">\n<meta property="article:modified_time" content="{modified}">') if published else ""
    cur = lambda k: ' aria-current="page"' if nav == k else ""
    return f"""<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
{robots}
<meta property="og:type" content="{'article' if story_slug else 'website'}">
<meta property="og:site_name" content="Newspin">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:locale" content="en_IN">
<meta property="og:image" content="{e(dom + og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(og_alt)}">
{times}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{e(dom + og_image)}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-48.png" sizes="48x48" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#F7F7F4">
<link rel="alternate" type="application/rss+xml" title="Newspin: latest updates" href="/feed.xml">
<link rel="alternate" type="application/rss+xml" title="Newspin: the week in review" href="/week/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Inter+Tight:wght@600;700;800&family=Newsreader:opsz,wght@6..72,500;6..72,600;6..72,700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/styles.css?v={ASSET_V['styles.css']}">
<meta name="color-scheme" content="light">
<script>(function(){{try{{var t=localStorage.getItem('np_theme')||'light';document.documentElement.setAttribute('data-theme',t);var m=document.querySelector('meta[name="theme-color"]');if(m)m.setAttribute('content',t==='dark'?'#0B0D12':'#F7F7F4');}}catch(e){{}}}})();</script>
{ld}
</head>
<body class="tl-b"{f' data-story="{e(story_slug)}"' if story_slug else ''}>
<a class="sr-only" href="#main">Skip to content</a>
<header class="site-header"><div class="wrap">
  <a class="logo" href="/">{LOGO_SVG}<span>Newspin</span></a>
  <button type="button" class="search-btn" id="search-btn" aria-haspopup="dialog" aria-label="Search stories"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.5-3.5"></path></svg><span>Search</span><kbd>/</kbd></button>
</div></header>
<dialog class="search-dlg" id="search-dlg" aria-label="Search stories">
  <div class="search-box"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.5-3.5"></path></svg><label class="sr-only" for="search-q">Search stories</label><input id="search-q" type="search" placeholder="Search stories, e.g. SpaceX, SpiceJet, RBI" autocomplete="off" spellcheck="false"><button type="button" class="search-close" id="search-close">Close</button></div>
  <ul class="search-res" id="search-res" role="listbox" aria-label="Results"></ul>
  <p class="search-hint" id="search-hint">Type to search all {N_STORIES} timelines.</p>
</dialog>
<main id="main">
{body}
</main>
<footer class="site-footer"><div class="wrap">
  <span>© {dt.date.today().year} Newspin · {e(site['tagline'])}</span>
  <nav class="foot-secs" aria-label="Sections">{''.join(f'<a href="/{v[0]}/"{cur("sec-" + v[0])}>{e(k)}</a>' for k, v in SECTIONS.items())}</nav>
  <nav aria-label="Footer"><a href="/week/">This week</a>{''.join(f'<a href="/{y}/"{cur("year")}>{y} in review</a>' for y in YEAR_LINKS)}<a href="/about/">How it works</a><a href="/about/#corrections">Corrections</a><a href="/privacy/">Privacy</a><a href="/terms/">Terms &amp; disclaimer</a></nav>
  <p class="foot-note">Newspin summarises reporting from the sources linked on each timeline. It is general information, not financial, legal or medical advice.</p>
  <button type="button" class="theme-btn" id="theme-btn" aria-label="Switch to dark mode"><svg class="i-moon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg><svg class="i-sun" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"></path></svg></button>
</div></footer>
<div class="toast" id="toast" role="status" aria-live="polite" hidden></div>
<script src="/app.js?v={ASSET_V['app.js']}" defer></script>
<!-- Cloudflare Web Analytics: anonymous, cookie-free page counts --><script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{{"token": "04ce30d7635e40bfbbe09b27ebc122ab"}}'></script>
</body>
</html>
"""


def follow_btn(slug, cls="btn btn-follow", on="Following", off="Follow", short=""):
    aria = f' aria-label="Follow {e(short)}"' if short else ""
    return f'<button type="button" class="{cls}" data-follow="{e(slug)}" data-on="{e(on)}" data-off="{e(off)}" aria-pressed="false"{aria}>{ICON_BELL}<span class="label">{e(off)}</span></button>'


def delta_tone(s):
    """Colour for a headline change: ▲ green, ▼ red, anything else neutral.
    A story can override with "deltaTone": "good" | "bad" | "neutral" (e.g. inflation rising is not good news)."""
    t = s.get("deltaTone")
    if t in ("good", "bad", "neutral"):
        return "dt-" + t
    dl = s.get("delta", "").lstrip()
    return "dt-good" if dl.startswith("▲") else "dt-bad" if dl.startswith("▼") else "dt-neutral"


def delta_html(text):
    """Colour only the change itself (arrow and figure); words after it, such as "on 20 Nov", stay neutral."""
    m = re.match(r"^\s*([▲▼]\s*[≈~]?\s*[-+−]?[$₹]?[\d.,]+\s*(?:%|bps|pts|points)?(?:\s*\([^)]*\))?)(.*)$", text)
    if not m or not m.group(2).strip():
        return e(text)
    return f'{e(m.group(1))}<span class="dl-rest">{e(m.group(2))}</span>'


# ---------- ranking (mirrors rank() in static/app.js) ----------
QUIET_DAYS = 60
KEY_BONUS = 3  # points for a key event added today or yesterday
NEW_DAYS = 3
# Most readers are in the US and India: stories tagged with those regions get a small lift.
# A story tagged with both gets the larger bonus, not both. Keep in step with AUDIENCE in static/app.js.
AUDIENCE = {"US": 2, "India": 1}
# Daily market wraps stay in the ranking but never take the lead card.
NO_LEAD = {"india-markets-daily", "us-markets-daily"}
# Stories tagged with people or companies on site.json "bigNames" get +1 each, at most NAME_CAP.
NAME_CAP = 2
BIG_NAMES = set()  # a story is tagged "New" for this many days after it was first added


def is_new_story(s, today):
    first = min(ev.get("added", ev["date"]) for ev in s["events"])
    return 0 <= (today - d(first)).days < NEW_DAYS


NEW_TAG = '<span class="new-tag">New</span>'


def news_day(ev):
    """When an event counts as news for ranking: the day it was added, but never more than two days
    after it happened. Back-story added with a new timeline keeps its own (old) date, so it does not
    count as fresh activity or a fresh turning point."""
    added = ev.get("added", ev["date"])
    cap = (d(ev["date"]) + dt.timedelta(days=2)).isoformat()
    return min(added, cap)


def story_facts(s, today):
    added = sorted(ev["added"] for ev in s["events"])
    nxt = sorted(u["date"] for u in s.get("upcoming", []) if d(u["date"]) >= today)
    # items marked "minor" (market holidays and other non-events) still show in Next, but earn no ranking bonus
    upn = sorted(u["date"] for u in s.get("upcoming", []) if d(u["date"]) >= today and not u.get("minor"))
    news = sorted(news_day(ev) for ev in s["events"])
    keys = sorted(news_day(ev) for ev in s["events"] if ev.get("key"))
    return {"latest": added[-1], "next": nxt[0] if nxt else "", "upnext": upn[0] if upn else "",
            "keyat": keys[-1] if keys else "", "added": added, "news": news, "imp": s.get("importance", 3),
            "aud": audience_bonus(s) + name_bonus(s, BIG_NAMES)}


def disclosure_html(s):
    """Optional conflict-of-interest note shown under a story's dek (e.g. the founder once worked at the company)."""
    note = s.get("disclosure")
    return f'\n    <p class="disclosure"><strong>Disclosure:</strong> {e(note)}</p>' if note else ""


def name_bonus(s, big_names):
    """+1 per name in the story's `people`/`companies` that is on site.json `bigNames`, capped at NAME_CAP."""
    names = set(s.get("people", [])) | set(s.get("companies", []))
    return min(NAME_CAP, len(names & big_names))


def audience_bonus(s):
    return max([AUDIENCE.get(r, 0) for r in s.get("regions", [])] or [0])


def rank(f, today):
    days = (today - d(f["latest"])).days
    fresh = max(0.0, 10 - days * 0.5)
    up = 0.0
    if f["upnext"]:
        until = (d(f["upnext"]) - today).days
        up = 6 - until * 0.5 if until <= 7 else (2 if until <= 21 else 0)
    recent = min(4, sum(1 for a in f["news"] if 0 <= (today - d(a)).days <= 14))
    # a turning point ("key": true) added in the last 48 hours lifts the story
    turn = KEY_BONUS if f["keyat"] and 0 <= (today - d(f["keyat"])).days <= 1 else 0
    score = fresh + up + f["imp"] * 2 + recent + turn + f["aud"]
    quiet = days > QUIET_DAYS and not (f["next"] and (d(f["next"]) - today).days <= 30)
    return score, quiet


# ---------- story mode data (used by "Catch me up") ----------
# Bright gradients for the home-page story bubbles (white letters stay readable on both stops)
BUBBLE_BG = {"Economy": ("#2563EB", "#60A5FA"), "Markets": ("#047857", "#10B981"), "World": ("#6D28D9", "#A78BFA"),
             "Trade": ("#C2410C", "#F97316"), "Policy": ("#BE185D", "#F472B6"), "Tech": ("#0369A1", "#0EA5E9"),
             "AI": ("#A21CAF", "#E879F9"), "Travel": ("#0E7490", "#22D3EE"), "People": ("#BE123C", "#FB7185")}


def bubble_face(s):
    """Bubble face: a country flag when the story sets `flag`, else the first letter on the category colour."""
    fl = s.get("flag")
    if fl:
        svg = (ROOT / "data" / "flags" / f"{fl}.svg").read_text(encoding="utf-8")
        svg = svg.replace("<svg ", '<svg aria-hidden="true" focusable="false" ', 1)
        return f'<span class="face flag">{svg}</span>'
    return f'<span class="face" style="background:{bubble_bg(s["category"])}">{e(s["short"][0].upper())}</span>'


def bubble_bg(cat):
    a, b = BUBBLE_BG.get(cat, ("#334155", "#64748B"))
    return f"linear-gradient(135deg,{a},{b})"


CAT_BG = {"Economy": "#1D3FB0", "Markets": "#0B5A4C", "World": "#4A2F82", "Trade": "#8A2E0E", "Policy": "#353A45", "Tech": "#0B5A8A", "AI": "#6A2380", "Travel": "#0B5E73", "People": "#8A1033"}


def sm_data(s):
    evs = []
    for i, ev in enumerate(s["events"]):
        evs.append({"i": i + 1, "date": ev["date"], "added": ev["added"], "label": ev["dateLabel"], "title": ev["title"],
                    "summary": ev["summary"], "status": ev["status"], "nums": ev.get("numbers", [])[:2],
                    "sources": len(ev["sources"]), "forecast": ev["phase"] == "forecast"})
    return {"slug": s["slug"], "short": s["short"], "url": f"/stories/{s['slug']}/", "bg": CAT_BG.get(s["category"], "#353A45"),
            "letter": s["short"][0].upper(), "latestAdded": max(ev["added"] for ev in s["events"]),
            "latestTitle": latest_event(s)["title"], "latestLabel": latest_event(s)["dateLabel"], "events": evs,
            "title": s["title"], "intro": [s["glance"]["what"], s["glance"]["why"], s["glance"]["next"]]}


# Home v3: roll-up stories repeat news that already sits in each company's timeline,
# so they stay out of "Moving now" and "Latest updates" (they still appear in the AI group).
ROLLUPS = {"ai-this-week", "ai-model-tracker"}
HOME_GROUPS = ["AI", "India economy", "India policy", "World and US", "People", "Travel"]
# One page per home group: (group, path slug, page heading, description for search and sharing)
SECTIONS = {
    "AI": ("ai", "AI news timelines", "Every big AI story as a sourced timeline: model launches, OpenAI, Anthropic, Google, Meta, xAI, Chinese labs, Nvidia and the rules."),
    "India economy": ("india-economy", "India economy and markets timelines", "Inflation, RBI rates, the rupee, the budget, trade deals and tariffs, and the daily Indian and US market wraps, as sourced timelines."),
    "India policy": ("india-policy", "India policy and politics timelines", "New laws, bills and rules in India and what they mean for ordinary people, as sourced timelines."),
    "World and US": ("world", "World and US news timelines", "The biggest world and US stories, from wars and peace talks to elections and courts, as sourced timelines."),
    "People": ("people", "People in the news", "Timelines of the public figures at the centre of the news: what they did, said and decided this year, every fact sourced."),
    "Travel": ("travel", "Travel and flying timelines", "Airline crises, air crash investigations, airfares and jet fuel, flight disruptions and airport rules, as sourced timelines."),
}


def home_group(s):
    if s.get("section") in SECTIONS:  # optional per-story override
        return s["section"]
    cat, regions = s["category"], s.get("regions", ["India"])
    if cat == "AI":
        return "AI"
    if cat == "People":
        return "People"
    if cat == "Travel":
        return "Travel"
    if cat in ("Economy", "Markets", "Trade"):
        return "India economy"
    if cat == "World" or (cat in ("Tech", "Policy") and "India" not in regions):
        return "World and US"
    return "India policy"


def section_path(s):
    return f"/{SECTIONS[home_group(s)][0]}/"


def day_label(x, today):
    gap = (today - x).days
    base = short_date(x, today)
    return f"Today · {base}" if gap == 0 else f"Yesterday · {base}" if gap == 1 else f"{x.strftime('%A')} · {base}"



# ---------- market sessions (open, close and the gap at the open) ----------
def sess_info(ss):
    """Gap = today's open minus the previous close; a gap under 0.1% counts as a flat open."""
    gap = ss["open"] - ss["prev"]
    gp = gap / ss["prev"] * 100
    kind = "flat" if abs(gp) < 0.1 else ("up" if gap > 0 else "down")
    chg = ss["close"] - ss["prev"]
    return {"gap": gap, "gp": gp, "kind": kind, "chg": chg, "cp": chg / ss["prev"] * 100,
            "day": "up" if chg > 0 else ("down" if chg < 0 else "flat")}


def fnum(v):
    return f"{v:,.2f}"


def fsign(v, pct=False):
    sign = "+" if v > 0 else ("−" if v < 0 else "")
    return f"{sign}{abs(v):,.2f}{'%' if pct else ''}"


GAP_LABEL = {"up": "Gap up", "down": "Gap down", "flat": "Flat open"}
GAP_ARROW = {"up": "▲", "down": "▼", "flat": "–"}


def session_tags(ss):
    si = sess_info(ss)
    close_l = {"up": "Closed higher", "down": "Closed lower", "flat": "Closed flat"}[si["day"]]
    return (f'<span class="stag g-{si["kind"]}">{GAP_ARROW[si["kind"]]} {GAP_LABEL[si["kind"]]}'
            f'{"" if si["kind"] == "flat" else " " + fsign(si["gap"])}</span>'
            f'<span class="stag d-{si["day"]}">{close_l}</span>')


def session_row(ss):
    si = sess_info(ss)
    rng = f'<div><span class="k">Day\'s range</span><span class="v">{fnum(ss["low"])} – {fnum(ss["high"])}</span></div>' if ss.get("low") and ss.get("high") else ""
    return (f'<div class="sess-row"><div><span class="k">Previous close</span><span class="v">{fnum(ss["prev"])}</span></div>'
            f'<div><span class="k">Open</span><span class="v">{fnum(ss["open"])} <em class="c-{si["kind"]}">{fsign(si["gap"])}</em></span></div>'
            f'<div><span class="k">Close</span><span class="v">{fnum(ss["close"])} <em class="c-{si["day"]}">{fsign(si["chg"])} ({fsign(si["cp"], True)})</em></span></div>{rng}</div>')


def session_svg(ss, label):
    si = sess_info(ss)
    vals = [ss["prev"], ss["open"], ss["close"]] + [ss[k] for k in ("low", "high") if ss.get(k)]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.06 or 1
    lo, hi = lo - pad, hi + pad
    X = lambda v: round(30 + (v - lo) / (hi - lo) * 580, 1)
    xp, xo, xc = X(ss["prev"]), X(ss["open"]), X(ss["close"])
    parts = ['<line x1="20" y1="62" x2="620" y2="62" class="sb-base"/>']
    if ss.get("low") and ss.get("high"):
        parts.append(f'<line x1="{X(ss["low"])}" y1="62" x2="{X(ss["high"])}" y2="62" class="sb-range"/>')
        parts.append(f'<text x="{X(ss["low"])}" y="84" class="sb-small" text-anchor="middle">low</text><text x="{X(ss["high"])}" y="84" class="sb-small" text-anchor="middle">high</text>')
    parts.append(f'<rect x="{min(xp, xo)}" y="56" width="{max(abs(xo - xp), 2)}" height="12" rx="3" class="sb-gap g-{si["kind"]}"/>')
    intr = "up" if ss["close"] >= ss["open"] else "down"
    parts.append(f'<rect x="{min(xo, xc)}" y="56" width="{max(abs(xc - xo), 2)}" height="12" rx="3" class="sb-day d-{intr}"/>')
    parts.append(f'<circle cx="{xp}" cy="62" r="7" class="sb-prev"/><circle cx="{xo}" cy="62" r="7" class="sb-open g-{si["kind"]}"/><circle cx="{xc}" cy="62" r="8" class="sb-close d-{si["day"]}"/>')
    # labels: alternate above/below so they never overlap
    labs = sorted([(xp, "Previous close", ss["prev"]), (xo, "Open", ss["open"]), (xc, "Close", ss["close"])], key=lambda t: t[0])
    ys = [30, 108, 30] if abs(labs[2][0] - labs[0][0]) > 150 else [30, 108, 132]
    if abs(labs[1][0] - labs[0][0]) > 150 and abs(labs[2][0] - labs[1][0]) > 150:
        ys = [30, 30, 30]
    for (x, name, v), y in zip(labs, ys):
        anchor = "start" if x < 90 else ("end" if x > 550 else "middle")
        parts.append(f'<text x="{x}" y="{y - 14}" class="sb-lbl" text-anchor="{anchor}">{name}</text><text x="{x}" y="{y}" class="sb-val" text-anchor="{anchor}">{fnum(v)}</text>')
    title = (f"{label}: previous close {fnum(ss['prev'])}, opened at {fnum(ss['open'])} ({GAP_LABEL[si['kind']].lower()}), "
             f"closed at {fnum(ss['close'])}, {fsign(si['chg'])} on the day.")
    return f'<svg viewBox="0 0 640 140" width="640" height="140" role="img" aria-label="{e(title)}">{"".join(parts)}</svg>'


def market_panel(s):
    mk = s["market"]
    sess_evs = [(ev, ev["session"]) for ev in s["events"] if ev.get("session")]
    if not sess_evs:
        return ""
    ev, ss = sess_evs[-1]
    si = sess_info(ss)
    intr = "rose through the day" if ss["close"] > ss["open"] else "fell through the day"
    pts = lambda v: f'{abs(v):,.2f} points {"higher" if v > 0 else "lower"}'
    opening = (f'Opened {pts(si["gap"])} ({fsign(si["gp"], True)}), a {GAP_LABEL[si["kind"]].lower()}'
               if si["kind"] != "flat" else f'Opened almost flat ({fsign(si["gap"])} points)')
    blurb = f'{opening}, then {intr} to close {pts(si["chg"])} ({fsign(si["cp"], True)}).'
    cells = ""
    for ev2, ss2 in sess_evs[-7:]:
        s2 = sess_info(ss2)
        cells += (f'<li><a href="#e{s["events"].index(ev2) + 1}"><span class="wk-d">{e(ev2["dateLabel"].rsplit(" ", 1)[0])}</span>'
                  f'<span class="wk-g g-{s2["kind"]}">{GAP_ARROW[s2["kind"]]} {GAP_LABEL[s2["kind"]]}</span>'
                  f'<span class="wk-r"><i>Open</i> {fnum(ss2["open"])}</span><span class="wk-r"><i>Close</i> {fnum(ss2["close"])}</span>'
                  f'<span class="wk-c c-{s2["day"]}">{fsign(s2["cp"], True)}</span></a></li>')
    return f"""<section class="panel mkt {cat_class(s['category'])}" aria-labelledby="mkt-h">
  <div class="mkt-hd"><h2 class="eyebrow" id="mkt-h">Latest session · {e(mk['index'])} · {e(ev['dateLabel'])}</h2>{session_tags(ss)}</div>
  <div class="mkt-bar">{session_svg(ss, mk['index'] + ' on ' + ev['dateLabel'])}</div>
  <div class="mkt-nums">{session_row(ss)}</div>
  <p class="mkt-blurb">{e(blurb)}</p>
  <h3 class="mkt-sub">Day by day</h3>
  <ul class="wk">{cells}</ul>
  <p class="mkt-note">The gap is the difference between the opening level and the previous day's close; under 0.1% counts as a flat open. Times: {e(mk.get('tz', ''))}. Information, not investment advice.</p>
</section>"""


# ---------- home ----------
def story_card(s, f, stories, axis, today, is_live):
    """One story in the full card style (home "Moving now" and the section pages)."""
    slug = s["slug"]
    latest = latest_event(s)
    feat = ""
    hot = " hot" if s["tone"] == "hot" else ""
    long_ = " long" if len(s["big"]) > 6 else ""
    stands = f'<p class="stands">{e(s["glance"]["what"])}</p>'
    links = ", ".join(f'<a href="/stories/{e(l)}/">{e(stories[l]["short"])}</a>' for l in s.get("links", []) if l in stories)
    linked = f'<div class="linked">Linked to {links}</div>' if links else ""
    if is_live:
        status_pill = f'<span class="status tone-{e(s["tone"])}">{e(s["status"])}</span>'
    else:
        status_pill = f'<span class="status tone-quiet">No update in {(today - d(f["latest"])).days} days</span>'
    return f"""
<article class="card {cat_class(s['category'])}{feat}{hot}" data-slug="{e(slug)}" data-cat="{e(s['category'])}" data-regions="{e(' '.join(s.get('regions', ['India'])))}" data-latest="{e(f['latest'])}" data-next="{e(f['next'])}" data-upnext="{e(f['upnext'])}" data-keyat="{e(f['keyat'])}" data-imp="{f['imp']}" data-added="{e(' '.join(f['added']))}" data-news="{e(' '.join(f['news']))}" data-aud="{f['aud']}">
  <div class="card-band">
    <div class="row"><span class="cat">{e(s['category'])}{NEW_TAG if is_new_story(s, today) else ''}</span>{status_pill}</div>
    <div class="big-row"><span class="big{long_}">{e(s['big'])}</span><span class="delta">{e(s['delta'])}</span></div>
    <span class="big-label">{e(s['bigLabel'])}</span>
  </div>
  <div class="card-body">
    <h3 style="view-transition-name:t-{e(slug)}"><a href="/stories/{e(slug)}/">{e(s['title'])}</a></h3>
    {stands}
    {track_html(s, axis, link_prefix=f"/stories/{slug}/", recent=True)}
    <div class="latest"><span class="d">{e(latest['dateLabel'])}</span><span class="t">{e(latest['title'])}</span></div>
    <div class="next"><strong>Next:</strong> {e(s['next'])}</div>
    {linked}
    <div class="card-actions">
      <a class="btn btn-dark btn-sm" href="/stories/{e(slug)}/">Open timeline</a>
      {follow_btn(slug, "btn btn-follow btn-sm", short=s['short'])}
    </div>
  </div>
</article>"""


def build_home(site, stories, order, axis):
    today = axis.today
    # calendar
    ups = []
    for slug in order:
        s = stories[slug]
        for u in s.get("upcoming", []):
            if d(u["date"]) >= today:
                ups.append((u["date"], u, s))
    ups.sort(key=lambda x: x[0])
    cal_items = []
    for date, u, s in ups[:6]:
        is_today = d(date) == today
        when = "Today" if is_today else u["label"]
        cal_items.append(f'<li><span class="when{" today" if is_today else ""}">{e(when)}</span><span class="what">{e(u["text"])} <a href="/stories/{e(s["slug"])}/">· {e(s["short"])}</a></span></li>')
    cal = "".join(cal_items) or '<li><span class="what">Nothing scheduled this month.</span></li>'

    def chain_row(items):
        out = []
        for i, it in enumerate(items):
            s = stories.get(it["slug"])
            if not s:
                continue
            if out:
                out.append('<span class="arr" aria-hidden="true">→</span>')
            out.append(f'<a class="{cat_class(s["category"])}" href="/stories/{e(s["slug"])}/">{e(it["label"])}</a>')
        return "".join(out)


    facts = {slug: story_facts(stories[slug], today) for slug in order}
    ranked = sorted(order, key=lambda x: -rank(facts[x], today)[0])
    live = [x for x in ranked if not rank(facts[x], today)[1]]
    quiet = [x for x in ranked if rank(facts[x], today)[1]]
    leadable = [x for x in live if x not in NO_LEAD]
    hero_slug = leadable[0] if leadable else (live[0] if live else ranked[0])
    grid_live = [x for x in live if x != hero_slug]
    # Moving now: up to four stories with news in the last 48 hours (roll-ups and the lead excluded),
    # topped up with the next most active stories if fewer than four moved.
    pool = [x for x in grid_live if x not in ROLLUPS]
    moved = [x for x in pool if (today - d(latest_event(stories[x]).get("added", latest_event(stories[x])["date"]))).days <= 2
             or (today - d(latest_event(stories[x])["date"])).days <= 2]
    moving = (moved + [x for x in pool if x not in moved])[:4]
    all_moved = all(x in moved for x in moving)
    cards, quiet_cards = [], []
    for slug in moving:
        cards.append(story_card(stories[slug], facts[slug], stories, axis, today, slug in live))

    js_data = [sm_data(stories[x]) for x in [hero_slug] + grid_live + quiet]

    # greeting + story bubbles (top 8 by rank)
    bubble_slugs = ([hero_slug] + grid_live)[:8]
    bubbles = "".join(
        f'<li><button type="button" class="bubble" data-sm-open="{e(x)}" aria-label="Catch up on {e(stories[x]["short"])}">'
        f'<span class="ring">{bubble_face(stories[x])}{'<span class="nb">New</span>' if is_new_story(stories[x], today) else ''}</span>'
        f'<span class="bl">{e(stories[x]["short"])}</span></button></li>' for x in bubble_slugs)

    # lead story
    h = stories[hero_slug]
    hl = latest_event(h)
    kn = h.get("keyNumbers", [{}])[0]
    # A hand-written lead headline only counts while it is at least as new as the latest event;
    # otherwise the lead follows the newest development so it never shows a stale headline.
    hero_fresh = h.get("heroTitle") and h.get("heroAsOf", "") >= hl.get("added", hl["date"])
    if hero_fresh:
        hero_title, hero_dek = h["heroTitle"], h.get("heroDek") or h["dek"]
    else:
        hero_title = hl["title"]
        first = re.split(r"(?<=[.!?])\s+(?=[A-Z])", hl.get("summary", "").strip())[0]
        hero_dek = first if 40 <= len(first) <= 240 else h["dek"]
    regions = " · ".join(h.get("regions", ["India"]))
    n_ev = len(h["events"])
    # the small label above the big number must describe that number, not a different key number
    if kn.get("value") == h["big"]:
        stat_label = kn.get("label", h["delta"]); show_delta = h["delta"].lower() not in stat_label.lower()
    else:
        stat_label, show_delta = h["delta"], False
    hero_html = f"""
  <section class="lead {cat_class(h['category'])}" aria-labelledby="lead-h">
    <div class="lead-main">
      <div class="lead-tags"><span class="live-tag">Top story · updated {e(short_date(d(h['updated']), today))}</span><span class="lead-cat">{e(h['category'])} · {e(regions)}</span>{NEW_TAG if is_new_story(h, today) else ''}</div>
      <h2 id="lead-h" style="view-transition-name:t-{e(hero_slug)}"><a href="/stories/{e(hero_slug)}/">{e(hero_title)}</a></h2>
      <p>{e(hero_dek)}</p>
      <div class="lead-actions">
        <button type="button" class="btn btn-pill-light" data-sm-open="{e(hero_slug)}">Catch me up · {n_ev} events</button>
        <button type="button" class="btn btn-pill-ghost listen-btn" data-listen-story="{e(hero_slug)}" hidden>{ICON_PLAY}Listen</button>
        <a class="btn btn-pill-ghost" href="/stories/{e(hero_slug)}/">Full timeline</a>
        {follow_btn(hero_slug, "btn btn-pill-ghost", short=h['short'])}
      </div>
    </div>
    <div class="lead-side">
      <div class="lead-stat"><span class="lbl2">{e(stat_label)}</span><div><span class="lead-big">{e(h['big'])}</span>{'<span class="lead-delta '+delta_tone(h)+'">'+delta_html(h['delta'])+'</span>' if show_delta else ''}</div></div>
      {track_html(h, axis, link_prefix=f"/stories/{hero_slug}/", recent=True)}
      <span class="lead-note">Next: {e(h['next'])}</span>
    </div>
  </section>"""

    # today / next strip
    # Strip shows only firm, dated items (labels like "17 Nov" or "2–4 Dec", not "Pending" or "2027"),
    # and each event once even if several stories list it.
    # Roll-up stories (AI this week, model tracker) repeat company news, so they are left out, and an
    # item is skipped if one already shown on the same day shares most of its words.
    def words(t):
        return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 3}
    firm, shown = [], {}
    for date, u, s in ups:
        if not re.match(r"\d", u["label"]) or s["slug"] in ROLLUPS:
            continue
        w = words(u["text"])
        if any(len(w & o) >= 0.4 * min(len(w), len(o)) for o in shown.get(date, [])):
            continue
        shown.setdefault(date, []).append(w)
        firm.append((date, u, s))

    def chip(lead, u, s):
        full = f'{s["short"]}: {u["text"]}'
        return (f'<a class="tchip" href="/stories/{e(s["slug"])}/" title="{e(full)}">'
                f'<b>{e(lead)}</b><span class="tc-t">{e(u["text"])}</span></a>')
    t_chips = [chip(s["short"], u, s) for date, u, s in firm if d(date) == today][:2]
    n_chips = [chip(u["label"], u, s) for date, u, s in firm if d(date) > today][:4]
    strip = '<div class="strip" aria-label="Today and next">'
    if t_chips:
        strip += f'<span class="strip-l hot" data-ist-day="{site["today"]}">Today</span>' + "".join(t_chips)
    if n_chips:
        strip += '<span class="strip-l">Next</span>' + "".join(n_chips)
    strip += '</div>'

    top_html = f"""
  <section class="hello" aria-labelledby="hello-h">
    <h1 class="sr-only">Newspin: the big news stories in India, the US and the world, as timelines</h1>
    <div class="hello-text"><p class="hello-hd" id="hello-h">Hello</p><p id="hello-sub">{len(order)} live timelines across India, the US and the world</p><button type="button" class="briefing-btn listen-btn" id="briefing-btn" hidden>{ICON_PLAY}<span>Play my briefing</span></button></div>
    <ul class="bubbles" aria-label="Catch up story by story">{bubbles}</ul>
  </section>
  {hero_html}
  {strip}"""

    # Latest updates: one line per event across all stories, newest first, grouped by day
    evs = []
    for slug in order:
        if slug in ROLLUPS:
            continue
        s = stories[slug]
        for i, ev in enumerate(s["events"]):
            if ev["phase"] == "forecast" or d(ev["date"]) > today:
                continue
            evs.append((ev["date"], ev["added"], i, slug, ev))
    evs.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    lu, last_day = [], None
    for date, _, i, slug, ev in evs[:8]:
        s = stories[slug]
        if date != last_day:
            lu.append(f'<li class="lu-day" data-day="{e(date)}">{e(day_label(d(date), today))}</li>')
            last_day = date
        lu.append(f'<li class="lu-item {cat_class(s["category"])}"><a href="/stories/{e(slug)}/#e{i + 1}"><span class="lu-dot" aria-hidden="true"></span>'
                  f'<span><span class="lu-s">{e(s["short"])}</span><span class="lu-t">{e(ev["title"])}</span></span></a></li>')

    # All timelines: every active story as one line, one group per section page
    groups = {g: [] for g in HOME_GROUPS}
    for slug in sorted(live, key=lambda x: (facts[x]["latest"], rank(facts[x], today)[0]), reverse=True):
        groups[home_group(stories[slug])].append(slug)
    ix_html = []
    for gi, g in enumerate(HOME_GROUPS):
        if not groups[g]:
            continue
        rows = []
        for slug in groups[g]:
            s = stories[slug]
            le = latest_event(s)
            fresh = (today - d(le["date"])).days <= 1
            rows.append(f'<li><a href="/stories/{e(slug)}/" data-ix="{e(slug)}"><span class="ix-dot{" fresh" if fresh else ""}" aria-hidden="true"></span>'
                        f'<span class="ix-main"><span class="ix-name">{e(s["short"])}{NEW_TAG if is_new_story(s, today) else ""}{"<span class=sr-only> (updated in the last day)</span>" if fresh else ""}</span>'
                        f'<span class="ix-t">{e(le["title"])}</span></span><span class="ix-d">{e(short_date(d(le["date"]), today))}</span></a></li>')
        ix_html.append(f'<details class="ix-group" open><summary><span>{e(g)}</span> <span class="n">· {len(groups[g])}</span></summary><ul class="ix">{"".join(rows)}</ul>'
                       f'<a class="ix-more" href="/{SECTIONS[g][0]}/">Open the {e(g)} page →</a></details>')
    quiet_links = ", ".join(f'<a href="/stories/{e(x)}/">{e(stories[x]["short"])}</a>' for x in quiet)
    quiet_line = (f'<p class="quiet-line"><b>Quiet for now · {len(quiet)}</b> {quiet_links}. '
                  f'<span class="note">No news in {QUIET_DAYS} days; they come back up when something happens.</span></p>') if quiet else ""
    moving_note = "News in the last 48 hours" if all_moved else "The most active stories right now"

    yb = (f'<a class="yr-banner" href="/{YEAR_BANNER[0]}/"><span class="yb-k">{YEAR_BANNER[0]} in review</span>'
          f'<span class="yb-t">{e(YEAR_BANNER[1])}</span><span class="yb-go" aria-hidden="true">→</span></a>') if YEAR_BANNER else ""
    body = f"""
<div class="wrap">
{yb}
{top_html}
  <div class="home-grid">
    <section class="moving-sec" aria-labelledby="moving-h">
      <div class="sec-head"><h2 id="moving-h">Moving now</h2><span class="note">{moving_note}</span></div>
      <div class="cards moving">{''.join(cards)}</div>
    </section>
    <section class="updates" aria-labelledby="lu-h">
      <div class="sec-head"><h2 id="lu-h">Latest updates</h2><a class="note lu-week" href="/week/">The week in review →</a></div>
      <ul class="lu">{''.join(lu)}</ul>
    </section>
  </div>

  <section class="index" id="all" aria-labelledby="all-h">
    <div class="sec-head"><h2 id="all-h">All timelines</h2><span class="note">{len(live)} active stories · <i class="ix-dot fresh" aria-hidden="true"></i> updated in the last day</span></div>
    <div class="index-grid">{''.join(ix_html)}</div>
  </section>

  <section class="foot-line" aria-label="More">
    {quiet_line}
    <details class="more"><summary>How these stories connect</summary>
      <div class="chain-row">{chain_row(site['chain'])}<span class="arr" aria-hidden="true" style="padding:0 6px">·</span>{chain_row(site['chain2']).replace('→', '↔')}</div>
    </details>
    <details class="more"><summary>How to read the timeline dots</summary>
      <div class="legend">
        <span><i class="kd" style="background:#3F444E"></i>Event</span>
        <span><i class="kd" style="width:18px;height:18px;background:#3F444E;color:#fff;font-size:10px;font-weight:700;font-style:normal;display:inline-flex;align-items:center;justify-content:center">3</i>Several events close together</span>
        <span><i class="kd" style="width:14px;height:14px;background:#3F444E;box-shadow:0 0 0 3px #fff,0 0 0 6px #3F444E33"></i>Latest</span>
        <span><i class="kd" style="width:12px;height:12px;border:2px dashed #3F444E;box-sizing:border-box"></i>Scheduled or forecast</span>
        <span>RBI: <i class="kd" style="background:#1D4ED8"></i>cut <i class="kd" style="background:#9CA3AF"></i>hold <i class="kd" style="background:#C2410C"></i>hike</span>
        <span>Tap a dot to jump to that event</span>
      </div>
    </details>
  </section>
  <p class="note" style="margin-top:28px">Every event links to the outlets that reported it and, where available, the original document. Forecasts are labelled as forecasts, and disagreements between sources are flagged. <a href="/about/">How Newspin works</a></p>
</div>
<script>window.NP_STORIES={json.dumps(js_data, ensure_ascii=False)};</script>
"""
    dom = site["domain"].rstrip("/")
    ranked = [hero_slug] + [x for x in order if x != hero_slug]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": f"{dom}/#site", "name": "Newspin", "url": dom + "/", "description": site["description"],
         "inLanguage": "en-IN", "publisher": {"@id": f"{dom}/#org"}},
        {"@type": "Organization", "@id": f"{dom}/#org", "name": "Newspin", "url": dom + "/",
         "logo": {"@type": "ImageObject", "url": f"{dom}/logo-512.png", "width": 512, "height": 512}},
        {"@type": "ItemList", "name": "Live news timelines", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": f"{dom}/stories/{x}/", "name": stories[x]["title"]}
            for i, x in enumerate(ranked)]}]}
    return page(site, title="Newspin: news timelines for India, the US and the world", desc=site["description"], path="/", body=body, jsonld=ld,
                og_alt="Newspin: the big stories, as timelines")


# ---------- story ----------
STATUS_GROUPS = [("allegation", "Allegation"), ("partly", "Reported"), ("confirmed", "Confirmed"), ("official data", "Official data"),
                 ("ap count", "Official data"), ("market data", "Market data"), ("reported", "Reported"), ("stated", "Stated"),
                 ("filed", "Filed"), ("forecast", "Forecast")]


def status_group(st):
    low = st.lower()
    return next((g for k, g in STATUS_GROUPS if low.startswith(k)), "")


def nice_ticks(lo, hi, n=4):
    raw = (hi - lo) / n or 1
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    t = math.floor(lo / step) * step
    out = []
    while True:  # ticks reach outward so the top and bottom of the plot are labelled
        out.append(round(t, 6))
        if t >= hi - step * 0.001:
            break
        t += step
    return out, step


def chart_panel(s):
    """Line chart of the story's main number. Points come from events: session closes for market wraps,
    otherwise each event's `chartValue`. Each point links to its event."""
    evs = s["events"]
    if s.get("market"):
        pts = [(i, ev, ev["session"]["close"]) for i, ev in enumerate(evs) if ev.get("session")]
        title, unit, step = s["market"]["index"] + ", daily close", "", False
        note = "Closing level on each trading day in this timeline."
        fmt = fnum
    elif s.get("chart"):
        c = s["chart"]
        pts = [(i, ev, ev["chartValue"]) for i, ev in enumerate(evs) if "chartValue" in ev]
        title, unit, step, note = c["title"], c.get("unit", ""), c.get("step", False), c.get("note", "")
        fmt = lambda v: f"{v:,.2f}".rstrip("0").rstrip(".")
    else:
        return ""
    if len(pts) < 3:
        return ""
    vals = [v for _, _, v in pts]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.12 or abs(hi) * 0.05 or 1
    ticks, tstep = nice_ticks(lo - pad, hi + pad)
    lo, hi = min(ticks[0], lo - pad), max(ticks[-1], hi + pad)
    t0, t1 = d(pts[0][1]["date"]), d(pts[-1][1]["date"])
    span = max((t1 - t0).days, 1)
    X = lambda ev: 3 + (d(ev["date"]) - t0).days / span * 94
    Y = lambda v: (hi - v) / (hi - lo) * 100
    path = ""
    for k, (_, ev, v) in enumerate(pts):
        x, y = X(ev), Y(v)
        if k == 0:
            path = f"M{x:.2f} {y:.2f}"
        elif step:
            path += f" H{x:.2f} V{y:.2f}"
        else:
            path += f" L{x:.2f} {y:.2f}"
    grid = "".join(f'<line x1="0" x2="100" y1="{Y(t):.2f}" y2="{Y(t):.2f}"/>' for t in ticks)
    tlab = lambda t: (f"{t:,.0f}" if tstep >= 1 else f"{t:,.2f}".rstrip("0").rstrip(".")) + unit
    ylabels = "".join(f'<span style="top:{Y(t):.2f}%">{e(tlab(t))}</span>' for t in ticks)
    dots = ""
    last_i = len(pts) - 1
    for k, (i, ev, v) in enumerate(pts):
        tip = f'{ev["dateLabel"]}: {fmt(v)}{unit} · {ev["title"]}'
        dots += (f'<a class="ch-pt{" last" if k == last_i else ""}" href="#e{i + 1}" style="left:{X(ev):.2f}%;top:{Y(v):.2f}%" '
                 f'data-tip="{e(tip)}" aria-label="{e(tip)}"></a>')
    lv = pts[-1][2]
    lx, ly = X(pts[-1][1]), Y(lv)
    vlabel = f'<span class="ch-last" style="right:{100 - lx:.2f}%;top:{ly:.2f}%">{e(fmt(lv))}{e(unit)}</span>'
    short = lambda ev: ev["dateLabel"]
    xl = f'<span style="left:0">{e(short(pts[0][1]))}</span><span style="right:0">{e(short(pts[-1][1]))}</span>'
    label = f"{title}: {len(pts)} values from {fmt(vals[0])}{unit} on {pts[0][1]['dateLabel']} to {fmt(lv)}{unit} on {pts[-1][1]['dateLabel']}."
    return f"""<section class="panel chart {cat_class(s['category'])}" aria-labelledby="ch-h">
  <div class="ch-hd"><h2 class="eyebrow" id="ch-h">{e(title)}</h2><span>Tap a point to jump to that event</span></div>
  <div class="ch-box" role="img" aria-label="{e(label)}">
    <div class="ch-y">{ylabels}</div>
    <div class="ch-plot"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><g class="ch-grid">{grid}</g><path class="ch-line" d="{path}"/></svg>{dots}{vlabel}<div class="ch-tip" hidden></div></div>
    <div class="ch-x">{xl}</div>
  </div>
  {f'<p class="ch-note">{e(note)}</p>' if note else ''}
</section>"""


def build_story(site, stories, s, axis):
    slug = s["slug"]
    evs = s["events"]
    latest = latest_event(s)
    # glossary: each term is marked once among the events, starting from the newest (always on screen)
    ev_used, glossed = set(), {}
    for i in range(len(evs) - 1, -1, -1):
        glossed[i] = gloss(evs[i]["summary"], ev_used)
    items = []
    for i, ev in enumerate(evs):
        ph = PHASES.get(ev["phase"], PHASES["policy"])
        dot_color = ph[3] or CAT_INK.get(s["category"], "#3F444E")
        if ev["phase"] == "forecast":
            dot = f"background:#fff;border:2px dashed #5B3A9A;"
        else:
            dot = f"background:{dot_color};"
        nums = "".join(f'<div><span class="k">{e(n["k"])}</span><span class="v">{e(n["v"])}</span></div>' for n in ev.get("numbers", []))
        nums_html = f'<div class="nums">{nums}</div>' if nums else ""
        differs = f'<div class="differs">{ICON_WARN}<span><strong>Sources differ:</strong> {e(ev["differs"])}</span></div>' if ev.get("differs") else ""
        srcs = "".join(src_link(src) for src in ev["sources"])
        link = ""
        if ev.get("link") and ev["link"] in stories:
            link = f'<a class="ev-link" href="/stories/{e(ev["link"])}/">Part of: {e(stories[ev["link"]]["title"])} →</a>'
        n = len(ev["sources"])
        x = d(ev["date"])
        items.append(f"""
<li class="ev{' key' if ev.get('key') else ''}{' latest-ev' if ev is latest else ''}" data-added="{e(ev['added'])}" data-date="{e(ev['date'])}" data-label="{e(ev['dateLabel'])}" data-phase="{e(ev['phase'])}" data-status="{e(status_group(ev['status']))}" data-aid="{e(ev['aid'])}" id="e{i+1}">
  <div class="ev-date"><i class="dd" style="{dot}"></i><b>{e(ev['dateLabel'].rsplit(' ', 1)[0] if ev['dateLabel'][-4:].isdigit() and ' ' in ev['dateLabel'] else ev['dateLabel'])}</b><span>{x.year}</span></div>
  <div class="ev-rail" aria-hidden="true"><div class="l1"></div><div class="d" style="{dot}"></div><div class="l2"></div></div>
  <div class="ev-card"><article><span class="ev-anchor" id="{e(ev['aid'])}" aria-hidden="true"></span>
    <div class="ev-tags">
      <span class="ev-when">{e(ev['dateLabel'])}</span>
      <span class="pill" style="background:{ph[2]};color:{ph[1]}">{e(ph[0])}</span>
      <span class="badge-new" hidden>New since your last visit</span>
      <span class="ev-status">{ICON_CHECK}{e(ev['status'])}</span>
    </div>
    <h3>{e(ev['title'])}</h3>
    {('<div class="sess"><div class="sess-tags">' + session_tags(ev['session']) + '</div>' + session_row(ev['session']) + '</div>') if ev.get('session') else ''}
    <p>{glossed[i]}</p>
    <details>
      <summary><span style="display:inline-flex;align-items:center;gap:6px">{ICON_CHEV}<span class="long-l">Sources, documents and numbers</span><span class="short-l">Sources &amp; numbers</span></span><span class="cnt">{n} source{'s' if n != 1 else ''}</span></summary>
      <div class="depth">{nums_html}{differs}<div><span class="lbl">Reported by</span><div class="srcs">{srcs}</div></div>{link}</div>
    </details>
    {share_row(site, s, ev)}
  </article></div>
</li>""")
    ups = ""
    for u in s.get("upcoming", []):
        if d(u["date"]) >= axis.today:
            ups += f"""
<div class="upcoming">
  <div class="ev-date"><i class="dd" style="border:2px dashed #1D4ED8;background:#fff"></i><b>{e(u['label'])}</b><span>Upcoming</span></div>
  <div class="ev-rail" aria-hidden="true"><div class="l1" style="height:16px"></div><div class="d" style="border:2px dashed #1D4ED8;background:#fff"></div></div>
  <div class="box"><div><span class="lbl" style="color:#1D4ED8;margin:0">Upcoming<span class="ev-when-up"> · {e(u['label'])}</span></span><span class="t">{e(u['text'])}</span></div>{follow_btn(slug, 'btn btn-follow btn-sm', on='You’ll be caught up', off='Remind me')}</div>
</div>"""

    keyn = ""
    for k in s.get("keyNumbers", []):
        word = " word" if len(k["value"]) > 9 else ""
        keyn += f'<div><span class="l">{e(k["label"])}</span><span class="v{word}">{e(k["value"])}</span><span class="n{" hot" if k.get("hot") else ""}">{e(k.get("note", ""))}</span></div>'

    xps = ""
    for i, x in enumerate(s.get("explainers", [])):
        frag = (ROOT / "data" / "explainers" / x["file"]).read_text(encoding="utf-8")
        srcs = " · ".join(f'<a href="{e(sr["url"])}" rel="noopener" target="_blank">{e(sr["name"])}</a>' for sr in x.get("sources", []))
        xps += f"""<figure class="panel explainer{' has-size' if 'xp-size' in frag else ''} {cat_class(s['category'])}" aria-labelledby="xp-h{i}">
  <h2 class="eyebrow" id="xp-h{i}">{e(x['title'])}</h2>
  {frag}
  <figcaption>{e(x.get('caption', ''))}{' Sources: ' + srcs if srcs else ''}</figcaption>
</figure>"""
    xps_html = f'<div class="explainers">{xps}</div>' if xps else ""
    if s.get("market"):
        xps_html = market_panel(s) + xps_html

    linked = ""
    for l in s.get("links", []):
        if l in stories:
            t = stories[l]
            linked += f'<a href="/stories/{e(l)}/">{e(t["title"])}<span>{e(t["status"])} · {e(t["big"])} {e(t["delta"])}</span></a>'
    linked_html = f'<section class="panel side side-links" aria-labelledby="rel-h"><h2 id="rel-h">Linked timelines</h2>{linked}</section>' if linked else ""

    if site.get("signupAction"):
        signup = f"""<section class="signup side" aria-labelledby="su-h"><h2 id="su-h">Get updates by email</h2><p>One short email when this story moves. No spam.</p>
<form method="post" action="{e(site['signupAction'])}"><label class="sr-only" for="su-email">Email address</label><input id="su-email" name="email" type="email" required placeholder="you@example.com"><input type="hidden" name="story" value="{e(slug)}"><button class="btn" type="submit">Notify me</button></form></section>"""
    else:
        signup = f"""<section class="signup side" aria-labelledby="su-h"><h2 id="su-h">Follow this story</h2><p>Follow it and the Newspin home page will show you what changed since your last visit. Email alerts are coming soon.</p><div style="margin-top:14px">{follow_btn(slug, 'btn btn-light')}</div></section>"""

    # timeline tools: key moments, order, filters
    n_key = sum(1 for ev in evs if ev.get("key"))
    show_key = n_key >= 3 and len(evs) >= 10
    default_mode = "key" if show_key and len(evs) >= 20 and n_key >= 5 else "all"
    desc = s.get("order") == "desc"
    def grp(label, inner):
        return f'<div class="tl-grp"><span class="tl-lbl" aria-hidden="true">{label}</span>{inner}</div>'
    tools = ""
    if show_key:
        tools += grp("Show", f'<div class="seg seg-sm" role="group" aria-label="How much to show"><button type="button" data-tl-mode="key" aria-pressed="{str(default_mode == "key").lower()}">Key moments</button>'
                     f'<button type="button" data-tl-mode="all" aria-pressed="{str(default_mode == "all").lower()}">Everything</button></div>')
    if len(evs) >= 4:
        tools += grp("Order", f'<div class="seg seg-sm" role="group" aria-label="Order"><button type="button" data-tl-order="desc" aria-pressed="{str(desc).lower()}">Newest first</button>'
                     f'<button type="button" data-tl-order="asc" aria-pressed="{str(not desc).lower()}">Oldest first</button></div>')
    tools += grp("Detail", '<div class="seg seg-sm" role="group" aria-label="Detail level"><button type="button" data-mode="simple" aria-pressed="true">Simple</button>'
                 '<button type="button" data-mode="detailed" aria-pressed="false">Detailed</button></div>')
    phases = {}
    for ev in evs:
        phases[ev["phase"]] = phases.get(ev["phase"], 0) + 1
    groups = {}
    for ev in evs:
        g = status_group(ev["status"])
        if g:
            groups[g] = groups.get(g, 0) + 1
    topic_chips, status_chips = "", ""
    if len(phases) > 1:
        topic_chips = "".join(f'<button type="button" class="fchip" data-tl-filter="phase:{e(p)}" aria-pressed="false">{e(PHASES.get(p, PHASES["policy"])[0])}<span>{c}</span></button>' for p, c in phases.items())
    phase_names = {PHASES.get(p, PHASES["policy"])[0] for p in phases} if len(phases) > 1 else set()
    groups = {g: c for g, c in groups.items() if g not in phase_names}
    if len(groups) > 1:
        order_g = [g for _, g in STATUS_GROUPS]
        status_chips = "".join(f'<button type="button" class="fchip st" data-tl-filter="status:{e(g)}" aria-pressed="false">{e(g)}<span>{groups[g]}</span></button>'
                               for g in sorted(groups, key=order_g.index))
    chips = ""
    if (topic_chips or status_chips) and len(evs) >= 6:
        all_chip = f'<button type="button" class="fchip" data-tl-filter="all" aria-pressed="true">All<span>{len(evs)}</span></button>'
        rows = []
        if topic_chips:
            rows.append(f'<div class="fchips" role="group" aria-label="Filter by topic"><span class="tl-lbl" aria-hidden="true">Topic</span>{all_chip}{topic_chips}</div>')
            all_chip = ""
        if status_chips:
            rows.append(f'<div class="fchips" role="group" aria-label="Filter by sourcing"><span class="tl-lbl" aria-hidden="true">Sourcing</span>{all_chip}{status_chips}</div>')
        chips = f'<div class="tl-filters">{"".join(rows)}</div>'
    tools_html = (f'<div class="tl-bar" id="tl-tools" data-default-mode="{default_mode}"><div class="tl-ctrls">{tools}</div>{chips}</div>')
    scrub_html = '<div class="scrub" id="scrub" hidden></div>' if len(evs) >= 8 else ""
    chart_html = chart_panel(s)

    n_src = sum(len(ev["sources"]) for ev in evs)
    g_used = set()
    body = f"""
<div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Timelines</a> / <a href="{section_path(s)}">{e(home_group(s))}</a></nav>
  <section class="story-hero" aria-labelledby="t">
    <div class="meta"><span class="pill pill-cat {cat_class(s['category'])}">{e(s['category'])}</span>{NEW_TAG if is_new_story(s, axis.today) else ''}<span>{len(evs)} events since {e(evs[0]['dateLabel'])}</span><span aria-hidden="true">·</span><span>Last updated {e(nice_date(s['updated']))}</span></div>
    <h1 id="t" style="view-transition-name:t-{e(slug)}">{e(s['title'])}</h1>
    <p class="dek">{e(s['dek'])}</p>{disclosure_html(s)}
    <div class="hero-actions">{follow_btn(slug, 'btn btn-follow', on='Following this story', off='Follow story')}<button type="button" class="btn btn-light" data-sm-open="{e(slug)}">Catch me up</button><button type="button" class="btn btn-light listen-btn" data-listen-story="{e(slug)}" hidden>{ICON_PLAY}Listen</button><button type="button" class="btn btn-light" data-share>{ICON_SHARE}Share</button></div>
  </section>
  <div class="story-cols">
    <div class="story-main">
      <section class="panel glance" aria-labelledby="g-h">
        <div class="glance-head"><h2 class="eyebrow" id="g-h">In 30 seconds</h2><span>For everyone</span></div>
        <div class="glance-cols">
          <div><h3>What happened</h3><p>{gloss(s['glance']['what'], g_used)}</p></div>
          <div><h3>Why it matters</h3><p>{gloss(s['glance']['why'], g_used)}</p></div>
          <div><h3>What’s next</h3><p>{gloss(s['glance']['next'], g_used)}</p></div>
        </div>
        <div class="keynums">{keyn}</div>
      </section>
      <div class="story-track {cat_class(s['category'])}">{track_html(s, axis)}</div>
      {chart_html}
      {xps_html}
      <section class="newbar" id="newbar" aria-live="polite" hidden>
        <div><span class="k"></span><span class="h"></span></div>
        <button type="button" class="btn btn-light" aria-pressed="false">Show only what’s new</button>
      </section>
      <section aria-labelledby="tl-h" style="display:flex;flex-direction:column;gap:18px">
        <div class="tl-head">
          <h2 id="tl-h">Timeline</h2><span class="tl-count" id="tl-count" aria-live="polite">{len(evs)} events</span>
        </div>
        {tools_html}
        {scrub_html}
        <div class="tl-wrap"><ol class="events" data-order="{'desc' if desc else 'asc'}">{''.join(reversed(items) if desc else items)}</ol>
        {ups}</div>
      </section>
      <p class="note">This timeline draws on {n_src} source links. Labels show whether each event is confirmed, official data, reported by a single outlet or a forecast. Spotted an error? <a href="/about/#corrections">Tell us</a>.</p>
    </div>
    <aside class="story-side">
      <section class="panel side" aria-labelledby="fy-h"><h2 id="fy-h">What this means for you</h2><p>{e(s['forYou'])}</p></section>
      {linked_html}
      {signup}
    </aside>
  </div>
</div>
"""
    used_keys = sorted(set(re.findall(r'data-gl="(g\d+)"', body)))
    if used_keys:
        body += f'<script>window.NP_GLOSS={json.dumps({k: GLOSS_DEFS[k] for k in used_keys}, ensure_ascii=False)};</script>'
    body += f'<script>window.NP_STORIES={json.dumps([sm_data(s)], ensure_ascii=False)};</script>'
    dom = site["domain"].rstrip("/")
    first, last = git_times(DATA / "stories" / f"{slug}.json")
    published = stamp(min(ev["added"] for ev in s["events"]), first)
    modified = max(stamp(s["updated"], last), published)
    url = f"{dom}/stories/{slug}/"
    org = {"@type": "Organization", "@id": f"{dom}/#org", "name": "Newspin", "url": dom + "/",
           "logo": {"@type": "ImageObject", "url": f"{dom}/logo-512.png", "width": 512, "height": 512}}
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "NewsArticle", "headline": s["title"][:110], "description": s["dek"], "url": url,
         "mainEntityOfPage": url, "inLanguage": "en-IN",
         "datePublished": published, "dateModified": modified,
         "image": [f"{dom}/og/{slug}.png"], "articleSection": s["category"],
         "author": {"@id": f"{dom}/#org"}, "publisher": {"@id": f"{dom}/#org"}},
        org,
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Timelines", "item": dom + "/"},
            {"@type": "ListItem", "position": 2, "name": home_group(s), "item": dom + section_path(s)},
            {"@type": "ListItem", "position": 3, "name": s["short"], "item": url}]}]}
    return page(site, title=f"{s['seoTitle']} | Newspin", desc=s["dek"], path=f"/stories/{slug}/", body=body,
                story_slug=slug, og_image=f"/og/{slug}.png", jsonld=ld, nav="story",
                og_alt=f"{s['short']} timeline: {s['big']}", published=published, modified=modified)


# ---------- section pages (one per home group) ----------
def build_section(site, stories, order, axis, group):
    today = axis.today
    path_slug, heading, desc = SECTIONS[group]
    path = f"/{path_slug}/"
    dom = site["domain"].rstrip("/")
    slugs = [x for x in order if home_group(stories[x]) == group]
    facts = {x: story_facts(stories[x], today) for x in slugs}
    ranked = sorted(slugs, key=lambda x: -rank(facts[x], today)[0])
    live = [x for x in ranked if not rank(facts[x], today)[1]]
    quiet = [x for x in ranked if rank(facts[x], today)[1]]
    cards = "".join(story_card(stories[x], facts[x], stories, axis, today, True) for x in live)
    newest = max((latest_event(stories[x]).get("added", latest_event(stories[x])["date"]) for x in slugs), default=site["today"])

    # latest updates in this section (roll-ups repeat company news, so they are left out)
    evs = []
    for slug in slugs:
        if slug in ROLLUPS:
            continue
        for i, ev in enumerate(stories[slug]["events"]):
            if ev["phase"] == "forecast" or d(ev["date"]) > today:
                continue
            evs.append((ev["date"], ev.get("added", ev["date"]), i, slug, ev))
    evs.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    lu, last_day = [], None
    for date, _, i, slug, ev in evs[:10]:
        st = stories[slug]
        if date != last_day:
            lu.append(f'<li class="lu-day" data-day="{e(date)}">{e(day_label(d(date), today))}</li>')
            last_day = date
        lu.append(f'<li class="lu-item {cat_class(st["category"])}"><a href="/stories/{e(slug)}/#{e(ev["aid"])}"><span class="lu-dot" aria-hidden="true"></span>'
                  f'<span><span class="lu-s">{e(st["short"])}</span><span class="lu-t">{e(ev["title"])}</span></span></a></li>')
    lu_html = "".join(lu) or '<li class="lu-day">No updates yet</li>'

    # coming up in the next 30 days
    ahead = []
    for slug in slugs:
        for u in stories[slug].get("upcoming", []):
            ud = d(u["date"])
            if today <= ud <= today + dt.timedelta(days=30) and not u.get("minor"):
                ahead.append((ud, stories[slug], u))
    ahead.sort(key=lambda x: x[0])
    ahead_html = "".join(f'<li><span class="when{" today" if ud == today else ""}">{"Today" if ud == today else e(u["label"])}</span><span class="what">{e(u["text"])} <a href="/stories/{e(st["slug"])}/">· {e(st["short"])}</a></span></li>' for ud, st, u in ahead[:8])
    ahead_sec = (f'<section class="cal sec-ahead" aria-labelledby="sa-h"><h2 class="eyebrow" id="sa-h">Coming up</h2><ol>{ahead_html}</ol></section>') if ahead else ""

    quiet_links = ", ".join(f'<a href="/stories/{e(x)}/">{e(stories[x]["short"])}</a>' for x in quiet)
    quiet_line = (f'<p class="quiet-line"><b>Quiet for now · {len(quiet)}</b> {quiet_links}. '
                  f'<span class="note">No news in {QUIET_DAYS} days; they come back up when something happens.</span></p>') if quiet else ""
    chips = "".join(f'<a class="sec-chip" href="/{v[0]}/"{" aria-current=page" if k == group else ""}>{e(k)}</a>' for k, v in SECTIONS.items())
    n = len(slugs)
    body = f"""
<div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Timelines</a> / {e(group)}</nav>
  <section class="story-hero sec-hero" aria-labelledby="t">
    <div class="meta"><span>{n} {"timeline" if n == 1 else "timelines"}</span><span aria-hidden="true">·</span><span>Last updated {e(nice_date(newest))}</span></div>
    <h1 id="t">{e(heading)}</h1>
    <p class="dek">{e(desc)}</p>
    <div class="hero-actions"><button type="button" class="btn btn-light" data-share="{e(dom + path)}" data-share-text="{e(heading)} on Newspin">{ICON_SHARE}Share</button></div>
  </section>
  <nav class="sec-nav" aria-label="Sections">{chips}</nav>
  <div class="home-grid">
    <section aria-labelledby="sc-h">
      <div class="sec-head"><h2 id="sc-h">Timelines</h2><span class="note">Most active first</span></div>
      <div class="cards sec-cards">{cards or '<p class="note">No active timelines right now.</p>'}</div>
      <div class="foot-line">{quiet_line}</div>
    </section>
    <div class="sec-side">
      <section class="updates" aria-labelledby="lu-h">
        <div class="sec-head"><h2 id="lu-h">Latest updates</h2><a class="note lu-week" href="/week/">The week in review →</a></div>
        <ul class="lu">{lu_html}</ul>
      </section>
      {ahead_sec}
    </div>
  </div>
</div>
"""
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": heading, "description": desc, "url": dom + path, "inLanguage": "en-IN",
         "isPartOf": {"@type": "WebSite", "name": "Newspin", "url": dom + "/"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Timelines", "item": dom + "/"},
            {"@type": "ListItem", "position": 2, "name": group, "item": dom + path}]},
        {"@type": "ItemList", "name": heading, "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": f"{dom}/stories/{x}/", "name": stories[x]["title"]}
            for i, x in enumerate(live + quiet)]}]}
    return page(site, title=f"{heading} | Newspin", desc=desc, path=path, body=body, jsonld=ld, nav="sec-" + path_slug,
                og_alt=f"Newspin: {heading}")


# ---------- simple pages ----------
def build_about(site):
    body = f"""<div class="wrap-narrow prose">
<h1>How Newspin works</h1>
<p>News is written for people who already know the background. Newspin is for everyone else: each big story becomes one timeline you can read in 30 seconds or study in depth.</p>
<h2>Three layers on every story</h2>
<p><strong>In 30 seconds:</strong> what happened, why it matters and what’s next. <strong>Timeline:</strong> the key events in order. <strong>Detailed:</strong> open any event for the numbers, the original documents and every outlet that reported it.</p>
<h2>How we source</h2>
<ul>
<li>Every event links to the reports it is based on. Where an official document exists (a regulator’s statement, a gazette notification, official statistics), we link it and mark it <em>primary</em>.</li>
<li>We prefer official sources, then established news outlets. Analyst and economist views are labelled <span class="pill" style="background:#F3EEFB;color:#5B3A9A">Forecast</span> and never presented as fact.</li>
<li>When an event rests on a single outlet, we say so.</li>
<li>When reliable sources disagree, we show a <strong>Sources differ</strong> note instead of quietly picking one.</li>
<li>We summarise in our own words and link to the original. We don’t republish articles.</li>
</ul>
<h2>How timelines are built</h2>
<p>AI tools help us gather reports and draft events. A person checks every event, its date and its sources before it is published.</p>
<h2 id="corrections">Corrections</h2>
<p>If something is wrong or missing, email <a href="mailto:{e(site.get('contactEmail', 'hello@newspinapp.com'))}">{e(site.get('contactEmail', 'hello@newspinapp.com'))}</a> with the story and the event. We fix errors quickly and note significant corrections on the timeline.</p>
<h2>Independence</h2>
<p>Newspin is independent and not affiliated with any political party or news outlet. Story selection is based on how big and long-running a story is, not on who it helps.</p>
</div>"""
    return page(site, title="How Newspin works | Newspin", desc="How Newspin builds sourced news timelines: three layers, sourcing rules, forecasts, and corrections.", path="/about/", body=body, nav="about")


def build_privacy(site):
    mail = e(site.get('contactEmail', 'hello@newspinapp.com'))
    body = f"""<div class="wrap-narrow prose">
<h1>Privacy</h1>
<p><em>Last updated 18 November 2026.</em></p>
<p>Newspin is built to work without knowing who you are. This page explains the little that is stored or shared when you use it.</p>
<h2>No accounts, no tracking</h2>
<p>You can read Newspin without signing up. We do not use advertising or tracking cookies, and we do not share data with advertisers.</p>
<h2>Counting visits</h2>
<p>Since 18 November 2026 we use Cloudflare Web Analytics to count how many people visit Newspin and which stories they read. It sets no cookies, does not build a profile of you and does not follow you across other websites. When a page loads, your browser sends Cloudflare basic details such as the page address, the site that linked you here, your browser and device type and your rough country. We see only totals, such as page views per story. Cloudflare's own privacy policy covers how it handles this data. If your browser or an extension blocks the script, Newspin works exactly the same.</p>
<h2>What your browser stores on your device</h2>
<p>To remember your choices, Newspin saves a few small items in your browser’s local storage:</p>
<ul>
<li>stories you follow, and the date you last opened each story (so we can show what changed since your last visit);</li>
<li>your detail level, sort order and light or dark theme;</li>
<li>your preferred listening speed.</li>
</ul>
<p>These stay on your device and are not sent to us. Clearing your browser data removes them.</p>
<h2>Listen</h2>
<p>The Listen feature uses your device’s built-in text-to-speech. Newspin does not send the text anywhere. Some browsers offer online voices run by the browser maker; if you have chosen one of those, your browser may process the text on its maker’s servers under its own privacy policy.</p>
<h2>Services we rely on</h2>
<ul>
<li><strong>Hosting:</strong> the site is hosted on GitHub Pages. Like any web host, GitHub may log technical data such as your IP address for security and operations.</li>
<li><strong>Visit counts:</strong> Cloudflare, Inc. (see Counting visits above).</li>
<li><strong>Fonts:</strong> pages load fonts from Google Fonts, so your browser connects to Google’s servers to fetch them.</li>
<li><strong>Sharing:</strong> if you use Share, your device’s own share menu or clipboard handles it.</li>
<li><strong>Links:</strong> source links take you to other websites, which have their own privacy policies.</li>
</ul>
<h2>Email alerts</h2>
<p>Email alerts are not live yet. When they are, we will use your email address only to send updates on the stories you chose, and every email will have an unsubscribe link.</p>
<h2>Children</h2>
<p>Newspin is a general news site and does not knowingly collect information from children.</p>
<h2>Changes and contact</h2>
<p>If this policy changes, we will update the date at the top. Questions or requests: <a href="mailto:{mail}">{mail}</a>.</p>
</div>"""
    return page(site, title="Privacy | Newspin", desc="What Newspin stores, what it shares and why.", path="/privacy/", body=body, nav="privacy")


def build_terms(site):
    mail = e(site.get('contactEmail', 'hello@newspinapp.com'))
    body = f"""<div class="wrap-narrow prose">
<h1>Terms of use and disclaimer</h1>
<p><em>Last updated 18 November 2026.</em></p>
<h2>What Newspin is</h2>
<p>Newspin organises reporting on major ongoing news stories into timelines. Each event summarises, in our own words, what published sources have reported, and links to those sources so you can read them yourself.</p>
<h2>Not advice</h2>
<p>Everything on Newspin is general information. It is not financial, investment, legal, tax or medical advice, and it is not a recommendation to buy, sell or hold anything. Make important decisions using the original sources and, where appropriate, a qualified professional.</p>
<h2>Accuracy</h2>
<p>We work to keep timelines accurate and current: every event is sourced, reports are labelled by how firm they are (confirmed, reported, allegation, forecast), and disagreements between outlets are flagged. News changes quickly, though, and sources can be wrong or updated after we read them. Newspin is provided as it is, without guarantees of completeness or accuracy. Allegations described on Newspin are claims made by the people or outlets named, not findings of fact.</p>
<h2>How Newspin is made</h2>
<p>Newspin uses AI tools to help find news, draft summaries and update timelines, working to written editorial rules. Updates may be published automatically. Every event links to its sources so you can check it.</p>
<h2>Corrections and complaints</h2>
<p>If you spot an error, or believe something on Newspin is unfair or unlawful, email <a href="mailto:{mail}">{mail}</a> with the page link and what is wrong. We review every report and correct mistakes openly on the timeline.</p>
<h2>Using Newspin</h2>
<p>You are welcome to read, link to and share Newspin pages. Please do not copy timelines wholesale, republish them or scrape the site for commercial use without permission.</p>
<h2>Other people’s content and names</h2>
<p>Linked articles and documents belong to their publishers. Company and product names belong to their owners and are used only to identify them; Newspin is not affiliated with or endorsed by them.</p>
<h2>Changes</h2>
<p>We may update these terms; the date at the top shows the latest version. Continuing to use Newspin means you accept the current terms.</p>
</div>"""
    return page(site, title="Terms and disclaimer | Newspin", desc="How to use Newspin, and what it is and is not.", path="/terms/", body=body, nav="terms")


def build_404(site):
    body = """<div class="wrap-narrow prose"><h1>That page isn’t here</h1><p>The story may have moved. <a href="/">See all live timelines</a>.</p></div>"""
    return page(site, title="Not found | Newspin", desc="Page not found.", path="/404.html", body=body, noindex=True)


# ---------- share images ----------
def build_og(site, stories, order, axis):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("Pillow not installed: skipping share images")
        return
    def font(names, size):
        for n in names:
            for base in ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/dejavu", "/Library/Fonts", "C:/Windows/Fonts"]:
                p = os.path.join(base, n)
                if os.path.exists(p):
                    return ImageFont.truetype(p, size)
        return ImageFont.load_default()
    bold = lambda sz: font(["Inter-Bold.otf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"], sz)
    semi = lambda sz: font(["Inter-SemiBold.otf", "DejaVuSans-Bold.ttf"], sz)
    serif = lambda sz: font(["DejaVuSerif-Bold.ttf", "Georgia Bold.ttf"], sz)
    reg = lambda sz: font(["Inter-Regular.otf", "DejaVuSans.ttf"], sz)
    out = DIST / "og"
    out.mkdir(parents=True, exist_ok=True)

    def wrap(draw, text, f, width):
        words, lines, cur = text.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if draw.textlength(t, font=f) <= width:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        return lines

    def card(path, kicker, big, title, s=None):
        im = Image.new("RGB", (1200, 630), "#15171C")
        dr = ImageDraw.Draw(im)
        # N-timeline mark, 44px tall, top-left
        sx, sy, k = 56, 50, 44 / 64
        pt = lambda x, y: (sx + x * k, sy + y * k)
        dr.line([pt(16, 50), pt(16, 14), pt(48, 50), pt(48, 14)], fill="#FFFFFF", width=5, joint="curve")
        for (cx, cy, r, col) in [(16, 50, 5, "#FFFFFF"), (16, 14, 5, "#FFFFFF"), (48, 50, 5, "#FFFFFF"), (48, 14, 9, "#6FC39C")]:
            x, y = pt(cx, cy); rr = r * k
            dr.ellipse((x - rr, y - rr, x + rr, y + rr), fill=col)
        dr.text((116, 50), "Newspin", font=serif(36), fill="#FFFFFF")
        dr.text((60, 130), kicker.upper(), font=semi(24), fill="#B9BEC8")
        y = 170
        if big:
            dr.text((56, y), big, font=bold(132), fill="#FFFFFF")
            y += 160
        for line in wrap(dr, title, serif(46 if big else 60), 1080)[:3]:
            dr.text((60, y), line, font=serif(46 if big else 60), fill="#FFFFFF")
            y += 58 if big else 74
        if s:
            x0, x1, ty = 60, 1140, 560
            dr.line((x0, ty, x1, ty), fill="#3A3F4A", width=3)
            for ev in s["events"]:
                px = x0 + (x1 - x0) * axis.pos(ev["date"]) / 100
                dr.ellipse((px - 8, ty - 8, px + 8, ty + 8), fill="#FFFFFF" if ev is not s["events"][-1] else "#6FC39C")
            dr.text((x0, ty + 16), str(axis.years[0]), font=reg(20), fill="#9CA3AF")
            dr.text((x1 - 50, ty + 16), "Now", font=semi(20), fill="#FFFFFF")
        im.save(path, optimize=True)

    card(out / "home.png", f"{len(order)} live timelines", None, "The biggest stories in India and the world, as timelines you can read in 30 seconds.")
    for slug in order:
        s = stories[slug]
        card(out / f"{slug}.png", s["category"] + " · " + s["status"], s["big"], s["title"], s)


# ---------- the year in review ----------
# data/year/<year>.json drives /<year>/. Lead sections and cards point at events on existing timelines
# ("slug#u-date" refs), so every moment stays sourced where it already is; market and sports cards carry
# their own sources. Items marked "pending": true (e.g. year-end figures before the last close) are skipped.
MAP_W, MAP_LON0, MAP_LON1, MAP_LAT0, MAP_LAT1 = 1200, -170, 190, 78, -58


def map_xy(lon, lat):
    lon = lon + 360 if lon < MAP_LON0 else lon
    return ((lon - MAP_LON0) / (MAP_LON1 - MAP_LON0) * 100, (MAP_LAT0 - lat) / (MAP_LAT0 - MAP_LAT1) * 100)


def load_years():
    out = {}
    for p in sorted((DATA / "year").glob("*.json")) if (DATA / "year").exists() else []:
        out[p.stem] = json.loads(p.read_text())
    return out


def year_ref(stories, ref):
    """'slug#aid' -> (story, event). Raises with a clear message if it doesn't exist (check.py reports it first)."""
    slug, _, aid = ref.partition("#")
    s = stories[slug]
    for ev in s["events"]:
        if ev["aid"] == aid:
            return s, ev
    raise KeyError(f"year page: no event {ref}")


def src_links(sources):
    return " · ".join(f'<a href="{e(x["url"])}" rel="noopener">{e(x["name"])}</a>' for x in sources)


def yr_chart(ch, year):
    """A small line chart from sourced points: [["2026-03-01", 73], ...]."""
    W, H = 600, 180
    vals = [v for _, v in ch["points"]]
    lo, hi = ch.get("min", min(vals) * 0.9), ch.get("max", max(vals) * 1.06)
    y0 = dt.date(year, 1, 1)
    X = lambda ds: (d(ds) - y0).days / 364 * W
    Y = lambda v: (hi - v) / (hi - lo) * H
    pts = " ".join(f"{X(ds):.0f},{Y(v):.0f}" for ds, v in ch["points"])
    grid = "".join(f'<line x1="0" y1="{Y(g):.0f}" x2="{W}" y2="{Y(g):.0f}"/>' for g in ch.get("grid", []))
    glab = "".join(f'<text x="0" y="{Y(g) - 5:.0f}">{e(ch.get("unit", ""))}{g}</text>' for g in ch.get("grid", []))
    months = "".join(f'<text x="{X(f"{year}-{m:02d}-01"):.0f}" y="{H + 30}">{dt.date(year, m, 1).strftime("%b")}</text>' for m in (1, 3, 5, 7, 9, 11))
    peak = max(ch["points"], key=lambda p: p[1])
    last = ch["points"][-1]
    return (f'<figure class="yr-chart"><svg viewBox="0 0 {W} {H + 40}" role="img" aria-label="{e(ch["alt"])}">'
            f'<g class="g">{grid}</g><g class="t">{glab}{months}</g>'
            f'<polyline points="{pts}" fill="none" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle class="pk" cx="{X(peak[0]):.0f}" cy="{Y(peak[1]):.0f}" r="6"/><circle class="ls" cx="{X(last[0]):.0f}" cy="{Y(last[1]):.0f}" r="6"/></svg>'
            f'<figcaption>{e(ch["caption"])}</figcaption></figure>')


SPORT_ICONS = {
    "cricket": '<svg viewBox="0 0 56 56" aria-hidden="true" fill="currentColor" stroke="none"><rect x="24" y="4" width="8" height="34" rx="3" transform="rotate(32 28 28)"/><rect x="25.5" y="34" width="5" height="16" rx="2" transform="rotate(32 28 28)"/><circle cx="44" cy="44" r="6"/></svg>',
    "football": '<svg viewBox="0 0 56 56" aria-hidden="true" fill="none" stroke-width="2.5"><circle cx="28" cy="28" r="24"/><path d="M28 16l9 6.5-3.4 10.5H22.4L19 22.5z" fill="currentColor"/><path d="M28 16V5M37 22.5l10-3.5M33.6 33l6.5 9M22.4 33l-6.5 9M19 22.5l-10-3.5"/></svg>',
    "ski": '<svg viewBox="0 0 56 56" aria-hidden="true" fill="none" stroke-width="2.5" stroke-linecap="round"><path d="M6 44l44-14M10 50l40-10M14 8l12 30M38 6l-4 30"/></svg>',
    "run": '<svg viewBox="0 0 56 56" aria-hidden="true" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="34" cy="9" r="4" fill="currentColor"/><path d="M32 16l-8 14 9 6-3 14M24 30l-10 4M30 21l10 7 7-3"/></svg>',
    "medal": '<svg viewBox="0 0 56 56" aria-hidden="true" fill="none" stroke-width="2.5" stroke-linejoin="round"><path d="M18 4l10 18 10-18"/><circle cx="28" cy="36" r="14"/><path d="M28 29l2 5h5l-4 3 2 5-5-3-5 3 2-5-4-3h5z" fill="currentColor"/></svg>',
}


def build_year(site, stories, yr, today):
    year = int(yr["year"])
    live = lambda xs: [x for x in xs if not x.get("pending")]
    # opening map
    pins = []
    for p in yr.get("pins", []):
        x, y = map_xy(p["lon"], p["lat"])
        side = " flip" if p.get("flip") else ""
        pins.append(f'<a class="yr-pin{side}{" in" if p.get("india") else ""}" href="{e(p["href"])}" style="left:{x:.1f}%;top:{y:.1f}%">'
                    f'<span class="dot" aria-hidden="true"></span><span class="lbl">{e(p["label"])}</span></a>')
    # year at a glance: one row per lead section, a dot per moment
    y0, y1 = dt.date(year, 1, 1), dt.date(year, 12, 31)
    pos = lambda ds: max(0, min(100, (d(ds) - y0).days / (y1 - y0).days * 100))
    rows = []
    for i, sec in enumerate(yr["sections"]):
        evs = [year_ref(stories, m["ref"])[1] for m in sec["moments"]]
        first, lastd = min(ev["date"] for ev in evs), max(ev["date"] for ev in evs)
        dots = "".join(f'<span class="d" style="left:{pos(ev["date"]):.1f}%" title="{e(nice_date(ev["date"]))}"></span>' for ev in evs)
        rows.append(f'<li class="c{i % 4}"><a href="#{e(sec["id"])}">{e(sec["short"])}</a><span class="tr"><span class="sp" style="left:{pos(first):.1f}%;width:{pos(lastd) - pos(first):.1f}%"></span>{dots}</span></li>')
    months = "".join(f"<span>{dt.date(year, m, 1).strftime('%b')}</span>" for m in range(1, 13))
    # year in numbers
    nums = "".join(f'<div class="yr-num"><span class="k">{e(n["label"])}</span><span class="v">{e(n["value"])}</span><span class="n">{e(n["note"])}'
                   + (f' · {src_links(n["sources"])}' if n.get("sources") else "") + "</span></div>" for n in live(yr.get("numbers", [])))
    # lead sections
    secs = []
    for i, sec in enumerate(yr["sections"]):
        s = stories[sec["story"]]
        lis = []
        for m in sec["moments"]:
            ms, ev = year_ref(stories, m["ref"])
            lis.append(f'<li><a href="/stories/{e(ms["slug"])}/#{e(ev["aid"])}"><span class="w">{e(d(ev["date"]).strftime("%-d %b"))}</span>'
                       f'<span class="t">{e(m.get("t") or ev["title"])}</span></a></li>')
        india = f'<div class="yr-india"><span class="tag">India</span><p>{e(sec["india"])}</p></div>' if sec.get("india") else ""
        chart = yr_chart(sec["chart"], year) if sec.get("chart") else ""
        now = sec.get("now") or s["status"]
        secs.append(f"""<section class="yr-sec {'dark' if sec.get('dark') else 'light'} {cat_class(s['category'])}" id="{e(sec['id'])}" aria-labelledby="{e(sec['id'])}-h">
  <div class="yr-sec-in">
    <div class="yr-sec-a">
      <p class="yr-kick">{i + 1:02d} · {e(sec['kicker'])}</p>
      <h2 id="{e(sec['id'])}-h">{e(sec['title'])}</h2>
      <div class="yr-big"><span class="v">{e(sec['big'])}</span><span class="l">{e(sec['bigLabel'])}</span></div>
      <h3 class="yr-h3">What happened</h3>
      <ol class="yr-moments">{''.join(lis)}</ol>
    </div>
    <div class="yr-sec-b">
      {chart}
      <div class="yr-pair"><div><h3 class="yr-h3">Why it mattered</h3><p>{e(sec['why'])}</p></div><div><h3 class="yr-h3">Where it stands now</h3><p>{e(now)}</p></div></div>
      {india}
      <a class="yr-more" href="/stories/{e(s['slug'])}/">Read the full timeline →</a>
    </div>
  </div>
</section>""")
    # markets
    mk = yr.get("markets")
    mk_html = ""
    if mk:
        tiles = "".join(f'<div class="t"><span class="k">{e(x["label"])}</span><span class="v">{e(x["value"])}</span><span class="n">{src_links(x["sources"])}</span></div>' for x in live(mk.get("tiles", [])))
        cards = []
        for c in live(mk.get("moments", [])):
            if c.get("ref"):
                ms, ev = year_ref(stories, c["ref"])
                cards.append(f'<a class="c" href="/stories/{e(ms["slug"])}/#{e(ev["aid"])}"><span class="w">{e(c.get("when") or nice_date(ev["date"]))}</span><span class="h">{e(c.get("t") or ev["title"])}</span><span class="s">{e(ms["short"])} timeline →</span></a>')
            else:
                cards.append(f'<div class="c"><span class="w">{e(c["when"])}</span><span class="h">{e(c["t"])}</span><span class="s">{src_links(c["sources"])}</span></div>')
        tiles_sec = (f'<div class="yr-mk-tiles">{tiles}</div><p class="yr-fine">{e(mk["tilesNote"])}</p>') if tiles else f'<p class="yr-fine">{e(mk.get("pendingNote", ""))}</p>'
        mk_html = f"""<section class="yr-mk" id="markets" aria-labelledby="mk-h"><div class="yr-mk-in">
  <p class="yr-kick">Markets · the year in money</p><h2 id="mk-h">{e(mk['title'])}</h2>
  {tiles_sec}
  <h3 class="yr-h3">The moments that moved markets</h3><div class="yr-mk-cards">{''.join(cards)}</div>
</div></section>"""
    # sports
    sp = live(yr.get("sports", []))
    sp_html = ""
    if sp:
        cards = "".join(f'<article class="yr-sp{" feat" if c.get("feature") else ""}">{SPORT_ICONS.get(c.get("icon"), "")}'
                        f'<div><p class="k">{e(c["kicker"])}</p><h3>{e(c["title"])}</h3><p class="l">{e(c["line"])}</p><p class="s">{src_links(c["sources"])}</p></div></article>' for c in sp)
        sp_html = f'<section class="yr-wrap" id="sport" aria-labelledby="sp-h"><p class="yr-kick">Sport</p><h2 class="yr-h2" id="sp-h">The year in sport</h2><div class="yr-sp-grid">{cards}</div></section>'
    # more of the year
    more = []
    for c in yr.get("cards", []):
        s = stories[c["story"]]
        more.append(f'<a class="yr-card {cat_class(s["category"])}" href="/stories/{e(s["slug"])}/"><span class="k">{e(c["kicker"])}</span>'
                    f'<span class="h">{e(c["title"])}</span>' + (f'<span class="v">{e(c["big"])}</span>' if c.get("big") else "")
                    + f'<span class="l">{e(c["line"])}</span></a>')
    more_html = f'<section class="yr-wrap" aria-labelledby="more-h"><h2 class="yr-h2" id="more-h">More of the year</h2><div class="yr-cards">{"".join(more)}</div></section>' if more else ""
    dom = site["domain"].rstrip("/")
    body = f"""<div class="yr">
<section class="yr-wrap yr-hero" id="top">
  <p class="yr-eyebrow">The year in review · 1 Jan – 31 Dec {year}</p>
  <h1>{e(yr['title'])}</h1>
  <p class="yr-dek">{e(yr['dek'])}</p>
  <div class="hero-actions"><a class="btn btn-dark" href="#{e(yr['sections'][0]['id'])}">Start reading</a><button type="button" class="btn btn-light" data-share="{dom}/{year}/" data-share-text="{e(yr['title'])}">{ICON_SHARE}Share</button></div>
</section>
<section class="yr-wrap" aria-label="Where the year's stories happened">
  <div class="yr-map"><img src="/world-dots.svg" alt="" width="1200" height="453">{''.join(pins)}</div>
  <p class="yr-fine">{e(yr['howChosen'])}</p>
</section>
<section class="yr-wrap" aria-labelledby="gl-h"><h2 class="yr-h2" id="gl-h">The year at a glance</h2>
  <div class="yr-glance"><div class="in"><div class="mo"><span></span>{months}</div><ol>{''.join(rows)}</ol>
  <p class="yr-fine">Each dot is a turning point; tap a story to jump to it.</p></div></div>
</section>
{('<section class="yr-wrap" aria-labelledby="num-h"><h2 class="yr-h2" id="num-h">The year in numbers</h2><div class="yr-nums">' + nums + '</div></section>') if nums else ''}
{''.join(secs)}
{mk_html}
{sp_html}
{more_html}
<p class="yr-wrap yr-fine yr-end">Every moment on this page links to a sourced timeline or to its news sources. Figures may be revised; see <a href="/about/#corrections">corrections</a>.</p>
</div>"""
    return page(site, title=f"{yr['title']} | Newspin", desc=yr["dek"], path=f"/{year}/", body=body, nav="year",
                noindex=not yr.get("published"))


# ---------- the week in review ----------
def week_items(stories, order, start, end):
    """Events added between start and end (inclusive), grouped by story, most active story first.
    Market wraps keep only their newest day; roll-ups (which repeat company news) are left out."""
    groups = []
    for slug in order:
        if slug in ROLLUPS:
            continue
        s = stories[slug]
        first_added = min(d(ev["added"]) for ev in s["events"])
        is_new = start <= first_added <= end
        if is_new:
            # a timeline launched this week: its whole history was "added" now, so show only its newest moments
            evs = sorted((ev for ev in s["events"] if d(ev["date"]) <= end and ev["phase"] != "forecast"), key=lambda ev: ev["date"])[-2:]
        else:
            # news from this week (allowing a few days' lag for late additions), not background filled in later
            evs = [ev for ev in s["events"] if start <= d(ev["added"]) <= end and ev["phase"] != "forecast"
                   and start - dt.timedelta(days=3) <= d(ev["date"]) <= end]
        if not evs:
            continue
        evs.sort(key=lambda ev: (ev["date"], ev["added"]))
        s = dict(s, _new=is_new)
        extra = 0
        if s.get("market") and len(evs) > 1:
            extra, evs = len(evs) - 1, evs[-1:]
        keys = sum(1 for ev in evs if ev.get("key"))
        groups.append((s, evs, extra, keys))
    groups.sort(key=lambda g: (g[3] > 0, len(g[1]) + g[2] * 0.2, g[0].get("importance", 3)), reverse=True)
    return groups


def week_range_label(start, end):
    if start.month == end.month:
        return f"{start.day}–{end.day} {end.strftime('%b %Y')}"
    return f"{start.day} {start.strftime('%b')} – {end.day} {end.strftime('%b %Y')}"


def build_week(site, stories, order, today):
    start = today - dt.timedelta(days=6)
    groups = week_items(stories, order, start, today)
    n_ev = sum(len(g[1]) + g[2] for g in groups)
    blocks = []
    for s, evs, extra, keys in groups:
        rows = []
        shown = evs[-4:]  # newest four; the rest are one tap away on the timeline
        hidden_n = len(evs) - len(shown)
        for ev in reversed(shown):
            rows.append(f'<li{" class=key" if ev.get("key") else ""}><a href="/stories/{e(s["slug"])}/#{e(ev["aid"])}">'
                        f'<span class="wk-when">{e(short_date(d(ev["date"]), today))}</span>'
                        f'<span class="wk-body"><span class="wk-t">{e(ev["title"])}</span><span class="wk-st">{ICON_CHECK}{e(ev["status"])}</span></span></a></li>')
        more = f'<li class="wk-more">Plus {extra} earlier daily {"wrap" if extra == 1 else "wraps"} this week</li>' if extra else ""
        if hidden_n:
            more += (f'<li class="wk-more"><a href="/stories/{e(s["slug"])}/">{hidden_n} more '
                     f'{"update" if hidden_n == 1 else "updates"} this week on the timeline →</a></li>')
        blocks.append(f"""<section class="wk-story {cat_class(s['category'])}">
  <div class="wk-hd"><a href="/stories/{e(s['slug'])}/"><span class="wk-cat">{e(s['category'])}{' · New timeline' if s.get('_new') else ''}</span><h2>{e(s['title'])}</h2></a>
  <div class="wk-now"><span class="wk-big">{e(s['big'])}</span>{('<span class="wk-delta ' + delta_tone(s) + '">' + delta_html(s['delta']) + '</span>') if s.get('delta') else ''}{('<span class="wk-lbl">' + e(s['bigLabel']) + '</span>') if 0 < len(s.get('bigLabel', '')) <= 70 else ''}</div></div>
  <ol class="wk-evs">{''.join(rows)}{more}</ol>
</section>""")
    ahead = []
    for slug in order:
        s = stories[slug]
        for u in s.get("upcoming", []):
            ud = d(u["date"])
            if today < ud <= today + dt.timedelta(days=7) and not u.get("minor"):
                ahead.append((ud, s, u))
    ahead.sort(key=lambda x: x[0])
    ahead_html = "".join(f'<li><span class="when">{e(u["label"])}</span><span class="what">{e(u["text"])} · <a href="/stories/{e(s["slug"])}/">{e(s["short"])}</a></span></li>' for _, s, u in ahead)
    ahead_sec = f'<section class="cal wk-ahead" aria-labelledby="wa-h"><h2 class="eyebrow" id="wa-h">Coming up in the next 7 days</h2><ol>{ahead_html}</ol></section>' if ahead else ""
    rng = week_range_label(start, today)
    empty = '<p class="note">No new updates in the last seven days.</p>' if not groups else ""
    body = f"""<div class="wrap-narrow week">
  <header class="wk-top">
    <p class="eyebrow">The week in review · {e(rng)}</p>
    <h1>This week on Newspin</h1>
    <p class="dek">{n_ev} updates across {len(groups)} stories in the last seven days, biggest moves first. Tap any line to open it on its timeline.</p>
    <div class="hero-actions"><button type="button" class="btn btn-light" data-share="{e(site['domain'].rstrip('/'))}/week/" data-share-text="This week on Newspin, {e(rng)}">{ICON_SHARE}Share</button><a class="btn btn-light" href="/week/feed.xml">Weekly RSS</a></div>
  </header>
  {empty}{''.join(blocks)}
  {ahead_sec}
</div>"""
    return page(site, title=f"The week in review, {rng} | Newspin", desc=f"Every big story that moved on Newspin in the last seven days ({rng}), with links to the full sourced timelines.",
                path="/week/", body=body, nav="week")


def build_week_feed(site, stories, order, today, weeks=6):
    """RSS with one item per finished week (Monday to Sunday, IST): what moved, story by story."""
    from email.utils import format_datetime
    dom = site["domain"].rstrip("/")
    last_sun = today - dt.timedelta(days=(today.weekday() + 1) % 7 or 7) if today.weekday() != 6 else today - dt.timedelta(days=7)
    items = []
    for w in range(weeks):
        end = last_sun - dt.timedelta(days=7 * w)
        start = end - dt.timedelta(days=6)
        groups = week_items(stories, order, start, end)
        if not groups:
            continue
        iso = end.isocalendar()
        rng = week_range_label(start, end)
        lines = "".join(f'<p><b>{e(s["short"])}</b>: ' + "; ".join(e(ev["title"]) for ev in reversed(evs[-4:])) + (f" (and {len(evs) - 4} more)" if len(evs) > 4 else "") + (f" (plus {extra} earlier daily wraps)" if extra else "") + "</p>" for s, evs, extra, _ in groups)
        pub = format_datetime(dt.datetime.combine(end + dt.timedelta(days=1), dt.time(6, 0), IST))
        guid = f"{dom}/week/#{iso[0]}-W{iso[1]:02d}"
        items.append(f"<item><title>The week in review, {e(rng)}</title><link>{dom}/week/</link><guid isPermaLink=\"false\">{guid}</guid>"
                     f"<pubDate>{pub}</pubDate><description>{e(lines)}</description></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>Newspin: the week in review</title><link>{dom}/week/</link><description>Every Monday: the stories that moved on Newspin last week.</description>"
            f'<language>en-in</language><atom:link href="{dom}/week/feed.xml" rel="self" type="application/rss+xml"/>' + "".join(items) + "</channel></rss>\n")


# ---------- main ----------
def main():
    site, stories, order = load()
    global GLOSS_PATS, GLOSS_DEFS
    GLOSS_PATS, GLOSS_DEFS = load_glossary()
    ist_today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()  # the site's home time zone
    today = dt.date.fromisoformat(os.environ.get("NEWSPIN_TODAY") or ist_today.isoformat())
    axis = Axis(stories, today)
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for f in STATIC.iterdir():
        shutil.copy(f, DIST / f.name)
    (DIST / "favicon.svg").write_text(FAVICON)
    global N_STORIES
    N_STORIES = len(order)
    years = load_years()
    YEAR_LINKS[:] = sorted((y for y, yr in years.items() if yr.get("published")), reverse=True)
    global YEAR_BANNER
    YEAR_BANNER = next(((y, years[y]["title"]) for y in YEAR_LINKS if today <= dt.date(int(y) + 1, 1, 15)), None)
    idx = []
    for slug in order:
        st = stories[slug]
        kw = " ".join([st.get("heroTitle", ""), st.get("status", "")] + [ev["title"] for ev in st["events"]])
        idx.append({"s": slug, "t": st["title"], "d": st["dek"], "c": st["category"], "u": st["updated"], "k": kw})
    (DIST / "search.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")))
    (DIST / "index.html").write_text(build_home(site, stories, order, axis))
    for slug in order:
        p = DIST / "stories" / slug
        p.mkdir(parents=True)
        (p / "index.html").write_text(build_story(site, stories, stories[slug], axis))
    for name, fn in [("about", build_about), ("privacy", build_privacy), ("terms", build_terms)]:
        (DIST / name).mkdir()
        (DIST / name / "index.html").write_text(fn(site))
    (DIST / "week").mkdir()
    (DIST / "week" / "index.html").write_text(build_week(site, stories, order, today))
    (DIST / "week" / "feed.xml").write_text(build_week_feed(site, stories, order, today))
    for y, yr in years.items():
        (DIST / y).mkdir()
        (DIST / y / "index.html").write_text(build_year(site, stories, yr, today))
    for g in HOME_GROUPS:
        (DIST / SECTIONS[g][0]).mkdir()
        (DIST / SECTIONS[g][0] / "index.html").write_text(build_section(site, stories, order, axis, g))
    (DIST / "404.html").write_text(build_404(site))
    dom = site["domain"].rstrip("/")
    newest = max(stories[x]["updated"] for x in order)
    urls = [("/", newest), ("/week/", newest)] + [(f"/{y}/", newest) for y, yr in years.items() if yr.get("published")] + [(f"/{SECTIONS[g][0]}/", max([stories[x]["updated"] for x in order if home_group(stories[x]) == g] or [newest])) for g in HOME_GROUPS] + [(f"/stories/{s}/", stories[s]["updated"]) for s in order] + [("/about/", site["today"]), ("/privacy/", site["today"]), ("/terms/", site["today"])]
    sm = "".join(f"<url><loc>{dom}{u}</loc><lastmod>{m}</lastmod></url>" for u, m in urls)
    (DIST / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {dom}/sitemap.xml\n")
    (DIST / "CNAME").write_text("newspinapp.com\n")
    (DIST / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)
    (DIST / "feed.xml").write_text(build_feed(site, stories, order))
    build_og(site, stories, order, axis)
    print(f"Built {len(order)} stories into {DIST}")


def build_feed(site, stories, order, limit=40):
    """RSS 2.0 feed of the newest timeline entries, for feed readers and news aggregators."""
    from email.utils import format_datetime
    dom = site["domain"].rstrip("/")
    items = []
    for slug in order:
        s = stories[slug]
        for i, ev in enumerate(s["events"]):
            if ev["phase"] == "forecast":
                continue
            items.append((ev["added"], i, s, ev))
    items.sort(key=lambda t: (t[0], t[3]["date"]), reverse=True)
    def rfc(d):
        return format_datetime(dt.datetime.fromisoformat(d + "T09:00:00+05:30"))
    out = []
    for added, i, s, ev in items[:limit]:
        link = f"{dom}/stories/{s['slug']}/#{ev['aid']}"
        out.append(f"<item><title>{e(s['short'])}: {e(ev['title'])}</title><link>{link}</link>"
                   f"<guid isPermaLink=\"true\">{link}</guid><pubDate>{rfc(added)}</pubDate>"
                   f"<category>{e(s['category'])}</category><description>{e(ev['dateLabel'] + ' · ' + ev['summary'])}</description></item>")
    newest = items[0][0] if items else site["today"]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>Newspin: latest timeline updates</title><link>{dom}/</link><description>{e(site['description'])}</description>"
            f"<language>en-in</language><lastBuildDate>{rfc(newest)}</lastBuildDate>"
            f'<atom:link href="{dom}/feed.xml" rel="self" type="application/rss+xml"/>' + "".join(out) + "</channel></rss>\n")


if __name__ == "__main__":
    main()
