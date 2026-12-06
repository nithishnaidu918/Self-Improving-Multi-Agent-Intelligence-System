"""Run with python -m evo.mcp_server for an MCP stdio endpoint."""
import json
from mcp.server.fastmcp import FastMCP
from evo import toolkit
from evo.contracts import Report, Source

mcp = FastMCP("Evo evidence")


@mcp.tool()
def search_sources(goal: str, sources: list[Source]) -> str:
    """Return the closest supplied evidence note as JSON."""
    return json.dumps(toolkit.call("search_sources", {"goal": goal, "sources": sources}))


@mcp.tool()
def compare_sources(goal: str, sources: list[Source]) -> str:
    """Return up to four ranked notes for cross-source analysis as JSON."""
    return json.dumps(toolkit.call("compare_sources", {"goal": goal, "sources": sources}))


@mcp.tool()
def search_papers(goal: str, broaden: bool = False) -> str:
    """Find indexed papers and return their source records as JSON."""
    return json.dumps(toolkit.call("search_papers", {"goal":goal, "broaden":broaden}))


@mcp.tool()
def evaluate_brief(goal: str, sources: list[Source], report: Report) -> str:
    """Check a decision brief against its source notes."""
    return json.dumps(toolkit.call("evaluate_brief", {"goal":goal, "sources":sources, "report":report}))


if __name__ == "__main__":
    mcp.run()
