#!/usr/bin/env python3
"""Generate sleek Tokyo Night (blue/cyan) light & dark SVGs for AnisHerdev's profile README.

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
# Color Palettes (Tokyo Night refined — blue / cyan / teal, high contrast)
# ---------------------------------------------------------------------------
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#131824",
        "bg_alt": "#1a2234",
        "well": "#1e273a",
        "border": "#2a3852",
        "grid_dot": "#26334a",
        "text": "#e6edf3",
        "text_sec": "#9aa5ce",
        "muted": "#6e7f9f",
        "blue": "#7aa2f7",
        "cyan": "#7dcfff",
        "deep_cyan": "#2ac3de",
        "teal": "#73daca",
        "indigo": "#565f89",
        "bar_bg": "#1f293d",
        "dot1": "#3b4c6b",
        "dot2": "#4f6894",
        "dot3": "#2ac3de",
        "pill_bg": "#1a263a",
        "pill_border": "#2e4163",
        "shadow_opacity": "0.35",
    },
    "light": {
        "bg": "#f6f8fb",
        "bg_alt": "#edf2f9",
        "well": "#e6ecf5",
        "border": "#cbd5e1",
        "grid_dot": "#cbd5e1",
        "text": "#1a202c",
        "text_sec": "#475569",
        "muted": "#64748b",
        "blue": "#2563eb",
        "cyan": "#0284c7",
        "deep_cyan": "#0369a1",
        "teal": "#0d9488",
        "indigo": "#64748b",
        "bar_bg": "#dce4f0",
        "dot1": "#94a3b8",
        "dot2": "#64748b",
        "dot3": "#0284c7",
        "pill_bg": "#e0f2fe",
        "pill_border": "#bae6fd",
        "shadow_opacity": "0.08",
    },
}

LANG_PALETTE: dict[str, list[str]] = {
    "dark": [
        "#7dcfff",  # bright cyan
        "#7aa2f7",  # tokyo blue
        "#2ac3de",  # electric cyan
        "#73daca",  # soft teal
        "#4d7cfe",  # royal blue
        "#449dab",  # muted cyan-teal
        "#9aa5ce",  # cool slate
        "#565f89",  # indigo slate
    ],
    "light": [
        "#0284c7",  # sky cyan
        "#2563eb",  # royal blue
        "#0891b2",  # deep cyan
        "#0d9488",  # teal
        "#1d4ed8",  # cobalt
        "#0e7490",  # slate cyan
        "#475569",  # cool slate
        "#94a3b8",  # mist slate
    ],
}

MONO = "'SF Mono', 'JetBrains Mono', 'Fira Code', ui-monospace, Menlo, Consolas, monospace"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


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
    # 1. Basic profile + contribution years + rolling last-12-month counts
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

    # Compute streaks (UTC date, forgiving today == 0 so morning doesn't zero streak)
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

    # Current streak walking back from today (or yesterday if today is still 0)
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

    # First contribution date overall
    first_contrib_date: dt.date | None = None
    for d, c in filtered_days:
        if c > 0:
            first_contrib_date = d
            break

    # 3. Public non-fork owned repositories: stars & language bytes (NO repo names queried!)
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
# Static SVGs (Hero, Terminal Card, Divider)
# ---------------------------------------------------------------------------
def render_hero(mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg width="900" height="176" viewBox="0 0 900 176" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="S A Herdev Anish - Software Developer">
  <defs>
    <linearGradient id="accent-bar-{mode}" x1="0" y1="0" x2="900" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['blue']}" />
      <stop offset="55%" stop-color="{t['cyan']}" />
      <stop offset="100%" stop-color="{t['teal']}" stop-opacity="0.3" />
    </linearGradient>
    <linearGradient id="glow-{mode}" x1="620" y1="0" x2="900" y2="176" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="0.0" />
      <stop offset="100%" stop-color="{t['cyan']}" stop-opacity="0.09" />
    </linearGradient>
    <pattern id="dots-{mode}" x="0" y="0" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="{t['grid_dot']}" opacity="0.55" />
    </pattern>
    <clipPath id="clip-hero-{mode}">
      <rect x="0.5" y="0.5" width="899" height="175" rx="14" />
    </clipPath>
  </defs>

  <g clip-path="url(#clip-hero-{mode})">
    <rect x="0.5" y="0.5" width="899" height="175" rx="14" fill="{t['bg']}" />
    <rect x="0" y="0" width="900" height="176" fill="url(#dots-{mode})" opacity="0.45" />
    <rect x="0" y="0" width="900" height="176" fill="url(#glow-{mode})" />

    <!-- Top accent hairline -->
    <rect x="0" y="0" width="900" height="3" fill="url(#accent-bar-{mode})" />

    <!-- Subtle terminal top chrome -->
    <rect x="0" y="3" width="900" height="32" fill="{t['bg_alt']}" opacity="0.72" />
    <line x1="0" y1="35" x2="900" y2="35" stroke="{t['border']}" stroke-width="1" />
    <circle cx="24" cy="19" r="5" fill="{t['dot1']}" />
    <circle cx="42" cy="19" r="5" fill="{t['dot2']}" />
    <circle cx="60" cy="19" r="5" fill="{t['dot3']}" />
    <text x="82" y="23" font-family="{MONO}" font-size="11.5" fill="{t['muted']}">~/anisherdev</text>

    <!-- Status pill on top right -->
    <rect x="742" y="9" width="136" height="20" rx="10" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1" />
    <circle cx="755" cy="19" r="3.5" fill="{t['teal']}">
      <animate attributeName="opacity" values="1;0.35;1" dur="2.6s" repeatCount="indefinite" />
    </circle>
    <text x="765" y="22.8" font-family="{MONO}" font-size="10.5" fill="{t['cyan']}">status: building</text>

    <!-- Subtle right-side geometric motif -->
    <g opacity="0.22" stroke="{t['cyan']}" stroke-width="1.3" fill="none">
      <path d="M775 76 L755 104 L775 132" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M838 76 L858 104 L838 132" stroke-linecap="round" stroke-linejoin="round" />
      <line x1="816" y1="70" x2="797" y2="138" stroke="{t['blue']}" stroke-linecap="round" />
    </g>
    <circle cx="726" cy="78" r="2.2" fill="{t['blue']}" opacity="0.35" />
    <circle cx="872" cy="142" r="2.5" fill="{t['cyan']}" opacity="0.35" />
    <circle cx="710" cy="134" r="1.8" fill="{t['teal']}" opacity="0.35" />

    <!-- Prompt line -->
    <text x="36" y="72" font-family="{MONO}" font-size="13" fill="{t['cyan']}">$ <tspan fill="{t['blue']}">whoami</tspan></text>

    <!-- Name + blinking cursor -->
    <text x="36" y="114" font-family="{SANS}" font-size="36" font-weight="700" letter-spacing="-0.8" fill="{t['text']}">S A Herdev Anish<tspan dx="6" font-family="{MONO}" font-size="30" font-weight="300" fill="{t['cyan']}">_<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.49;0.5;1" dur="1.15s" repeatCount="indefinite" /></tspan></text>

    <!-- Subtitle & mission -->
    <text x="36" y="146" font-family="{MONO}" font-size="13.5" fill="{t['text_sec']}"><tspan fill="{t['cyan']}" font-weight="600">Software Developer</tspan>  <tspan fill="{t['muted']}">//</tspan>  Engineering solutions that make life easy for everyone.</text>
  </g>

  <rect x="0.5" y="0.5" width="899" height="175" rx="14" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def render_terminal(mode: str) -> str:
    t = THEMES[mode]
    rows = [
        ("role", "Software Developer  ·  AI/ML, Full-Stack &amp; Cross-Platform"),
        ("mission", "Building practical, privacy-first tools that simplify everyday life"),
        ("focus", "LLMs &amp; RAG  ·  Intelligent Systems  ·  Automation  ·  Data"),
        ("education", "B.Tech (Hons.) CSE  ·  Minor in Fintech  ·  AIML  (RVU, Bangalore)"),
        ("beyond", "Co-founder, Poéthra Writer's Club  —  code by day, prose by night"),
        ("interests", "Clean architecture, resilient backends, and thoughtful UX"),
    ]

    row_svg = []
    y = 94
    for key, val in rows:
        row_svg.append(
            f'  <text x="34" y="{y}" font-family="{MONO}" font-size="12.5" fill="{t["blue"]}">{key}</text>'
            f'  <text x="128" y="{y}" font-family="{MONO}" font-size="12.5" fill="{t["muted"]}">:</text>'
            f'  <text x="148" y="{y}" font-family="{MONO}" font-size="12.5" fill="{t["text_sec"]}">{val}</text>'
        )
        y += 23

    return f'''<svg width="900" height="258" viewBox="0 0 900 258" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Terminal profile card">
  <defs>
    <clipPath id="clip-term-{mode}">
      <rect x="0.5" y="0.5" width="899" height="257" rx="12" />
    </clipPath>
  </defs>

  <g clip-path="url(#clip-term-{mode})">
    <rect x="0.5" y="0.5" width="899" height="257" rx="12" fill="{t['bg']}" />
    <rect x="0" y="0" width="900" height="34" fill="{t['bg_alt']}" />
    <line x1="0" y1="34" x2="900" y2="34" stroke="{t['border']}" stroke-width="1" />

    <circle cx="22" cy="17" r="4.5" fill="{t['dot1']}" />
    <circle cx="38" cy="17" r="4.5" fill="{t['dot2']}" />
    <circle cx="54" cy="17" r="4.5" fill="{t['dot3']}" />
    <text x="450" y="21" text-anchor="middle" font-family="{MONO}" font-size="11.5" fill="{t['muted']}">herdev@bangalore — zsh</text>

    <!-- Command -->
    <text x="34" y="64" font-family="{MONO}" font-size="12.8" fill="{t['cyan']}">$ <tspan fill="{t['text']}">cat</tspan> <tspan fill="{t['blue']}">profile.yml</tspan></text>

{chr(10).join(row_svg)}

    <!-- Closing prompt -->
    <text x="34" y="234" font-family="{MONO}" font-size="12.2" fill="{t['cyan']}">$ <tspan fill="{t['muted']}">open to collaborating on ambitious engineering problems</tspan><tspan dx="6" fill="{t['cyan']}">&#9610;<animate attributeName="opacity" values="0.95;0.95;0.08;0.08" keyTimes="0;0.49;0.5;1" dur="1.15s" repeatCount="indefinite" /></tspan></text>
  </g>

  <rect x="0.5" y="0.5" width="899" height="257" rx="12" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def render_divider(mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg width="900" height="12" viewBox="0 0 900 12" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="div-{mode}" x1="0" y1="6" x2="900" y2="6" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['blue']}" stop-opacity="0" />
      <stop offset="28%" stop-color="{t['blue']}" stop-opacity="0.55" />
      <stop offset="50%" stop-color="{t['cyan']}" stop-opacity="0.9" />
      <stop offset="72%" stop-color="{t['blue']}" stop-opacity="0.55" />
      <stop offset="100%" stop-color="{t['cyan']}" stop-opacity="0" />
    </linearGradient>
  </defs>
  <line x1="20" y1="6" x2="880" y2="6" stroke="url(#div-{mode})" stroke-width="1" />
  <rect x="447" y="3" width="6" height="6" rx="1" transform="rotate(45 450 6)" fill="{t['cyan']}" opacity="0.85" />
</svg>
'''


# ---------------------------------------------------------------------------
# Dynamic SVGs (Stats, Streak, Top Languages)
# ---------------------------------------------------------------------------
def render_stats_card(data: dict, mode: str) -> str:
    t = THEMES[mode]
    total_all = fmt_num(data["all_time_total"])
    total_yr = fmt_num(data["recent_total"])
    commits_combined = data["all_time_commits"] + data["all_time_private"]
    prs = fmt_num(data["all_time_prs"])
    issues = fmt_num(data["all_time_issues"])
    stars = fmt_num(data["total_stars"])
    repos = fmt_num(data["public_repos"])
    span = f"{data['created_year']} – {data['current_year']}"

    # Small clean 14x14 line icons (stroke-only, monochrome accent)
    items = [
        ("Contributions (12m)", total_yr, "M3 12h4l3-7 4 14 3-7h4", t["cyan"]),
        ("Contributions (All-Time)", total_all, "M4 17l5-5 4 4 7-8", t["blue"]),
        ("Total Commits", fmt_num(commits_combined), "M12 8v8m0-8a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm0 8a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", t["cyan"]),
        ("Pull Requests / Issues", f"{prs}  /  {issues}", "M6 3v12m0 0a3 3 0 1 0 0 6 3 3 0 0 0 0-6zm12-6v6m0-6a3 3 0 1 0-3-3m3 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", t["blue"]),
        ("Public Repos / Stars", f"{repos}  /  {stars}", "M12 3l2.7 5.5 6.1.9-4.4 4.3 1 6-5.4-2.8-5.4 2.8 1-6L3.2 9.4l6.1-.9L12 3z", t["teal"]),
    ]

    row_lines = []
    y = 74
    for label, value, icon_path, color in items:
        row_lines.append(
            f'  <g transform="translate(24, {y - 11}) scale(0.58)">'
            f'<path d="{icon_path}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />'
            f'</g>'
            f'  <text x="46" y="{y}" font-family="{MONO}" font-size="12" fill="{t["text_sec"]}">{escape(label)}</text>'
            f'  <text x="416" y="{y}" text-anchor="end" font-family="{MONO}" font-size="12.8" font-weight="600" fill="{t["text"]}">{escape(value)}</text>'
        )
        y += 28

    return f'''<svg width="440" height="206" viewBox="0 0 440 206" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Stats">
  <defs>
    <clipPath id="clip-stats-{mode}">
      <rect x="0.5" y="0.5" width="439" height="205" rx="12" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-stats-{mode})">
    <rect x="0.5" y="0.5" width="439" height="205" rx="12" fill="{t['bg']}" />
    <rect x="0" y="0" width="440" height="38" fill="{t['bg_alt']}" />
    <line x1="0" y1="38" x2="440" y2="38" stroke="{t['border']}" stroke-width="1" />

    <text x="24" y="23.5" font-family="{MONO}" font-size="12.2" font-weight="600" fill="{t['cyan']}">// <tspan fill="{t['text']}">github.stats</tspan></text>
    <text x="416" y="23.5" text-anchor="end" font-family="{MONO}" font-size="11" fill="{t['muted']}">{escape(span)}</text>

{chr(10).join(row_lines)}
  </g>
  <rect x="0.5" y="0.5" width="439" height="205" rx="12" stroke="{t['border']}" stroke-width="1" />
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

    # Circular ring progress (ratio of current streak to longest streak, min visual 12%)
    radius = 37
    circ = 2 * math.pi * radius
    ratio = 0.0
    if data["streak_longest"] > 0:
        ratio = min(1.0, max(0.10 if data["streak_current"] > 0 else 0.0, data["streak_current"] / data["streak_longest"]))
    dash_offset = circ * (1 - ratio)

    return f'''<svg width="440" height="206" viewBox="0 0 440 206" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Contribution Streak Stats">
  <defs>
    <linearGradient id="ring-{mode}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['blue']}" />
      <stop offset="100%" stop-color="{t['cyan']}" />
    </linearGradient>
    <clipPath id="clip-streak-{mode}">
      <rect x="0.5" y="0.5" width="439" height="205" rx="12" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-streak-{mode})">
    <rect x="0.5" y="0.5" width="439" height="205" rx="12" fill="{t['bg']}" />
    <rect x="0" y="0" width="440" height="38" fill="{t['bg_alt']}" />
    <line x1="0" y1="38" x2="440" y2="38" stroke="{t['border']}" stroke-width="1" />

    <text x="24" y="23.5" font-family="{MONO}" font-size="12.2" font-weight="600" fill="{t['cyan']}">// <tspan fill="{t['text']}">contribution.streak</tspan></text>
    <circle cx="364" cy="19" r="3.3" fill="{status_color}">
      <animate attributeName="opacity" values="1;0.35;1" dur="2.6s" repeatCount="indefinite" />
    </circle>
    <text x="373" y="23" font-family="{MONO}" font-size="11" fill="{status_color}">{status_label}</text>

    <!-- Vertical column dividers -->
    <line x1="146" y1="60" x2="146" y2="180" stroke="{t['border']}" stroke-width="1" />
    <line x1="294" y1="60" x2="294" y2="180" stroke="{t['border']}" stroke-width="1" />

    <!-- Left: Total Contributions -->
    <text x="73" y="106" text-anchor="middle" font-family="{SANS}" font-size="27" font-weight="700" fill="{t['text']}">{escape(total_all)}</text>
    <text x="73" y="130" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="600" fill="{t['blue']}">TOTAL</text>
    <text x="73" y="146" text-anchor="middle" font-family="{MONO}" font-size="9.8" fill="{t['muted']}">{escape(first_range)}</text>

    <!-- Center: Current Streak with ring -->
    <circle cx="220" cy="100" r="{radius}" stroke="{t['bar_bg']}" stroke-width="5.5" fill="none" />
    <circle cx="220" cy="100" r="{radius}" stroke="url(#ring-{mode})" stroke-width="5.5" fill="none"
            stroke-linecap="round"
            stroke-dasharray="{circ:.2f}"
            stroke-dashoffset="{dash_offset:.2f}"
            transform="rotate(-90 220 100)" />
    <text x="220" y="108" text-anchor="middle" font-family="{SANS}" font-size="26" font-weight="700" fill="{t['cyan']}">{escape(cur)}</text>
    <text x="220" y="156" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="600" fill="{t['cyan']}">CURRENT</text>
    <text x="220" y="172" text-anchor="middle" font-family="{MONO}" font-size="9.5" fill="{t['muted']}">{escape(cur_range)}</text>

    <!-- Right: Longest Streak -->
    <text x="367" y="106" text-anchor="middle" font-family="{SANS}" font-size="27" font-weight="700" fill="{t['text']}">{escape(lng)}</text>
    <text x="367" y="130" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="600" fill="{t['blue']}">LONGEST</text>
    <text x="367" y="146" text-anchor="middle" font-family="{MONO}" font-size="9.5" fill="{t['muted']}">{escape(lng_range)}</text>
  </g>
  <rect x="0.5" y="0.5" width="439" height="205" rx="12" stroke="{t['border']}" stroke-width="1" />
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
    # Build bar segments across 852px (x=24 to x=876)
    bar_x = 24
    bar_w = 852
    bar_y = 58
    bar_h = 12

    bar_rects = []
    cur_x = float(bar_x)
    for idx, (name, b) in enumerate(top):
        frac = b / (shown_bytes or 1)
        seg_w = frac * bar_w
        if idx == len(top) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        bar_rects.append(
            f'    <rect x="{cur_x:.2f}" y="{bar_y}" width="{max(seg_w, 0):.2f}" height="{bar_h}" fill="{palette[idx % len(palette)]}" />'
        )
        cur_x += seg_w

    # 4-column x 2-row legend grid
    legend = []
    col_w = 213
    for idx, (name, b) in enumerate(top):
        col = idx % 4
        row = idx // 4
        x = 24 + col * col_w
        y = 104 + row * 38
        pct = (b / total_bytes) * 100
        color = palette[idx % len(palette)]
        legend.append(
            f'    <circle cx="{x + 5}" cy="{y - 4}" r="4.5" fill="{color}" />'
            f'    <text x="{x + 17}" y="{y}" font-family="{SANS}" font-size="13" font-weight="600" fill="{t["text"]}">{escape(name)}</text>'
            f'    <text x="{x + 17}" y="{y + 16}" font-family="{MONO}" font-size="11" fill="{t["muted"]}">{pct:.1f}%  ·  {escape(fmt_bytes(b))}</text>'
        )

    subtitle = f"public repos  ·  {fmt_bytes(total_bytes)} indexed"
    return f'''<svg width="900" height="176" viewBox="0 0 900 176" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Top Languages">
  <defs>
    <clipPath id="clip-lang-{mode}">
      <rect x="0.5" y="0.5" width="899" height="175" rx="12" />
    </clipPath>
    <clipPath id="clip-bar-{mode}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" />
    </clipPath>
  </defs>
  <g clip-path="url(#clip-lang-{mode})">
    <rect x="0.5" y="0.5" width="899" height="175" rx="12" fill="{t['bg']}" />
    <rect x="0" y="0" width="900" height="38" fill="{t['bg_alt']}" />
    <line x1="0" y1="38" x2="900" y2="38" stroke="{t['border']}" stroke-width="1" />

    <text x="24" y="23.5" font-family="{MONO}" font-size="12.2" font-weight="600" fill="{t['cyan']}">// <tspan fill="{t['text']}">top.languages</tspan></text>
    <text x="876" y="23.5" text-anchor="end" font-family="{MONO}" font-size="11" fill="{t['muted']}">{escape(subtitle)}</text>

    <!-- Stacked progress bar -->
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="{t['bar_bg']}" />
    <g clip-path="url(#clip-bar-{mode})">
{chr(10).join(bar_rects)}
    </g>

    <!-- Legend grid -->
{chr(10).join(legend)}
  </g>
  <rect x="0.5" y="0.5" width="899" height="175" rx="12" stroke="{t['border']}" stroke-width="1" />
</svg>
'''


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    # Always write static custom SVGs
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
