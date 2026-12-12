#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.2,<2", "httpx>=0.27"]
# ///
"""MCP server for the Wikipedia Citations Database (WCD) at https://wayback-labs.sf.archive.org/wcd/

The WCD holds every footnote, short footnote, citation template and external link of the English Wikipedia articles
in one dump, parsed from their wikitext, plus each URL they cite and every external link on the rendered page.
Each page of the site answers ?format=json; this server turns those pages into tools. It only reads.

Run:  uv run --script server.py            (stdio transport: the client starts it)
      WCD_MCP_TRANSPORT=streamable-http uv run --script server.py     (HTTP: one shared server people connect to)

Environment (all optional):
  WCD_BASE            the site's public address (used for the links in results); default the Wayback Machine Labs site
  WCD_API_BASE        where to fetch the JSON pages from, if not WCD_BASE (the hosted copy uses http://127.0.0.1:8370)
  WCD_MCP_TRANSPORT   stdio (default) or streamable-http
  WCD_MCP_HOST/PORT   HTTP listen address, default 127.0.0.1:8466
  WCD_MCP_HOSTS       extra Host header values to accept over HTTP, comma separated (the public host name is built in)
"""
import os
from typing import Literal, Optional
from urllib.parse import quote, urlsplit

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

BASE = os.environ.get("WCD_BASE", "https://wayback-labs.sf.archive.org/wcd").rstrip("/")
API = os.environ.get("WCD_API_BASE", BASE).rstrip("/")
PUBLIC_HOST = urlsplit(BASE).netloc
UA = "wcd-mcp/1.0 (read-only client)"
# The site stops a search after 30 s; wait a little longer so its own "too slow" message reaches us.
TIMEOUT = httpx.Timeout(45.0, connect=10.0)

Kind = Literal["ref", "note", "sfn", "cite", "nested", "link"]
SearchField = Literal["url", "host", "template", "title", "work", "authors", "publisher"]

_hosts = [PUBLIC_HOST, "127.0.0.1:*", "localhost:*", "[::1]:*"] + [h for h in os.environ.get("WCD_MCP_HOSTS", "").split(",") if h]
mcp = FastMCP(
    "wcd",
    host=os.environ.get("WCD_MCP_HOST", "127.0.0.1"), port=int(os.environ.get("WCD_MCP_PORT", "8466")),
    stateless_http=True, json_response=True,           # no per-client state, so restarts and proxies are harmless
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=_hosts),
    instructions=(
        "Read-only access to the Wikipedia Citations Database: the citations and external links of English Wikipedia "
        "articles, parsed from one Wikipedia dump (see wcd_overview for which). Row kinds: ref = <ref> footnote; "
        "note = {{efn}}/{{refn}} note; sfn = short footnote; cite = citation template outside a footnote; "
        "nested = second or later citation template inside a footnote or note (parent_seq = the footnote's seq); "
        "link = external link outside footnotes. A <ref name=… /> that repeats an earlier footnote is not a new row; "
        "it adds to that footnote's reuse_count. n_citations counts every kind except link; n_unique_citations counts "
        "only footnotes with different text (a footnote repeated word for word, such as the same short footnote used "
        "hundreds of times, counts once), and is the better measure of how many sources an article has. "
        "To search by URL give a URL prefix such as 'nytimes.com/1998' (field=url). Searches on title, work, authors "
        "and publisher match every word you give, in any order, and need words of at least 3 letters to be fast. "
        "Broad URL-prefix or very common-word searches can hit the site's 30-second limit; the tool then returns an "
        "error message telling you to narrow the search. "
        "Citations that have a URL carry first_ts: the date of the first revision of the article that contains the URL "
        "(first_rev is that revision's id), from Wikipedia's edit history as of 2026-11-01. runs > 1 means the URL was "
        "removed and added again (run_ts is the latest addition); present=false means it was no longer in the article "
        "at that dump; how says the match was loose if it is not 'exact'. Citations added after 2026-11-01, on newer "
        "pages, or without a URL have no first_ts."
    ),
)


def _get(path: str, **params) -> dict:
    params = {k: v for k, v in params.items() if v not in (None, "")}
    params["format"] = "json"
    try:
        r = httpx.get(f"{API}/{path.lstrip('/')}", params=params, headers={"User-Agent": UA},
                      timeout=TIMEOUT, follow_redirects=True)
    except httpx.HTTPError as e:
        raise RuntimeError(f"could not reach the WCD site: {e!r}") from e
    if r.status_code == 404:
        raise ValueError(f"not found: {path}")
    if r.status_code == 503:
        raise RuntimeError("the WCD site says its database is being loaded; try again in a few minutes")
    r.raise_for_status()
    return r.json()


