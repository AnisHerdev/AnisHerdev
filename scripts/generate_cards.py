#!/usr/bin/env python3
"""Generate minimalist glassmorphic blue/cyan light & dark SVGs for AnisHerdev's profile README.

Zero third-party dependencies (Python stdlib only).
Privacy guarantee: never requests, logs, or outputs private repository names.
Contribution counts include aggregate `restrictedContributionsCount` when returned
by GitHub's GraphQL API (or when a read:user token is provided via GITHUB_TOKEN).
Languages and star counts are strictly aggregated from public non-fork owned repos.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
GENERATED_DIR = ASSETS_DIR / "generated"

USERNAME = os.environ.get("GITHUB_USERNAME", "AnisHerdev")
GRAPHQL_URL = "https://api.github.com/graphql"

# ---------------------------------------------------------------------------
# Color Palettes — Minimal obsidian glass + calm blue / cyan / teal glow
# ---------------------------------------------------------------------------
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "glass_top": "#141a29",
        "glass_bot": "#0b0e16",
        "border": "#ffffff14",
        "highlight": "#ffffff",
        "highlight_op": "0.14",
        "text": "#f1f5f9",
        "text_sec": "#cbd5e1",
        "muted": "#8a99b2",
        "blue": "#60a5fa",
        "cyan": "#38bdf8",
        "teal": "#34d399",
        "orb_blue": "#3b82f6",
        "orb_cyan": "#22d3ee",
        "orb_teal": "#10b981",
        "orb_op_1": "0.22",
        "orb_op_2": "0.16",
        "bar_bg": "#1a2335",
        "pill_bg": "#131b2b",
        "pill_border": "#ffffff18",
        "sep": "#ffffff12",
    },
    "light": {
        "glass_top": "#ffffff",
        "glass_bot": "#f3f6fb",
        "border": "#0f172a14",
        "highlight": "#ffffff",
        "highlight_op": "0.9",
        "text": "#0f172a",
        "text_sec": "#334155",
        "muted": "#64748b",
        "blue": "#2563eb",
        "cyan": "#0284c7",
        "teal": "#0d9488",
        "orb_blue": "#60a5fa",
        "orb_cyan": "#38bdf8",
        "orb_teal": "#34d399",
        "orb_op_1": "0.18",
        "orb_op_2": "0.15",
        "bar_bg": "#e2e8f0",
        "pill_bg": "#f8fafc",
        "pill_border": "#0f172a14",
        "sep": "#0f172a10",
    },
}

LANG_PALETTE: dict[str, list[str]] = {
    "dark": [
        "#38bdf8",
        "#60a5fa",
        "#22d3ee",
        "#34d399",
        "#818cf8",
        "#06b6d4",
        "#94a3b8",
        "#475569",
    ],
    "light": [
        "#0284c7",
        "#2563eb",
        "#0891b2",
        "#0d9488",
        "#4f46e5",
        "#0e7490",
        "#475569",
        "#94a3b8",
    ],
}

SANS = "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


# ---------------------------------------------------------------------------
# GitHub GraphQL Helper
# ---------------------------------------------------------------------------
def graphql(query: str, variables: dict, token: str) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "anisherdev-profile-cards",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {body[:400]}") from exc
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")
    return data["data"]


def fetch_github_data(username: str, token: str) -> dict:
    q_meta = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        repositories(privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false) {
          totalCount
        }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalPullRequestReviewContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
          }
        }
        contributionYears: contributionsCollection {
          contributionYears
        }
      }
    }
    """
    meta = graphql(q_meta, {"login": username}, token)["user"]
    years: list[int] = sorted(meta["contributionYears"]["contributionYears"])
    recent = meta["contributionsCollection"]
    created_year = int(meta["createdAt"][:4])
    public_repos = meta["repositories"]["totalCount"]

    q_year = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalPullRequestReviewContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    day_counts: dict[str, int] = {}
    all_time_total = 0
    all_time_commits = 0
    all_time_prs = 0
    all_time_issues = 0
    all_time_private = 0

    for yr in years:
        data = graphql(
            q_year,
            {
                "login": username,
                "from": f"{yr}-01-01T00:00:00Z",
                "to": f"{yr}-12-31T23:59:59Z",
            },
            token,
        )["user"]["contributionsCollection"]
        all_time_total += data["contributionCalendar"]["totalContributions"]
        all_time_commits += data["totalCommitContributions"]
        all_time_prs += data["totalPullRequestContributions"]
        all_time_issues += data["totalIssueContributions"]
        all_time_private += data["restrictedContributionsCount"]
        for week in data["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                d = day["date"]
                c = int(day["contributionCount"])
                day_counts[d] = max(day_counts.get(d, 0), c)

    today = dt.datetime.now(dt.timezone.utc).date()
    filtered_days = sorted(
        (dt.date.fromisoformat(d), c)
        for d, c in day_counts.items()
        if dt.date.fromisoformat(d) <= today
    )

    longest_len = 0
    longest_start: dt.date | None = None
    longest_end: dt.date | None = None
    run_len = 0
    run_start: dt.date | None = None
    prev_date: dt.date | None = None

    for cur_date, count in filtered_days:
        if count > 0:
            if prev_date is not None and (cur_date - prev_date).days == 1 and run_len > 0:
                run_len += 1
            else:
                run_len = 1
                run_start = cur_date
            if run_len >= longest_len:
                longest_len = run_len
                longest_start = run_start
                longest_end = cur_date
        else:
            run_len = 0
            run_start = None
        prev_date = cur_date

    day_map = dict(filtered_days)
    cur_len = 0
    cur_end: dt.date | None = None
    cur_start: dt.date | None = None
    check = today
    if day_map.get(check, 0) == 0:
        check = today - dt.timedelta(days=1)
    if day_map.get(check, 0) > 0:
        cur_end = check
        while day_map.get(check, 0) > 0:
            cur_start = check
            cur_len += 1
            check -= dt.timedelta(days=1)

    first_contrib_date: dt.date | None = None
    for d, c in filtered_days:
        if c > 0:
            first_contrib_date = d
            break

    # Public non-fork owned repositories only; repository names are never queried.
    q_repos = """
    query($login: String!, $cursor: String) {
      user(login: $login) {
        repositories(
          privacy: PUBLIC
          ownerAffiliations: OWNER
          isFork: false
          first: 100
          after: $cursor
          orderBy: { field: PUSHED_AT, direction: DESC }
        ) {
          pageInfo {
            hasNextPage
            endCursor
          }
          nodes {
            stargazerCount
            languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
              edges {
                size
                node {
                  name
                }
              }
            }
          }
        }
      }
    }
    """
    total_stars = 0
    lang_bytes: dict[str, int] = {}
    cursor: str | None = None
    while True:
        page = graphql(q_repos, {"login": username, "cursor": cursor}, token)["user"]["repositories"]
        for node in page["nodes"]:
            total_stars += int(node["stargazerCount"])
            for edge in node["languages"]["edges"]:
                lname = edge["node"]["name"]
                lsize = int(edge["size"])
                if lname and lsize > 0:
                    lang_bytes[lname] = lang_bytes.get(lname, 0) + lsize
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    return {
        "username": username,
        "created_year": created_year,
        "current_year": today.year,
        "public_repos": public_repos,
        "total_stars": total_stars,
        "recent_total": recent["contributionCalendar"]["totalContributions"],
        "all_time_total": all_time_total,
        "all_time_commits": all_time_commits,
        "all_time_private": all_time_private,
        "all_time_prs": all_time_prs,
        "all_time_issues": all_time_issues,
        "streak_current": cur_len,
        "streak_current_start": cur_start.isoformat() if cur_start else None,
        "streak_current_end": cur_end.isoformat() if cur_end else None,
        "streak_longest": longest_len,
        "streak_longest_start": longest_start.isoformat() if longest_start else None,
        "streak_longest_end": longest_end.isoformat() if longest_end else None,
        "first_contrib_date": first_contrib_date.isoformat() if first_contrib_date else None,
        "lang_bytes": lang_bytes,
    }


# ---------------------------------------------------------------------------
# Formatting Helpers
# ---------------------------------------------------------------------------
def fmt_num(n: int) -> str:
    return f"{n:,}"


def fmt_bytes(b: int) -> str:
    if b >= 1_000_000:
        return f"{b / 1_000_000:.1f} MB"
    if b >= 1_000:
        return f"{b / 1_000:.1f} KB"
    return f"{b} B"


def fmt_short_date(iso: str | None) -> str:
    if not iso:
        return "-"
    d = dt.date.fromisoformat(iso)
    if d.year == dt.datetime.now(dt.timezone.utc).year:
        return d.strftime("%b %d").replace(" 0", " ")
    return d.strftime("%b %d, %y").replace(" 0", " ")


def fmt_range(start_iso: str | None, end_iso: str | None) -> str:
    if not start_iso or not end_iso:
        return "No active streak"
    s = dt.date.fromisoformat(start_iso)
    e = dt.date.fromisoformat(end_iso)
    if s == e:
        return fmt_short_date(start_iso)
    if s.year == e.year:
        left = s.strftime("%b %d").replace(" 0", " ")
        right = e.strftime("%b %d, %Y").replace(" 0", " ")
        return f"{left} – {right}"
    left = s.strftime("%b %y")
    right = e.strftime("%b %y")
    return f"{left} – {right}"


# ---------------------------------------------------------------------------
# Minimalist Static SVGs (Hero, Link Pills, Quiet Stack Strip)
# ---------------------------------------------------------------------------
def render_hero(mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg width="900" height="196" viewBox="0 0 900 196" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="S A Herdev Anish — Software Developer">
  <defs>
    <linearGradient id="bg-hero-{mode}" x1="0" y1="0" x2="900" y2="196" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="spec-hero-{mode}" x1="0" y1="0" x2="900" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['highlight']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['highlight']}" stop-opacity="{t['highlight_op']}" />
      <stop offset="100%" stop-color="{t['highlight']}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="orb1-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_blue']}" stop-opacity="{t['orb_op_1']}" />
      <stop offset="100%" stop-color="{t['orb_blue']}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="orb2-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_cyan']}" stop-opacity="{t['orb_op_2']}" />
      <stop offset="100%" stop-color="{t['orb_cyan']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-hero-{mode}">
      <rect x="0.5" y="0.5" width="899" height="195" rx="22" />
    </clipPath>
  </defs>

  <g clip-path="url(#clip-hero-{mode})">
    <rect x="0.5" y="0.5" width="899" height="195" rx="22" fill="url(#bg-hero-{mode})" />
    <ellipse cx="140" cy="14" rx="300" ry="170" fill="url(#orb1-{mode})" />
    <ellipse cx="790" cy="180" rx="310" ry="180" fill="url(#orb2-{mode})" />
    <line x1="28" y1="1" x2="872" y2="1" stroke="url(#spec-hero-{mode})" stroke-width="1.2" />

    <!-- Subtle orbital geometry on right -->
    <g opacity="0.14" fill="none" stroke="{t['cyan']}" stroke-width="1">
      <circle cx="776" cy="98" r="64" />
      <circle cx="776" cy="98" r="98" stroke="{t['blue']}" />
    </g>
    <circle cx="722" cy="64" r="2.6" fill="{t['cyan']}" opacity="0.45" />
    <circle cx="842" cy="138" r="2.4" fill="{t['blue']}" opacity="0.5" />

    <!-- Name speaks first (no eyebrow pill) -->
    <text x="52" y="76" font-family="{SANS}" font-size="38" font-weight="700" letter-spacing="-0.9" fill="{t['text']}">S A Herdev Anish</text>

    <!-- Role + mission -->
    <text x="52" y="109" font-family="{SANS}" font-size="15.5" font-weight="600" fill="{t['cyan']}">Software Developer</text>
    <text x="52" y="137" font-family="{SANS}" font-size="14.5" font-weight="400" fill="{t['text_sec']}">Passionate about engineering solutions that make life easy for everyone.</text>

    <!-- Quiet summary line (location, focus, education) -->
    <text x="52" y="167" font-family="{SANS}" font-size="12.5" font-weight="400" fill="{t['muted']}">Bengaluru, India  ·  AI/ML &amp; RAG  ·  Full-Stack &amp; Cross-Platform  ·  B.Tech (Hons.) CSE, AIML &amp; Fintech (RVU)</text>
  </g>

  <rect x="0.5" y="0.5" width="899" height="195" rx="22" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def render_link_pill(label: str, icon_svg: str, accent: str, mode: str, width: int = 128) -> str:
    t = THEMES[mode]
    color = t[accent]
    return f'''<svg width="{width}" height="36" viewBox="0 0 {width} 36" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(label)}">
  <rect x="0.5" y="0.5" width="{width - 1}" height="35" rx="18" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1" />
  <g transform="translate(18, 10)" fill="{color}" stroke="{color}">{icon_svg}</g>
  <text x="42" y="22.5" font-family="{SANS}" font-size="13" font-weight="600" fill="{t['text']}">{escape(label)}</text>
</svg>
'''


def render_stack_strip(mode: str) -> str:
    t = THEMES[mode]
    line1 = "Python  ·  TypeScript  ·  JavaScript  ·  C++  ·  C  ·  Java  ·  Dart  ·  SQL"
    line2 = "React  ·  Flutter  ·  Flask  ·  TensorFlow  ·  LangChain  ·  Firebase  ·  MongoDB  ·  Docker  ·  Git"
    return f'''<svg width="900" height="58" viewBox="0 0 900 58" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Technical stack">
  <text x="450" y="23" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="500" fill="{t['text_sec']}">{escape(line1)}</text>
  <text x="450" y="45" text-anchor="middle" font-family="{SANS}" font-size="12.5" font-weight="400" fill="{t['muted']}">{escape(line2)}</text>
</svg>
'''


# ---------------------------------------------------------------------------
# Dynamic SVGs (Activity, Streak, Languages) — Zero Duplicate Stats
# ---------------------------------------------------------------------------
def render_stats_card(data: dict, mode: str) -> str:
    t = THEMES[mode]
    total_yr = fmt_num(data["recent_total"])
    commits_combined = fmt_num(data["all_time_commits"] + data["all_time_private"])
    prs_issues = f"{fmt_num(data['all_time_prs'])}  /  {fmt_num(data['all_time_issues'])}"
    repos_stars = f"{fmt_num(data['public_repos'])}  /  {fmt_num(data['total_stars'])}"
    span = f"{data['created_year']} – {data['current_year']}"

    # Single job: break down activity (total all-time lives on Streak card, no duplication!)
    rows = [
        ("Past 12 months", total_yr, t["cyan"], "600"),
        ("Total commits", commits_combined, t["text"], "600"),
        ("Pull requests / Issues", prs_issues, t["text"], "600"),
        ("Public repos / Stars", repos_stars, t["text"], "600"),
    ]

    row_lines = []
    y = 76
    for idx, (label, value, val_color, weight) in enumerate(rows):
        row_lines.append(
            f'    <text x="30" y="{y}" font-family="{SANS}" font-size="13.5" font-weight="400" fill="{t["text_sec"]}">{escape(label)}</text>'
            f'    <text x="410" y="{y}" text-anchor="end" font-family="{SANS}" font-size="14.5" font-weight="{weight}" fill="{val_color}">{escape(value)}</text>'
        )
        if idx < len(rows) - 1:
            row_lines.append(
                f'    <line x1="30" y1="{y + 13}" x2="410" y2="{y + 13}" stroke="{t["sep"]}" stroke-width="1" />'
            )
        y += 35

    return f'''<svg width="440" height="206" viewBox="0 0 440 206" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Activity Stats">
  <defs>
    <linearGradient id="bg-stats-{mode}" x1="0" y1="0" x2="440" y2="206" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="spec-stats-{mode}" x1="0" y1="0" x2="440" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['highlight']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['highlight']}" stop-opacity="{t['highlight_op']}" />
      <stop offset="100%" stop-color="{t['highlight']}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="sorb-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_blue']}" stop-opacity="0.16" />
      <stop offset="100%" stop-color="{t['orb_blue']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-stats-{mode}">
      <rect x="0.5" y="0.5" width="439" height="205" rx="22" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-stats-{mode})">
    <rect x="0.5" y="0.5" width="439" height="205" rx="22" fill="url(#bg-stats-{mode})" />
    <ellipse cx="90" cy="18" rx="200" ry="120" fill="url(#sorb-{mode})" />
    <line x1="26" y1="1" x2="414" y2="1" stroke="url(#spec-stats-{mode})" stroke-width="1.2" />

    <text x="30" y="37" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t['text']}">Activity</text>
    <text x="410" y="36" text-anchor="end" font-family="{SANS}" font-size="11.5" fill="{t['muted']}">{escape(span)}</text>

{chr(10).join(row_lines)}
  </g>
  <rect x="0.5" y="0.5" width="439" height="205" rx="22" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def render_streak_card(data: dict, mode: str) -> str:
    t = THEMES[mode]
    total_all = fmt_num(data["all_time_total"])
    cur = str(data["streak_current"])
    lng = str(data["streak_longest"])

    first_range = (
        f"{fmt_short_date(data['first_contrib_date'])} – Now"
        if data["first_contrib_date"]
        else "All time"
    )
    cur_range = fmt_range(data["streak_current_start"], data["streak_current_end"])
    lng_range = fmt_range(data["streak_longest_start"], data["streak_longest_end"])
    status_label = "active" if data["streak_current"] > 0 else "idle"
    status_color = t["teal"] if data["streak_current"] > 0 else t["muted"]

    radius = 38
    circ = 2 * math.pi * radius
    ratio = 0.0
    if data["streak_longest"] > 0:
        ratio = min(1.0, max(0.10 if data["streak_current"] > 0 else 0.0, data["streak_current"] / data["streak_longest"]))
    dash_offset = circ * (1 - ratio)

    return f'''<svg width="440" height="206" viewBox="0 0 440 206" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Contribution Streak Stats">
  <defs>
    <linearGradient id="bg-streak-{mode}" x1="0" y1="0" x2="440" y2="206" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="spec-streak-{mode}" x1="0" y1="0" x2="440" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['highlight']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['highlight']}" stop-opacity="{t['highlight_op']}" />
      <stop offset="100%" stop-color="{t['highlight']}" stop-opacity="0" />
    </linearGradient>
    <linearGradient id="ring-{mode}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['blue']}" />
      <stop offset="100%" stop-color="{t['cyan']}" />
    </linearGradient>
    <radialGradient id="k-orb-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_cyan']}" stop-opacity="0.18" />
      <stop offset="100%" stop-color="{t['orb_cyan']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-streak-{mode}">
      <rect x="0.5" y="0.5" width="439" height="205" rx="22" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-streak-{mode})">
    <rect x="0.5" y="0.5" width="439" height="205" rx="22" fill="url(#bg-streak-{mode})" />
    <ellipse cx="220" cy="108" rx="160" ry="110" fill="url(#k-orb-{mode})" />
    <line x1="26" y1="1" x2="414" y2="1" stroke="url(#spec-streak-{mode})" stroke-width="1.2" />

    <text x="30" y="37" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t['text']}">Streak</text>
    <circle cx="362" cy="32" r="3.2" fill="{status_color}">
      <animate attributeName="opacity" values="1;0.38;1" dur="3.0s" repeatCount="indefinite" />
    </circle>
    <text x="371" y="36" font-family="{SANS}" font-size="11.5" font-weight="500" fill="{status_color}">{status_label}</text>

    <line x1="142" y1="62" x2="142" y2="178" stroke="{t['sep']}" stroke-width="1" />
    <line x1="298" y1="62" x2="298" y2="178" stroke="{t['sep']}" stroke-width="1" />

    <!-- Left: Total All-Time (lives here uniquely) -->
    <text x="72" y="108" text-anchor="middle" font-family="{SANS}" font-size="25" font-weight="700" letter-spacing="-0.4" fill="{t['text']}">{escape(total_all)}</text>
    <text x="72" y="131" text-anchor="middle" font-family="{SANS}" font-size="12" font-weight="600" fill="{t['blue']}">Total</text>
    <text x="72" y="149" text-anchor="middle" font-family="{SANS}" font-size="10.8" fill="{t['muted']}">{escape(first_range)}</text>

    <!-- Center: Current Streak -->
    <circle cx="220" cy="102" r="{radius}" stroke="{t['bar_bg']}" stroke-width="5.5" fill="none" />
    <circle cx="220" cy="102" r="{radius}" stroke="url(#ring-{mode})" stroke-width="5.5" fill="none"
            stroke-linecap="round"
            stroke-dasharray="{circ:.2f}"
            stroke-dashoffset="{dash_offset:.2f}"
            transform="rotate(-90 220 102)" />
    <text x="220" y="107" text-anchor="middle" font-family="{SANS}" font-size="26" font-weight="700" fill="{t['cyan']}">{escape(cur)}</text>
    <text x="220" y="122" text-anchor="middle" font-family="{SANS}" font-size="10.2" fill="{t['muted']}">days</text>
    <text x="220" y="162" text-anchor="middle" font-family="{SANS}" font-size="12" font-weight="600" fill="{t['cyan']}">Current</text>
    <text x="220" y="180" text-anchor="middle" font-family="{SANS}" font-size="10.5" fill="{t['muted']}">{escape(cur_range)}</text>

    <!-- Right: Longest Streak -->
    <text x="368" y="108" text-anchor="middle" font-family="{SANS}" font-size="25" font-weight="700" letter-spacing="-0.4" fill="{t['text']}">{escape(lng)}</text>
    <text x="368" y="131" text-anchor="middle" font-family="{SANS}" font-size="12" font-weight="600" fill="{t['blue']}">Longest</text>
    <text x="368" y="149" text-anchor="middle" font-family="{SANS}" font-size="10.5" fill="{t['muted']}">{escape(lng_range)}</text>
  </g>
  <rect x="0.5" y="0.5" width="439" height="205" rx="22" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def render_languages_card(data: dict, mode: str) -> str:
    t = THEMES[mode]
    palette = LANG_PALETTE[mode]
    lang_bytes: dict[str, int] = data["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1

    ranked = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:8]
    shown_bytes = sum(b for _, b in top)

    bar_x = 30
    bar_w = 840
    bar_y = 58
    bar_h = 12

    bar_rects = []
    cur_x = float(bar_x)
    for idx, (_name, b) in enumerate(top):
        frac = b / (shown_bytes or 1)
        seg_w = frac * bar_w
        if idx == len(top) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        bar_rects.append(
            f'    <rect x="{cur_x:.2f}" y="{bar_y}" width="{max(seg_w, 0):.2f}" height="{bar_h}" fill="{palette[idx % len(palette)]}" />'
        )
        cur_x += seg_w

    legend = []
    col_w = 210
    for idx, (name, b) in enumerate(top):
        col = idx % 4
        row = idx // 4
        x = 30 + col * col_w
        y = 104 + row * 38
        pct = (b / total_bytes) * 100
        color = palette[idx % len(palette)]
        legend.append(
            f'    <circle cx="{x + 4.5}" cy="{y - 4.5}" r="4.5" fill="{color}" />'
            f'    <text x="{x + 16}" y="{y}" font-family="{SANS}" font-size="13" font-weight="600" fill="{t["text"]}">{escape(name)}</text>'
            f'    <text x="{x + 16}" y="{y + 16}" font-family="{SANS}" font-size="11.2" fill="{t["muted"]}">{pct:.1f}%  ·  {escape(fmt_bytes(b))}</text>'
        )

    subtitle = f"{fmt_bytes(total_bytes)} across public repos"
    return f'''<svg width="900" height="176" viewBox="0 0 900 176" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Top Languages">
  <defs>
    <linearGradient id="bg-lang-{mode}" x1="0" y1="0" x2="900" y2="176" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="spec-lang-{mode}" x1="0" y1="0" x2="900" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['highlight']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['highlight']}" stop-opacity="{t['highlight_op']}" />
      <stop offset="100%" stop-color="{t['highlight']}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="lorb-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_cyan']}" stop-opacity="0.12" />
      <stop offset="100%" stop-color="{t['orb_cyan']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-lang-{mode}">
      <rect x="0.5" y="0.5" width="899" height="175" rx="22" />
    </clipPath>
    <clipPath id="clip-bar-{mode}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-lang-{mode})">
    <rect x="0.5" y="0.5" width="899" height="175" rx="22" fill="url(#bg-lang-{mode})" />
    <ellipse cx="450" cy="58" rx="340" ry="105" fill="url(#lorb-{mode})" />
    <line x1="28" y1="1" x2="872" y2="1" stroke="url(#spec-lang-{mode})" stroke-width="1.2" />

    <text x="30" y="36" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t['text']}">Languages</text>
    <text x="870" y="35" text-anchor="end" font-family="{SANS}" font-size="11.5" fill="{t['muted']}">{escape(subtitle)}</text>

    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="{t['bar_bg']}" />
    <g clip-path="url(#clip-bar-{mode})">
{chr(10).join(bar_rects)}
    </g>

{chr(10).join(legend)}
  </g>
  <rect x="0.5" y="0.5" width="899" height="175" rx="22" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    # Clean simple SVG icons for the 3 rounded link pills (stroke/fill consistent)
    icon_linkedin = (
        '<path stroke="none" d="M2.5 2.5a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zM1.2 6.8h2.6v8H1.2zm4.4 0h2.5v1.1h.04'
        'c.35-.66 1.2-1.36 2.46-1.36 2.63 0 3.12 1.73 3.12 3.98v4.28h-2.6v-3.8c0-.9-.02-2.06-1.26-2.06'
        '-1.26 0-1.45.98-1.45 2v3.86H5.6z"/>'
    )
    icon_resume = (
        '<path fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
        'd="M3.5 1.5h6l3.5 3.5v9.5a1 1 0 0 1-1 1h-8.5a1 1 0 0 1-1-1v-12a1 1 0 0 1 1-1zM9.2 1.5v3.8h3.8M5.5 8.5h5M5.5 11.5h3.5"/>'
    )
    icon_portfolio = (
        '<circle fill="none" stroke-width="1.6" cx="8" cy="8" r="6.2"/>'
        '<ellipse fill="none" stroke-width="1.4" cx="8" cy="8" rx="2.7" ry="6.2"/>'
        '<line stroke-width="1.4" x1="2" y1="8" x2="14" y2="8"/>'
    )

    for mode in ("dark", "light"):
        (ASSETS_DIR / f"hero-{mode}.svg").write_text(render_hero(mode), encoding="utf-8")
        (ASSETS_DIR / f"stack-{mode}.svg").write_text(render_stack_strip(mode), encoding="utf-8")
        (ASSETS_DIR / f"link-linkedin-{mode}.svg").write_text(
            render_link_pill("LinkedIn", icon_linkedin, "cyan", mode, width=124), encoding="utf-8"
        )
        (ASSETS_DIR / f"link-resume-{mode}.svg").write_text(
            render_link_pill("Resume", icon_resume, "blue", mode, width=116), encoding="utf-8"
        )
        (ASSETS_DIR / f"link-portfolio-{mode}.svg").write_text(
            render_link_pill("Portfolio", icon_portfolio, "teal", mode, width=124), encoding="utf-8"
        )

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if "--static-only" in sys.argv:
        print("Generated static SVGs only.")
        return 0

    if not token:
        print("ERROR: GITHUB_TOKEN env var is required to generate live stats SVGs.", file=sys.stderr)
        return 1

    print(f"Fetching aggregate GitHub metrics for {USERNAME}...")
    data = fetch_github_data(USERNAME, token)

    for mode in ("dark", "light"):
        (GENERATED_DIR / f"stats-{mode}.svg").write_text(render_stats_card(data, mode), encoding="utf-8")
        (GENERATED_DIR / f"streak-{mode}.svg").write_text(render_streak_card(data, mode), encoding="utf-8")
        (GENERATED_DIR / f"languages-{mode}.svg").write_text(render_languages_card(data, mode), encoding="utf-8")

    print(
        f"OK: all_time={data['all_time_total']}, recent={data['recent_total']}, "
        f"streak={data['streak_current']}/{data['streak_longest']}, "
        f"public_repos={data['public_repos']}, langs={len(data['lang_bytes'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
