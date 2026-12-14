import asyncio
import json
import os
import sys

LOCAL_ACTOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(LOCAL_ACTOR_DIR, ".."))
for p in (ROOT_DIR, LOCAL_ACTOR_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from src.extractors import (  # noqa: E402
    extract_saas_pricing,
    mine_hn_b2b_signals,
    mine_reddit_painpoints,
)


async def run_actor(inp: dict | None = None) -> list[dict]:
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
            items = _execute_modes(cfg)
            for it in items:
                await actor_mod.push_data(it)
            return items

    cfg = inp or {
        "mode": "all",
        "pricingUrls": ["https://apify.com/pricing", "https://supabase.com/pricing"],
        "subreddits": ["SaaS", "entrepreneur"],
        "query": "automation",
        "limit": 5,
    }
    return _execute_modes(cfg)


def _execute_modes(cfg: dict) -> list[dict]:
    mode = cfg.get("mode", "all")
    limit = int(cfg.get("limit", 15))
    query = cfg.get("query", "AI automation")
    out: list[dict] = []

    if mode in ("saas_pricing", "all"):
        urls = cfg.get("pricingUrls") or ["https://apify.com/pricing"]
        for row in extract_saas_pricing(urls):
            row["record_type"] = "saas_pricing"
            out.append(row)

    if mode in ("reddit_painpoints", "all"):
        subs = cfg.get("subreddits") or ["SaaS", "entrepreneur"]
        for row in mine_reddit_painpoints(subs, query=query, limit=limit):
            row["record_type"] = "reddit_painpoint"
            out.append(row)

    if mode in ("hn_b2b_signals", "all"):
        for row in mine_hn_b2b_signals(query=query, days_back=14, limit=limit):
            row["record_type"] = "hn_b2b_signal"
            out.append(row)

    return out


if __name__ == "__main__":
    data = asyncio.run(run_actor())
    print(json.dumps({"count": len(data), "sample": data[:2]}, ensure_ascii=False, indent=2))
