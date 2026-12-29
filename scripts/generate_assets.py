#!/usr/bin/env python3
"""
Generate bespoke, data-driven SVG assets for Deekshith-j's GitHub profile.
Stdlib-only (no external pip dependencies). Runs locally or in GitHub Actions.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import random
import re
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "Deekshith-j")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"
PROJECTS_DIR = OUT_DIR / "projects"

# Curated crisp descriptions for repos whose GitHub description is currently empty.
CURATED_DESCRIPTIONS = {
    "Financial-Anamoly-Detection-RL-env": "Reinforcement learning environment for financial anomaly detection.",
    "Jan-seva-": "Civic services platform designed to streamline public access.",
    "sunodawa": "Voice prescription reader helping patients understand medicine in India.",
    "Hello-Doc-voice-agent": "Real-time AI voice agent built for healthcare workflows.",
    "crystal-rag-agent-": "Retrieval-augmented generation agent for grounded Q&A.",
    "research-assistant": "Automated AI research assistant for synthesis and exploration.",
    "hydrovisionai": "AI-powered water analysis and computer vision platform.",
    "hydrovision-2.0": "Next-generation HydroVision web app and analytics interface.",
    "face-scan": "Computer vision pipeline for real-time face scanning.",
    "ai-grant-agent": "Autonomous agent for discovering and drafting grant applications.",
    "portfolio": "Personal developer portfolio built with TypeScript.",
    "RAY": "Experimental Python AI & automation toolkit.",
}

# Preferred showcase order (falls back to stars + recency)
FEATURED_ORDER = [
    "Financial-Anamoly-Detection-RL-env",
    "sunodawa",
    "Hello-Doc-voice-agent",
    "Jan-seva-",
    "crystal-rag-agent-",
    "research-assistant",
]

LANG_COLORS = {
    "TypeScript": "#3178c6",
    "Python": "#3572a5",
    "JavaScript": "#f1e05a",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Go": "#00add8",
    "Rust": "#dea584",
    "C++": "#f34b7d",
    "Java": "#b07219",
    "Shell": "#89e051",
}


def http_get_json(url: str, headers: dict | None = None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_get_text(url: str, headers: dict | None = None) -> str:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def graphql_contributions(username: str, token: str):
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    body = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "deekshith-j-profile-generator",
        },
        method="POST",
    )
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = []
    for week in cal["weeks"]:
        for d in week["contributionDays"]:
            days.append(
                {
                    "date": d["date"],
                    "count": int(d["contributionCount"]),
                    "level": level_map.get(d["contributionLevel"], 0),
                }
            )
    return int(cal["totalContributions"]), days


def scrape_contributions(username: str):
    page = http_get_text(
        f"https://github.com/users/{username}/contributions",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    # Parse tooltips keyed by cell id: <tool-tip ... for="contribution-day-component-0-0">3 contributions on ...</tool-tip>
    tooltips = {}
    for m in re.finditer(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>(.*?)</tool-tip>', page, re.DOTALL
    ):
        cell_id = m.group(1)
        text = re.sub(r"\s+", " ", html.unescape(m.group(2))).strip()
        if text.lower().startswith("no contribution"):
            tooltips[cell_id] = 0
        else:
            cm = re.match(r"(\d+)\s+contribution", text)
            tooltips[cell_id] = int(cm.group(1)) if cm else 0

    days = []
    for m in re.finditer(
        r'<td[^>]*id="([^"]+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"[^>]*>',
        page,
    ):
        cid, date_str, lvl = m.group(1), m.group(2), int(m.group(3))
        cnt = tooltips.get(cid, lvl)
        days.append({"date": date_str, "count": cnt, "level": lvl})

    # Alternate attribute order fallback if GitHub changes markup
    if not days:
        for m in re.finditer(
            r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', page
        ):
            date_str, lvl = m.group(1), int(m.group(2))
            days.append({"date": date_str, "count": lvl, "level": lvl})

    days.sort(key=lambda d: d["date"])
    tm = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", page)
    total = int(tm.group(1).replace(",", "")) if tm else sum(d["count"] for d in days)
    return total, days


def fetch_github_data():
    headers = {"User-Agent": "deekshith-j-profile-generator"}
    if TOKEN:
        headers["Authorization"] = f"bearer {TOKEN}"

    user = http_get_json(f"https://api.github.com/users/{USERNAME}", headers=headers)
    repos = http_get_json(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed",
        headers=headers,
    )

    total_contribs = 0
    days = []
    if TOKEN:
        try:
            total_contribs, days = graphql_contributions(USERNAME, TOKEN)
        except Exception as e:
            print(f"[warn] GraphQL fallback to public calendar: {e}")
    if not days:
        total_contribs, days = scrape_contributions(USERNAME)

    return user, repos, total_contribs, days


def compute_stats(repos, days):
    own_repos = [r for r in repos if not r.get("fork")]
    stars = sum(int(r.get("stargazers_count", 0)) for r in own_repos)
    forks = sum(int(r.get("forks_count", 0)) for r in own_repos)

    lang_counts: dict[str, int] = {}
    for r in own_repos:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
    lang_sorted = sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))

    active_days = sum(1 for d in days if d["count"] > 0)
    peak_day = max(days, key=lambda d: d["count"]) if days else {"date": "", "count": 0}

    # Streaks
    longest = 0
    cur = 0
    for d in days:
        if d["count"] > 0:
            cur += 1
            if cur > longest:
                longest = cur
        else:
            cur = 0

    current_streak = 0
    for d in reversed(days):
        if d["count"] > 0:
            current_streak += 1
        else:
            # Allow today to be 0 if yesterday had commits
            if current_streak == 0 and d == days[-1]:
                continue
            break

    # Weekly buckets (up to 52 weeks)
    weekly = []
    for i in range(0, len(days), 7):
        chunk = days[i : i + 7]
        weekly.append(sum(x["count"] for x in chunk))

    return {
        "repo_count": len(own_repos),
        "stars": stars,
        "forks": forks,
        "languages": lang_sorted,
        "active_days": active_days,
        "peak_day": peak_day,
        "longest_streak": longest,
        "current_streak": current_streak,
        "weekly": weekly[-28:],  # last 28 weeks for sparkline
    }


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def generate_hero_svg(user, stats, total_contribs) -> str:
    name = esc(user.get("name") or USERNAME)
    login = esc(user.get("login") or USERNAME)
    location = esc(user.get("location") or "Earth")
    created_raw = user.get("created_at", "2025-08-16T00:00:00Z")[:10]
    try:
        joined = dt.datetime.strptime(created_raw, "%Y-%m-%d").strftime("%b %Y")
    except ValueError:
        joined = created_raw

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 206" width="880" height="206">
  <defs>
    <linearGradient id="heroBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#090c12"/>
      <stop offset="55%" stop-color="#0d1117"/>
      <stop offset="100%" stop-color="#0e1621"/>
    </linearGradient>
    <linearGradient id="topAccent" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#39d353" stop-opacity="0"/>
      <stop offset="25%" stop-color="#39d353" stop-opacity="0.9"/>
      <stop offset="55%" stop-color="#58a6ff" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#58a6ff" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="heroGlow" cx="78%" cy="48%" r="36%">
      <stop offset="0%" stop-color="#39d353" stop-opacity="0.14"/>
      <stop offset="60%" stop-color="#1f6feb" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#0d1117" stop-opacity="0"/>
    </radialGradient>
    <pattern id="microGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#21262d" stroke-width="0.6" opacity="0.42"/>
    </pattern>
    <clipPath id="heroClip">
      <rect x="1" y="1" width="878" height="204" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
    @keyframes pulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.35; }}
    }}
    @keyframes ringExpand {{
      0% {{ r: 4; opacity: 0.85; }}
      100% {{ r: 14; opacity: 0; }}
    }}
    @keyframes floatSlow {{
      0%, 100% {{ transform: translateY(0px); }}
      50% {{ transform: translateY(-4px); }}
    }}
    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    .dot {{ animation: pulse 2.2s ease-in-out infinite; }}
    .ring {{ animation: ringExpand 2.6s ease-out infinite; }}
    .float-a {{ animation: floatSlow 5.2s ease-in-out infinite; }}
    .float-b {{ animation: floatSlow 6.4s ease-in-out infinite; }}
    .cursor {{ animation: blink 1.1s step-end infinite; }}
  </style>

  <rect x="1" y="1" width="878" height="204" rx="12" fill="url(#heroBg)" stroke="#21262d" stroke-width="1"/>

  <g clip-path="url(#heroClip)">
    <rect x="0" y="0" width="880" height="206" fill="url(#microGrid)"/>
    <rect x="0" y="0" width="880" height="206" fill="url(#heroGlow)"/>
    <rect x="0" y="1" width="880" height="2" fill="url(#topAccent)"/>

    <!-- Top status strip -->
    <circle cx="38" cy="36" r="3.8" fill="#39d353" class="dot"/>
    <circle cx="38" cy="36" r="4" fill="none" stroke="#39d353" stroke-width="1" class="ring"/>
    <text x="52" y="40" fill="#8b949e" font-size="11.5" letter-spacing="0.9" class="mono">
      @{login}  ·  {location}  ·  est. {joined}
    </text>

    <!-- Main Identity -->
    <text x="34" y="96" fill="#f0f6fc" font-size="44" font-weight="750" letter-spacing="-1.2" class="sans">
      {name}
    </text>
    <text x="36" y="128" fill="#c9d1d9" font-size="15.5" font-weight="400" class="sans">
      Code. Debug. Improve. Engineering ideas into reality.
    </text>
    <text x="36" y="160" fill="#7d8590" font-size="12.5" class="mono">
      <tspan fill="#39d353">$</tspan> building AI agents, voice interfaces &amp; full-stack systems<tspan fill="#39d353" class="cursor">_</tspan>
    </text>

    <!-- Divider -->
    <line x1="600" y1="28" x2="600" y2="178" stroke="#21262d" stroke-width="1" stroke-dasharray="3 4"/>

    <!-- Right Blueprint Index -->
    <text x="628" y="44" fill="#6e7681" font-size="10" letter-spacing="1.8" class="mono">
      INDEX / FOCUS AREAS
    </text>

    <g class="float-a">
      <rect x="628" y="58" width="218" height="32" rx="6" fill="#11161f" stroke="#21262d" stroke-width="1"/>
      <text x="642" y="78" fill="#39d353" font-size="11" font-weight="600" class="mono">01</text>
      <text x="668" y="78" fill="#e6edf3" font-size="12" font-weight="500" class="sans">AI Agents &amp; RAG</text>
      <circle cx="830" cy="74" r="3" fill="#39d353" opacity="0.8"/>
    </g>

    <g class="float-b">
      <rect x="628" y="98" width="218" height="32" rx="6" fill="#11161f" stroke="#21262d" stroke-width="1"/>
      <text x="642" y="118" fill="#58a6ff" font-size="11" font-weight="600" class="mono">02</text>
      <text x="668" y="118" fill="#e6edf3" font-size="12" font-weight="500" class="sans">Voice &amp; Vision AI</text>
      <circle cx="830" cy="114" r="3" fill="#58a6ff" opacity="0.8"/>
    </g>

    <g class="float-a">
      <rect x="628" y="138" width="218" height="32" rx="6" fill="#11161f" stroke="#21262d" stroke-width="1"/>
      <text x="642" y="158" fill="#f2cc60" font-size="11" font-weight="600" class="mono">03</text>
      <text x="668" y="158" fill="#e6edf3" font-size="12" font-weight="500" class="sans">Full-Stack &amp; RL</text>
      <circle cx="830" cy="154" r="3" fill="#f2cc60" opacity="0.8"/>
    </g>
  </g>
</svg>
"""


