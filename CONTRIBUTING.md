# Contributing a source

The starter catalog (`sources/default.yaml`) is meant to grow with the people who use it. If there is a source that every agent in your field should use before its own memory, add it.

## What gets in

A source joins the starter catalog when it meets all of these:

1. **Maintained by an authority**: the vendor of the product, a standards body, or a recognized expert in the field. No aggregators, no unofficial mirrors, no SEO content.
2. **Usable by an agent**: there is a concrete way to query it from a terminal: a search CLI, an `llms.txt` or Markdown docs, an expert skill readable with `hermes skills inspect`, or an RSS/Atom feed plus a search URL.
3. **Generic**: useful to many users of the domain, not tied to one project or company setup. Project-specific sources belong in your own `sources_file`.
4. **License stated**: the source's license or terms, or `unverified (link only)`. The plugin points to sources, it never copies them.
5. **Kept alive**: if it has a git repository, pin the commit you reviewed so `hermes source-first check` can report upstream changes.

A new domain is welcome when it comes with at least one source that meets these rules.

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
        kind: tool                 # tool | doctrine | reference | reading
        consult: 'exact command or URL the agent runs to query it'
        markers: ["string seen in the consult command"]  # how the plugin detects a consultation
        repo: owner/repo           # optional, for drift checks
        path: path/in/repo.md      # required with repo
        pin: <40-hex commit you reviewed>  # required with repo
        license: Apache-2.0        # or proprietary, or "unverified (link only)"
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
python3 -m unittest discover -s tests          # catalog is well formed
hermes plugins validate .
hermes source-first show my-domain            # with the plugin installed from your branch
hermes source-first check                      # your pin reads as `current`
```

Run the `consult` command yourself once and make sure it answers.

In the PR description, say who maintains the source and why an agent should use it first. One domain or source per PR keeps review quick.

## Code changes

Bug fixes and features are welcome too. Keep the plugin on Hermes's public surfaces (hooks and `register_*` APIs), standard library only, and add a test with the change.
