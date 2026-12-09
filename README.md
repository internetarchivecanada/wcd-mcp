# wcd-mcp

A read-only [MCP](https://modelcontextprotocol.io) server for the **Wikipedia Citations Database** at
<https://wayback-labs.sf.archive.org/wcd/>: every footnote, short footnote, citation template and external link of the
English Wikipedia articles in one dump (now `enwiki-20261201`, 7,272,048 articles), with each URL they cite.

It calls the site's own JSON pages (every page answers `?format=json`); it needs no database access and no key.

## Tools

| tool | what it does |
|---|---|
| `wcd_overview` | totals, which dump and scope, row counts by kind and template, top cited sites, most-cited articles |
| `wcd_find_articles` | articles whose title starts with some text; sort by title or by citation count; 100 per page |
| `wcd_get_article` | one article by `page_id`: metadata, counts by kind, and its citations (optionally one kind, with wikitext, with rendered-page links no citation contains) |
| `wcd_search_citations` | search all citations by URL prefix, site, citation template, or words in title / work / authors / publisher; filter by kind and by archived or not; `limit` rows per call |
| | `group=true` on `wcd_search_citations` collapses citations that look the same (same URL, DOI, title and first author, ISBN or footnote text) into one row with a count and example articles |
| `wcd_cited_sites` | cited sites (hosts), most-cited first, optionally by prefix |

Row kinds: `ref` (`<ref>` footnote), `note` (`{{efn}}`, `{{refn}}`), `sfn` (short footnote), `cite` (citation template outside
a footnote), `nested` (second or later citation template inside a footnote or note; `parent_seq` is the footnote's `seq`),
`link` (external link outside footnotes). A `<ref name=… />` that repeats an earlier footnote adds to that footnote's
`reuse_count` and is not a new row. Searches on title, work, authors and publisher match every word in any order
(authors are stored as "Last, First"); words under 3 letters are slow, and the site stops any search after 30 seconds
(the tool then returns an `error` asking you to narrow it).

## Run it

Needs [uv](https://docs.astral.sh/uv/). The script lists its own dependencies (`mcp<2`, `httpx`).

```sh
uv run --script server.py          # stdio transport
uv run --script test_client.py     # starts the server and calls every tool once
```

Add it to Claude Code:

```sh
claude mcp add wcd -- uv run --script /Users/markgraham/tmp/wcd-mcp/server.py
```

or, for any MCP client that reads a JSON config (Claude Desktop, `.mcp.json`):

```json
{ "mcpServers": { "wcd": { "command": "uv", "args": ["run", "--script", "/Users/markgraham/tmp/wcd-mcp/server.py"] } } }
```

`WCD_BASE` (environment variable) points it at another copy of the site.