def _wiki(title: str, rev: Optional[int] = None) -> str:
    if rev:
        return f"https://en.wikipedia.org/w/index.php?oldid={rev}"
    return "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="/:,()'")


def _page(n: Optional[int]) -> int:
    return max(1, int(n or 1))


@mcp.tool()
def wcd_overview(top_hosts: int = 10) -> dict:
    """Totals for the whole database, the dump it came from, and the most-cited sites.

    Returns article, citation, URL and site counts, the share of citations with an archive URL, row counts by kind
    and by citation template, the articles with the most unique citations (footnotes with different text), and the top cited sites. Call this first to learn which
    Wikipedia dump the data is from and what it covers.
    """
    s = _get("")["s"]
    return {
        "dump": s["meta"].get("dump"),
        "scope": s["meta"].get("scope"),
        "loaded_at": s["meta"].get("loaded_at"),
        "articles": s["articles"], "disambiguation_pages": s["disambig"], "articles_with_no_citation": s["uncited"],
        "citation_and_link_rows": s["citations"], "distinct_cited_urls": s["cited_urls"],
        "distinct_cited_sites": s["cited_hosts"], "distinct_external_links_on_rendered_pages": s["linked_urls"],
        "citations_with_a_url": s["with_url"], "citations_with_an_archive_url": s["with_archive"],
        "archive_urls": s["archive_urls"], "archive_urls_that_are_wayback_captures": s["wayback_archive"],
        "rows_by_kind": s["by_kind"], "top_templates": s["templates"],
        "top_cited_sites": s["hosts"][: max(0, min(top_hosts, len(s["hosts"])))],
        "most_cited_articles_by_unique_citations": [
            {"page_id": t["page_id"], "title": t["title"], "n_unique_citations": t["n"], "n_citations": t["total"]}
            for t in s["top"]],
        "site": BASE + "/",
    }


@mcp.tool()
def wcd_find_articles(title_prefix: str = "", sort: Literal["title", "citations"] = "title", page: int = 1) -> dict:
    """List articles whose title starts with the given text (case-insensitive), 100 per page.

    sort='citations' puts the articles with the most unique citations first (footnotes with different text; a
    footnote repeated word for word counts once). Each row has page_id (use it with wcd_get_article), title,
    wikitext length in bytes, n_unique_citations, citations (every footnote, repeats included), how many of them
    are archived, and the number of external links on the rendered page. An empty prefix lists every article (use sort='citations' for the biggest).
    """
    d = _get("articles", q=title_prefix.strip(), sort=sort, page=_page(page))
    rows = [{**{("n_unique_citations" if k == "n_unique" else k): v for k, v in r.items()}, "wikipedia_url": _wiki(r["title"]), "wcd_url": f"{BASE}/article/{r['page_id']}"} for r in d["rows"]]
    return {"rows": rows, "page": d["page"], "more_pages": d["more"]}


@mcp.tool()
def wcd_get_article(page_id: int, kind: Optional[Kind] = None, include_wikitext: bool = False,
                    max_citations: int = 200, include_unlisted_links: bool = False) -> dict:
    """One article: its metadata, row counts by kind, and its citations in page order.

    kind filters the rows to one kind. Rows carry the parsed citation fields (template, title, url, archive_url,
    dates, authors, work, publisher, doi, isbn, pages). include_wikitext adds each row's raw wikitext (large).
    Rows with a URL also carry first_ts (date first added to the article, from the 2026-11-01 edit history), first_rev,
    run_ts and runs (if removed and re-added), present (false: gone by 2026-11-01) and how (exact or a loose match).
    max_citations caps the rows returned (the article may have thousands; counts_by_kind always shows the totals).
    include_unlisted_links also returns external links on the rendered page that no citation row contains.
    """
    d = _get(f"article/{int(page_id)}", kind=kind)
    a = d["a"]
    rows = d["citations"]
    out_rows = []
    for c in rows[: max(0, max_citations)]:
        c = dict(c)
        if not include_wikitext:
            c.pop("wikitext", None)
        out_rows.append({k: v for k, v in c.items() if v not in (None, "", 0) or k in ("seq", "kind", "present") and v is not None})
    res = {
        "page_id": a["page_id"], "title": a["title"], "wikipedia_url": _wiki(a["title"], a.get("rev_id")),
        "wcd_url": f"{BASE}/article/{a['page_id']}", "revision": a.get("rev_id"), "revision_time": a.get("rev_timestamp"),
        "wikitext_bytes": a.get("length"), "is_disambiguation": a.get("is_disambig"),
        "n_unique_citations": a.get("n_unique"), "n_citations": a.get("n_citations"), "n_links_outside_footnotes": a.get("n_links"),
        "n_with_archive_url": a.get("n_archived"), "n_external_links_on_rendered_page": a.get("n_page_links"),
        "counts_by_kind": {c["kind"]: c["n"] for c in d["counts"]},
        "kind_filter": kind, "rows_matching": len(rows), "rows_returned": len(out_rows),
        "citations": out_rows,
    }
    if include_unlisted_links:
        extra = d.get("extra") or []
        res["links_on_rendered_page_not_in_any_citation"] = extra[:500]
        res["links_on_rendered_page_not_in_any_citation_total"] = len(extra)
    return res


