"""Fetch live data for the profile cards. Standard library only.

Writes:
  data/contributions.json  daily counts for the last year + a total per calendar year
  data/repos.json          description / language / stars of the featured repos

Contribution counts come from the public contributions page, which includes
private contributions when "Private contributions" is on in profile settings.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = json.loads((ROOT / "data" / "profile.json").read_text())
USER = PROFILE["github_user"]
UA = {"User-Agent": "profile-cards-refresh"}


def get(url: str, headers: dict | None = None) -> str:
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


DAY_RE = re.compile(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*?id="([^"]+)"[^>]*?data-level="(\d)"')
TIP_RE = re.compile(r'<tool-tip[^>]*?for="([^"]+)"[^>]*>([^<]*)</tool-tip>')
COUNT_RE = re.compile(r"^(\d[\d,]*) contribution")


def parse_calendar(html: str) -> list[dict]:
    counts = {}
    for target, text in TIP_RE.findall(html):
        m = COUNT_RE.match(text.strip())
        counts[target] = int(m.group(1).replace(",", "")) if m else 0
    days = [
        {"date": date, "count": counts.get(cell_id, 0), "level": int(level)}
        for date, cell_id, level in DAY_RE.findall(html)
    ]
    if not days:
        raise SystemExit("contributions page changed shape: no calendar cells found")
    return sorted(days, key=lambda d: d["date"])


def fetch_contributions() -> dict:
    base = f"https://github.com/users/{USER}/contributions"
    last_year = parse_calendar(get(base))
    years = {}
    this_year = dt.date.today().year
    for year in range(PROFILE["first_year"], this_year + 1):
        days = parse_calendar(get(f"{base}?from={year}-01-01&to={year}-12-31"))
        years[str(year)] = sum(d["count"] for d in days if d["date"].startswith(str(year)))
    return {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "days": last_year,
        "years": years,
    }


def fetch_repos() -> list[dict]:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    repos = []
    for item in PROFILE["featured_repos"]:
        data = json.loads(get(f"https://api.github.com/repos/{USER}/{item['repo']}", headers))
        repos.append({
            "repo": item["repo"],
            "title": item.get("title") or data["name"],
            "description": item.get("description") or data.get("description") or "",
            "language": data.get("language") or "",
            "stars": data.get("stargazers_count", 0),
            "url": data["html_url"],
        })
    return repos


def main() -> None:
    contributions = fetch_contributions()
    (ROOT / "data" / "contributions.json").write_text(json.dumps(contributions, indent=1) + "\n")
    total = sum(d["count"] for d in contributions["days"])
    print(f"contributions: {total} in the last year, years={contributions['years']}")

    repos = fetch_repos()
    (ROOT / "data" / "repos.json").write_text(json.dumps(repos, indent=1) + "\n")
    print(f"repos: {[r['repo'] for r in repos]}")


if __name__ == "__main__":
    main()
