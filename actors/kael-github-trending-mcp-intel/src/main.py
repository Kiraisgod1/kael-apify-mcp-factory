import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote_plus

import httpx


def fetch_trending_repos(
    topic_query: str = "mcp-server OR fastmcp OR ai-agent",
    days_back: int = 90,
    min_stars: int = 20,
    limit: int = 20,
) -> list[dict[str, Any]]:
    since_date = (datetime.now(timezone.utc) - timedelta(days=max(1, min(365, days_back)))).strftime("%Y-%m-%d")
    q = f"({topic_query}) created:>{since_date} stars:>={min_stars}"
    url = f"https://api.github.com/search/repositories?q={quote_plus(q)}&sort=stars&order=desc&per_page={min(50, limit)}"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "KaelGitHubIntelActor/1.0"}
    resp = httpx.get(url, headers=headers, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"GitHub Search API HTTP {resp.status_code}: {resp.text[:200]}")

    now = datetime.now(timezone.utc)
    out: list[dict[str, Any]] = []
    for r in resp.json().get("items", []):
        created = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        age_days = max(1.0, (now - created).total_seconds() / 86400.0)
        stars = int(r.get("stargazers_count") or 0)
        owner = r.get("owner") or {}
        out.append({
            "full_name": r.get("full_name"),
            "stars": stars,
            "stars_per_day": round(stars / age_days, 2),
            "forks": r.get("forks_count") or 0,
            "language": r.get("language") or "",
            "description": (r.get("description") or "")[:300],
            "topics": (r.get("topics") or [])[:10],
            "homepage": r.get("homepage") or "",
            "repo_url": r.get("html_url"),
            "owner_login": owner.get("login") or "",
            "owner_type": owner.get("type") or "",
            "created_at": r.get("created_at"),
            "updated_at": r.get("pushed_at"),
        })
    out.sort(key=lambda x: (x["stars_per_day"], x["stars"]), reverse=True)
    return out[:limit]


async def run_actor(inp: dict | None = None) -> list[dict[str, Any]]:
    use_apify = False
    actor_mod = None
    try:
        from apify import Actor  # type: ignore
        actor_mod = Actor
        use_apify = bool(os.getenv("APIFY_IS_AT_HOME") or os.getenv("APIFY_TOKEN"))
    except Exception:
        use_apify = False

    if use_apify and actor_mod is not None:
        async with actor_mod:
            cfg = await actor_mod.get_input() or inp or {}
            items = fetch_trending_repos(
                cfg.get("topicQuery") or "mcp-server OR fastmcp OR ai-agent",
                int(cfg.get("daysBack", 90)),
                int(cfg.get("minStars", 20)),
                int(cfg.get("limit", 20)),
            )
            for it in items:
                await actor_mod.push_data(it)
            return items

    cfg = inp or {"topicQuery": "mcp-server OR fastmcp", "daysBack": 120, "minStars": 10, "limit": 6}
    return fetch_trending_repos(cfg["topicQuery"], cfg["daysBack"], cfg["minStars"], cfg["limit"])


if __name__ == "__main__":
    rows = asyncio.run(run_actor())
    print(json.dumps({"count": len(rows), "sample": rows[:2]}, ensure_ascii=False, indent=2))
