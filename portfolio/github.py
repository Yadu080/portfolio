"""Minimal GitHub REST client (standard library only).

Set GITHUB_TOKEN in the environment to raise the anonymous rate limit
(60 requests/hour) — it is optional for a public profile.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.utils.dateparse import parse_datetime

API = "https://api.github.com"


class GitHubError(RuntimeError):
    pass


@dataclass
class Repo:
    full_name: str
    name: str
    description: str
    html_url: str
    homepage: str
    language: str
    stars: int
    fork: bool
    topics: list[str]
    pushed_at: datetime | None
    forks: int = 0


def _get(path: str):
    req = urllib.request.Request(
        API + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "portfolio-site",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:  # pragma: no cover - network
        raise GitHubError(f"GitHub returned {exc.code} for {path}") from exc
    except urllib.error.URLError as exc:  # pragma: no cover - network
        raise GitHubError(f"Could not reach GitHub: {exc.reason}") from exc


def fetch_repos(username: str) -> list[Repo]:
    repos: list[Repo] = []
    page = 1
    while True:
        batch = _get(f"/users/{username}/repos?per_page=100&page={page}&sort=pushed")
        if not batch:
            break
        for r in batch:
            repos.append(
                Repo(
                    full_name=r["full_name"],
                    name=r["name"],
                    description=r.get("description") or "",
                    html_url=r["html_url"],
                    homepage=r.get("homepage") or "",
                    language=r.get("language") or "",
                    stars=r.get("stargazers_count", 0),
                    fork=r.get("fork", False),
                    topics=r.get("topics") or [],
                    pushed_at=parse_datetime(r["pushed_at"]) if r.get("pushed_at") else None,
                    forks=r.get("forks_count", 0),
                )
            )
        if len(batch) < 100:
            break
        page += 1
    return repos


def pretty_title(name: str) -> str:
    """'Two-Tower_Recommendation_System' -> 'Two Tower Recommendation System'."""
    words = name.replace("_", " ").replace("-", " ").split()
    return " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in words)


# --------------------------------------------------------------------------
# Public snapshot shown in the site's GitHub section
# --------------------------------------------------------------------------
# Rendered into the page, so visitors see it without any request to GitHub and
# no token ever reaches the browser. Refreshed by "Publish" or `manage.py sync_github`.
def _snapshot_path() -> Path:
    return Path(settings.MEDIA_ROOT) / "github" / "snapshot.json"


_TIP = re.compile(r'<tool-tip[^>]*for="([\w-]+)"[^>]*>\s*(No|[\d,]+) contribution')


def fetch_contributions(username: str) -> list[list]:
    """[date, count, level] per day for the last year, exactly as shown on the public profile."""
    req = urllib.request.Request(
        f"https://github.com/users/{username}/contributions",
        headers={"User-Agent": "portfolio-site", "X-Requested-With": "XMLHttpRequest"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise GitHubError(f"Could not read the contribution calendar: {exc}") from exc
    counts = {i: 0 if n == "No" else int(n.replace(",", "")) for i, n in _TIP.findall(html)}
    days = []
    for cell in re.findall(r"<td[^>]*data-date=[^>]*>", html):
        date = re.search(r'data-date="([\d-]+)"', cell)
        level = re.search(r'data-level="(\d)"', cell)
        ident = re.search(r'id="([\w-]+)"', cell)
        if date and level:
            days.append([date[1], counts.get(ident[1], 0) if ident else 0, int(level[1])])
    return sorted(days)


def save_snapshot(username: str) -> dict:
    """Fetch and store. The calendar is optional: if GitHub changes its page, repos still update."""
    repos = fetch_repos(username)
    hidden = {name.lower() for name in settings.GITHUB_HIDDEN_REPOS}
    try:
        days = fetch_contributions(username)
    except GitHubError:
        days = (load_snapshot() or {}).get("days", [])
    data = {
        "username": username,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repos": [
            {
                "name": r.name,
                "url": r.html_url,
                "about": r.description,
                "language": r.language,
                "stars": r.stars,
                "forks": r.forks,
                "pushed": r.pushed_at.isoformat() if r.pushed_at else None,
            }
            for r in repos
            if not r.fork and r.name.lower() not in hidden
        ],
        "days": days,
    }
    path = _snapshot_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")))
    return data


def load_snapshot() -> dict | None:
    try:
        return json.loads(_snapshot_path().read_text())
    except (OSError, ValueError):
        return None
