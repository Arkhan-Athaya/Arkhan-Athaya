"""Refresh public-only GitHub data. No user secrets or private repository queries."""
import html
import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import quote

USER = "Arkhan-Athaya"
ROOT = Path(__file__).resolve().parent.parent
TOKEN = os.environ.get("GITHUB_TOKEN", "")
COLORS = {"Rust": "#d79970", "Python": "#7fb8d0", "C": "#a7adc5", "C++": "#bc8ebe", "JavaScript": "#e9c878", "TypeScript": "#7f9fdc", "HTML": "#c7947e", "CSS": "#9d8cd1", "Svelte": "#ea9465", "Shell": "#91c9a6"}

def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "od1c-public-profile", "X-GitHub-Api-Version": "2022-11-28"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    request = urllib.request.Request("https://api.github.com/" + path, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

def esc(s):
    return html.escape(str(s), quote=True)

repos = []
for page in range(1, 21):
    batch = api(f"users/{USER}/repos?type=owner&sort=pushed&per_page=100&page={page}")
    if not isinstance(batch, list):
        raise ValueError("Unexpected repository response")
    repos.extend(r for r in batch if not r.get("private", True) and not r.get("fork", False) and r.get("owner", {}).get("login", "").casefold() == USER.casefold() and r.get("name", "").casefold() != USER.casefold())
    if len(batch) < 100:
        break
else:
    raise ValueError("Repository pagination limit reached; not writing partial data")
repos.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
languages = Counter()
for r in repos:
    name = r["name"]
    raw = api(f"repos/{USER}/{quote(name, safe='')}/languages")
    if not isinstance(raw, dict) or any(not isinstance(v, int) or v < 0 for v in raw.values()):
        raise ValueError("Unexpected language response")
    languages.update(raw)

total = sum(languages.values())
items = languages.most_common()
if len(items) > 5:
    items = items[:4] + [("Other", sum(v for _, v in items[4:]))]
colors = ["#d79970", "#7fb8d0", "#a7adc5", "#91c9a6", "#b4a6c8"]
g = []
x = 34.0
for i, (lang, amount) in enumerate(items):
    w = 892 * amount / total if total else 0
    color = COLORS.get(lang, colors[i % len(colors)])
    g.append(f'<rect x="{x:.3f}" y="58" width="{w:.3f}" height="12" fill="{color}"/>')
    x += w
    lx = 34 + (i % 3) * 298
    ly = 96 + (i // 3) * 26
    pct = 100 * amount / total if total else 0
    pct_label = f"{pct:.1f}%" if pct >= 0.05 else "&lt;0.1%"
    g.append(f'<rect x="{lx}" y="{ly-10}" width="9" height="9" rx="2" fill="{color}"/><text x="{lx+16}" y="{ly}" fill="#c6d2d7" font-family="system-ui,sans-serif" font-size="15">{esc(lang)} <tspan fill="#8fa2ad">{pct_label}</tspan></text>')
h = 146 if len(items)>3 else 121
if not items:
    g.append('<text x="34" y="96" fill="#aab7c2" font-family="system-ui,sans-serif" font-size="15">No public code language data yet.</text>')
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{h}" viewBox="0 0 960 {h}" role="img" aria-labelledby="title desc">
<title id="title">Public code language distribution</title>
<desc id="desc">Code bytes across original public repositories. Profile repository and forks excluded.</desc>
<rect width="960" height="{h}" rx="12" fill="#111923"/>
<rect x=".5" y=".5" width="959" height="{h-1}" rx="11.5" fill="none" stroke="#394650"/>
<text x="34" y="34" font-family="system-ui,sans-serif" font-weight="600" font-size="18" fill="#f1e5d4">Code by language</text>
<text x="926" y="34" text-anchor="end" font-family="ui-monospace,monospace" font-size="13" fill="#91cfc7">{len(repos)} public originals</text>
<rect x="34" y="58" width="892" height="12" rx="3" fill="#293744"/>
{"".join(g)}
</svg>
'''

def md_name(s):
    return re.sub(r"([^a-zA-Z0-9_. -])", r"\\\1", s)

lines = ["| Recently updated public projects | Main language | Last push (UTC) |", "| :--- | :--- | :--- |"]
for r in repos[:4]:
    name = r["name"]
    date = (r.get("pushed_at") or "—")[:10]
    language = (r.get("language") or "—").replace("|", "\\|").replace("\n", " ")
    lines.append(f"| [{md_name(name)}](https://github.com/{USER}/{quote(name, safe='')}) | {language} | {date} |")
if not repos:
    lines = ["No original public projects yet."]
readme = ROOT / "README.md"
old = readme.read_text()
start, end = "<!-- public-projects:start -->", "<!-- public-projects:end -->"
if old.count(start) != 1 or old.count(end) != 1 or old.index(start) >= old.index(end):
    raise ValueError("Missing or ambiguous README markers")
new = old[:old.index(start)+len(start)] + "\n\n" + "\n".join(lines) + "\n\n" + old[old.index(end):]
(ROOT / "assets/public-code.svg").write_text(svg)
readme.write_text(new)
print(f"Refreshed {len(repos)} original public repositories and {len(languages)} languages.")
