"""Run with python -m evo.mcp_server for an MCP stdio endpoint."""
from mcp.server.fastmcp import FastMCP
from evo import research
from evo.contracts import Source

mcp = FastMCP("Evo evidence")


@mcp.tool()
def search_sources(goal: str, sources: list[Source]) -> str:
    """Return the closest supplied evidence note as JSON."""
    import json
    return json.dumps(research.search_sources(goal, [s.model_dump() for s in sources]))


@mcp.tool()
def compare_sources(goal: str, sources: list[Source]) -> str:
    """Return up to four ranked notes for cross-source analysis as JSON."""
    import json
    return json.dumps(research.compare_sources(goal, [s.model_dump() for s in sources]))


if __name__ == "__main__":
    mcp.run()
