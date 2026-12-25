"""Build two matching profile cards from public GitHub data, using only stdlib."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


OUT = Path(__file__).resolve().parents[1] / "profile"
USER = os.getenv("GITHUB_REPOSITORY_OWNER", "tada-zako")
THEMES = {
    # background, outline, heading, text, icon
    "":      ("#faf9ff", "#dad8f3", "#60569e", "#484361", "#8a81cd"),
    "-dark": ("#191929", "#393957", "#c8c2ff", "#dddff5", "#a79ee7"),
}
PALETTE = ("#858cdd", "#ed9db8", "#76c7c5", "#bb92db", "#efb674", "#8fbbea")


def api(path, **params):
    url = "https://api.github.com/" + path
    if params:
        url += "?" + urlencode(params)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-cards"}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    with urlopen(Request(url, headers=headers), timeout=25) as response:
        return json.load(response)


def count(kind, query):
    result = api(f"search/{kind}", q=f"author:{USER} is:public {query}", per_page=1)
    if result["incomplete_results"]:
        raise RuntimeError("GitHub returned partial search results")
    return result["total_count"]


def fetch():
    since = datetime.now(timezone.utc).date() - timedelta(days=365)
    activity = [
        ("Commits · 365 days", count("commits", f"author-date:>{since}")),
        ("Pull requests", count("issues", "is:pr")),
        ("Issues", count("issues", "is:issue")),
    ]
    sizes = Counter()
    page = 1
    total = 0
    while True:
        repos = api(f"users/{USER}/repos", type="owner", per_page=100, page=page)
        for repo in repos:
            if repo["private"]:
                continue
            total += 1
            if not repo["fork"] and repo["language"]:
                sizes.update(api(f'repos/{repo["full_name"]}/languages'))
        if len(repos) < 100:
            break
        page += 1
    activity.append(("Public repositories", total))
    if not sizes:
        raise RuntimeError("No language data available")
    return activity, sizes.most_common(6)


def card(title, body, colors):
    bg, border, heading, text, icon = colors
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="342" height="186" viewBox="-5 -4 342 186" role="img">
  <title>{title}</title>
  <rect x=".5" y=".5" width="331" height="177" rx="16" fill="{bg}" stroke="{border}"/>
  <g font-family="Segoe UI, Ubuntu, sans-serif" font-size="13" fill="{text}" color="{icon}">
    <text x="22" y="33" font-size="17" font-weight="600" fill="{heading}">{title}</text>
    <path fill="{icon}" d="M301 16Q302 25 309 26Q302 27 301 36Q300 27 293 26Q300 25 301 16Z"/>
    <circle cx="311" cy="18" r="2" fill="#e89eba"/>
    {body}
  </g>
</svg>
"""


def stats_rows(activity):
    icons = [
        "M1 8H5M11 8H15M11 8a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
        "M3 5v6m5-8h3q2 0 2 2v6M10 1 8 3l2 2M5 3a2 2 0 1 1-4 0 2 2 0 1 1 4 0M5 13a2 2 0 1 1-4 0 2 2 0 1 1 4 0M15 13a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
        "M14.5 8a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0M8 7.5v1",
        "M2 13V3q0-2 2-2h10v14H4a2 2 0 0 1 0-4h10M6 1v10",
    ]
    rows = []
    for i, (label, value) in enumerate(activity):
        rows.append(f"""<g transform="translate(22 {55+i*27})">
      <path d="{icons[i]}" stroke="currentColor" fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      <text x="26" y="13">{label}</text>
      <text x="288" y="13" text-anchor="end" font-weight="600">{value:,}</text>
    </g>""")
    return "\n    ".join(rows)


def language_rows(languages):
    total = sum(size for _, size in languages)
    rows = ['<clipPath id="bar"><rect x="22" y="54" width="288" height="10" rx="5"/></clipPath>']
    x = 22
    for i, (name, size) in enumerate(languages):
        share = size / total
        color = PALETTE[i]
        rows.append(f'<rect clip-path="url(#bar)" x="{x:.3f}" y="54" width="{288*share:.3f}" height="10" fill="{color}"/>')
        x += 288 * share
        rows.append(f"""<g transform="translate({22 + (i//3)*156} {92 + (i%3)*29})">
      <circle cx="4" cy="-4" r="4" fill="{color}"/>
      <text x="15" font-size="12">{escape(name)}</text>
      <text x="132" text-anchor="end" font-size="12">{share:.2%}</text>
    </g>""")
    return "\n    ".join(rows)


if __name__ == "__main__":
    # Complete both queries before replacing the last successful snapshots.
    activity, languages = fetch()
    for suffix, colors in THEMES.items():
        for name, title, body in [
            ("stats", "GitHub Activity", stats_rows(activity)),
            ("top-langs", "Top Languages", language_rows(languages)),
        ]:
            (OUT / f"{name}{suffix}.svg").write_text(card(title, body, colors), encoding="utf-8", newline="\n")
