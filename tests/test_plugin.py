"""Tests for source-first. Standard library only; no network (fetch is injected)."""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "source_first", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
es = importlib.util.module_from_spec(_spec)
sys.modules["source_first"] = es
_spec.loader.exec_module(es)
registry, drift = es.registry, es.drift


READING = {"domains": {"ux": {"title": "UX", "topics": ["usability", "ux", "onboarding"], "sources": [
    {"id": "nng", "kind": "reading", "consult": "curl feed", "markers": ["nngroup.com"],
     "feed": "https://x/feed", "links": [{"title": "T", "url": "https://x/a"}]}]}}}


class Reading(unittest.TestCase):
    def test_topics_match_whole_words_only(self):
        self.assertEqual(registry.topics_for_text(READING, "Améliore le UX de l'onboarding"), ["ux"])
        self.assertEqual(registry.topics_for_text(READING, "linuxux boot"), [])

    def test_hint_once_per_session_and_skipped_after_consultation(self):
        g = es.Guard(READING, "block")
        out = g.pre_llm_call("revue usability", session_id="s")
        self.assertIn("nngroup.com" if False else "https://x/a", out["context"])
        self.assertIsNone(g.pre_llm_call("usability encore", session_id="s"))
        g2 = es.Guard(READING, "block")
        g2.observe("terminal", {"command": "curl https://www.nngroup.com/feed"}, session_id="t")
        self.assertIsNone(g2.pre_llm_call("usability", session_id="t"))

    def test_probe_status(self):
        src = READING["domains"]["ux"]["sources"][0]
        ok = lambda u: "<rss><item></item></rss>"
        self.assertEqual(drift.check_reading(src, ok)[0], "current")
        def bad(u):
            raise OSError("404")
        self.assertEqual(drift.check_reading(src, bad)[0], "broken")
        self.assertEqual(drift.check_reading(src, lambda u: "<rss></rss>")[0], "broken")
        rows = drift.check(READING, probe=ok)
        self.assertEqual(rows[0]["status"], "current")