@mcp.tool()
def wcd_search_citations(query: str, field: SearchField = "url", kind: Optional[Kind] = None,
                         archived: Optional[Literal["yes", "no"]] = None, page: int = 1, limit: int = 25,
                         group: bool = False, added_from: Optional[str] = None, added_to: Optional[str] = None,
                         sort: Optional[Literal["oldest_added", "newest_added"]] = None) -> dict:
    """Search citations across all articles, 100 per page, ordered by id (article then position).

    field='url': query is a URL prefix, e.g. 'nytimes.com/1998' or 'https://www.bbc.co.uk/news/' (http/https and
    www variants are tried). field='host': exact site, e.g. 'nytimes.com'. field='template': a citation template
    name, e.g. 'cite web'. field='title' | 'work' | 'authors' | 'publisher': every word must appear, in any order
    (authors are stored as 'Last, First'). kind restricts to one row kind. archived='yes' keeps citations that
    have an archive URL; 'no' keeps citations with a URL and no archive URL.
    group=True collapses citations the site thinks are the same (same URL ignoring http/https, www., #fragment and a
    trailing slash; else the same DOI; else the same title before any colon and first author; else ISBN; else the same
    footnote text) into one row each, most-repeated first. Grouped rows add n (times cited), n_articles and examples
    (up to five articles). It is a best guess, not proof of the same source. If the search matches too many citations
    to group in 15 s, only the first 10,000 matches are grouped and 'grouped_first_matches_only' is true.
    added_from / added_to keep citations whose URL first appeared in the article within that period, written as
    '2019', '2019-05' or '2019-05-17' (added_to is inclusive of that year, month or day), e.g. added_from='2015',
    added_to='2016' for citations first added in 2015 or 2016. They also work with an empty query when you give a
    kind or a date range. sort='oldest_added' or 'newest_added' orders results by that date and leaves out citations
    that have no date. Result rows carry first_ts, first_rev, run_ts, runs, present and how (see wcd_get_article);
    grouped rows carry first_min and first_max, the earliest and latest first-added dates in the group.
    The site returns 100 rows per page; limit (default 25, max 100) keeps only the first rows of that page to save
    space, and rows_on_site_page says how many the page had. Ask for page=2 etc. for the next 100.
    If the site's 30-second limit stops the search, 'error' says so; narrow it and retry.
    """
    d = _get("citations", q=query.strip(), **{"in": field}, kind=kind, archived=archived, page=_page(page),
             group="1" if group else None, since=added_from, until=added_to,
             sort={"oldest_added": "oldest", "newest_added": "newest"}.get(sort or ""))
    keep = d["rows"][: max(1, min(int(limit), 100))]
    rows = [{**{k: v for k, v in r.items() if v not in (None, "")}, "wcd_url": f"{BASE}/article/{r['page_id']}"}
            for r in keep]
    return {"rows": rows, "rows_on_site_page": len(d["rows"]), "page": d["page"], "more_pages": d["more"],
            "error": d.get("error"), "grouped": bool(group), "grouped_first_matches_only": bool(d.get("windowed")),
            "searched": {"query": query, "field": field, "kind": kind, "archived": archived, "group": group,
                         "added_from": added_from, "added_to": added_to, "sort": sort}}


@mcp.tool()
def wcd_cited_sites(host_prefix: str = "", page: int = 1) -> dict:
    """List cited sites (hosts), most-cited first, 100 per page; optionally only hosts starting with the text.

    Each row has host, citation count, number of articles, and number of distinct URLs cited on that host.
    Use the host with wcd_search_citations(field='host') to see its citations.
    """
    d = _get("hosts", q=host_prefix.strip(), page=_page(page))
    return {"rows": d["rows"], "page": d["page"], "more_pages": d["more"]}


if __name__ == "__main__":
    mcp.run(transport=os.environ.get("WCD_MCP_TRANSPORT", "stdio"))
