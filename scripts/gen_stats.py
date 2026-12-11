#!/usr/bin/env python3
"""Render gruvbox stats, languages and activity cards for the profile README.

Runs in GitHub Actions with the repo's GITHUB_TOKEN, so it only sees public data.
Writes assets/contrib.svg, assets/stats.svg, assets/langs.svg and assets/activity.svg.
Usage: python scripts/gen_stats.py            (live data from the GitHub API)
       python scripts/gen_stats.py --sample   (made-up data, for previewing the look)
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

BG, PANE, BORDER = "#282828", "#1d2021", "#504945"
FG, MUTED, DIM = "#ebdbb2", "#a89984", "#3c3836"
YELLOW, ORANGE, GREEN, AQUA, BLUE, PURPLE, RED = (
    "#fabd2f", "#fe8019", "#b8bb26", "#8ec07c", "#83a598", "#d3869b", "#fb4934")
LANG_COLORS = [ORANGE, YELLOW, BLUE, AQUA, GREEN, PURPLE, RED]
HIDDEN_LANGS = {"Java"}  # languages left off the langs card
# Contribution calendar colours follow the season (northern hemisphere).
SEASONS = {
    "winter": [DIM, "#076678", "#458588", "#83a598", "#ebdbb2"],  # Dec-Feb: blues up to snow
    "spring": [DIM, "#5a5c1e", "#79740e", "#98971a", "#b8bb26"],  # Mar-May: greens
    "summer": [DIM, "#b57614", "#d79921", "#fabd2f", "#ebdbb2"],  # Jun-Aug: yellows
    "fall":   [DIM, "#af3a03", "#d65d0e", "#fe8019", "#fabd2f"],  # Sep-Nov: orange to yellow
}
CONTRIB_MODE = "today"  # "today": whole calendar in today's season; "per-day": each day in its own season


def season_of(day):
    return ("winter", "winter", "spring", "spring", "spring", "summer",
            "summer", "summer", "fall", "fall", "fall", "winter")[day.month - 1]
FONT = "'JetBrains Mono','Fira Code',Consolas,'DejaVu Sans Mono',monospace"
OUT = os.environ.get("OUT_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY], first: 1) { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
      }
    }
  }
}
"""


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats-cards"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(f"GraphQL errors: {data['errors']}")
    u = data["data"]["user"]
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name in HIDDEN_LANGS:
                continue
            langs[name] = langs.get(name, 0) + e["size"]
    return {
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "contributed": u["repositoriesContributedTo"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "year_total": cc["contributionCalendar"]["totalContributions"],
        "langs": langs,
        "days": [(d["date"], d["contributionCount"]) for d in days],
        "year": [(d["date"], d["contributionCount"]) for d in days],
    }


def sample():
    import random
    rnd = random.Random(7)
    today = dt.date(2026, 12, 11)
    start = today - dt.timedelta(days=today.weekday() + 1 + 52 * 7)
    year = []
    for i in range((today - start).days + 1):
        day = start + dt.timedelta(days=i)
        busy = 0.45 if day.month in (6, 7, 8, 9, 10, 11) else 0.04
        c = rnd.choice([1, 2, 3, 4, 6, 9, 14]) if rnd.random() < busy else 0
        year.append((day.isoformat(), c))
    counts = [0, 3, 5, 2, 0, 8, 6, 1, 0, 4, 9, 7, 2, 0, 5, 11, 6, 3, 0, 2, 7, 10, 4, 1, 0, 6, 12, 8, 5, 9]
    days = [((today - dt.timedelta(days=29 - i)).isoformat(), c) for i, c in enumerate(counts)]
    return {"stars": 32, "commits": 412, "prs": 18, "issues": 6, "contributed": 4, "repos": 1,
            "langs": {"C": 61000, "HTML": 21000, "JavaScript": 12000, "CSS": 6000},
            "days": days, "year": year, "year_total": sum(c for _, c in year)}


def pane(w, h, title, inner):
    tw = 14 + 7.4 * len(title)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{escape(title)}">'
            f'<rect x="1" y="9" width="{w - 2}" height="{h - 10}" rx="4" fill="{PANE}" stroke="{BORDER}"/>'
            f'<rect x="14" y="1" width="{tw:.0f}" height="16" fill="{BG}"/>'
            f'<text x="20" y="13" font-family="{FONT}" font-size="12" font-weight="700" fill="{YELLOW}">'
            f'{escape(title)}</text>{inner}</svg>\n')


def text(x, y, s, fill=FG, size=13, weight="400", anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>')


def stats_card(d):
    rows = [("stars", d["stars"]), ("commits, last year", d["commits"]), ("pull requests", d["prs"]),
            ("issues", d["issues"]), ("contributed to", d["contributed"]), ("public repos", d["repos"])]
    inner = ""
    for i, (label, val) in enumerate(rows):
        y = 44 + i * 23
        inner += text(20, y, ">", GREEN, weight="700") + text(36, y, label) + \
            text(400, y, f"{val:,}", ORANGE, weight="700", anchor="end")
    return pane(420, 190, "3: stats", inner)


def langs_card(d):
    total = sum(d["langs"].values()) or 1
    top = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:6]
    inner, x = "", 20.0
    width = 380
    inner += f'<clipPath id="bar"><rect x="20" y="36" width="{width}" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">'
    inner += f'<rect x="20" y="36" width="{width}" height="10" fill="{DIM}"/>'
    for i, (_, size) in enumerate(top):
        w = width * size / total
        inner += f'<rect x="{x:.1f}" y="36" width="{w:.1f}" height="10" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>'
        x += w
    inner += "</g>"
    if not top:
        inner += text(20, 80, "no public code yet", MUTED)
    for i, (name, size) in enumerate(top):
        col, row = i % 2, i // 2
        cx, cy = 20 + col * 195, 76 + row * 30
        inner += f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>'
        inner += text(cx + 18, cy, name) + text(cx + 180, cy, f"{100 * size / total:.1f}%", MUTED, 12, anchor="end")
    return pane(420, 190, "4: langs", inner)