def generate_telemetry_svg(stats, total_contribs) -> str:
    # Weekly sparkline
    weekly = stats["weekly"] or [0]
    w_max = max(max(weekly), 1)
    sx0, sy0, sw, sh = 30, 126, 178, 28
    step = sw / max(len(weekly) - 1, 1)
    pts = []
    for i, val in enumerate(weekly):
        x = sx0 + i * step
        y = sy0 + sh - (val / w_max) * sh
        pts.append(f"{x:.1f},{y:.1f}")
    polyline = " ".join(pts)
    area_pts = f"{sx0:.1f},{sy0 + sh:.1f} {polyline} {sx0 + sw:.1f},{sy0 + sh:.1f}"

    # Languages bar
    langs = stats["languages"]
    lang_total = sum(c for _, c in langs) or 1
    bar_x, bar_y, bar_w, bar_h = 652, 82, 198, 9
    bar_rects = []
    cur_x = bar_x
    for idx, (lang, cnt) in enumerate(langs[:4]):
        seg_w = (cnt / lang_total) * bar_w
        if idx == len(langs[:4]) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        color = LANG_COLORS.get(lang, "#8b949e")
        bar_rects.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{max(seg_w - 1.5, 2):.1f}" height="{bar_h}" rx="2" fill="{color}"/>'
        )
        cur_x += seg_w

    legend_items = []
    lx, ly = 652, 114
    for idx, (lang, cnt) in enumerate(langs[:3]):
        pct = round((cnt / lang_total) * 100)
        color = LANG_COLORS.get(lang, "#8b949e")
        y_off = ly + idx * 18
        legend_items.append(
            f'<circle cx="{lx + 4}" cy="{y_off - 4}" r="3.5" fill="{color}"/>'
            f'<text x="{lx + 14}" y="{y_off}" fill="#c9d1d9" font-size="11.5" class="sans">{esc(lang)}</text>'
            f'<text x="850" y="{y_off}" text-anchor="end" fill="#8b949e" font-size="11" class="mono">{pct}%</text>'
        )

    peak_count = stats["peak_day"]["count"]
    peak_date = stats["peak_day"]["date"]
    if peak_date:
        try:
            peak_label = dt.datetime.strptime(peak_date, "%Y-%m-%d").strftime("%b %d")
        except ValueError:
            peak_label = peak_date
    else:
        peak_label = "—"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 168" width="880" height="168">
  <defs>
    <linearGradient id="sparkFill" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#39d353" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#39d353" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
  </style>

  <!-- Outer grid of 4 bento cards -->
  <rect x="1" y="1" width="232" height="166" rx="10" fill="#0d1117" stroke="#21262d" stroke-width="1"/>
  <rect x="245" y="1" width="194" height="166" rx="10" fill="#0d1117" stroke="#21262d" stroke-width="1"/>
  <rect x="451" y="1" width="173" height="166" rx="10" fill="#0d1117" stroke="#21262d" stroke-width="1"/>
  <rect x="636" y="1" width="243" height="166" rx="10" fill="#0d1117" stroke="#21262d" stroke-width="1"/>

  <!-- Card 1: Contributions -->
  <text x="30" y="34" fill="#6e7681" font-size="10" letter-spacing="1.4" class="mono">CONTRIBUTIONS · 12M</text>
  <text x="30" y="84" fill="#f0f6fc" font-size="40" font-weight="700" letter-spacing="-1.5" class="sans">{total_contribs:,}</text>
  <text x="30" y="106" fill="#39d353" font-size="11.5" class="mono">{stats['active_days']} active days</text>
  <polygon points="{area_pts}" fill="url(#sparkFill)"/>
  <polyline points="{polyline}" fill="none" stroke="#39d353" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>

  <!-- Card 2: Streak & Peak -->
  <text x="267" y="34" fill="#6e7681" font-size="10" letter-spacing="1.4" class="mono">BEST STREAK</text>
  <text x="267" y="84" fill="#f0f6fc" font-size="40" font-weight="700" letter-spacing="-1.5" class="sans">{stats['longest_streak']}<tspan font-size="16" fill="#8b949e" font-weight="500">d</tspan></text>
  <line x1="267" y1="108" x2="417" y2="108" stroke="#21262d" stroke-width="1"/>
  <text x="267" y="130" fill="#8b949e" font-size="11" class="mono">current</text>
  <text x="417" y="130" text-anchor="end" fill="#e6edf3" font-size="11.5" font-weight="600" class="mono">{stats['current_streak']}d</text>
  <text x="267" y="150" fill="#8b949e" font-size="11" class="mono">peak ({peak_label})</text>
  <text x="417" y="150" text-anchor="end" fill="#f2cc60" font-size="11.5" font-weight="600" class="mono">{peak_count} commits</text>

  <!-- Card 3: Repositories -->
  <text x="473" y="34" fill="#6e7681" font-size="10" letter-spacing="1.4" class="mono">REPOSITORIES</text>
  <text x="473" y="84" fill="#f0f6fc" font-size="40" font-weight="700" letter-spacing="-1.5" class="sans">{stats['repo_count']}</text>
  <line x1="473" y1="108" x2="602" y2="108" stroke="#21262d" stroke-width="1"/>
  <text x="473" y="130" fill="#8b949e" font-size="11" class="mono">total stars</text>
  <text x="602" y="130" text-anchor="end" fill="#f2cc60" font-size="11.5" font-weight="600" class="mono">★ {stats['stars']}</text>
  <text x="473" y="150" fill="#8b949e" font-size="11" class="mono">total forks</text>
  <text x="602" y="150" text-anchor="end" fill="#e6edf3" font-size="11.5" font-weight="600" class="mono">{stats['forks']}</text>

  <!-- Card 4: Language Mix -->
  <text x="652" y="34" fill="#6e7681" font-size="10" letter-spacing="1.4" class="mono">LANGUAGE MIX</text>
  <text x="652" y="64" fill="#e6edf3" font-size="13.5" font-weight="600" class="sans">By primary repo stack</text>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="2" fill="#161b22"/>
  {"".join(bar_rects)}
  {"".join(legend_items)}
