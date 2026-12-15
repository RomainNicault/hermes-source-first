# Changelog

## 0.10.0

- The starter catalog keeps generic professional practice only. Removed: Ghost theme sources (`ghost-theme-docs`, `gscan-rules`; one product, not the front-end domain) and laws (`cnil-electronic-prospecting`, `us-code-can-spam`; they depend on the user's country). To keep them, copy their entries into your own `sources_file`. CONTRIBUTING gains a "Practice, not law" gate.
- The README table has one row per domain and publisher (for example, one Cloudflare row), with every source still linked by its full name.

## 0.9.2

- The README lists every source of the starter catalog with its full name, author or publisher, and a link. The table is generated from `sources/default.yaml` (`python3 tools/readme_catalog.py`); a test fails when they drift apart.
- Each catalog source now carries `author` and `url` fields (see the template in `CONTRIBUTING.md`). The plugin reads no network for them.

## 0.9.1

- The Docker write reminder now covers Compose override and variant files (`compose.override.yaml`, `docker-compose.cpu.yml`) and suffixed Dockerfiles (`Dockerfile.dev`, `build.Dockerfile`). Edits to these files triggered no reminder before.

## 0.9.0

- Works on a stock Hermes install: YAML is read with Hermes's public `hermes_yaml.safe_load` (PyYAML is only a fallback outside Hermes).
- The usage journal moves to `<hermes home>/plugin-data/source-first/journal.jsonl`, resolved at each use through Hermes's plugin storage, so it follows the active profile. A 0.8 journal at `<hermes home>/source-first/journal.jsonl` is moved there once.
- The recommended npm tools are pinned to an exact version (`modern-web-guidance@1.0.4`, `ctx7@0.13.3`) instead of `@latest`.

## 0.8.1

- `check` stops calling the GitHub API at the first rate-limit answer and marks the remaining pinned sources with one clear message (set `GITHUB_TOKEN` or `GH_TOKEN`). Anonymous access allows 60 calls per hour; the starter catalog pins about 40 sources.

## 0.8.0

- Source evaluation grid in `CONTRIBUTING.md`: four gates (authority, agent access, right to use, generic), then ranking (recency, tracking, LLM format, coverage, density).
- `reviewed:` date for sources with no repository and no feed; `check` reports them `stale` after 180 days. The 22 such sources added in 0.7.0 are dated.

## 0.7.0

Starter catalog built around what Hermes users do every day. Nine new domains:

- `hermes`: Hermes docs, Nous Research's `hermes-agent` skill, plugin guide and catalog rules. Writing `.hermes/config.yaml` or a `plugin.yaml` triggers it.
- `agent-craft`: Agent Skills specification, Anthropic `skill-creator`, Anthropic Engineering, OpenAI prompt engineering guide. Writing a `SKILL.md` triggers it.
- `llm-providers`: Anthropic, OpenAI, Gemini and OpenRouter API docs.
- `agent-security`: OWASP cheat sheets (AI agents, prompt injection, secrets) and Simon Willison on prompt injection.
- `productivity-apis`: Google Workspace and Microsoft Graph.
- `browser-automation`: Playwright, RFC 9309.
- `social-platforms`: X, LinkedIn, Reddit and Meta developer policies.
- `email-outreach`: Gmail and Yahoo sender requirements, RFC 8058, CNIL, CAN-SPAM.
- `content-seo`: Google Search Central.

The prompt index now covers content and skills, not only code and config.

## 0.6.0

- Source First as a platform: a starter catalog you extend, `CONTRIBUTING.md` and a pull request template for new sources.
- The bundled `consult` skill covers writing and revising skills.

## 0.5.1

- `usage` counts topic hints together with write reminders per domain.

## 0.5.0

- First public release.