def activity_card(d):
    days = d["days"][-30:]
    w, h = 860, 210
    left, right, top, bottom = 44, 20, 46, 40
    cw, ch = w - left - right, h - top - bottom
    peak = max([c for _, c in days] + [1])
    step = cw / max(len(days) - 1, 1)
    pts = [(left + i * step, top + ch - ch * c / peak) for i, (_, c) in enumerate(days)]
    inner = ""
    for frac in (0, 0.5, 1):
        y = top + ch - ch * frac
        inner += f'<line x1="{left}" x2="{w - right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{DIM}" stroke-dasharray="3 4"/>'
        inner += text(left - 8, y + 4, round(peak * frac), MUTED, 11, anchor="end")
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{left},{top + ch} {line} {left + cw:.1f},{top + ch}"
    inner += f'<polygon points="{area}" fill="{YELLOW}" fill-opacity="0.15"/>'
    inner += f'<polyline points="{line}" fill="none" stroke="{YELLOW}" stroke-width="2.5" stroke-linejoin="round"/>'
    for x, y in pts:
        inner += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{ORANGE}"/>'
    for i in range(0, len(days), 5):
        label = dt.date.fromisoformat(days[i][0]).strftime("%b %d")
        inner += text(left + i * step, h - 14, label, MUTED, 11, anchor="middle")
    inner += text(w - right - 4, 32, f"{d['year_total']:,} contributions in the last year", MUTED, 11, anchor="end")
    return pane(w, h, "5: activity (30 days)", inner)


def contrib_card(d, mode=None, season=None):
    mode = mode or CONTRIB_MODE
    year = d["year"]
    season = season or season_of(dt.date.fromisoformat(year[-1][0]))
    nonzero = sorted(c for _, c in year if c)
    def level(c):
        if not c:
            return 0
        for lvl, q in ((1, 0.25), (2, 0.5), (3, 0.75)):
            if c <= nonzero[int(q * (len(nonzero) - 1))]:
                return lvl
        return 4
    w, h = 860, 200
    x0, y0, step, cell = 52, 60, 14.6, 11
    first = dt.date.fromisoformat(year[0][0])
    offset = (first.weekday() + 1) % 7  # rows start on Sunday, like GitHub
    inner = text(w - 20, 36, f"{d['year_total']:,} contributions in the last year", MUTED, 12, anchor="end")
    inner += text(20, 36, "anas@sfu:~$ git log --since=1.year", MUTED, 12)
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        inner += text(x0 - 8, y0 + r * step + 9, name, MUTED, 10, anchor="end")
    last_month = None
    for i, (date, c) in enumerate(year):
        day = dt.date.fromisoformat(date)
        col, row = divmod(i + offset, 7)
        x, y = x0 + col * step, y0 + row * step
        if row == 0 or i == 0:
            if day.month != last_month and day.day <= 7 + (i == 0) * 31 and col < 52:
                inner += text(x, y0 - 8, day.strftime("%b"), MUTED, 10)
                last_month = day.month
        colors = SEASONS[season_of(day) if mode == "per-day" else season]
        tip = f"<title>{c} on {day.strftime('%b %d')}</title>"
        inner += f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2" fill="{colors[level(c)]}">{tip}</rect>'
    lx = w - 20 - 5 * step - 34
    if mode == "per-day":
        x = 20
        for name in SEASONS:
            inner += text(x, h - 20, name, MUTED, 10)
            x += 7 * len(name) + 6
            for lv in range(1, 5):
                inner += f'<rect x="{x:.1f}" y="{h - 29}" width="{cell}" height="{cell}" rx="2" fill="{SEASONS[name][lv]}"/>'
                x += step
            x += 14
    else:
        inner += text(20, h - 20, f"season: {season}", MUTED, 10)
        inner += text(lx - 8, h - 20, "less", MUTED, 10, anchor="end")
        for lv in range(5):
            inner += f'<rect x="{lx + lv * step:.1f}" y="{h - 29}" width="{cell}" height="{cell}" rx="2" fill="{SEASONS[season][lv]}"/>'
        inner += text(lx + 5 * step + 2, h - 20, "more", MUTED, 10)
    return pane(w, h, "contributions", inner)


def main():
    if "--sample" in sys.argv:
        d = sample()
    else:
        d = fetch(os.environ.get("GH_USER", "AnasHassar"), os.environ["GITHUB_TOKEN"])
    os.makedirs(OUT, exist_ok=True)
    if "--all-styles" in sys.argv:
        previews = {f"contrib-{n}.svg": contrib_card(d, "today", n) for n in SEASONS}
        previews["contrib-per-day.svg"] = contrib_card(d, "per-day")
        for name, svg in previews.items():
            with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
                f.write(svg)
    for name, svg in (("contrib.svg", contrib_card(d)), ("stats.svg", stats_card(d)), ("langs.svg", langs_card(d)), ("activity.svg", activity_card(d))):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote", name)


if __name__ == "__main__":
    main()
