from mcp.server.fastmcp import FastMCP

from src.extractors import (
    extract_saas_pricing,
    mine_hn_b2b_signals,
    mine_reddit_painpoints,
)

mcp = FastMCP("kael-b2b-market-intel")


@mcp.tool()
def tool_extract_saas_pricing(urls: list[str]) -> list[dict]:
    """Extract live pricing tiers, amounts, billing intervals, and change SHA-256 hashes from SaaS pricing URLs."""
    return extract_saas_pricing(urls)


@mcp.tool()
def tool_mine_reddit_painpoints(
    subreddits: list[str] | None = None,
    query: str = "",
    limit: int = 15,
) -> list[dict]:
    """Mine public Reddit posts for high-intent B2B buying signals and software pain points."""
    return mine_reddit_painpoints(subreddits=subreddits, query=query, limit=limit)


@mcp.tool()
def tool_mine_hn_b2b_signals(
    query: str = "AI automation",
    days_back: int = 14,
    limit: int = 20,
) -> list[dict]:
    """Search HackerNews Algolia API for recent Show HN, Ask HN, and B2B automation opportunities."""
    return mine_hn_b2b_signals(query=query, days_back=days_back, limit=limit)


if __name__ == "__main__":
    mcp.run()
