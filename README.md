# Source First

![Source First](assets/banner.png)

**Your model learned the web platform, Cloudflare and Python tooling a year ago. Source First makes your Hermes agent check the official guidance before it writes.**

```bash
hermes plugins install source-first
```

Models write code from memory, and memory ages: deprecated APIs, last year's config keys, a JavaScript workaround for something the browser now does natively. Browser teams, vendors and standards bodies now publish guidance built for agents. Source First sends your agent to it at the moment that matters: right before it writes a file.

## Before and after

In a test session, the agent was asked for a modal that closes when the user clicks outside it.

- **Without Source First**, it wrote the classic JavaScript workaround from memory.
- **With Source First**, its first write to an `.html` file triggered a reminder. It queried Modern Web Guidance (Chrome, Edge, Firefox and MDN), then used the platform feature, with a fallback for browsers that lack it:

```html
<dialog id="menu" closedby="any">…</dialog>
```

No prompt change, no extra instruction from the user.

## In action

![Write reminder](assets/shot-1-reminder.png)
![Sources of a domain](assets/shot-2-refs.png)
![Drift check](assets/shot-3-drift.png)

## Sources you can trust

A source enters the default catalog only if a vendor, a standards body or a recognized expert maintains it:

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

Add your own sources or pin the versions you reviewed in one YAML file (see [Configure](#configure)).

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
| `hermes source-first check [--json]` | Compares pinned sources with upstream and reports drift, so you know when a rule you distilled has changed. |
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
- Optional GitHub token: `check` sends `GITHUB_TOKEN` or `GH_TOKEN` to `api.github.com` only when Hermes exposes it to the active agent (higher rate limit). Authenticated requests never follow redirects; outside Hermes the check is anonymous. No credential file is read.
- The plugin runs no command itself. It proposes commands that the agent runs through Hermes's normal tools and approvals. Some download and execute third-party code: `npx modern-web-guidance@latest`, `npx -y ctx7@latest`, the `cf` CLI. Commit pins only detect upstream drift; they do not freeze the npm packages or documents an agent reads.
- Local reads: the bundled catalog and the YAML files named in `sources_file`.
- The hooks read tool names, arguments and the user message in memory to detect writes, topics and consultations; nothing is sent. With `reminder: block`, the first covered write per domain and session is refused once.
- The usage journal (`$HERMES_HOME/source-first/journal.jsonl`; `journal_file: off` disables it) stores one line per hint, reminder or consultation: timestamp, event, session id, domain and source id. No arguments, paths or message content.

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
