"""source-first: route agents to expert sources per domain, without importing skills.

Surfaces (public plugin API only):
- system prompt section: a one-line index of covered domains;
- bundled skill `source-first:consult` (not in the skill index, so no bloat);
- slash command `/refs <domain>`;
- CLI `hermes source-first list | show <domain> | check [--json] | usage [--days N] [--json]`;
- usage journal (ids only) of reminders and consultations, `journal_file: off` disables it;
- hook pre_llm_call: a once-per-session, per-domain consult hint when the task matches a domain's `topics`;
- hooks: a once-per-session, per-domain reminder when the agent writes a file of a
  covered domain without having consulted a source (`block` or `warn` mode).
"""
from __future__ import annotations

import json
import logging
import re
import threading
from pathlib import Path
from typing import Any, Optional

from . import drift, journal, registry

log = logging.getLogger(__name__)
HERE = Path(__file__).resolve().parent
WRITE_TOOLS = ("write_file", "patch")
V4A_PATH = re.compile(r"\*\*\* (?:Update|Add) File: (.+)")
MODES = ("block", "warn", "off")


class Guard:
    """Per-session memory: domains consulted, domains already reminded."""

    def __init__(self, data: dict[str, Any], mode: str = "warn", journal_path: Optional[Path] = None):
        self.data = data
        self.journal_path = journal_path
        self._logged: dict[str, set[tuple[str, str]]] = {}
        self.mode = mode if mode in MODES else "warn"
        self._consulted: dict[str, set[str]] = {}
        self._reminded: dict[str, set[str]] = {}
        self._hinted: dict[str, set[str]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def session(kw: dict[str, Any]) -> str:
        return str(kw.get("session_id") or kw.get("task_id") or "")

    @staticmethod
    def paths(tool_name: str, args: Any) -> list[str]:
        if not isinstance(args, dict):
            return []
        out = [args["path"]] if isinstance(args.get("path"), str) else []
        if tool_name == "patch" and isinstance(args.get("patch"), str):
            out += [m.strip() for m in V4A_PATH.findall(args["patch"])]
        return out

    def observe(self, tool_name: str = "", args: Any = None, **kw: Any) -> None:
        if tool_name in WRITE_TOOLS:
            return
        text = json.dumps(args, ensure_ascii=False, default=str)
        found = registry.consulted_domains(self.data, text)
        if found:
            sid = self.session(kw)
            with self._lock:
                self._consulted.setdefault(sid, set()).update(found)
                new = registry.consulted_sources(self.data, text) - self._logged.setdefault(sid, set())
                self._logged[sid] |= new
            for dom, src in sorted(new):
                journal.record(self.journal_path, "consult", sid, dom, src)

    def due(self, tool_name: str, args: Any, kw: dict[str, Any]) -> list[str]:
        """Domains to remind for this write (marks them reminded)."""
        if self.mode == "off" or tool_name not in WRITE_TOOLS:
            return []
        doms = []
        for p in self.paths(tool_name, args):
            doms += [d for d in registry.domains_for_path(self.data, p) if d not in doms]
        sid = self.session(kw)
        with self._lock:
            done = self._consulted.get(sid, set()) | self._reminded.get(sid, set())
            todo = [d for d in doms if d not in done]
            self._reminded.setdefault(sid, set()).update(todo)
        for dom in todo:
            journal.record(self.journal_path, "reminder", sid, dom)
        return todo

    def pre_llm_call(self, user_message: str = "", **kw: Any) -> Optional[dict[str, str]]:
        """Inject a short consult hint once per session and domain when the task matches `topics`."""
        if self.mode == "off" or not isinstance(user_message, str):
            return None
        sid = self.session(kw)
        with self._lock:
            seen = self._hinted.setdefault(sid, set())
            hit = [d for d in registry.topics_for_text(self.data, user_message)
                   if d not in seen and d not in self._consulted.get(sid, set())]
            seen.update(hit)
        if not hit:
            return None
        for dom in hit:
            journal.record(self.journal_path, "hint", sid, dom)
        lines = ["source-first: this task matches " + ", ".join(hit)
                 + ". Consult the sources below before relying on model memory; cite by link, copy nothing."]
        lines += [registry.describe(self.data, d) for d in hit]
        return {"context": "\n".join(lines)}

    def message(self, domains: list[str]) -> str:
        lines = ["source-first: this write touches " + ", ".join(domains)
                 + " with no expert source consulted in this session."]
        for d in domains:
            lines.append(registry.describe(self.data, d))
        lines.append("Query the source for the capability at hand, apply what fits the local "
                     "project rules, cite it. One reminder per domain and session: the next write passes.")
        return "\n".join(lines)

    def pre_tool_call(self, tool_name: str = "", args: Any = None, **kw: Any) -> Optional[dict[str, str]]:
        if self.mode != "block":
            return None
        todo = self.due(tool_name, args, kw)
        return {"action": "block", "message": self.message(todo)} if todo else None

    def transform_tool_result(self, tool_name: str = "", args: Any = None, result: Any = None,
                              **kw: Any) -> Optional[str]:
        if self.mode != "warn" or not isinstance(result, str):
            return None
        todo = self.due(tool_name, args, kw)
        return result + "\n\n---\n" + self.message(todo) if todo else None


def _cli(data_ref: dict[str, Any], journal_ref: dict[str, Any]):
    def setup(sub):
        cmds = sub.add_subparsers(dest="source_first_cmd")
        cmds.add_parser("list", help="List covered domains")
        show = cmds.add_parser("show", help="Show the sources of a domain")
        show.add_argument("domain")
        chk = cmds.add_parser("check", help="Compare pinned sources with upstream")
        chk.add_argument("--json", action="store_true", help="Machine-readable output")
        use = cmds.add_parser("usage", help="Sessions that consulted each source (journal)")
        use.add_argument("--days", type=int, default=90, help="Window in days (default 90)")
        use.add_argument("--json", action="store_true", help="Machine-readable output")
        sub.set_defaults(func=handler)

    def handler(args) -> int:
        data = data_ref["data"]
        cmd = getattr(args, "source_first_cmd", None)
        if cmd == "show":
            print(registry.describe(data, args.domain))
        elif cmd == "check":
            rows = drift.check(data)
            print(json.dumps(rows, indent=2) if args.json else drift.render(rows))
            return 1 if any(r["status"] == "error" for r in rows) else 0
        elif cmd == "usage":
            report = journal.usage(data, journal.read(journal_ref["path"]), args.days)
            print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else journal.render(report))
        else:
            for name, dom in sorted(data.get("domains", {}).items()):
                print(f"{name}: {dom.get('title', '')} ({len(dom.get('sources', []))} sources)")
        return 0

    return setup, handler


