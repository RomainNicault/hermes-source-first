# Contributing a source

The starter catalog (`sources/default.yaml`) is meant to grow with the people who use it. If there is a source that every agent in your field should use before its own memory, add it.

## How a source is judged

Quality first, format second: an official HTML page beats a third-party `llms.txt`.

**Gates.** A source that fails one of these stays out.

| Gate | Question |
|---|---|
| Authority | Is it published by the vendor of the thing, a standards body, or a recognized expert in the field? No aggregators, unofficial mirrors or SEO content. |
| Agent access | Can an agent read it from a terminal, without a browser, a login or a bot-wall workaround? A page that answers 403 to `curl` fails. |
| Right to use | Can it at least be read and cited? State the license or terms, or `unverified (link only)`. The plugin points to sources; it never copies them. |
| Generic | Is it useful to many users of the domain, not tied to one project, product niche or company setup? Project-specific sources belong in your own `sources_file`. |
| Practice, not law | Does it teach how the work is done well (vendor guidance, standards, platform rules of use)? Laws and regulator guidance depend on the user's country: keep them in your own `sources_file`. |

**Ranking.** Among sources that pass, prefer the one that scores better on:

| Criterion | Strong | Weak |
|---|---|---|
| Recency | Current version, updated this year | Undated page |
| Tracking | Git repository we can pin, or an RSS/Atom feed | No change signal (then set `reviewed:`) |
| LLM format | Search CLI, `llms.txt`, Markdown, a vendor skill | Heavy HTML; JavaScript required |
| Coverage | Answers the real questions of the domain | Generalities |
| Density | A focused page or cheat sheet | A portal home page |

Two to four sources per domain: the best ones, not every good one. A new domain is welcome when it comes with at least one source that passes the gates.

## Template

```yaml
domains:
  my-domain:                       # lowercase, short
    title: Human title (what it covers)
    files: ["*.ext", "config.name"] # files whose first write triggers the reminder; [] for none
    topics: ["keyword", "two words"] # optional: user-message keywords that trigger a consult hint
    sources:
      - id: my-source              # unique within the domain
        name: Publisher, what it is
        author: Publisher or expert    # who maintains it, shown in the README catalog
        url: https://example.org/page  # human-readable page, linked from the README catalog
        kind: tool                 # tool | doctrine | reference | reading
        consult: 'exact command or URL the agent runs to query it'
        markers: ["string seen in the consult command"]  # how the plugin detects a consultation
        repo: owner/repo           # optional, for drift checks
        path: path/in/repo.md      # required with repo
        pin: <40-hex commit you reviewed>  # required with repo
        license: Apache-2.0        # or proprietary, or "unverified (link only)"
        reviewed: 2026-12-09       # sources with no repo and no feed: date you last read it; `check` reports `stale` after 180 days
        # reading sources only:
        # feed: https://example.org/feed.xml
        # links:
        #   - {title: "Key article", url: "https://example.org/article"}
```

Kinds:

- **tool**: queried at each real question (search CLI, docs service).
- **doctrine**: an expert skill read without installing it, then distilled by selection into the user's own skills.
- **reference**: a standard or guide to audit a setup or compare a local rule.
- **reading**: articles with no agent package; give a `feed`, a search URL in `consult`, and optional `links`. All URLs must be `https://`.

## Check before you open the PR

```bash
python3 tools/readme_catalog.py                # regenerate the README catalog table
python3 -m unittest discover -s tests          # catalog is well formed, README in sync
hermes plugins validate .
hermes source-first show my-domain            # with the plugin installed from your branch
hermes source-first check                      # your pin reads as `current`
```

Run the `consult` command yourself once and make sure it answers.

In the PR description, say who maintains the source and why an agent should use it first. One domain or source per PR keeps review quick.

## Code changes

Bug fixes and features are welcome too. Keep the plugin on Hermes's public surfaces (hooks and `register_*` APIs), standard library only, and add a test with the change.
