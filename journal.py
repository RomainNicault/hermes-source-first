"""Usage journal: one JSON line per reminder or consultation, ids only.

No tool arguments, paths or session content are stored. Standard library only.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Optional


NAME = "source-first"
DEFAULT = "default"  # resolved at each use, so the journal follows the active profile


def default_path() -> Optional[Path]:
    """`<hermes home>/plugin-data/source-first/journal.jsonl`; None if no active home.

    A journal left by 0.8 at `<hermes home>/source-first/journal.jsonl` is moved there once.
    """
    try:
        from hermes_constants import get_hermes_home
    except ImportError:  # outside Hermes (tests, standalone use)
        return None
    try:
        from plugins.plugin_storage import plugin_data_dir
        base = plugin_data_dir(NAME)
    except ImportError:  # older Hermes without the plugin storage API
        base = get_hermes_home() / "plugin-data" / NAME
    except (FileNotFoundError, ValueError):  # active agent deleted or renamed
        return None
    path = base / "journal.jsonl"
    legacy = get_hermes_home() / NAME / "journal.jsonl"
    try:
        if legacy.is_file() and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(legacy, path)
    except OSError:
        pass
    return path


def resolve(setting: str):
    """`""` = default path (resolved at each use), `"off"` = journal disabled."""
    if setting.strip().lower() == "off":
        return None
    return Path(os.path.expanduser(setting)) if setting.strip() else DEFAULT


def target(path) -> Optional[Path]:
    return default_path() if path == DEFAULT else path


def record(path, event: str, session: str, domain: str,
           source: str = "", now: Optional[float] = None) -> None:
    """Append one line; a journal failure never reaches the agent."""
    path = target(path)
    if path is None:
        return
    row = {"ts": int(now if now is not None else time.time()), "event": event,
           "session": session, "domain": domain}
    if source:
        row["source"] = source
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))
        finally:
            os.close(fd)
    except OSError:
        pass


def read(path) -> list[dict[str, Any]]:
    path = target(path)
    if path is None or not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and "ts" in row and "event" in row:
            rows.append(row)
    return rows


def usage(data: dict[str, Any], rows: list[dict[str, Any]], days: int,
          now: Optional[float] = None) -> dict[str, Any]:
    """Per catalog source: sessions that consulted it. Zero rows are kept."""
    now = now if now is not None else time.time()
    cutoff = now - days * 86400
    recent = [r for r in rows if r["ts"] >= cutoff]
    sources = []
    for dom, spec in sorted(data.get("domains", {}).items()):
        reminders = {r["session"] for r in recent if r["event"] in ("reminder", "hint") and r.get("domain") == dom}
        for src in spec.get("sources", []):
            sess = {r["session"] for r in recent
                    if r["event"] == "consult" and r.get("domain") == dom and r.get("source") == src.get("id")}
            sources.append({"domain": dom, "id": src.get("id"), "sessions": len(sess),
                            "reminded_sessions": len(reminders)})
    first = min((r["ts"] for r in rows), default=None)
    return {"days": days, "journal_days": int((now - first) / 86400) if first else 0,
            "sources": sources}


def render(report: dict[str, Any]) -> str:
    lines = [f"Journal: {report['journal_days']} days of history; window {report['days']} days"]
    for s in report["sources"]:
        lines.append(f"{s['sessions']:>4}  {s['domain']}/{s['id']}  (domain sessions reminded or hinted: {s['reminded_sessions']})")
    return "\n".join(lines)