def register(ctx) -> None:
    sources_file = ctx.get_config("sources_file", default="") or ""
    disabled = ctx.get_config("disabled_domains", default=[]) or []
    mode = ctx.get_config("reminder", default="warn") or "warn"
    try:
        data = registry.load(sources_file, disabled)
    except Exception as exc:  # a broken user file must not break Hermes
        log.warning("source-first: %s; falling back to the default catalog", exc)
        data = registry.load("", disabled)
    journal_path = journal.resolve(str(ctx.get_config("journal_file", default="") or ""))
    guard = Guard(data, mode, journal_path)
    data_ref = {"data": data}

    ctx.register_skill("consult", HERE / "skills" / "consult" / "SKILL.md")
    ctx.register_system_prompt_section("source-first.index", registry.index_text(data),
                                       position="after_memory", max_chars=600)
    ctx.register_command("refs", lambda raw="": registry.describe(data, (raw or "").strip()),
                         description="Show expert sources for a domain")
    setup, handler = _cli(data_ref, {"path": journal_path})
    ctx.register_cli_command(name="source-first", help="Expert sources registry",
                             setup_fn=setup, handler_fn=handler)
    ctx.register_hook("post_tool_call", guard.observe)
    ctx.register_hook("pre_llm_call", guard.pre_llm_call)
    ctx.register_hook("pre_tool_call", guard.pre_tool_call)
    ctx.register_hook("transform_tool_result", guard.transform_tool_result)
