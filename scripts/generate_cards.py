#!/usr/bin/env python3
"""Generate cozy glassmorphic blue/cyan light & dark SVGs for AnisHerdev's profile README.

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
# Color Palettes — Cozy obsidian glass + ambient blue / cyan / teal glow
# (Inspired by herdev-portfolio.vercel.app)
# ---------------------------------------------------------------------------
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0b0e16",
        "glass_top": "#161d2e",
        "glass_bot": "#0c1019",
        "well": "#141b2b",
        "well_border": "#ffffff14",
        "border": "#ffffff16",
        "highlight": "#ffffff",
        "highlight_op": "0.18",
        "text": "#f1f5f9",
        "text_sec": "#cbd5e1",
        "muted": "#8594ad",
        "blue": "#60a5fa",
        "cyan": "#38bdf8",
        "deep_cyan": "#06b6d4",
        "teal": "#34d399",
        "orb_blue": "#3b82f6",
        "orb_cyan": "#22d3ee",
        "orb_teal": "#10b981",
        "orb_op_1": "0.26",
        "orb_op_2": "0.18",
        "orb_op_3": "0.12",
        "bar_bg": "#1a2335",
        "pill_bg": "#131c2e",
        "pill_border": "#2a3b59",
        "name_grad_1": "#f8fafc",
        "name_grad_2": "#7dd3fc",
        "sep": "#ffffff12",
    },
    "light": {
        "bg": "#f7f9fc",
        "glass_top": "#ffffff",
        "glass_bot": "#f1f5fb",
        "well": "#ffffff",
        "well_border": "#0f172a12",
        "border": "#0f172a14",
        "highlight": "#ffffff",
        "highlight_op": "0.9",
        "text": "#0f172a",
        "text_sec": "#334155",
        "muted": "#64748b",
        "blue": "#2563eb",
        "cyan": "#0284c7",
        "deep_cyan": "#0891b2",
        "teal": "#0d9488",
        "orb_blue": "#60a5fa",
        "orb_cyan": "#38bdf8",
        "orb_teal": "#34d399",
        "orb_op_1": "0.22",
        "orb_op_2": "0.18",
        "orb_op_3": "0.10",
        "bar_bg": "#e2e8f0",
        "pill_bg": "#e0f2fe",
        "pill_border": "#bae6fd",
        "name_grad_1": "#0f172a",
        "name_grad_2": "#0284c7",
        "sep": "#0f172a12",
    },
}

LANG_PALETTE: dict[str, list[str]] = {
    "dark": [
        "#38bdf8",  # sky cyan
        "#60a5fa",  # soft blue
        "#22d3ee",  # bright cyan
        "#34d399",  # soft teal-emerald
        "#818cf8",  # gentle periwinkle
        "#06b6d4",  # ocean cyan
        "#94a3b8",  # cool slate
        "#475569",  # deep slate
    ],
    "light": [
        "#0284c7",  # sky cyan
        "#2563eb",  # royal blue
        "#0891b2",  # deep cyan
        "#0d9488",  # teal
        "#4f46e5",  # soft indigo
        "#0e7490",  # slate cyan
        "#475569",  # cool slate
        "#94a3b8",  # mist slate
    ],
}

SANS = "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'SF Mono', 'JetBrains Mono', 'Fira Code', ui-monospace, Menlo, Consolas, monospace"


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
    # 1. Profile metadata + contribution years + rolling 12-month counts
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

    # 2. Per-year aggregate contribution counts & daily calendar (zero repo names)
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
    all_time_reviews = 0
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
        all_time_reviews += data["totalPullRequestReviewContributions"]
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

    # 3. Public non-fork owned repositories: stars & language bytes (NO repo names queried)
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
        "recent_commits": recent["totalCommitContributions"],
        "recent_private": recent["restrictedContributionsCount"],
        "all_time_total": all_time_total,
        "all_time_commits": all_time_commits,
        "all_time_private": all_time_private,
        "all_time_prs": all_time_prs,
        "all_time_issues": all_time_issues,
        "all_time_reviews": all_time_reviews,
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
# Cozy Glassmorphic SVGs (Hero, About, Divider)
# ---------------------------------------------------------------------------
def render_hero(mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg width="900" height="214" viewBox="0 0 900 214" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Hi, I am S A Herdev Anish — Software Developer">
  <defs>
    <linearGradient id="bg-hero-{mode}" x1="0" y1="0" x2="900" y2="214" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="name-grad-{mode}" x1="48" y1="115" x2="540" y2="115" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['name_grad_1']}" />
      <stop offset="100%" stop-color="{t['name_grad_2']}" />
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
    <radialGradient id="orb3-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_teal']}" stop-opacity="{t['orb_op_3']}" />
      <stop offset="100%" stop-color="{t['orb_teal']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-hero-{mode}">
      <rect x="0.5" y="0.5" width="899" height="213" rx="24" />
    </clipPath>
  </defs>

  <g clip-path="url(#clip-hero-{mode})">
    <rect x="0.5" y="0.5" width="899" height="213" rx="24" fill="url(#bg-hero-{mode})" />

    <!-- Soft ambient orbs inspired by the portfolio -->
    <ellipse cx="145" cy="18" rx="300" ry="190" fill="url(#orb1-{mode})" />
    <ellipse cx="785" cy="192" rx="310" ry="200" fill="url(#orb2-{mode})" />
    <ellipse cx="520" cy="40" rx="220" ry="140" fill="url(#orb3-{mode})" />

    <!-- Subtle decorative orbital rings on right -->
    <g opacity="0.16" fill="none" stroke="{t['cyan']}" stroke-width="1">
      <circle cx="772" cy="107" r="68" />
      <circle cx="772" cy="107" r="102" stroke="{t['blue']}" />
      <circle cx="772" cy="107" r="136" stroke-dasharray="3 6" />
    </g>
    <circle cx="716" cy="68" r="3" fill="{t['cyan']}" opacity="0.45" />
    <circle cx="842" cy="148" r="2.5" fill="{t['blue']}" opacity="0.5" />
    <circle cx="792" cy="42" r="2.2" fill="{t['teal']}" opacity="0.5" />

    <!-- Top frosted specular hairline -->
    <line x1="28" y1="1" x2="872" y2="1" stroke="url(#spec-hero-{mode})" stroke-width="1.2" />

    <!-- Soft location/status pill -->
    <rect x="48" y="34" width="164" height="26" rx="13" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1" />
    <circle cx="64" cy="47" r="3.8" fill="{t['teal']}">
      <animate attributeName="opacity" values="1;0.38;1" dur="3.0s" repeatCount="indefinite" />
    </circle>
    <text x="76" y="51" font-family="{SANS}" font-size="11.5" font-weight="500" fill="{t['text_sec']}">Bengaluru, India</text>

    <!-- Warm display heading -->
    <text x="48" y="114" font-family="{SANS}" font-size="40" font-weight="700" letter-spacing="-1.0" fill="{t['text_sec']}">Hi, I&#8217;m <tspan fill="url(#name-grad-{mode})">S A Herdev Anish</tspan></text>

    <!-- Subtitle -->
    <text x="48" y="148" font-family="{SANS}" font-size="15.5" font-weight="500" fill="{t['cyan']}">Software Developer</text>
    <text x="48" y="176" font-family="{SANS}" font-size="14.5" font-weight="400" fill="{t['text_sec']}">Passionate about engineering solutions that make life easy for everyone.</text>
  </g>

  <rect x="0.5" y="0.5" width="899" height="213" rx="24" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def render_terminal(mode: str) -> str:
    t = THEMES[mode]
    rows = [
        ("focus", "AI/ML &amp; RAG systems, full-stack web, and cross-platform apps"),
        ("craft", "Privacy-first design, resilient backends, and thoughtful UX"),
        ("studies", "B.Tech (Hons.) CSE  ·  AIML  ·  Minor in Fintech  (RV University)"),
        ("community", "Co-founder &amp; Treasurer, Poéthra — building a community for poets"),
    ]

    row_svg = []
    y = 78
    for key, val in rows:
        row_svg.append(
            f'  <text x="48" y="{y}" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{t["blue"]}">{key}</text>'
            f'  <text x="150" y="{y}" font-family="{SANS}" font-size="14" font-weight="400" fill="{t["text_sec"]}">{val}</text>'
        )
        y += 30

    return f'''<svg width="900" height="232" viewBox="0 0 900 232" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="About S A Herdev Anish">
  <defs>
    <linearGradient id="bg-term-{mode}" x1="0" y1="0" x2="900" y2="232" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="spec-term-{mode}" x1="0" y1="0" x2="900" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['highlight']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['highlight']}" stop-opacity="{t['highlight_op']}" />
      <stop offset="100%" stop-color="{t['highlight']}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="torb1-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_cyan']}" stop-opacity="0.11" />
      <stop offset="100%" stop-color="{t['orb_cyan']}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="torb2-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_blue']}" stop-opacity="0.13" />
      <stop offset="100%" stop-color="{t['orb_blue']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-term-{mode}">
      <rect x="0.5" y="0.5" width="899" height="231" rx="22" />
    </clipPath>
  </defs>

  <g clip-path="url(#clip-term-{mode})">
    <rect x="0.5" y="0.5" width="899" height="231" rx="22" fill="url(#bg-term-{mode})" />
    <ellipse cx="760" cy="24" rx="280" ry="150" fill="url(#torb1-{mode})" />
    <ellipse cx="140" cy="215" rx="270" ry="140" fill="url(#torb2-{mode})" />
    <line x1="28" y1="1" x2="872" y2="1" stroke="url(#spec-term-{mode})" stroke-width="1.2" />

    <!-- Soft minimal header dots (no heavy bar) -->
    <circle cx="48" cy="34" r="4" fill="{t['blue']}" opacity="0.65" />
    <circle cx="64" cy="34" r="4" fill="{t['cyan']}" opacity="0.65" />
    <circle cx="80" cy="34" r="4" fill="{t['teal']}" opacity="0.65" />
    <text x="852" y="38" text-anchor="end" font-family="{MONO}" font-size="11.2" fill="{t['muted']}">~/anisherdev</text>

    <line x1="48" y1="50" x2="852" y2="50" stroke="{t['sep']}" stroke-width="1" />

{chr(10).join(row_svg)}

    <!-- Gentle closing prompt -->
    <line x1="48" y1="184" x2="852" y2="184" stroke="{t['sep']}" stroke-width="1" />
    <text x="48" y="209" font-family="{MONO}" font-size="12" fill="{t['cyan']}">$ <tspan fill="{t['muted']}">always open to thoughtful collaborations &amp; interesting problems</tspan><tspan dx="6" fill="{t['cyan']}">&#9610;<animate attributeName="opacity" values="0.9;0.9;0.1;0.1" keyTimes="0;0.49;0.5;1" dur="1.25s" repeatCount="indefinite" /></tspan></text>
  </g>

  <rect x="0.5" y="0.5" width="899" height="231" rx="22" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def render_divider(mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg width="900" height="8" viewBox="0 0 900 8" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="div-{mode}" x1="0" y1="4" x2="900" y2="4" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['blue']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['cyan']}" stop-opacity="0.38" />
      <stop offset="100%" stop-color="{t['blue']}" stop-opacity="0" />
    </linearGradient>
  </defs>
  <line x1="60" y1="4" x2="840" y2="4" stroke="url(#div-{mode})" stroke-width="1" />
</svg>
'''


# ---------------------------------------------------------------------------
# Dynamic SVGs (Activity Stats, Streak, Top Languages)
# ---------------------------------------------------------------------------
def render_stats_card(data: dict, mode: str) -> str:
    t = THEMES[mode]
    total_all = fmt_num(data["all_time_total"])
    total_yr = fmt_num(data["recent_total"])
    commits_combined = fmt_num(data["all_time_commits"] + data["all_time_private"])
    prs_issues = f"{fmt_num(data['all_time_prs'])}  /  {fmt_num(data['all_time_issues'])}"
    repos_stars = f"{fmt_num(data['public_repos'])}  /  {fmt_num(data['total_stars'])}"
    span = f"{data['created_year']} – {data['current_year']}"

    rows = [
        ("Total Commits", commits_combined, "M12 8v8m0-8a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm0 8a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", t["cyan"]),
        ("Pull Requests / Issues", prs_issues, "M6 3v12m0 0a3 3 0 1 0 0 6 3 3 0 0 0 0-6zm12-6v6m0-6a3 3 0 1 0-3-3m3 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", t["blue"]),
        ("Public Repos / Stars", repos_stars, "M12 3l2.7 5.5 6.1.9-4.4 4.3 1 6-5.4-2.8-5.4 2.8 1-6L3.2 9.4l6.1-.9L12 3z", t["teal"]),
    ]

    row_lines = []
    y = 152
    for label, value, icon_path, color in rows:
        row_lines.append(
            f'    <g transform="translate(26, {y - 11}) scale(0.58)">'
            f'<path d="{icon_path}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />'
            f'</g>'
            f'    <text x="48" y="{y}" font-family="{SANS}" font-size="12.8" fill="{t["text_sec"]}">{escape(label)}</text>'
            f'    <text x="414" y="{y}" text-anchor="end" font-family="{SANS}" font-size="13.2" font-weight="600" fill="{t["text"]}">{escape(value)}</text>'
        )
        y += 27

    return f'''<svg width="440" height="226" viewBox="0 0 440 226" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Activity Stats">
  <defs>
    <linearGradient id="bg-stats-{mode}" x1="0" y1="0" x2="440" y2="226" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="spec-stats-{mode}" x1="0" y1="0" x2="440" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['highlight']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['highlight']}" stop-opacity="{t['highlight_op']}" />
      <stop offset="100%" stop-color="{t['highlight']}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="sorb-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_blue']}" stop-opacity="0.18" />
      <stop offset="100%" stop-color="{t['orb_blue']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-stats-{mode}">
      <rect x="0.5" y="0.5" width="439" height="225" rx="22" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-stats-{mode})">
    <rect x="0.5" y="0.5" width="439" height="225" rx="22" fill="url(#bg-stats-{mode})" />
    <ellipse cx="90" cy="20" rx="210" ry="130" fill="url(#sorb-{mode})" />
    <line x1="26" y1="1" x2="414" y2="1" stroke="url(#spec-stats-{mode})" stroke-width="1.2" />

    <text x="26" y="34" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t['text']}">Activity</text>
    <text x="414" y="33" text-anchor="end" font-family="{MONO}" font-size="11" fill="{t['muted']}">{escape(span)}</text>

    <!-- Two hero glass wells -->
    <rect x="26" y="50" width="188" height="72" rx="14" fill="{t['well']}" stroke="{t['well_border']}" stroke-width="1" />
    <text x="42" y="84" font-family="{SANS}" font-size="25" font-weight="700" letter-spacing="-0.5" fill="{t['cyan']}">{escape(total_yr)}</text>
    <text x="42" y="106" font-family="{SANS}" font-size="11.5" fill="{t['muted']}">Past 12 months</text>

    <rect x="226" y="50" width="188" height="72" rx="14" fill="{t['well']}" stroke="{t['well_border']}" stroke-width="1" />
    <text x="242" y="84" font-family="{SANS}" font-size="25" font-weight="700" letter-spacing="-0.5" fill="{t['text']}">{escape(total_all)}</text>
    <text x="242" y="106" font-family="{SANS}" font-size="11.5" fill="{t['muted']}">All-time contributions</text>

{chr(10).join(row_lines)}
  </g>
  <rect x="0.5" y="0.5" width="439" height="225" rx="22" stroke="{t['border']}" stroke-width="1" />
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

    radius = 40
    circ = 2 * math.pi * radius
    ratio = 0.0
    if data["streak_longest"] > 0:
        ratio = min(1.0, max(0.10 if data["streak_current"] > 0 else 0.0, data["streak_current"] / data["streak_longest"]))
    dash_offset = circ * (1 - ratio)

    return f'''<svg width="440" height="226" viewBox="0 0 440 226" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Contribution Streak Stats">
  <defs>
    <linearGradient id="bg-streak-{mode}" x1="0" y1="0" x2="440" y2="226" gradientUnits="userSpaceOnUse">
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
      <stop offset="0%" stop-color="{t['orb_cyan']}" stop-opacity="0.20" />
      <stop offset="100%" stop-color="{t['orb_cyan']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-streak-{mode}">
      <rect x="0.5" y="0.5" width="439" height="225" rx="22" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-streak-{mode})">
    <rect x="0.5" y="0.5" width="439" height="225" rx="22" fill="url(#bg-streak-{mode})" />
    <ellipse cx="220" cy="116" rx="165" ry="120" fill="url(#k-orb-{mode})" />
    <line x1="26" y1="1" x2="414" y2="1" stroke="url(#spec-streak-{mode})" stroke-width="1.2" />

    <text x="26" y="34" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t['text']}">Streak</text>

    <!-- Status pill -->
    <rect x="350" y="17" width="64" height="22" rx="11" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1" />
    <circle cx="364" cy="28" r="3.2" fill="{status_color}">
      <animate attributeName="opacity" values="1;0.38;1" dur="3.0s" repeatCount="indefinite" />
    </circle>
    <text x="373" y="31.5" font-family="{SANS}" font-size="10.8" font-weight="500" fill="{status_color}">{status_label}</text>

    <!-- Soft vertical separators -->
    <line x1="142" y1="68" x2="142" y2="192" stroke="{t['sep']}" stroke-width="1" />
    <line x1="298" y1="68" x2="298" y2="192" stroke="{t['sep']}" stroke-width="1" />

    <!-- Left: Total -->
    <text x="72" y="118" text-anchor="middle" font-family="{SANS}" font-size="25" font-weight="700" letter-spacing="-0.4" fill="{t['text']}">{escape(total_all)}</text>
    <text x="72" y="142" text-anchor="middle" font-family="{SANS}" font-size="11.5" font-weight="600" fill="{t['blue']}">Total</text>
    <text x="72" y="159" text-anchor="middle" font-family="{SANS}" font-size="10" fill="{t['muted']}">{escape(first_range)}</text>

    <!-- Center: Current Streak with glowing ring -->
    <circle cx="220" cy="112" r="{radius}" stroke="{t['bar_bg']}" stroke-width="6" fill="none" />
    <circle cx="220" cy="112" r="{radius}" stroke="url(#ring-{mode})" stroke-width="6" fill="none"
            stroke-linecap="round"
            stroke-dasharray="{circ:.2f}"
            stroke-dashoffset="{dash_offset:.2f}"
            transform="rotate(-90 220 112)" />
    <text x="220" y="117" text-anchor="middle" font-family="{SANS}" font-size="27" font-weight="700" fill="{t['cyan']}">{escape(cur)}</text>
    <text x="220" y="133" text-anchor="middle" font-family="{SANS}" font-size="10" fill="{t['muted']}">days</text>
    <text x="220" y="175" text-anchor="middle" font-family="{SANS}" font-size="11.5" font-weight="600" fill="{t['cyan']}">Current</text>
    <text x="220" y="192" text-anchor="middle" font-family="{SANS}" font-size="9.8" fill="{t['muted']}">{escape(cur_range)}</text>

    <!-- Right: Longest -->
    <text x="368" y="118" text-anchor="middle" font-family="{SANS}" font-size="25" font-weight="700" letter-spacing="-0.4" fill="{t['text']}">{escape(lng)}</text>
    <text x="368" y="142" text-anchor="middle" font-family="{SANS}" font-size="11.5" font-weight="600" fill="{t['blue']}">Longest</text>
    <text x="368" y="159" text-anchor="middle" font-family="{SANS}" font-size="9.8" fill="{t['muted']}">{escape(lng_range)}</text>
  </g>
  <rect x="0.5" y="0.5" width="439" height="225" rx="22" stroke="{t['border']}" stroke-width="1" />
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

    bar_x = 32
    bar_w = 836
    bar_y = 60
    bar_h = 14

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
    col_w = 209
    for idx, (name, b) in enumerate(top):
        col = idx % 4
        row = idx // 4
        x = 32 + col * col_w
        y = 109 + row * 40
        pct = (b / total_bytes) * 100
        color = palette[idx % len(palette)]
        legend.append(
            f'    <circle cx="{x + 5}" cy="{y - 4.5}" r="4.8" fill="{color}" />'
            f'    <text x="{x + 18}" y="{y}" font-family="{SANS}" font-size="13.2" font-weight="600" fill="{t["text"]}">{escape(name)}</text>'
            f'    <text x="{x + 18}" y="{y + 17}" font-family="{SANS}" font-size="11.2" fill="{t["muted"]}">{pct:.1f}%  ·  {escape(fmt_bytes(b))}</text>'
        )

    subtitle = f"{fmt_bytes(total_bytes)} across public repos"
    return f'''<svg width="900" height="186" viewBox="0 0 900 186" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Top Languages">
  <defs>
    <linearGradient id="bg-lang-{mode}" x1="0" y1="0" x2="900" y2="186" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['glass_top']}" />
      <stop offset="100%" stop-color="{t['glass_bot']}" />
    </linearGradient>
    <linearGradient id="spec-lang-{mode}" x1="0" y1="0" x2="900" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['highlight']}" stop-opacity="0" />
      <stop offset="50%" stop-color="{t['highlight']}" stop-opacity="{t['highlight_op']}" />
      <stop offset="100%" stop-color="{t['highlight']}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="lorb-{mode}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['orb_cyan']}" stop-opacity="0.14" />
      <stop offset="100%" stop-color="{t['orb_cyan']}" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clip-lang-{mode}">
      <rect x="0.5" y="0.5" width="899" height="185" rx="22" />
    </clipPath>
    <clipPath id="clip-bar-{mode}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="7" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-lang-{mode})">
    <rect x="0.5" y="0.5" width="899" height="185" rx="22" fill="url(#bg-lang-{mode})" />
    <ellipse cx="450" cy="60" rx="340" ry="110" fill="url(#lorb-{mode})" />
    <line x1="28" y1="1" x2="872" y2="1" stroke="url(#spec-lang-{mode})" stroke-width="1.2" />

    <text x="32" y="36" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t['text']}">Languages</text>
    <text x="868" y="35" text-anchor="end" font-family="{SANS}" font-size="11.5" fill="{t['muted']}">{escape(subtitle)}</text>

    <!-- Soft stacked progress pill -->
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="7" fill="{t['bar_bg']}" />
    <g clip-path="url(#clip-bar-{mode})">
{chr(10).join(bar_rects)}
    </g>

    <!-- Legend grid -->
{chr(10).join(legend)}
  </g>
  <rect x="0.5" y="0.5" width="899" height="185" rx="22" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    for mode in ("dark", "light"):
        (ASSETS_DIR / f"hero-{mode}.svg").write_text(render_hero(mode), encoding="utf-8")
        (ASSETS_DIR / f"terminal-{mode}.svg").write_text(render_terminal(mode), encoding="utf-8")
        (ASSETS_DIR / f"divider-{mode}.svg").write_text(render_divider(mode), encoding="utf-8")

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
