"""Registry of expert sources: load, merge, match files, render text.

Pure logic, standard library plus Hermes's YAML reader (`hermes_yaml`). No network.
"""
from __future__ import annotations

import copy
import fnmatch
import os
import re
from pathlib import Path
from typing import Any, Iterable

try:
    from hermes_yaml import safe_load as _yaml_load  # Hermes's public YAML reader
except ImportError:  # outside Hermes (tests, standalone use): PyYAML if installed
    from yaml import safe_load as _yaml_load

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "sources" / "default.yaml"


def _read(path: Path) -> dict[str, Any]:
    data = _yaml_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict) or not isinstance(data.get("domains", {}), dict):
        raise ValueError(f"{path}: expected a mapping with a 'domains' mapping")
    return data


def merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """Overlay `extra` on `base`: domain fields replace, sources merge by id."""
    out = copy.deepcopy(base)
    domains = out.setdefault("domains", {})
    for name, dom in (extra.get("domains") or {}).items():
        dom = dom or {}
        if name not in domains:
            domains[name] = copy.deepcopy(dom)
            continue
        target = domains[name]
        for key, value in dom.items():
            if key != "sources":
                target[key] = copy.deepcopy(value)
        by_id = {s.get("id"): s for s in target.get("sources", [])}
        order = [s.get("id") for s in target.get("sources", [])]
        for src in dom.get("sources", []) or []:
            sid = src.get("id")
            if sid in by_id:
                by_id[sid] = {**by_id[sid], **copy.deepcopy(src)}
            else:
                by_id[sid] = copy.deepcopy(src)
                order.append(sid)
        target["sources"] = [by_id[i] for i in order]
    return out


def catalog_table(data: dict[str, Any]) -> str:
    """Markdown table, one row per domain and author: linked full names of its sources."""
    def cell(text: Any) -> str:
        return str(text or "").replace("|", "\\|").strip()

    rows = ["| Domain | Sources | Author or publisher |", "|---|---|---|"]
    for dom in (data.get("domains") or {}).values():
        title = cell(dom.get("title"))
        groups: dict[str, list[str]] = {}
        for src in dom.get("sources", []) or []:
            name = cell(src.get("name") or src.get("id"))
            if src.get("url"):
                name = f"[{name}]({src['url']})"
            groups.setdefault(cell(src.get("author")), []).append(name)
        for author, names in groups.items():
            rows.append(f"| {title} | {'<br>'.join(names)} | {author} |")
            title = ""
    return "\n".join(rows) + "\n"


def user_files(sources_file: str | Iterable[str] = "") -> list[str]:
    """`sources_file` as a list: a YAML list, or one string split on os.pathsep."""
    if not sources_file:
        return []
    items = sources_file.split(os.pathsep) if isinstance(sources_file, str) else list(sources_file)
    return [str(i).strip() for i in items if str(i).strip()]


def load(sources_file: str | Iterable[str] = "", disabled: Iterable[str] = ()) -> dict[str, Any]:
    """Default catalog, then each user file merged in order (later files win)."""
    data = _read(DEFAULT_FILE)
    for name in user_files(sources_file):
        data = merge(data, _read(Path(os.path.expanduser(name))))
    for name in disabled or ():
        data["domains"].pop(name, None)
    return data


def domains_for_path(data: dict[str, Any], path: str) -> list[str]:
    """Domains whose file patterns match `path` (full path or basename)."""
    if not path:
        return []
    base = os.path.basename(path)
    hits = []
    for name, dom in data.get("domains", {}).items():
        for pat in dom.get("files") or []:
            if fnmatch.fnmatch(path, pat) or fnmatch.fnmatch(base, pat) or fnmatch.fnmatch(path, "*/" + pat):
                hits.append(name)
                break
    return hits


def topics_for_text(data: dict[str, Any], text: str) -> list[str]:
    """Domains whose `topics` keywords occur in `text` (a user message), case-insensitive, whole words."""
    low = (text or "").lower()
    hits = []
    for name, dom in data.get("domains", {}).items():
        for kw in dom.get("topics") or []:
            if kw and re.search(r"(?<!\w)" + re.escape(str(kw).lower()) + r"(?!\w)", low):
                hits.append(name)
                break
    return hits


def markers(data: dict[str, Any], domain: str) -> list[str]:
    out = []
    for src in data["domains"].get(domain, {}).get("sources", []):
        out.extend(src.get("markers") or [])
    return out


def consulted_domains(data: dict[str, Any], text: str) -> set[str]:
    """Domains whose consultation shows in `text` (a tool call's arguments)."""
    found = set()
    for name in data.get("domains", {}):
        if any(m and m in text for m in markers(data, name)):
            found.add(name)
    return found


def consulted_sources(data: dict[str, Any], text: str) -> set[tuple[str, str]]:
    """(domain, source id) pairs whose markers show in `text`."""
    found = set()
    for name, dom in data.get("domains", {}).items():
        for src in dom.get("sources", []):
            if any(m and m in text for m in src.get("markers") or []):
                found.add((name, src.get("id")))
    return found


def index_text(data: dict[str, Any]) -> str:
    names = ", ".join(sorted(data.get("domains", {})))
    return (
        f"Source First (expert sources) covers: {names}. "
        "Before relying on memory in a covered domain (code, config, content or a skill), load "
        "skill_view(\"source-first:consult\") or run `hermes source-first show <domain>`, "
        "then query the source. "
        "Local project skills take precedence; cite the source you used."
    )


def describe(data: dict[str, Any], domain: str) -> str:
    dom = data.get("domains", {}).get(domain)
    if not dom:
        return "Domains: " + ", ".join(sorted(data.get("domains", {})))
    lines = [f"{domain}: {dom.get('title', '')}".rstrip(": ")]
    for src in dom.get("sources", []):
        lines.append(f"- {src.get('name', src.get('id'))} [{src.get('kind', '?')}]: {src.get('consult', '')}")
        for link in src.get("links") or []:
            lines.append(f"    {link.get('title', '')}: {link.get('url', '')}")
    return "\n".join(lines)
