# Source First

![Source First](assets/banner.png)

**Give your Hermes agent the expert sources it should draw on first, domain by domain: in every session, and whenever it writes a skill.**

```bash
hermes plugins install source-first
```

Source First is a platform, not a fixed list. It keeps a catalog of expert sources per domain (vendor guidance, standards, recognized experts), tells your agent to use them before its own memory, and reminds it at the right moment. It ships with a starter catalog. You shape it to your own domains, and the community grows it.

## How the value builds up

| Layer | Who shapes it | Where |
|---|---|---|
| Starter catalog | This repository and its contributors | `sources/default.yaml` |
| Your catalog | You: add domains and sources, drop what you don't use, pin the versions you reviewed | One or more YAML files (`sources_file`) |
| Your agent | Draws on your catalog first, cites what it used | Prompt index, bundled skill, reminders |

The plugin is the same for everyone. What your agent gains depends on the catalog you give it.

## What your agent does with it

**In a session.** Before it relies on memory in a covered domain, the agent queries the source: a search CLI, hosted docs, or a vendor's expert skill read without installing it. It applies what fits your project and cites the source.

For example, asked for a modal that closes on an outside click, an agent working from memory wrote the classic JavaScript workaround. With the Source First reminder on, its first write to an `.html` file triggered a reminder; it queried Modern Web Guidance (Chrome, Edge, Firefox and MDN) and used the platform feature, with a fallback for browsers that lack it:

```html
<dialog id="menu" closedby="any">…</dialog>
```

**When it writes or revises a skill.** The agent compares the rule it is about to write with the expert source, keeps what fits your environment, and records the source's repository, path and commit next to the distilled rule. Your skills stay short and grounded, and `hermes source-first check` tells you when an upstream source changed under a rule you distilled.

## In action

![Write reminder](assets/shot-1-reminder.png)
![Sources of a domain](assets/shot-2-refs.png)
![Drift check](assets/shot-3-drift.png)

## Starter catalog

A source enters the starter catalog only if a vendor, a standards body or a recognized expert maintains it:

| Domain | Sources |
|---|---|
| Web platform | Modern Web Guidance (Chrome, Edge, Firefox, MDN); Ghost theme docs; GScan rules |
| Library APIs | Context7 |
| Cloudflare | `cf cli search`; Cloudflare's own agent skills; Cloudflare docs `llms.txt` |
| Python tooling | Trail of Bits `modern-python` |
| Linux administration | Ubuntu Server docs; Brendan Gregg's USE Method; systemd man pages |
| GitHub CI | GitHub Docs (workflow syntax, required checks); actionlint |
| Docker | Docker's agent skills (Compose, builds); Docker docs |
| SQLite | sqlite.org (PRAGMA, WAL, backup, STRICT tables); Python `sqlite3` docs |
| UX and design | Nielsen Norman Group; Luke Wroblewski |
| Hermes itself | Hermes docs; Nous Research's `hermes-agent` skill; plugin guide and catalog rules |
| Agent craft (skills, prompts, context) | Agent Skills specification; Anthropic `skill-creator`; Anthropic Engineering; OpenAI prompt engineering guide |
| LLM providers | Anthropic, OpenAI, Gemini and OpenRouter API docs |
| Agent security | OWASP cheat sheets (AI agents, prompt injection, secrets); Simon Willison on prompt injection |
| Productivity APIs | Google Workspace (CLI guide, OAuth scopes); Microsoft Graph docs |
| Browser automation | Playwright best practices and locators; Playwright MCP; RFC 9309 (robots.txt) |
| Social platforms | X developer policy; LinkedIn community policies and API; Reddit Data API terms; Meta platform policy |
| Email outreach | Gmail and Yahoo sender requirements; RFC 8058 (one-click unsubscribe); CNIL; CAN-SPAM |
| Content and SEO | Google Search Central (helpful content, AI content, spam policies, structured data, blog) |

