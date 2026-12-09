---
name: consult
description: "Use before coding in a covered domain. Query expert sources."
---

# Consult expert sources

Model knowledge ages; maintained expert sources do not. Query them before writing code or config in a covered domain.

1. **Local first.** A project skill or AGENTS.md rule that covers the task wins on environment, access and proven pitfalls.
2. **Find the source.** `hermes source-first show <domain>` (terminal) lists the sources and the command to run; the user can type `/refs <domain>`. Domains are in the "Expert sources" line of the system prompt. Listing is not consulting: run the source itself.
3. **Query by kind.**
   - `tool`: run the command for the capability at hand, one capability per query, generic words (no framework or project names).
   - `doctrine`: read it with `hermes skills inspect <id>`. Never install it: take only the rules that fit, and cite the source.
   - `reading`: articles and guides with no repo. Fetch the feed or search page, read the matching articles, then cite title and URL. Quote nothing beyond a few words; never copy content into the vault.
   - `reference`: compare the local rule or the host with it; record each gap as kept or set aside, with a reason.
4. **Apply and cite.** Use what fits the local rules. Name the source (guide id, library id, doctrine path) in the reply. Citing does not license copying: distill rules in your own words or quote briefly, and respect share-alike terms (CC BY-SA).
5. **On failure** (network, quota), say so. Never present model memory as checked.

When a doctrine is distilled into a local skill, record its repo, path and commit next to the rule, so `hermes source-first check` can report upstream drift.