class Catalog(unittest.TestCase):
    def setUp(self):
        self.data = registry.load()

    def test_docker_topics_skip_generic_words(self):
        hit = lambda text: "docker" in registry.topics_for_text(self.data, text)
        for text in ("Docker non applicable", "édite le compose.yaml", "un docker compose up", "Dockerfile multi-stage"):
            self.assertTrue(hit(text), text)
        for text in ("étape compose-mandat du projet", "compose la page wiki", "un container CSS", "conteneur de preuves"):
            self.assertFalse(hit(text), text)

    def test_docker_files_cover_variants(self):
        hit = lambda path: "docker" in registry.domains_for_path(self.data, path)
        for path in ("/p/compose.yaml", "/p/docker-compose.yml", "/p/minuspod/docker-compose.cpu.yml",
                     "/p/compose.override.yaml", "/p/docker-compose.prod.yaml", "/p/Dockerfile",
                     "/p/Dockerfile.dev", "/p/build.Dockerfile", "/p/app.dockerfile", "/p/.dockerignore"):
            self.assertTrue(hit(path), path)
        for path in ("/p/compose_project.py", "/p/compose-finalize.md", "/p/test_compose_split.py"):
            self.assertFalse(hit(path), path)

    def test_docker_markers_attribute_one_source(self):
        found = registry.consulted_sources(
            self.data, "hermes skills inspect docker/skills/skills/docker-compose-patterns")
        self.assertEqual(found, {("docker", "docker-compose-patterns")})

    def test_default_catalog_is_well_formed(self):
        for name, dom in self.data["domains"].items():
            self.assertTrue(dom.get("title"), name)
            for src in dom["sources"]:
                self.assertIn(src["kind"], ("tool", "doctrine", "reference", "reading"), src["id"])
                self.assertTrue(src.get("consult") and src.get("markers"), src["id"])
                if src.get("pin"):
                    self.assertRegex(src["pin"], r"^[0-9a-f]{40}$")
                    self.assertTrue(src.get("repo") and src.get("path"), src["id"])
                self.assertTrue(src.get("author"), src["id"])
                self.assertRegex(src.get("url", ""), r"^https://\S+$", src["id"])

    def test_readme_lists_the_whole_catalog(self):
        spec = importlib.util.spec_from_file_location("readme_catalog", ROOT / "tools" / "readme_catalog.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(tool.render(text), text, "run python3 tools/readme_catalog.py")
        for dom in self.data["domains"].values():
            for src in dom["sources"]:
                self.assertIn(f"]({src['url']})", text, src["id"])

    def test_catalog_table_groups_by_author_escapes_pipes_and_links_names(self):
        data = {"domains": {"d": {"title": "A | B", "sources": [
            {"id": "s", "name": "N", "url": "https://x/y", "author": "P"}, {"id": "t"},
            {"id": "u", "name": "M", "url": "https://x/z", "author": "P"}]}}}
        self.assertEqual(registry.catalog_table(data).splitlines()[2:],
                         ["| A \\| B | [N](https://x/y)<br>[M](https://x/z) | P |", "|  | t |  |"])

    def test_files_route_to_domains(self):
        cases = {"/x/theme/assets/main.css": ["front-web"], "partials/modal.hbs": ["front-web"],
                 "site/wrangler.toml": ["cloudflare"], "pyproject.toml": ["python"],
                 "/etc/ssh/sshd_config": ["linux"], "README.md": [],
                 "/home/me/project/.github/workflows/ci.yml": ["ci-github"], ".github/workflows/ci.yaml": ["ci-github"]}
        for path, want in cases.items():
            self.assertEqual(registry.domains_for_path(self.data, path), want, path)

    def test_hermes_user_domains_route(self):
        cases = {"/home/me/.hermes/config.yaml": ["hermes"], "/home/me/.hermes/profiles/work/config.yaml": ["hermes"],
                 "skills/research/SKILL.md": ["agent-craft"], "config.yaml": []}
        for path, want in cases.items():
            self.assertEqual(registry.domains_for_path(self.data, path), want, path)
        for text, dom in {"write a cold email campaign": "email-outreach", "post a tweet": "social-platforms",
                          "use the anthropic api with prompt caching": "llm-providers"}.items():
            self.assertIn(dom, registry.topics_for_text(self.data, text), text)

    def test_consultation_is_recognized_from_tool_arguments(self):
        text = '{"command": "npx -y modern-web-guidance@latest search \\"light dismiss dialog\\""}'
        self.assertEqual(registry.consulted_domains(self.data, text), {"front-web"})
        self.assertEqual(registry.consulted_domains(self.data, '{"command": "ls"}'), set())

    def test_index_fits_its_prompt_budget(self):
        text = registry.index_text(self.data)
        self.assertLessEqual(len(text), 600)
        self.assertIn("source-first:consult", text)

    def test_user_file_overrides_pins_adds_sources_and_domains(self):
        extra = ("domains:\n  front-web:\n    sources:\n      - id: modern-web-guidance\n"
                 "        pin: " + "a" * 40 + "\n      - id: house-style\n        kind: reference\n"
                 "        consult: read docs/style.md\n        markers: [style.md]\n"
                 "  ghost:\n    title: Ghost themes\n    files: ['*.hbs']\n    sources: []\n")
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
            fh.write(extra)
        data = registry.load(fh.name, disabled=["linux"])
        web = {s["id"]: s for s in data["domains"]["front-web"]["sources"]}
        self.assertEqual(web["modern-web-guidance"]["pin"], "a" * 40)
        self.assertEqual(web["modern-web-guidance"]["kind"], "tool")
        self.assertIn("house-style", web)
        self.assertIn("ghost", data["domains"])
        self.assertNotIn("linux", data["domains"])
        self.assertEqual(registry.domains_for_path(data, "x.hbs"), ["front-web", "ghost"])
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as pins:
            pins.write("domains:\n  front-web:\n    sources:\n      - id: modern-web-guidance\n"
                       "        pin: " + "b" * 40 + "\n")
        for value in (fh.name + os.pathsep + pins.name, [fh.name, pins.name]):
            stacked = registry.load(value)
            web = {s["id"]: s for s in stacked["domains"]["front-web"]["sources"]}
            self.assertEqual(web["modern-web-guidance"]["pin"], "b" * 40)
            self.assertIn("house-style", web)


class Reminder(unittest.TestCase):
    def setUp(self):
        self.data = registry.load()

    def test_block_once_per_domain_and_session(self):
        g = es.Guard(self.data, "block")
        first = g.pre_tool_call("write_file", {"path": "a.css"}, session_id="s1")
        self.assertEqual(first["action"], "block")
        self.assertIn("modern-web-guidance", first["message"])
        self.assertIsNone(g.pre_tool_call("write_file", {"path": "b.css"}, session_id="s1"))
        self.assertIsNotNone(g.pre_tool_call("write_file", {"path": "a.css"}, session_id="s2"))

    def test_consulting_first_lets_the_write_through(self):
        g = es.Guard(self.data, "block")
        g.observe("terminal", {"command": "npx -y modern-web-guidance@latest retrieve dialog"}, session_id="s")
        self.assertIsNone(g.pre_tool_call("write_file", {"path": "a.css"}, session_id="s"))

    def test_listing_or_writing_is_not_consulting(self):
        g = es.Guard(self.data, "block")
        g.observe("terminal", {"command": "hermes source-first show front-web"}, session_id="s")
        g.observe("write_file", {"path": "x", "content": "modern-web-guidance"}, session_id="s")
        self.assertIsNotNone(g.pre_tool_call("write_file", {"path": "a.css"}, session_id="s"))

    def test_v4a_patch_paths_are_checked(self):
        g = es.Guard(self.data, "block")
        args = {"mode": "patch", "patch": "*** Begin Patch\n*** Update File: site/wrangler.toml\n@@\n-a\n+b\n"}
        self.assertIn("cloudflare", g.pre_tool_call("patch", args, session_id="s")["message"])

    def test_warn_mode_appends_once_and_never_blocks(self):
        g = es.Guard(self.data, "warn")
        self.assertIsNone(g.pre_tool_call("write_file", {"path": "a.css"}, session_id="s"))
        out = g.transform_tool_result("write_file", {"path": "a.css"}, '{"ok": true}', session_id="s")
        self.assertIn("source-first:", out)
        self.assertIsNone(g.transform_tool_result("write_file", {"path": "a.css"}, "{}", session_id="s"))

    def test_off_mode_and_uncovered_files_are_silent(self):
        self.assertIsNone(es.Guard(self.data, "off").pre_tool_call("write_file", {"path": "a.css"}, session_id="s"))
        self.assertIsNone(es.Guard(self.data, "block").pre_tool_call("write_file", {"path": "notes.md"}, session_id="s"))


class Publication(unittest.TestCase):
    def test_default_and_invalid_mode_is_warn(self):
        data = registry.load()
        self.assertEqual(es.Guard(data).mode, "warn")
        self.assertEqual(es.Guard(data, "bogus").mode, "warn")
        self.assertIsNone(es.Guard(data).pre_tool_call("write_file", {"path": "a.css"}, session_id="s"))

    def test_probe_refuses_non_https(self):
        with self.assertRaises(ValueError):
            drift._probe("http://example.com/feed")
        with self.assertRaises(ValueError):
            drift._probe("file:///etc/passwd")


class RateLimit(unittest.TestCase):
    def test_rate_limit_stops_further_github_calls(self):
        import urllib.error
        calls = []
        def fetch(url):
            calls.append(url)
            raise urllib.error.HTTPError(url, 403, "rate limit exceeded", {}, None)
        src = {"kind": "doctrine", "consult": "x", "markers": ["x"], "repo": "o/r", "path": "p.md", "pin": "a" * 40}
        data = {"domains": {"d": {"title": "D", "sources": [dict(src, id=f"s{i}") for i in range(5)]}}}
        rows = drift.check(data, fetch=fetch)
        self.assertEqual(len(calls), 1)
        self.assertTrue(all(r["status"] == "error" for r in rows))
        self.assertIn("GITHUB_TOKEN", rows[-1]["error"])


class Reviewed(unittest.TestCase):
    def test_untracked_source_goes_stale_after_review_window(self):
        import datetime
        src = {"id": "p", "kind": "reference", "consult": "curl -s https://example.org/x", "markers": ["example.org"]}
        data = {"domains": {"d": {"title": "D", "sources": [dict(src, reviewed="2026-01-01"), dict(src, id="q", reviewed=datetime.date(2026, 11, 1)), dict(src, id="r")]}}}
        rows = {r["id"]: r for r in drift.check(data, today=datetime.date(2026, 12, 9))}
        self.assertEqual(rows["p"]["status"], "stale")
        self.assertIn("2026-01-01", rows["p"]["error"])
        self.assertEqual(rows["q"]["status"], "untracked")
        self.assertEqual(rows["r"]["status"], "untracked")


class Drift(unittest.TestCase):
    def test_statuses(self):
        pin = "b" * 40
        data = {"domains": {"d": {"sources": [
            {"id": "same", "repo": "o/r", "path": "p", "pin": pin},
            {"id": "moved", "repo": "o/r", "path": "q", "pin": pin},
            {"id": "broken", "repo": "o/r", "path": "z", "pin": pin},
            {"id": "nopin", "repo": "o/r", "path": "p"},
            {"id": "url", "consult": "https://example.org"}]}}}

        def fetch(url):
            if "path=z" in url:
                raise OSError("rate limited")
            return [{"sha": pin if "path=p" in url else "c" * 40}]

        got = {r["id"]: r["status"] for r in drift.check(data, fetch)}
        self.assertEqual(got, {"same": "current", "moved": "drift", "broken": "error",
                               "nopin": "unpinned", "url": "untracked"})
        self.assertIn("drift", drift.render(drift.check(data, fetch)))


class Journal(unittest.TestCase):
    def setUp(self):
        self.data = registry.load()
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "j.jsonl"
        self.guard = es.Guard(self.data, "block", self.path)

    def tearDown(self):
        self.dir.cleanup()

    def test_reminder_and_consultation_are_logged_once_with_ids_only(self):
        kw = {"session_id": "s1"}
        self.guard.pre_tool_call("write_file", {"path": "a.html", "content": "SECRET"}, **kw)
        for _ in range(2):
            self.guard.observe("terminal", {"command": "npx -y modern-web-guidance@latest search x"}, **kw)
        rows = es.journal.read(self.path)
        self.assertEqual([(r["event"], r["domain"], r.get("source")) for r in rows],
                         [("reminder", "front-web", None), ("consult", "front-web", "modern-web-guidance")])
        self.assertNotIn("SECRET", self.path.read_text())

    def test_usage_counts_topic_hints_as_reminders(self):
        import time
        now = time.time()
        es.journal.record(self.path, "hint", "h1", "sqlite", now=now - 3600)
        es.journal.record(self.path, "reminder", "r1", "sqlite", now=now - 3600)
        es.journal.record(self.path, "hint", "r1", "sqlite", now=now - 3600)
        rep = es.journal.usage(self.data, es.journal.read(self.path), 90, now=now)
        row = next(s for s in rep["sources"] if s["domain"] == "sqlite")
        self.assertEqual(row["reminded_sessions"], 2)

    def test_usage_counts_sessions_and_keeps_zero_sources(self):
        now = 1_000_000_000
        for sid in ("s1", "s2"):
            es.journal.record(self.path, "consult", sid, "front-web", "modern-web-guidance", now=now - 86400)
        es.journal.record(self.path, "consult", "s3", "front-web", "modern-web-guidance", now=now - 200 * 86400)
        rep = es.journal.usage(self.data, es.journal.read(self.path), 90, now=now)
        by = {(s["domain"], s["id"]): s["sessions"] for s in rep["sources"]}
        self.assertEqual(by[("front-web", "modern-web-guidance")], 2)
        self.assertEqual(by[("libraries", "context7")], 0)
        self.assertEqual(rep["journal_days"], 200)

    def test_off_disables_and_bad_path_never_raises(self):
        self.assertIsNone(es.journal.resolve("off"))
        es.journal.record(None, "consult", "s", "d")
        es.journal.record(Path("/proc/nope/j.jsonl"), "consult", "s", "d")

    def test_default_follows_active_hermes_home_and_moves_old_journal(self):
        import types
        homes = [Path(self.dir.name) / "a", Path(self.dir.name) / "b"]
        current = {"home": homes[0]}
        fake = types.ModuleType("hermes_constants")
        fake.get_hermes_home = lambda: current["home"]
        old = homes[0] / "source-first" / "journal.jsonl"
        old.parent.mkdir(parents=True)
        old.write_text('{"ts": 1, "event": "consult", "session": "s", "domain": "d"}\n')
        saved = {k: sys.modules.get(k) for k in ("hermes_constants", "plugins", "plugins.plugin_storage")}
        sys.modules.update({"hermes_constants": fake, "plugins": None, "plugins.plugin_storage": None})
        try:
            path = es.journal.resolve("")
            self.assertEqual(len(es.journal.read(path)), 1)  # 0.8 journal moved, not lost
            self.assertFalse(old.exists())
            current["home"] = homes[1]
            es.journal.record(path, "hint", "s2", "d")
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.assertTrue((homes[0] / "plugin-data" / "source-first" / "journal.jsonl").is_file())
        self.assertTrue((homes[1] / "plugin-data" / "source-first" / "journal.jsonl").is_file())


class StockHermes(unittest.TestCase):
    def test_catalog_loads_with_hermes_yaml_and_without_pyyaml(self):
        import types
        import yaml as parser  # stands in for the parser behind hermes_yaml
        calls = []
        fake = types.ModuleType("hermes_yaml")
        fake.safe_load = lambda text: calls.append(1) or parser.safe_load(text)
        saved = {k: sys.modules.get(k) for k in ("yaml", "hermes_yaml")}
        sys.modules.update({"yaml": None, "hermes_yaml": fake})
        try:
            spec = importlib.util.spec_from_file_location("source_first_registry_stock", ROOT / "registry.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertIn("front-web", mod.load()["domains"])
            self.assertTrue(calls)
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v


class Registration(unittest.TestCase):
    class Ctx:
        def __init__(self, settings=None):
            self.settings, self.calls = settings or {}, []

        def get_config(self, key, default=None):
            return self.settings.get(key, default)

        def __getattr__(self, name):
            return lambda *a, **k: self.calls.append((name, a, k))

    def test_registers_public_surfaces(self):
        ctx = self.Ctx()
        es.register(ctx)
        names = [c[0] for c in ctx.calls]
        for want in ("register_skill", "register_system_prompt_section", "register_command",
                     "register_cli_command"):
            self.assertIn(want, names)
        hooks = sorted(c[1][0] for c in ctx.calls if c[0] == "register_hook")
        self.assertEqual(hooks, ["post_tool_call", "pre_llm_call", "pre_tool_call", "transform_tool_result"])
        self.assertTrue((ROOT / "skills" / "consult" / "SKILL.md").is_file())

    def test_broken_user_file_falls_back_to_default(self):
        ctx = self.Ctx({"sources_file": "/nonexistent/sources.yaml"})
        es.register(ctx)
        section = [c for c in ctx.calls if c[0] == "register_system_prompt_section"][0]
        self.assertIn("front-web", section[1][1])


if __name__ == "__main__":
    unittest.main()
