#!/usr/bin/env python3
"""Build self-hosted SVG profile cards using GitHub's API."""
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

LOGIN = "Natzxdev"
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = Path("profile")
OUT.mkdir(exist_ok=True)

BG = "#071A30"
PANEL = "#0B2542"
PANEL_2 = "#0E3157"
STROKE = "#1A4772"
WHITE = "#EDF6FF"
MUTED = "#91AFCB"
BLUE = "#55AEFF"
PALETTE = ["#153B60", "#1D5A8D", "#2879B8", "#3D9BE0", "#83C9FF"]

def get_json(url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {TOKEN}",
        "User-Agent": "Natzxdev-Profile-Dashboard",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)

def svg_shell(width, height, title, subtitle):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{escape(title)}">'
        f'<defs><linearGradient id="top" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="#0D3D70"/><stop offset="1" stop-color="#0B2542"/>'
        f'</linearGradient></defs>'
        f'<rect width="{width}" height="{height}" rx="22" fill="{BG}" stroke="{STROKE}"/>'
        f'<path d="M22 0H{width-22}Q{width} 0 {width} 22V66H0V22Q0 0 22 0Z" fill="url(#top)" opacity=".72"/>'
        f'<text x="28" y="35" fill="{WHITE}" font-size="19" font-weight="700">{escape(title)}</text>'
        f'<text x="28" y="54" fill="{MUTED}" font-size="11">{escape(subtitle)}</text>'
    )

def stats_svg(user, repos):
    # Aggregate stars/forks from all public owner repositories returned by the API.
    stars = sum(repo.get("stargazers_count", 0) for repo in repos)
    forks = sum(repo.get("forks_count", 0) for repo in repos)
    values = [
        ("PUBLIC REPOSITORIES", user.get("public_repos", len(repos))),
        ("TOTAL STARS", stars),
        ("TOTAL FORKS", forks),
        ("FOLLOWERS", user.get("followers", 0)),
    ]
    width, height = 760, 278
    parts = [svg_shell(width, height, "GitHub Overview", "A snapshot of public profile activity")]
    card_w, card_h = 340, 82
    positions = [(28, 82), (392, 82), (28, 178), (392, 178)]
    for (label, value), (x, y) in zip(values, positions):
        parts.append(
            f'<rect x="{x}" y="{y}" width="{card_w}" height="{card_h}" rx="15" '
            f'fill="{PANEL}" stroke="{STROKE}"/>'
            f'<rect x="{x+16}" y="{y+18}" width="4" height="46" rx="2" fill="{BLUE}"/>'
            f'<text x="{x+32}" y="{y+30}" fill="{MUTED}" font-size="11" font-weight="600" letter-spacing=".7">{escape(label)}</text>'
            f'<text x="{x+32}" y="{y+61}" fill="{WHITE}" font-size="27" font-weight="700">{int(value):,}</text>'
        )
    return "".join(parts) + "</svg>"

def languages_svg(repos):
    totals = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        try:
            language_data = get_json(repo["languages_url"])
        except Exception:
            continue
        for language, bytes_count in language_data.items():
            totals[language] = totals.get(language, 0) + bytes_count

    ranked = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:6]
    total = sum(count for _, count in ranked)
    width, height = 760, 222
    parts = [svg_shell(width, height, "Most Used Languages", "Based on language bytes across public repositories")]
    if total <= 0:
        parts.append(f'<text x="28" y="126" fill="{MUTED}" font-size="14">No public language data available.</text>')
    else:
        x, bar_y, bar_width = 28.0, 88, 704.0
        for index, (language, count) in enumerate(ranked):
            segment = bar_width * count / total
            parts.append(f'<rect x="{x:.2f}" y="{bar_y}" width="{segment:.2f}" height="13" rx="6" fill="{PALETTE[index % len(PALETTE)]}"/>')
            x += segment
        for index, (language, count) in enumerate(ranked):
            col, row = index % 3, index // 3
            lx, ly = 32 + col * 238, 139 + row * 34
            percent = count * 100 / total
            parts.append(
                f'<circle cx="{lx}" cy="{ly-4}" r="5" fill="{PALETTE[index % len(PALETTE)]}"/>'
                f'<text x="{lx+13}" y="{ly}" fill="{WHITE}" font-size="12">{escape(language)}</text>'
                f'<text x="{lx+210}" y="{ly}" fill="{MUTED}" font-size="11" text-anchor="end">{percent:.1f}%</text>'
            )
    return "".join(parts) + "</svg>"

def contributions_svg(calendar):
    weeks = calendar["weeks"][-53:]
    # Compact 53-column heatmap with weekday labels and month markers.
    width, height = 920, 206
    cell, gap = 11, 4
    left, top = 38, 78
    parts = [svg_shell(width, height, "Contribution Activity", f'{calendar["totalContributions"]:,} contributions over the last year')]
    parts.append('<text x="12" y="91" fill="#91AFCB" font-size="9">Mon</text>')
    parts.append('<text x="12" y="121" fill="#91AFCB" font-size="9">Wed</text>')
    parts.append('<text x="12" y="151" fill="#91AFCB" font-size="9">Fri</text>')
    last_month = None
    for week_index, week in enumerate(weeks):
        if not week["contributionDays"]:
            continue
        month_key = week["contributionDays"][0]["date"][:7]
        if month_key != last_month:
            month_label = datetime.strptime(month_key, "%Y-%m").strftime("%b")
            parts.append(f'<text x="{left + week_index*(cell+gap)}" y="72" fill="{MUTED}" font-size="10">{month_label}</text>')
            last_month = month_key
        for day in week["contributionDays"]:
            count = day["contributionCount"]
            level = 0 if count == 0 else 1 if count <= 2 else 2 if count <= 5 else 3 if count <= 9 else 4
            x = left + week_index * (cell + gap)
            y = top + int(day["weekday"]) * (cell + gap)
            label = escape(f'{day["date"]}: {count} contributions')
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" '
                f'fill="{PALETTE[level]}"><title>{label}</title></rect>'
            )
    parts.append('<text x="38" y="190" fill="#91AFCB" font-size="10">Less</text>')
    for index, color in enumerate(PALETTE):
        parts.append(f'<rect x="{78+index*18}" y="179" width="11" height="11" rx="3" fill="{color}"/>')
    parts.append('<text x="178" y="190" fill="#91AFCB" font-size="10">More</text>')
    return "".join(parts) + "</svg>"

def main():
    user = get_json(f"https://api.github.com/users/{LOGIN}")
    repos = get_json(f"https://api.github.com/users/{LOGIN}/repos?per_page=100&type=owner&sort=updated")
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=365)).strftime("%Y-%m-%dT00:00:00Z")
    end = now.strftime("%Y-%m-%dT23:59:59Z")
    gql = (
        'query { user(login: "' + LOGIN + '") { contributionsCollection(from: "' + start +
        '", to: "' + end + '") { contributionCalendar { totalContributions weeks { '
        'contributionDays { contributionCount date weekday } } } } } }'
    )
    result = get_json("https://api.github.com/graphql", {"query": gql})
    if result.get("errors"):
        raise RuntimeError("GraphQL request failed: " + str(result["errors"]))
    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]

    (OUT / "stats.svg").write_text(stats_svg(user, repos), encoding="utf-8")
    (OUT / "languages.svg").write_text(languages_svg(repos), encoding="utf-8")
    (OUT / "contributions.svg").write_text(contributions_svg(calendar), encoding="utf-8")
    print("Profile dashboard generated successfully.")

if __name__ == "__main__":
    main()
