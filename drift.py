"""Drift check: compare each pinned source file with its upstream head.

Network: HTTPS GET to api.github.com only, one request per pinned source.
Uses GITHUB_TOKEN or GH_TOKEN when set (higher rate limit); works without.
The token is optional, read only through Hermes's secret scope (active agent); outside
Hermes the check runs anonymously. Authenticated requests never follow redirects.
Reading probes accept https:// URLs only.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import urllib.parse
import urllib.request
from typing import Any, Callable

API = "https://api.github.com/repos/{repo}/commits?path={path}&per_page=1"
Fetch = Callable[[str], Any]
Probe = Callable[[str], str]  # URL -> body text; raises on HTTP or network error


def _secret(name: str) -> str | None:
    try:
        from agent.secret_scope import get_secret
    except ImportError:  # outside Hermes: anonymous
        return None
    return get_secret(name)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # keep the token on api.github.com
        return None


_AUTH_OPENER = urllib.request.build_opener(_NoRedirect)


def _fetch(url: str) -> Any:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "hermes-source-first"})
    token = _secret("GITHUB_TOKEN") or _secret("GH_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        req.add_header("Authorization", f"Bearer {token}")
        opener = _AUTH_OPENER.open
    else:
        opener = urllib.request.urlopen
    with opener(req, timeout=20) as resp:
        return json.load(resp)


def _probe(url: str) -> str:
    if not url.startswith("https://"):
        raise ValueError("https only")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 hermes-source-first"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read(2_000_000).decode("utf-8", errors="replace")


def check_reading(src: dict[str, Any], probe: Probe) -> tuple[str, str]:
    """Reading source (no repo): the feed answers with items and each cited link answers.

    Returns (status, detail): current | broken. Feed content changing is normal, not drift.
    """
    broken = []
    feed = src.get("feed")
    if feed:
        try:
            if not re.search(r"<(item|entry)[ >]", probe(feed)):
                broken.append("feed without items")
        except Exception as exc:
            broken.append(f"feed {type(exc).__name__}")
    for link in src.get("links") or []:
        try:
            probe(link["url"])
        except Exception as exc:
            broken.append(f"{link.get('url')} {type(exc).__name__}")
    return ("broken", "; ".join(broken)[:200]) if broken else ("current", "")


STALE_DAYS = 180


def _stale(src: dict[str, Any], row: dict[str, Any], today: datetime.date) -> None:
    """A source with no upstream signal goes stale when its `reviewed` date is older than STALE_DAYS."""
    rev = src.get("reviewed")
    if not rev or row["status"] not in ("current", "untracked"):
        return
    try:
        day = rev if isinstance(rev, datetime.date) else datetime.date.fromisoformat(str(rev))
    except ValueError:
        row["status"], row["error"] = "error", f"reviewed: not a date ({rev})"
        return
    age = (today - day).days
    if age > STALE_DAYS:
        row["status"], row["error"] = "stale", f"reviewed {day.isoformat()}, {age} days ago"


def check(data: dict[str, Any], fetch: Fetch = _fetch, probe: Probe = _probe,
          today: datetime.date | None = None) -> list[dict[str, Any]]:
    """One row per source: status current | drift | unpinned | untracked | stale | broken | error."""
    today = today or datetime.date.today()
    rows = []
    limited = False
    for domain, dom in sorted(data.get("domains", {}).items()):
        for src in dom.get("sources", []):
            row = {"domain": domain, "id": src.get("id"), "repo": src.get("repo"),
                   "path": src.get("path"), "pin": src.get("pin")}
            if src.get("feed") or src.get("links"):
                row["status"], detail = check_reading(src, probe)
                if detail:
                    row["error"] = detail
            elif not (src.get("repo") and src.get("path")):
                row["status"] = "untracked"
            elif not src.get("pin"):
                row["status"] = "unpinned"
            else:
                url = API.format(repo=src["repo"], path=urllib.parse.quote(src["path"]))
                try:
                    if limited:
                        raise RuntimeError("skipped: GitHub API rate limit reached; set GITHUB_TOKEN or GH_TOKEN")
                    body = fetch(url)
                    head = body[0]["sha"] if isinstance(body, list) and body else None
                    if not head:
                        raise ValueError("no commit for path")
                    row["head"] = head
                    row["status"] = "current" if head.startswith(src["pin"]) else "drift"
                except Exception as exc:  # network, rate limit, renamed path
                    row["status"] = "error"
                    if getattr(exc, "code", None) in (403, 429) and "rate limit" in str(exc).lower():
                        limited = True
                        row["error"] = "GitHub API rate limit reached; set GITHUB_TOKEN or GH_TOKEN"
                    else:
                        row["error"] = f"{type(exc).__name__}: {exc}"[:200]
            _stale(src, row, today)
            rows.append(row)
    return rows


def render(rows: list[dict[str, Any]]) -> str:
    lines = []
    for r in rows:
        extra = r.get("head", "")[:12] if r["status"] == "drift" else r.get("error", "")
        lines.append(f"{r['status']:<9} {r['domain']}/{r['id']} {extra}".rstrip())
    return "\n".join(lines)
