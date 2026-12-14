#!/usr/bin/env python3
"""Render Hanna Kurian's GitHub profile card.

Outputs (dark + light pairs):
  images/profile.svg / profile-light.svg                wide card for desktop
  images/profile-mobile.svg / profile-mobile-light.svg  tall card for phones
  images/link-*.svg / link-*-light.svg                  buttons under the card

Live numbers come from the GitHub GraphQL API when GITHUB_TOKEN is set.
The last good fetch is cached in images/stats.json, so the card still
renders (with cached numbers) when the API is unreachable.
"""

import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USER = os.environ.get("PROFILE_USER", "hanna-kurian04")
ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
CACHE = IMAGES / "stats.json"

# ---------------------------------------------------------------- palette (dark)
BG, PANEL, EDGE, GRID = "#0b0f14", "#111821", "#233040", "#141c26"
TEXT, MUTED = "#e6edf3", "#7d8b99"
TEAL, AMBER, ROSE, BLUE, VIOLET = "#3ee6c1", "#ffb547", "#ff6b9a", "#7aa2ff", "#b48cff"
LANG_COLORS = [TEAL, AMBER, ROSE, BLUE, VIOLET, MUTED]

LIGHT = {
    BG: "#ffffff", PANEL: "#f6f8fa", EDGE: "#d0d7de", GRID: "#eef1f4",
    TEXT: "#1f2328", MUTED: "#57606a",
    TEAL: "#0a8a6f", AMBER: "#9a6700", ROSE: "#bf3989", BLUE: "#0969da", VIOLET: "#8250df",
}

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
CW = 0.6  # monospace glyph width as a fraction of font size

# Markup / build files that would skew the language mix.
NOT_CODE = {"TeX", "HTML", "CSS", "Makefile", "CMake", "Batchfile", "PowerShell",
            "Dockerfile", "Jupyter Notebook", "Markdown", "Shell"}

# ---------------------------------------------------------------- content
NAME = "HANNA KURIAN"
TITLES = ["TECHNO-COMMERCIAL ENGINEER"]
SUBTITLE = "ECE · EMBEDDED SYSTEMS · MACHINE LEARNING"
ROLES = [
    "EMBEDDED PROTOTYPING · ESP32 · ARDUINO",
    "SENSOR INTERFACING · UART · RFID",
    "BUILD → TEST → DEBUG → VALIDATE",
    "FIELD ISSUE TRIAGE WITH ENGINEERING",
    "WIRELESS LINKS · LI-FI",
    "COMPUTER VISION · YOLO · CNN",
]
STATUS = [
    ("NOW", "YUDU ROBOTICS"),
    ("BASE", "BANGALORE, IN"),
    ("FOCUS", "EMBEDDED · TEST"),
]
CHAIN = ["SPEC", "BUILD", "TEST", "DEBUG", "VALIDATE"]

# (kicker, title, lines, colour); lines stay <= 26 chars to fit both layouts.
CARDS = [
    ("01 / HARDWARE", "EMBEDDED",
     ["ESP32 · ESP-IDF", "Arduino Uno · Mega", "Li-Fi · UART · RFID"], AMBER),
    ("02 / INTELLIGENCE", "AI · VISION",
     ["YOLOv5 · OpenCV", "CNN · ResNet", "Python · Flask"], ROSE),
    ("03 / FIELD", "YUDU ROBOTICS",
     ["customer requirements", "demos · proposals", "service issue triage"], TEAL),
    ("04 / RECOGNITION", "TRACK RECORD",
     ["SIH 2024 Grand Finalist", "Industry Challenge win", "2 research papers"], BLUE),
]
TICKER_ITEMS = ["SMART INDIA HACKATHON 2024 GRAND FINALIST", "LI-FI HEALTH MONITOR · AICERA",
                "REAL-TIME TRAFFIC SYSTEM · MATJOURNALS", "DEFENDHER · VIOLENCE DETECTION",
                "TUNEGLOW · MUSIC-REACTIVE LEDS", "ACM-W SECRETARY", "BTECH ECE + ML MINOR 2026"]
