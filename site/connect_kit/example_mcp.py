"""Expose a scripted decision as a local MCP tool over standard input/output."""
import sys
from mcp.server.fastmcp import FastMCP
from starters import policy

server = FastMCP("practice")


@server.tool()
def decide(view: dict) -> str:
    """Return one decision without calling any real service."""
    return policy(view, "--repair" in sys.argv)


if __name__ == "__main__":
    server.run(transport="stdio")
