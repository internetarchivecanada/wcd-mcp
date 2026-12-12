# wcd-mcp

A read-only [MCP](https://modelcontextprotocol.io) server for the **Wikipedia Citations Database** (WCD) from Wayback
Machine Labs, Internet Archive: <https://wayback-labs.sf.archive.org/wcd/>. The database holds every footnote, short
footnote, citation template and external link of the English Wikipedia articles in one dump (now `enwiki-20261201`,
7,272,048 articles), parsed from their wikitext, plus each URL they cite and whether it has an archive copy.

With this server an AI assistant can look up an article's citations, find every article that cites a URL or site, search
by author, title, work or publisher, and group repeats of the same citation. It only reads.

## Use the hosted server (nothing to install)

The server runs at

```
https://wayback-labs.sf.archive.org/wcd-mcp/mcp
```

It is open (no key, no sign-in) and uses MCP's streamable HTTP transport.

Claude Code:

```sh
claude mcp add --transport http wcd https://wayback-labs.sf.archive.org/wcd-mcp/mcp
```

Add `--scope user` to have it in every project. Other MCP clients that take a server URL (for example Claude's
custom connectors, Cursor, VS Code, the MCP Inspector) only need the address above.

If your client says `UNABLE_TO_GET_ISSUER_CERT_LOCALLY`: the site's certificate is from Let's Encrypt's newer chain
(intermediate `YE2`, root `ISRG Root YE`, cross-signed by `ISRG Root X2` and `X1`), and a machine that sets its own CA bundle
(for example `NODE_OPTIONS=--use-openssl-ca` with `SSL_CERT_FILE`) may not have those roots. Clients with default settings
connect fine; otherwise update the CA bundle or run the server yourself (below).

## Run it yourself (stdio)

Needs [uv](https://docs.astral.sh/uv/). The script lists its own dependencies (`mcp<2`, `httpx`).

```sh
git clone https://github.com/internetarchivecanada/wcd-mcp
claude mcp add wcd -- uv run --script "$PWD/wcd-mcp/server.py"
```

or in any client's JSON config:

```json
{ "mcpServers": { "wcd": { "command": "uv", "args": ["run", "--script", "/full/path/to/wcd-mcp/server.py"] } } }
```

The local copy calls the public website, so it needs an internet connection but nothing else. To serve it over HTTP
yourself: `WCD_MCP_TRANSPORT=streamable-http uv run --script server.py` (listens on `127.0.0.1:8466`, path `/mcp`).

## Tools

| tool | what it does |
|---|---|
| `wcd_overview` | totals, which dump and scope, row counts by kind and template, top cited sites, articles with the most unique citations |
| `wcd_find_articles` | articles whose title starts with some text; sort by title or by unique citation count; 100 per page |
| `wcd_get_article` | one article by `page_id`: metadata, counts by kind, and its citations (optionally one kind, with wikitext, with rendered-page links no citation contains) |
| `wcd_search_citations` | search all citations by URL prefix, site, citation template, or words in title / work / authors / publisher; filter by kind and by archived or not; `limit` rows per call; `group=true` collapses citations that look the same (same URL, DOI, title and first author, ISBN or footnote text) into one row with a count and example articles; `added_from` / `added_to` (`2019`, `2019-05` or `2019-05-17`) and `sort=oldest_added\|newest_added` use the date a citation's URL first appeared in its article |
| `wcd_cited_sites` | cited sites (hosts), most-cited first, optionally by prefix |

Row kinds: `ref` (`<ref>` footnote), `note` (`{{efn}}`, `{{refn}}`), `sfn` (short footnote), `cite` (citation template
outside a footnote), `nested` (second or later citation template inside a footnote or note; `parent_seq` is the
footnote's `seq`), `link` (external link outside footnotes). A `<ref name=… />` that repeats an earlier footnote adds to
that footnote's `reuse_count` and is not a new row. Searches on title, work, authors and publisher match every word in
any order (authors are stored as "Last, First"); words under 3 letters are slow, and the site stops any search after 30
seconds (the tool then returns an `error` asking you to narrow it). Grouping is a best guess, not proof of the same
source; if a search matches too many citations to group in 15 seconds, only the first 10,000 matches are grouped and
the reply says so (`grouped_first_matches_only`).

**When a citation was added.** Rows that have a URL carry `first_ts` (the date of the first revision of the article
that contains the URL, with `first_rev` as that revision's id), taken from Wikipedia's full edit history as of
2026-11-01. `runs` greater than 1 means the URL was removed and added again (`run_ts` is the latest addition),
`present: false` means it was no longer in the article at that dump, and `how` says so when the match was loose
(for example `http` changed to `https`). Citations added after 2026-11-01, on newer pages, or without a URL
have no date, and `sort` leaves them out. Grouped rows carry `first_min` and `first_max`.

## Files

- `server.py`: the server (stdio by default; HTTP with `WCD_MCP_TRANSPORT=streamable-http`). Settings are environment
  variables, listed at the top of the file.
- `test_client.py`, `test_http.py`: start or connect to the server and call every tool once
  (`uv run --script test_client.py`, `uv run --script test_http.py [URL]`).
- `deploy/run.sh`: how the hosted copy is started on the Wayback Machine Labs studio (a launchd service behind Caddy at
  `/wcd-mcp/`; it fetches the JSON pages from the local WCD app and returns public links).

Made by Claude, an AI model made by Anthropic, working in Claude Code at the direction of Mark Graham (Internet Archive).
Mark Graham decided what it should be and what it should cover; Claude did the research and wrote the code.
