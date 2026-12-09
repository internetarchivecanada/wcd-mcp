# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.2,<2", "httpx>=0.27"]
# ///
"""Calls a running HTTP copy of the server: uv run --script test_http.py [URL]   (default http://127.0.0.1:8466/mcp)"""
import asyncio, json, sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8466/mcp"

async def main():
    async with streamablehttp_client(URL) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            print("tools:", [t.name for t in (await s.list_tools()).tools])
            o = json.loads((await s.call_tool("wcd_overview", {"top_hosts": 2})).content[0].text)
            print(o["dump"], o["articles"], [h["host"] for h in o["top_cited_sites"]], o["site"])
            g = json.loads((await s.call_tool("wcd_get_article", {"page_id": 2150841, "max_citations": 1})).content[0].text)
            print(g["title"], g["n_citations"], g["wcd_url"])
            c = json.loads((await s.call_tool("wcd_search_citations", {"query": "ostrom elinor", "field": "authors", "group": True, "limit": 3})).content[0].text)
            print(c["grouped"], [(x["n"], x["n_articles"]) for x in c["rows"]])
asyncio.run(main())