</svg>
"""


def generate_city_svg(days, total_contribs, stats) -> str:
    """
    Generate a bespoke isometric 3D night-city skyline SVG from the real 365-day calendar.
    Painter's algorithm (back-to-front) with shaded roofs, glowing windows, stars & peak beacon.
    """
    W, H = 880, 390

    # Organize into 52 weeks x 7 days
    recent = days[-364:] if len(days) >= 364 else days
    pad_len = (7 - (len(recent) % 7)) % 7
    padded = ([{"date": "", "count": 0, "level": 0}] * pad_len) + recent
    num_weeks = max(len(padded) // 7, 1)

    grid = []
    max_count = 1
    peak_pos = (0, 0, 0, "")
    for w in range(num_weeks):
        col = []
        for r in range(7):
            d = padded[w * 7 + r]
            col.append(d)
            if d["count"] > max_count:
                max_count = d["count"]
                peak_pos = (w, r, d["count"], d["date"])
        grid.append(col)

    # Isometric projection parameters — tuned to frame a 52x7 island beautifully in 880x390
    tile_w = 13.8
    tile_h = 6.9
    origin_x = 134.0
    origin_y = 266.0

    # Shift so the 52x7 island sits centered nicely inside 880x390
    def iso(gx: float, gy: float, gz: float = 0.0):
        # gx runs along weeks (0..52) going up-right, gy runs along days (0..7) going down-right
        x = origin_x + (gx - gy) * (tile_w * 0.5) + gy * tile_w * 1.15
        # Better clean oblique-isometric projection for wide aspect ratio:
        x = 104 + gx * 11.4 + gy * 11.6
        y = 262 - gx * 2.15 + gy * 6.5 - gz
        return x, y

    # Recompute exact clean isometric vectors:
    # dx per week: (+11.2, -2.0), dy per day: (+10.5, +6.6) -> spans ~650px wide x 150px deep!
    ux, uy = 11.2, -2.1
    vx, vy = 10.6, 6.8
    ox = 112.0
    oy = 268.0

    def pt(gx: float, gy: float, gz: float = 0.0):
        return (ox + gx * ux + gy * vx, oy + gx * uy + gy * vy - gz)

    # Plinth base corners
    p00 = pt(-0.35, -0.35, 0)
    p10 = pt(num_weeks + 0.35, -0.35, 0)
    p11 = pt(num_weeks + 0.35, 7.35, 0)
    p01 = pt(-0.35, 7.35, 0)
    depth = 14.0

    elements = []

    # Subtle ambient plinth shadow
    elements.append(
        f'<polygon points="{p00[0]:.1f},{p00[1]+depth+12:.1f} {p10[0]:.1f},{p10[1]+depth+12:.1f} '
        f'{p11[0]:.1f},{p11[1]+depth+14:.1f} {p01[0]:.1f},{p01[1]+depth+14:.1f}" '
        f'fill="#000000" opacity="0.45"/>'
    )

    # Plinth deck
    elements.append(
        f'<polygon points="{p00[0]:.1f},{p00[1]:.1f} {p10[0]:.1f},{p10[1]:.1f} '
        f'{p11[0]:.1f},{p11[1]:.1f} {p01[0]:.1f},{p01[1]:.1f}" '
        f'fill="#0c121b" stroke="#1e293b" stroke-width="1"/>'
    )
    # Plinth front-left bevel (gx=0 -> 0..num_weeks at gy=7)
    elements.append(
        f'<polygon points="{p01[0]:.1f},{p01[1]:.1f} {p11[0]:.1f},{p11[1]:.1f} '
        f'{p11[0]:.1f},{p11[1]+depth:.1f} {p01[0]:.1f},{p01[1]+depth:.1f}" '
        f'fill="#090e16" stroke="#1a2433" stroke-width="0.8"/>'
    )
    # Plinth left bevel (gy=0..7 at gx=0)
    elements.append(
        f'<polygon points="{p00[0]:.1f},{p00[1]:.1f} {p01[0]:.1f},{p01[1]:.1f} '
        f'{p01[0]:.1f},{p01[1]+depth:.1f} {p00[0]:.1f},{p00[1]+depth:.1f}" '
        f'fill="#070b12" stroke="#1a2433" stroke-width="0.8"/>'
    )

    # Subtle deck grid lines
    for w in range(0, num_weeks + 1, 4):
        a = pt(w, 0, 0)
        b = pt(w, 7, 0)
        elements.append(
            f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
            f'stroke="#162030" stroke-width="0.6"/>'
        )
    for r in range(8):
        a = pt(0, r, 0)
        b = pt(num_weeks, r, 0)
        elements.append(
            f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
            f'stroke="#162030" stroke-width="0.6"/>'
        )

    # Color palettes per contribution level (top, left, right)
    palettes = {
        0: ("#121926", "#0d131d", "#0a0f18"),
        1: ("#1b5e38", "#0e4429", "#0a301e"),
        2: ("#2ea043", "#1d7a32", "#145323"),
        3: ("#39d353", "#26a641", "#196c2e"),
        4: ("#6ee787", "#2ecc4f", "#1e8737"),
    }

    rng = random.Random(42)

    # Painter's algorithm: back row (gy=0) to front row (gy=6), and right (gx=num_weeks-1) to left (gx=0)
    # Because uy < 0 (up-right), higher gx is further back vertically!
    beacon_svg = ""
    for w in range(num_weeks - 1, -1, -1):
        for r in range(7):
            d = grid[w][r]
            cnt = d["count"]
            lvl = d["level"]
            if cnt == 0:
                # Flat city block tile
                a = pt(w + 0.14, r + 0.14, 0)
                b = pt(w + 0.86, r + 0.14, 0)
                c = pt(w + 0.86, r + 0.86, 0)
                e = pt(w + 0.14, r + 0.86, 0)
                elements.append(
                    f'<polygon points="{a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f} '
                    f'{c[0]:.1f},{c[1]:.1f} {e[0]:.1f},{e[1]:.1f}" fill="#131c29" opacity="0.72"/>'
                )
                continue

            # Logarithmic-ish skyscraper height (dramatic yet balanced)
            h = 10.0 + (cnt / max_count) ** 0.62 * 96.0
            pad = 0.12
            top_col, left_col, right_col = palettes.get(lvl, palettes[1])

            # 4 base corners
            b00 = pt(w + pad, r + pad, 0)
            b10 = pt(w + 1 - pad, r + pad, 0)
            b11 = pt(w + 1 - pad, r + 1 - pad, 0)
            b01 = pt(w + pad, r + 1 - pad, 0)
            # 4 roof corners
            t00 = (b00[0], b00[1] - h)
            t10 = (b10[0], b10[1] - h)
            t11 = (b11[0], b11[1] - h)
            t01 = (b01[0], b01[1] - h)

            # Left face (b00 -> b01)
            elements.append(
                f'<polygon points="{b00[0]:.1f},{b00[1]:.1f} {b01[0]:.1f},{b01[1]:.1f} '
                f'{t01[0]:.1f},{t01[1]:.1f} {t00[0]:.1f},{t00[1]:.1f}" fill="{right_col}"/>'
            )
            # Front face (b01 -> b11)
            elements.append(
                f'<polygon points="{b01[0]:.1f},{b01[1]:.1f} {b11[0]:.1f},{b11[1]:.1f} '
                f'{t11[0]:.1f},{t11[1]:.1f} {t01[0]:.1f},{t01[1]:.1f}" fill="{left_col}"/>'
            )
            # Roof
            elements.append(
                f'<polygon points="{t00[0]:.1f},{t00[1]:.1f} {t10[0]:.1f},{t10[1]:.1f} '
                f'{t11[0]:.1f},{t11[1]:.1f} {t01[0]:.1f},{t01[1]:.1f}" fill="{top_col}"/>'
            )

            # Glowing architectural windows on taller buildings
            if h >= 24:
                floors = min(int((h - 10) // 11), 8)
                for f in range(floors):
                    zf = 7.0 + f * 10.5
                    if rng.random() < 0.72:
                        wa = pt(w + pad + 0.16, r + 1 - pad, zf)
                        wb = pt(w + pad + 0.36, r + 1 - pad, zf)
                        w_col = "#f2cc60" if rng.random() < 0.24 else "#9ef7b0"
                        elements.append(
                            f'<line x1="{wa[0]:.1f}" y1="{wa[1]:.1f}" x2="{wb[0]:.1f}" y2="{wb[1]:.1f}" '
                            f'stroke="{w_col}" stroke-width="1.5" stroke-linecap="round" opacity="0.88"/>'
                        )
                    if rng.random() < 0.65:
                        wa = pt(w + pad + 0.50, r + 1 - pad, zf)
                        wb = pt(w + pad + 0.68, r + 1 - pad, zf)
                        w_col = "#f2cc60" if rng.random() < 0.2 else "#9ef7b0"
                        elements.append(
                            f'<line x1="{wa[0]:.1f}" y1="{wa[1]:.1f}" x2="{wb[0]:.1f}" y2="{wb[1]:.1f}" '
                            f'stroke="{w_col}" stroke-width="1.5" stroke-linecap="round" opacity="0.82"/>'
                        )

            # Peak skyscraper antenna & glowing beacon
            if w == peak_pos[0] and r == peak_pos[1]:
                cx = (t00[0] + t11[0]) * 0.5
                cy = (t00[1] + t11[1]) * 0.5
                tip_y = cy - 22
                beacon_svg = (
                    f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{cx:.1f}" y2="{tip_y:.1f}" '
                    f'stroke="#f0f6fc" stroke-width="1.1" opacity="0.75"/>'
                    f'<circle cx="{cx:.1f}" cy="{tip_y:.1f}" r="2.6" fill="#f2cc60" class="beacon"/>'
                    f'<circle cx="{cx:.1f}" cy="{tip_y:.1f}" r="2.6" fill="none" stroke="#f2cc60" stroke-width="1" class="beacon-ring"/>'
                    f'<text x="{cx + 8:.1f}" y="{tip_y + 3:.1f}" fill="#f2cc60" font-size="9.5" letter-spacing="0.8" class="mono">PEAK · {cnt}</text>'
                )

    # Subtle starfield in upper sky
    stars_svg = []
    srng = random.Random(7)
    for i in range(44):
        sx = srng.uniform(24, W - 24)
        sy = srng.uniform(18, 175)
        sr = srng.uniform(0.6, 1.45)
        op = srng.uniform(0.22, 0.78)
        cls = ' class="twinkle"' if i % 6 == 0 else ""
        stars_svg.append(
            f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr:.2f}" fill="#e6edf3" opacity="{op:.2f}"{cls}/>'
        )

    # Month labels subtly along the front-left axis
    month_labels = []
    seen = set()
    for w in range(0, num_weeks, 4):
        d_str = grid[w][6]["date"]
        if not d_str:
            continue
        try:
            m_name = dt.datetime.strptime(d_str, "%Y-%m-%d").strftime("%b")
        except ValueError:
            continue
        if m_name in seen and w > 0:
            continue
        seen.add(m_name)
        mp = pt(w + 0.5, 8.2, -16)
        month_labels.append(
            f'<text x="{mp[0]:.1f}" y="{mp[1]:.1f}" fill="#6e7681" font-size="9" class="mono">{m_name}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <defs>
    <linearGradient id="skyGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#05080f"/>
      <stop offset="55%" stop-color="#09101c"/>
      <stop offset="100%" stop-color="#0d1522"/>
    </linearGradient>
    <radialGradient id="cityHalo" cx="56%" cy="56%" r="44%">
      <stop offset="0%" stop-color="#39d353" stop-opacity="0.16"/>
      <stop offset="50%" stop-color="#1f6feb" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#09101c" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bottomMist" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#0d1522" stop-opacity="0"/>
      <stop offset="100%" stop-color="#070a10" stop-opacity="0.65"/>
    </linearGradient>
    <clipPath id="cityClip">
      <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.25; }}
      50% {{ opacity: 0.9; }}
    }}
    @keyframes beaconPulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.4; }}
    }}
    @keyframes beaconRing {{
      0% {{ r: 2.6; opacity: 0.9; }}
      100% {{ r: 12; opacity: 0; }}
    }}
    .twinkle {{ animation: twinkle 3.6s ease-in-out infinite; }}
    .beacon {{ animation: beaconPulse 1.8s ease-in-out infinite; }}
    .beacon-ring {{ animation: beaconRing 2.2s ease-out infinite; }}
  </style>

  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="url(#skyGrad)" stroke="#21262d" stroke-width="1"/>

  <g clip-path="url(#cityClip)">
    {"".join(stars_svg)}
    <rect x="0" y="0" width="{W}" height="{H}" fill="url(#cityHalo)"/>

    <!-- Header -->
    <text x="30" y="36" fill="#6e7681" font-size="10" letter-spacing="1.8" class="mono">CONTRIBUTION CITY</text>
    <text x="30" y="58" fill="#f0f6fc" font-size="18" font-weight="650" letter-spacing="-0.3" class="sans">365-Day Isometric Skyline</text>
    <text x="850" y="36" text-anchor="end" fill="#8b949e" font-size="11" class="mono">
      <tspan fill="#39d353" font-weight="600">{total_contribs:,}</tspan> commits  ·  <tspan fill="#e6edf3">{stats['active_days']}</tspan> active days
    </text>

    <!-- 3D Isometric Metropolis -->
    {"".join(elements)}
    {beacon_svg}

    <!-- Subtle Mist -->
    <rect x="0" y="310" width="{W}" height="80" fill="url(#bottomMist)"/>

    <!-- Month Labels -->
    {"".join(month_labels)}

    <!-- Legend -->
    <text x="748" y="364" fill="#6e7681" font-size="9.5" class="mono">Less</text>
    <rect x="778" y="355" width="9" height="9" rx="2" fill="#131c29" stroke="#21262d" stroke-width="0.6"/>
    <rect x="791" y="355" width="9" height="9" rx="2" fill="#0e4429"/>
    <rect x="804" y="355" width="9" height="9" rx="2" fill="#1d7a32"/>
    <rect x="817" y="355" width="9" height="9" rx="2" fill="#26a641"/>
    <rect x="830" y="355" width="9" height="9" rx="2" fill="#6ee787"/>
    <text x="844" y="364" fill="#6e7681" font-size="9.5" class="mono">More</text>
  </g>
</svg>
"""


