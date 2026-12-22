"""Render a small language strip from code bytes in original public repositories."""
from collections import Counter
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OWNER = "Arkhan-Athaya"
ACCENTS = ["#F58459", "#817BCE", "#42958C", "#CD678B", "#C4903D", "#74869D"]


def get_json(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Arkhan-Athaya-profile"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request("https://api.github.com/" + path, headers=headers)
    with urlopen(req, timeout=20) as response:
        return json.load(response)


def languages():
    totals = Counter()
    updated = []
    for page in range(1, 21):
        repos = get_json(f"users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        if not isinstance(repos, list):
            raise ValueError("Unexpected repository data")
        for repo in repos:
            if repo["private"] or repo["fork"] or repo["owner"]["login"].lower() != OWNER.lower():
                continue
            if repo["name"].lower() == OWNER.lower():
                continue
            if repo.get("pushed_at"):
                updated.append((repo["pushed_at"], repo["name"]))
            if not repo["size"]:
                continue
            counts = get_json(f"repos/{OWNER}/{quote(repo['name'], safe='')}/languages")
            if not isinstance(counts, dict) or any(type(v) is not int or v < 0 for v in counts.values()):
                raise ValueError("Unexpected language data")
            totals.update(counts)
        if len(repos) < 100:
            return totals, sorted(updated, reverse=True)[:4]
    raise RuntimeError("Too many pages to produce a complete snapshot")


def snapshot(counts, recent):
    total = sum(counts.values())
    data = sorted(((k, n) for k, n in counts.items() if n), key=lambda pair: (-pair[1], pair[0]))
    if len(data) > 6:
        data = data[:5] + [("Other", sum(n for _, n in data[5:]))]
    bar, legend = [], []
    left = 0
    for i, (label, n) in enumerate(data):
        pct = n * 100 / total
        perc = f"{pct:.1f}%" if pct >= 0.05 else "&lt;0.1%"
        legend.append(f"{escape(label)} {perc}")
        right = left + n * 1000 / total
        bar.append(f'<rect x="{left:.4f}" width="{right-left:.4f}" height="12" fill="{ACCENTS[i]}"/>')
        left = right
    caption = " · ".join(legend) or "No public code yet"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="12" viewBox="0 0 1000 12">
<title>{caption}</title>
<defs><pattern id="gaps" width="10" height="12" patternUnits="userSpaceOnUse"><rect width="9" height="12" fill="white"/></pattern><mask id="pixels"><rect width="1000" height="12" fill="url(#gaps)"/></mask></defs>
<g mask="url(#pixels)">{''.join(bar)}</g>
</svg>
"""
    rows = []
    for date, name in recent:
        url = f"https://github.com/{OWNER}/{quote(name, safe='')}"
        label = escape(name).replace("_", "&#95;")
        rows.append(f"- [{label}]({url}) · {date[:10]}")
    pushes = "\n".join(rows)
    legend_text = " · ".join(part.replace(" ", "&nbsp;") for part in legend)
    footer = f'''[**Repositories**](https://github.com/{OWNER}?tab=repositories) · {legend_text}

<img src="./assets/public-code.svg" width="100%" alt="Code by language in my public repositories">

<details>
<summary>Recent project updates</summary>

{pushes or "No public updates yet."}

<sub>Push dates are in UTC. Languages are measured by code size. Forks and this profile are excluded. [Daily workflow](https://github.com/{OWNER}/{OWNER}/actions/workflows/refresh-public-profile.yml)</sub>

</details>'''
    return svg, footer


def refresh(counts, recent):
    path = ROOT / "README.md"
    readme = path.read_text(encoding="utf-8")
    start, end = "<!-- public-projects:start -->", "<!-- public-projects:end -->"
    if readme.count(start) != 1 or readme.count(end) != 1 or readme.index(start) >= readme.index(end):
        raise ValueError("Expected exactly one set of ordered profile markers")
    svg, footer = snapshot(counts, recent)
    updated = readme.split(start)[0] + start + "\n\n" + footer + "\n\n" + end + readme.split(end)[1]
    (ROOT / "assets/public-code.svg").write_text(svg, encoding="utf-8")
    path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    refresh(*languages())