TICKER = "  ◆  ".join(TICKER_ITEMS) + "  ◆  "

# ---------------------------------------------------------------- data
QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount } }
      }
    }
  }
}
"""

EMPTY = {"repos": 0, "stars": 0, "followers": 0, "commits": 0, "contributions": 0,
         "weekly": [0] * 26, "languages": [], "updated": None}


def graphql(token, query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-card-renderer"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


def fetch_stats(token):
    u = graphql(token, QUERY, {"login": USER})["user"]
    repos = u["repositories"]
    langs = {}
    for repo in repos["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name not in NOT_CODE:
                langs[name] = langs.get(name, 0) + e["size"]
    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
    languages = [[n, round(100 * s / total, 1)] for n, s in top]
    cal = u["contributionsCollection"]["contributionCalendar"]
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]][-26:]
    return {
        "repos": repos["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos["nodes"]),
        "followers": u["followers"]["totalCount"],
        "commits": u["contributionsCollection"]["totalCommitContributions"],
        "contributions": cal["totalContributions"],
        "weekly": weekly,
        "languages": languages,
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def load_stats():
    cached = json.loads(CACHE.read_text()) if CACHE.exists() else dict(EMPTY)
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN not set; using cached stats", file=sys.stderr)
        return cached
    try:
        stats = fetch_stats(token)
    except Exception as exc:  # keep rendering with the last good numbers
        print(f"stats fetch failed ({exc}); using cache", file=sys.stderr)
        return cached
    CACHE.write_text(json.dumps(stats, indent=2) + "\n")
    return stats


# ---------------------------------------------------------------- primitives
def t(x, y, s, size, fill=TEXT, weight=400, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{escape(s)}</text>')


def fade(begin, dur=0.6):
    return (f'<animate attributeName="opacity" from="0" to="1" begin="{begin}s" dur="{dur}s" '
            f'fill="freeze"/>')


def defs(w, h):
    return f"""<defs>
  <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
    <path d="M20 0H0V20" fill="none" stroke="{GRID}" stroke-width="1"/>
  </pattern>
  <linearGradient id="glow" x1="0" x2="1">
    <stop offset="0" stop-color="{TEAL}" stop-opacity="0"/>
    <stop offset=".5" stop-color="{TEAL}" stop-opacity=".9"/>
    <stop offset="1" stop-color="{TEAL}" stop-opacity="0"/>
  </linearGradient>
