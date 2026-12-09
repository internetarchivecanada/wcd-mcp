#!/bin/bash
# wcd-mcp: the Wikipedia Citations Database MCP server over streamable HTTP, launched by launchd (KeepAlive).
# Public address: https://wayback-labs.sf.archive.org/wcd-mcp/mcp  (Caddy strips /wcd-mcp). It fetches the WCD
# JSON pages from the local app (port 8370) and puts the public addresses in the links it returns.
set -euo pipefail
cd /opt/services/wcd-mcp
export WCD_MCP_TRANSPORT=streamable-http WCD_MCP_HOST=127.0.0.1 WCD_MCP_PORT="$PORT"
export WCD_BASE=https://wayback-labs.sf.archive.org/wcd WCD_API_BASE=http://127.0.0.1:8370
exec ./venv/bin/python server.py