Make it yours in one YAML file: see [Configure](#configure).

## Contribute a source

Know a source every agent in your field should use first? Add it to `sources/default.yaml` with a pull request. A new domain is welcome too. [CONTRIBUTING.md](CONTRIBUTING.md) gives the admission criteria and a template; it takes a few minutes.

## Why a plugin, not more skills

Installing every vendor skill bloats the skill index, and most installed skills are never opened. Source First adds **one line** to the prompt and installs **no third-party skill**. Sources are queried on demand, read with `hermes skills inspect`, and cited.

## How it works

| Surface | Behavior |
|---|---|
| Prompt index | One line (under 600 characters) naming the covered domains. |
| Write reminder | The first write per domain and session, with no source consulted yet: `warn` (default) appends the sources to query to the tool result; `block` (opt-in) refuses that write once, and the retry passes; `off` does nothing. |
| Topic hint | When the user message matches a domain's topics (for example UX or SQLite), a short consult hint is injected once per session and domain. |
| Bundled skill `source-first:consult` | How to query each kind of source. Plugin skills are not listed in the skill index, so it costs nothing until loaded. |
| `/refs <domain>` | Lists a domain's sources and the command to run. |
| `hermes source-first list \| show <domain>` | Same listing from the agent's terminal. |
| `hermes source-first check [--json]` | Compares pinned sources with upstream and reports drift, so you know when a rule you distilled has changed. Sources with no repository carry a `reviewed:` date and turn `stale` after 180 days. |
| `hermes source-first usage [--days N]` | Which sources your sessions consulted, and how many sessions of each domain were reminded or hinted, from a local journal. An estimate: it counts consultation markers in tool arguments, not successful reads, and sources sharing a repository can be credited together. |

The `hermes source-first` subcommands are not registered when `plugins.isolation: host` is set; use `/refs <domain>` or the bundled skill instead.

Source kinds:

- **tool**: a search CLI queried at each real question (`npx modern-web-guidance search`, Context7, `cf cli search`).
- **doctrine**: an expert skill read with `hermes skills inspect`, never installed; the rules that fit are distilled into your own skills with their source and commit.
- **reference**: a standard or guide to audit a host or compare a local rule.
- **reading**: articles with no agent package (NN/g, LukeW). The agent reads, then cites title and link; it copies nothing. `check` reports `broken` when the feed is empty or a cited link fails.

## Configure

Settings live under `plugins.entries.source-first.settings` in `config.yaml`:

```yaml
plugins:
  entries:
    source-first:
      settings:
        reminder: warn           # warn (default) | block | off
        disabled_domains: [linux]
        sources_file: ~/.hermes/source-first.yaml
```

`reminder: off` stops reminders and topic hints only; consultations are still journaled unless `journal_file: off`. `sources_file` takes one file or several files separated by `:` (`os.pathsep`), merged in order, later files winning. Each file uses the catalog format (`sources/default.yaml`): new domains are added, domain fields replace, sources merge by `id`. Pin the commit you last reviewed and `check` reports upstream drift for your setup:

```yaml
domains:
  front-web:
    sources:
      - id: modern-web-guidance
        pin: <commit you distilled>
```

## Network and data

- The plugin itself uses the network only in `hermes source-first check`: one HTTPS GET to `api.github.com` per pinned source, and one HTTPS GET per `reading` feed and cited link (default catalog: NN/g, LukeW, sqlite.org, docs.python.org, simonwillison.net; plus any URL in your `sources_file`). Non-HTTPS URLs are refused.
- Anonymous GitHub API access allows 60 calls per hour, and the starter catalog pins about 40 sources: set a token if you run `check` more than once an hour or add many pinned sources.
- Optional GitHub token: `check` sends `GITHUB_TOKEN` or `GH_TOKEN` to `api.github.com` only when Hermes exposes it to the active agent (higher rate limit). Authenticated requests never follow redirects; outside Hermes the check is anonymous. No credential file is read.
- The plugin runs no command itself. It proposes commands that the agent runs through Hermes's normal tools and approvals. Some download and execute third-party code: `npx modern-web-guidance`, `npx ctx7`, the `cf` CLI. The catalog pins these npm packages to an exact version; commit pins only detect upstream drift, they do not freeze the documents an agent reads.
- Local reads: the bundled catalog and the YAML files named in `sources_file`.
- The hooks read tool names, arguments and the user message in memory to detect writes, topics and consultations; nothing is sent. With `reminder: block`, the first covered write per domain and session is refused once.
- The usage journal (`<hermes home>/plugin-data/source-first/journal.jsonl`, under the active profile; `journal_file: off` disables it) stores one line per hint, reminder or consultation: timestamp, event, session id, domain and source id. No arguments, paths or message content.

## Prior art

- `enterprise-pathfinder` routes SAP questions to official sources: same idea, one domain.
- `nvidia-skills` finds and installs NVIDIA skills: one vendor, installs.
- `skill-hint`, `hermes-skill-router`, `triage` route among installed skills; Source First sources skills you have not installed.
- `security-guidance` (bundled) checks writes for dangerous patterns; its warn mode inspired `reminder: warn`.
- Tessl and Context7 are registries and services; here they can be sources.

## Develop

```bash
python3 -m unittest discover -s tests
hermes plugins validate .
```

## License

MIT, for this plugin's code and catalog only. Catalog entries point to third-party sources, which keep their own licenses and terms: citing a source does not license republishing an adaptation of it under MIT (for example CC BY-SA content).