# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.2,<2"]
# ///
"""Starts server.py over stdio like an MCP client would and calls every tool once. Run: uv run --script test_client.py"""
import asyncio, json, os, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))

async def main():
    params = StdioServerParameters(command="uv", args=["run", "--script", os.path.join(HERE, "server.py")])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = (await s.list_tools()).tools
            print("tools:", [t.name for t in tools])
            async def call(name, **args):
                res = await s.call_tool(name, args)
                text = res.content[0].text if res.content else ""
                print(f"\n== {name} {args}  isError={res.isError}  ({len(text)} chars)")
                try: return json.loads(text)
                except Exception: print(text[:300]); return None
            o = await call("wcd_overview", top_hosts=3)
            print({k: o[k] for k in ("dump", "scope", "articles", "citation_and_link_rows")}, [h["host"] for h in o["top_cited_sites"]])
            print(o["most_cited_articles_by_unique_citations"][:2])
            assert all(x["n_unique_citations"] <= x["n_citations"] for x in o["most_cited_articles_by_unique_citations"])
            a = await call("wcd_find_articles", title_prefix="Lionel Messi", sort="citations")
            print([(x["page_id"], x["title"], x["n_unique_citations"], x["citations"]) for x in a["rows"][:3]], a["more_pages"])
            g = await call("wcd_get_article", page_id=2150841, max_citations=3)
            print(g["title"], g["n_unique_citations"], g["n_citations"], g["counts_by_kind"], g["rows_matching"], g["rows_returned"])
            print(json.dumps(g["citations"][0], ensure_ascii=False)[:300])
            n = await call("wcd_get_article", page_id=2150841, kind="nested", max_citations=2, include_wikitext=True)
            print(n["rows_matching"], n["citations"][0].get("parent_seq"), len(n["citations"][0].get("wikitext", "")))
            u = await call("wcd_get_article", page_id=75374839, include_unlisted_links=True, max_citations=1)
            print(u["links_on_rendered_page_not_in_any_citation_total"])
            c = await call("wcd_search_citations", query="ostrom elinor", field="authors", archived="yes")
            print(len(c["rows"]), c["error"], c["rows"][0]["authors"], c["rows"][0]["article"])
            c2 = await call("wcd_search_citations", query="nytimes.com/1998", field="url", kind="ref")
            print(len(c2["rows"]), c2["more_pages"], c2["rows"][0].get("url"))
            c3 = await call("wcd_search_citations", query="cite news", field="template", page=2)
            print(len(c3["rows"]), c3["page"])
            gr = await call("wcd_search_citations", query="ostrom elinor", field="authors", group=True, limit=5)
            print(gr["grouped"], gr["grouped_first_matches_only"], [(x["n"], x["n_articles"], x["title"][:40], len(x["examples"])) for x in gr["rows"]])
            dt = await call("wcd_search_citations", query="nytimes.com/2001", field="url", added_from="2015", added_to="2016", sort="oldest_added", limit=5)
            print([(x["first_ts"], x["first_rev"]) for x in dt["rows"]], dt["searched"]["sort"])
            assert dt["rows"] and all("2015" <= x["first_ts"][:4] <= "2016" for x in dt["rows"]) and [x["first_ts"] for x in dt["rows"]] == sorted(x["first_ts"] for x in dt["rows"])
            dg = await call("wcd_search_citations", query="history of rome", field="title", group=True, limit=3)
            print([(x["n"], x.get("first_min"), x.get("first_max")) for x in dg["rows"]])
            ks = await call("wcd_get_article", page_id=9854726, max_citations=1)
            print(ks["n_unique_citations"], ks["n_citations"]); assert ks["n_unique_citations"] < 400 < ks["n_citations"]
            ga = await call("wcd_get_article", page_id=62250399, max_citations=4)
            print([(c["seq"], c.get("first_ts"), c.get("how")) for c in ga["citations"]])
            bd = await call("wcd_search_citations", query="nytimes.com/2001", added_from="20x", limit=1)
            print("bad date:", bd["error"])
            h = await call("wcd_cited_sites", host_prefix="bbc")
            print([(x["host"], x["citations"]) for x in h["rows"][:3]])
            bad = await call("wcd_get_article", page_id=1)
            print("bad id handled")
asyncio.run(main())