</defs>
<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="{BG}" stroke="{EDGE}" stroke-width="1.5"/>
<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="url(#grid)" opacity=".7"/>"""


def panel(x, y, w, h, label=None, size=10):
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{PANEL}" stroke="{EDGE}"/>'
    if label:
        out += t(x + 14, y + 20, label, size, MUTED, 700, extra='letter-spacing="1.5"')
    return out


def cycler(x, y, size, items, color, step, spacing=1):
    """Show one item at a time, cross-fading through the list forever."""
    if len(items) == 1:  # nothing to cycle: plain, always-visible text
        return t(x, y, items[0], size, color, 700, extra=f'letter-spacing="{spacing}"')
    n, total = len(items), len(items) * step
    a = 1 / n
    kt = f"0;{a*0.08:.4f};{a*0.92:.4f};{a:.4f};1"
    out = []
    for i, item in enumerate(items):
        out.append(
            f'<text x="{x:.1f}" y="{y}" font-size="{size}" fill="{color}" font-weight="700" '
            f'letter-spacing="{spacing}" opacity="0">{escape(item)}'
            f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="{kt}" dur="{total}s" '
            f'begin="{i*step}s" repeatCount="indefinite"/></text>')
    return "".join(out)


def role_cycler(x, y, size, step=2.6):
    return t(x, y, "▸", size, AMBER, 700) + cycler(x + size * 1.4, y, size, ROLES, AMBER, step)


def status_block(x, y, w, size, lh):
    out = [panel(x, y, w, lh * (len(STATUS) + 1) + 12)]
    out.append(f'<circle cx="{x+18}" cy="{y+22}" r="4.5" fill="{TEAL}">'
               f'<animate attributeName="opacity" values="1;.25;1" dur="1.8s" repeatCount="indefinite"/></circle>')
    out.append(t(x + 30, y + 26, "OPEN TO OPPORTUNITIES", size, TEAL, 700, extra='letter-spacing="1"'))
    for i, (k, v) in enumerate(STATUS):
        yy = y + 26 + lh * (i + 1)
        out.append(t(x + 14, yy, k, size, MUTED, 700))
        out.append(t(x + w - 14, yy, v, size, TEXT, 400, "end"))
    return "".join(out)


def signal_chain(x, y, w, box_w, box_h, size, label_size, spacing=1):
    n = len(CHAIN)
    gap = (w - n * box_w) / (n - 1)
    out = [t(x, y - 10, "SIGNAL CHAIN  //  HOW I WORK", label_size, MUTED, 700, extra='letter-spacing="1.5"')]
    cy = y + box_h / 2
    out.append(f'<line x1="{x}" y1="{cy}" x2="{x+w}" y2="{cy}" stroke="{EDGE}" stroke-width="2" '
               f'stroke-dasharray="4 5"/>')
    # a pulse (drawn under the boxes, so it shows in the gaps) that travels the chain, need → partner
    out.append(f'<circle r="4" cy="{cy}" fill="{TEAL}"><animate attributeName="cx" values="{x};{x+w}" '
               f'dur="4.5s" repeatCount="indefinite"/>'
               f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.9;1" dur="4.5s" '
               f'repeatCount="indefinite"/></circle>')
    colors = [MUTED, BLUE, TEAL, AMBER, ROSE]
    for i, label in enumerate(CHAIN):
        bx = x + i * (box_w + gap)
        c = colors[i]
        out.append(f'<g opacity="0">{fade(0.2 + i*0.15)}'
                   f'<rect x="{bx:.1f}" y="{y}" width="{box_w}" height="{box_h}" rx="8" fill="{PANEL}" '
                   f'stroke="{c}" stroke-width="1.5"/>'
                   + t(bx + box_w / 2, cy + size * 0.36, label, size, c, 700, "middle", f'letter-spacing="{spacing}"')
                   + "</g>")
    return "".join(out)


def card(x, y, w, h, kicker, title, lines, color, ks, ts, ls, lh, begin):
    out = [f'<g opacity="0">{fade(begin)}', panel(x, y, w, h)]
    out.append(f'<rect x="{x}" y="{y+14}" width="3" height="{h-28}" rx="1.5" fill="{color}"/>')
    out.append(t(x + 16, y + 10 + ks * 1.4, kicker, ks, color, 700, extra='letter-spacing="1.5"'))
    out.append(t(x + 16, y + 10 + ks * 1.4 + ts * 1.5, title, ts, TEXT, 700))
    base = y + 10 + ks * 1.4 + ts * 1.5 + lh * 1.15
    for i, line in enumerate(lines):
        out.append(t(x + 16, base + i * lh, line, ls, MUTED))
    out.append("</g>")
    return "".join(out)


def stat_cell(x, y, label, value, color, ls, ns, begin):
    return (f'<g opacity="0">{fade(begin)}'
            + t(x, y, f"{value:,}", ns, color, 700)
            + t(x, y + ls * 1.7, label, ls, MUTED, 700, extra='letter-spacing="1.2"')
            + "</g>")


def language_bar(x, y, w, languages, size):
    out = []
    if not languages:
        return t(x, y + 10, "languages: syncing…", size, MUTED)
    cx = x
    for i, (name, pct) in enumerate(languages):
        seg = w * pct / 100
        out.append(f'<rect x="{cx:.1f}" y="{y}" width="{max(seg-2, 1):.1f}" height="8" rx="2" '
                   f'fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>')
        cx += seg
    lx, ly = x, y + 8 + size * 1.8
    for i, (name, pct) in enumerate(languages):
        label = f"{name} {pct:g}%"
        width = len(label) * size * CW + 26
        if lx + width > x + w:
            lx, ly = x, ly + size * 1.6
        c = LANG_COLORS[i % len(LANG_COLORS)]
        out.append(f'<circle cx="{lx+4}" cy="{ly - size*0.35:.1f}" r="4" fill="{c}"/>')
        out.append(t(lx + 13, ly, label, size, TEXT))
        lx += width
    return "".join(out)


def scope(x, y, w, h, weekly, size, label_size, total):
    """Weekly contributions drawn as an oscilloscope trace."""
    out = [panel(x, y, w, h)]
    out.append(t(x + 14, y + 20, "CONTRIBUTIONS  //  26 WEEKS", label_size, MUTED, 700, extra='letter-spacing="1.5"'))
    out.append(t(x + w - 14, y + 20, f"{total:,} THIS YEAR", label_size, TEAL, 700, "end"))
    px, py, pw, ph = x + 14, y + 34, w - 28, h - 48
    for i in range(1, 4):
        gy = py + ph * i / 4
        out.append(f'<line x1="{px}" y1="{gy:.1f}" x2="{px+pw}" y2="{gy:.1f}" stroke="{EDGE}" '
                   f'stroke-dasharray="2 4"/>')
    weekly = weekly or [0]
    peak = max(max(weekly), 1)
    n = len(weekly)
    pts = []
    for i, v in enumerate(weekly):
        xx = px + pw * i / max(n - 1, 1)
        yy = py + ph - 4 - (ph - 8) * v / peak
        pts.append(f"{xx:.1f},{yy:.1f}")
    path = "M" + " L".join(pts)
    out.append(f'<path d="{path}" fill="none" stroke="{TEAL}" stroke-width="2.2" stroke-linejoin="round" '
               f'pathLength="100" stroke-dasharray="100" stroke-dashoffset="100">'
               f'<animate attributeName="stroke-dashoffset" from="100" to="0" begin="0.8s" dur="2.4s" '
               f'fill="freeze"/></path>')
    # sweeping scan line
    out.append(f'<rect y="{py}" width="40" height="{ph}" fill="url(#glow)" opacity=".18">'
               f'<animate attributeName="x" values="{px};{px+pw-40}" dur="3.5s" repeatCount="indefinite"/></rect>')
    return "".join(out)


def ticker(x, y, w, size, clip):
    tw = len(TICKER) * size * CW
    return (f'<clipPath id="{clip}"><rect x="{x}" y="{y-size-4}" width="{w}" height="{size*2}"/></clipPath>'
            f'<g clip-path="url(#{clip})"><g>'
            + t(x, y, TICKER + TICKER, size, MUTED, 700, extra='letter-spacing="0"')
            + f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{-tw:.1f} 0" '
              f'dur="{tw/40:.0f}s" repeatCount="indefinite"/></g></g>')


def telemetry_cells(stats):
    return [("REPOS", stats["repos"], TEAL), ("COMMITS · 1Y", stats["commits"], AMBER),
            ("STARS", stats["stars"], ROSE), ("FOLLOWERS", stats["followers"], BLUE)]


def svg_open(w, h, alt):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{escape(alt)}" font-family="{MONO}">')


ALT = ("Hanna Kurian, techno-commercial engineer: ECE graduate with embedded systems "
       "(ESP32, Arduino) and machine learning (YOLO, CNN) projects and field experience at Yudu Robotics. "
       "Animated card with live GitHub stats.")


# ---------------------------------------------------------------- layouts
def render_desktop(s):
    W, H = 1000, 610
    o = [svg_open(W, H, ALT), defs(W, H)]
    o.append(f'<g opacity="0">{fade(0)}' + t(40, 72, NAME, 42, TEXT, 800, extra='letter-spacing="3"') + "</g>")
    o.append(cycler(40, 104, 17, TITLES, TEAL, 3.2, 2))
    o.append(t(40, 128, SUBTITLE, 13, MUTED, 400, extra='letter-spacing="1"'))
    o.append(role_cycler(40, 162, 14))
    o.append(status_block(690, 34, 270, 12, 24))

    o.append(signal_chain(40, 210, 920, 150, 38, 13, 11))

    cw, gap = (920 - 3 * 16) / 4, 16
    for i, c in enumerate(CARDS):
        o.append(card(40 + i * (cw + gap), 274, cw, 142, *c, 11, 16, 12.5, 21, 0.6 + i * 0.15))

    # telemetry
    o.append(panel(40, 432, 450, 136, "TELEMETRY  //  GITHUB", 11))
    for i, (label, val, col) in enumerate(telemetry_cells(s)):
        o.append(stat_cell(56 + i * 108, 486, label, val, col, 10, 26, 1.0 + i * 0.12))
    o.append(language_bar(56, 520, 418, s["languages"], 11))
    o.append(scope(506, 432, 454, 136, s["weekly"], 11, 11, s["contributions"]))

    o.append(ticker(40, 592, 920, 11, "tick-d"))
    o.append("</svg>")
    return "\n".join(o)


def render_mobile(s):
    W, H = 600, 1296
    o = [svg_open(W, H, ALT), defs(W, H)]
    o.append(f'<g opacity="0">{fade(0)}' + t(36, 84, NAME, 44, TEXT, 800, extra='letter-spacing="2"') + "</g>")
    o.append(cycler(36, 120, 20, TITLES, TEAL, 3.2, 1.5))
    o.append(t(36, 148, SUBTITLE, 15, MUTED))
    o.append(role_cycler(36, 186, 16))
    o.append(status_block(36, 214, 528, 16, 30))

    o.append(signal_chain(36, 404, 528, 98, 40, 11, 13, 0))

    cw = (528 - 16) / 2
    for i, c in enumerate(CARDS):
        cx = 36 + (i % 2) * (cw + 16)
        cy = 476 + (i // 2) * 186
        o.append(card(cx, cy, cw, 170, *c, 13, 19, 15, 26, 0.6 + i * 0.15))

    o.append(panel(36, 862, 528, 166, "TELEMETRY  //  GITHUB", 13))
    for i, (label, val, col) in enumerate(telemetry_cells(s)):
        o.append(stat_cell(56 + (i % 2) * 260, 922 + (i // 2) * 66, label, val, col, 13, 32, 1.0 + i * 0.12))
    o.append(scope(36, 1044, 528, 130, s["weekly"], 13, 13, s["contributions"]))
    o.append(panel(36, 1190, 528, 56))
    o.append(language_bar(52, 1208, 496, s["languages"], 13))
    o.append(ticker(36, 1274, 528, 13, "tick-m"))
    o.append("</svg>")
    return "\n".join(o)


# ---------------------------------------------------------------- buttons
BUTTONS = [("linkedin", "LINKEDIN", BLUE), ("email", "EMAIL", TEAL),
           ("resume", "RESUME", AMBER), ("tuneglow", "TUNEGLOW", ROSE)]


def button(label, color):
    w = int(len(label) * 13 * CW + 46)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 40" width="{w}" height="40" '
            f'role="img" aria-label="{label}" font-family="{MONO}">'
            f'<rect x="1" y="1" width="{w-2}" height="38" rx="8" fill="{BG}" stroke="{color}" stroke-opacity=".75"/>'
            f'<path d="M14 14 L20 20 L14 26" fill="none" stroke="{color}" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<text x="30" y="25" fill="{TEXT}" font-size="13" font-weight="700" letter-spacing="1.5">{label}</text>'
            f'</svg>\n')


def to_light(svg):
    for dark, light in LIGHT.items():
        svg = svg.replace(dark, light)
    return svg


def write_pair(name, svg):
    (IMAGES / f"{name}.svg").write_text(svg)
    (IMAGES / f"{name}-light.svg").write_text(to_light(svg))


def main():
    IMAGES.mkdir(exist_ok=True)
    stats = load_stats()
    write_pair("profile", render_desktop(stats))
    write_pair("profile-mobile", render_mobile(stats))
    for slug, label, color in BUTTONS:
        write_pair(f"link-{slug}", button(label, color))
    print(f"rendered with repos={stats['repos']} commits={stats['commits']} "
          f"languages={[l[0] for l in stats['languages']]}")


if __name__ == "__main__":
    main()