def wrap_lines(text: str, max_chars: int = 50, max_lines: int = 2) -> list[str]:
    words = text.split()
    lines = []
    cur = ""
    for word in words:
        cand = f"{cur} {word}".strip()
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = word
            if len(lines) == max_lines - 1:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and len(" ".join(words)) > len(" ".join(lines)):
        if len(lines[-1]) > max_chars - 3:
            lines[-1] = lines[-1][: max_chars - 3].rstrip() + "..."
        elif not lines[-1].endswith("..."):
            lines[-1] += "..."
    return lines


def generate_project_card_svg(repo: dict) -> str:
    name = repo["name"]
    display_name = name.rstrip("-")
    lang = repo.get("language") or "Code"
    color = LANG_COLORS.get(lang, "#8b949e")
    stars = int(repo.get("stargazers_count", 0))
    raw_desc = (repo.get("description") or "").strip()
    if raw_desc:
        # Remove emojis so card typography stays ultra-clean
        cleaned = re.sub(r"[^\x00-\x7F]+", "", raw_desc).strip()
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" —-")
        desc = cleaned or CURATED_DESCRIPTIONS.get(name, "Software engineering project.")
    else:
        desc = CURATED_DESCRIPTIONS.get(name, "Software engineering project.")

    lines = wrap_lines(desc, max_chars=52, max_lines=2)
    desc_svg = ""
    for i, line in enumerate(lines):
        desc_svg += (
            f'<text x="22" y="{61 + i * 17}" fill="#8b949e" font-size="12" class="sans">{esc(line)}</text>'
        )

    star_svg = (
        f'<text x="406" y="103" text-anchor="end" fill="#f2cc60" font-size="11" class="mono">★ {stars}</text>'
        if stars > 0
        else ""
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 428 122" width="428" height="122">
  <defs>
    <linearGradient id="cbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d1117"/>
      <stop offset="100%" stop-color="#0a0e14"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
  </style>

  <rect x="1" y="1" width="426" height="120" rx="10" fill="url(#cbg)" stroke="#21262d" stroke-width="1"/>
  <rect x="1" y="1" width="3" height="120" rx="1.5" fill="{color}" opacity="0.75"/>

  <text x="22" y="34" fill="#f0f6fc" font-size="14.5" font-weight="650" class="sans">{esc(display_name)}</text>
  <text x="406" y="34" text-anchor="end" fill="#6e7681" font-size="13" class="mono">↗</text>

  {desc_svg}

  <circle cx="26" cy="99" r="3.6" fill="{color}"/>
  <text x="36" y="103" fill="#c9d1d9" font-size="11" class="mono">{esc(lang)}</text>
  {star_svg}
</svg>
"""


def generate_rhythm_svg(days) -> str:
    """
    Generate a bespoke 'Engineering Rhythm' SVG:
    Left: 12-month rolling commit bar + trend curve.
    Right: Day-of-week shipping cadence with peak day highlighted.
    """
    W, H = 880, 198

    # Monthly buckets (last 12 months)
    month_totals: dict[str, int] = {}
    month_order: list[str] = []
    dow_totals = [0] * 7  # 0=Mon .. 6=Sun

    for d in days:
        d_str = d.get("date", "")
        cnt = int(d.get("count", 0))
        if not d_str:
            continue
        try:
            parsed = dt.datetime.strptime(d_str, "%Y-%m-%d")
        except ValueError:
            continue
        key = parsed.strftime("%Y-%m")
        if key not in month_totals:
            month_totals[key] = 0
            month_order.append(key)
        month_totals[key] += cnt
        dow_totals[parsed.weekday()] += cnt

    recent_months = month_order[-12:]
    m_vals = [month_totals[k] for k in recent_months] or [0]
    m_max = max(max(m_vals), 1)
    peak_m_idx = m_vals.index(max(m_vals)) if m_vals else 0

    # Left panel chart geometry (inside x: 1..548)
    cx0, cy0, cw, ch = 36, 66, 482, 92
    n = max(len(recent_months), 1)
    slot = cw / n
    bar_w = min(slot * 0.56, 22)

    bars_svg = []
    curve_pts = []
    for i, key in enumerate(recent_months):
        val = month_totals[key]
        bh = max((val / m_max) * ch, 3.0 if val > 0 else 1.5)
        bx = cx0 + i * slot + (slot - bar_w) * 0.5
        by = cy0 + ch - bh
        mid_x = bx + bar_w * 0.5
        curve_pts.append((mid_x, by))

        if i == peak_m_idx and val > 0:
            fill = "#f2cc60"
            op = "0.95"
        elif val > 0:
            fill = "#39d353"
            op = f"{0.38 + 0.52 * (val / m_max):.2f}"
        else:
            fill = "#1f2937"
            op = "0.55"

        bars_svg.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" fill="{fill}" opacity="{op}"/>'
        )
        m_label = dt.datetime.strptime(key + "-01", "%Y-%m-%d").strftime("%b")
        bars_svg.append(
            f'<text x="{mid_x:.1f}" y="{cy0 + ch + 18}" text-anchor="middle" fill="#6e7681" font-size="9.5" class="mono">{m_label}</text>'
        )
        if i == peak_m_idx and val > 0:
            bars_svg.append(
                f'<text x="{mid_x:.1f}" y="{by - 6:.1f}" text-anchor="middle" fill="#f2cc60" font-size="9.5" font-weight="600" class="mono">{val}</text>'
            )

    poly_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in curve_pts)

    # Right panel: Day-of-week cadence (inside x: 560..879)
    dow_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    d_max = max(max(dow_totals), 1)
    peak_dow = dow_totals.index(max(dow_totals)) if any(dow_totals) else 0
    dow_rows = []
    for i, nm in enumerate(dow_names):
        val = dow_totals[i]
        ry = 64 + i * 18.2
        track_x, track_w = 620, 200
        fw = max((val / d_max) * track_w, 3.0 if val > 0 else 0.0)
        is_peak = i == peak_dow and val > 0
        bar_col = "#f2cc60" if is_peak else "#39d353"
        bar_op = "0.95" if is_peak else f"{0.35 + 0.55 * (val / d_max):.2f}"
        lbl_col = "#f2cc60" if is_peak else "#8b949e"
        cnt_col = "#f2cc60" if is_peak else "#c9d1d9"
        dow_rows.append(
            f'<text x="582" y="{ry + 7.5:.1f}" fill="{lbl_col}" font-size="10.5" class="mono">{nm}</text>'
            f'<rect x="{track_x}" y="{ry:.1f}" width="{track_w}" height="8" rx="4" fill="#161b22"/>'
            + (
                f'<rect x="{track_x}" y="{ry:.1f}" width="{fw:.1f}" height="8" rx="4" fill="{bar_col}" opacity="{bar_op}"/>'
                if fw > 0
                else ""
            )
            + f'<text x="854" y="{ry + 7.5:.1f}" text-anchor="end" fill="{cnt_col}" font-size="10.5" class="mono">{val}</text>'
        )

    peak_day_name = dow_names[peak_dow]
    peak_month_label = (
        dt.datetime.strptime(recent_months[peak_m_idx] + "-01", "%Y-%m-%d").strftime("%b %Y")
        if recent_months
        else "—"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
  </style>

  <!-- Left panel: Monthly Rhythm -->
  <rect x="1" y="1" width="548" height="{H - 2}" rx="12" fill="#0d1117" stroke="#21262d" stroke-width="1"/>
  <text x="28" y="30" fill="#6e7681" font-size="10" letter-spacing="1.6" class="mono">MONTHLY RHYTHM</text>
  <text x="28" y="48" fill="#e6edf3" font-size="13.5" font-weight="600" class="sans">Commit volume across 12 months</text>
  <text x="522" y="30" text-anchor="end" fill="#f2cc60" font-size="10.5" class="mono">peak: {peak_month_label}</text>

  <!-- Subtle guide lines -->
  <line x1="{cx0}" y1="{cy0}" x2="{cx0 + cw}" y2="{cy0}" stroke="#1c2128" stroke-width="1" stroke-dasharray="3 4"/>
  <line x1="{cx0}" y1="{cy0 + ch * 0.5:.1f}" x2="{cx0 + cw}" y2="{cy0 + ch * 0.5:.1f}" stroke="#1c2128" stroke-width="1" stroke-dasharray="3 4"/>
  <line x1="{cx0}" y1="{cy0 + ch}" x2="{cx0 + cw}" y2="{cy0 + ch}" stroke="#21262d" stroke-width="1"/>

  {"".join(bars_svg)}
  {f'<polyline points="{poly_str}" fill="none" stroke="#e6edf3" stroke-width="1.2" opacity="0.28" stroke-linejoin="round"/>' if len(curve_pts) > 1 else ''}

  <!-- Right panel: Day-of-week cadence -->
  <rect x="561" y="1" width="318" height="{H - 2}" rx="12" fill="#0d1117" stroke="#21262d" stroke-width="1"/>
  <text x="582" y="30" fill="#6e7681" font-size="10" letter-spacing="1.6" class="mono">WEEKLY CADENCE</text>
  <text x="582" y="48" fill="#e6edf3" font-size="13.5" font-weight="600" class="sans">Most active: <tspan fill="#f2cc60">{peak_day_name}</tspan></text>
  {"".join(dow_rows)}
</svg>
"""


def select_featured_repos(repos: list[dict]) -> list[dict]:
    by_name = {r["name"]: r for r in repos if not r.get("fork") and r["name"] != USERNAME}
    picked = []
    for nm in FEATURED_ORDER:
        if nm in by_name:
            picked.append(by_name[nm])
    if len(picked) < 6:
        rest = sorted(
            [r for r in by_name.values() if r["name"] not in {x["name"] for x in picked}],
            key=lambda r: (-int(r.get("stargazers_count", 0)), r.get("pushed_at", "")),
        )
        picked.extend(rest[: 6 - len(picked)])
    return picked[:6]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

    user, repos, total_contribs, days = fetch_github_data()
    stats = compute_stats(repos, days)

    (OUT_DIR / "hero.svg").write_text(
        generate_hero_svg(user, stats, total_contribs), encoding="utf-8"
    )
    (OUT_DIR / "telemetry.svg").write_text(
        generate_telemetry_svg(stats, total_contribs), encoding="utf-8"
    )
    (OUT_DIR / "contribution-city.svg").write_text(
        generate_city_svg(days, total_contribs, stats), encoding="utf-8"
    )
    (OUT_DIR / "rhythm.svg").write_text(
        generate_rhythm_svg(days), encoding="utf-8"
    )

    featured = select_featured_repos(repos)
    for idx, repo in enumerate(featured, start=1):
        (PROJECTS_DIR / f"project-{idx}.svg").write_text(
            generate_project_card_svg(repo), encoding="utf-8"
        )

    print(
        f"Generated profile assets for @{USERNAME}: "
        f"{total_contribs} contributions, {stats['repo_count']} repos, "
        f"{len(featured)} featured project cards."
    )


if __name__ == "__main__":
    main()
