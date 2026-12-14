import os
import time
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from src.extractors import (
    extract_saas_pricing,
    mine_hn_b2b_signals,
    mine_reddit_painpoints,
)

load_dotenv()

app = FastAPI(
    title="Kael B2B Market & Pricing Intelligence API",
    version="1.0.0",
    description="High-intent SaaS pricing monitor, Reddit B2B pain-point miner, and HackerNews signal extractor (RapidAPI + Self-Serve).",
)


def verify_access(
    x_rapidapi_proxy_secret: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> dict:
    expected_rapid = os.getenv("RAPIDAPI_PROXY_SECRET", "").strip()
    allowed_keys = {k.strip() for k in os.getenv("KAEL_API_KEYS", "").split(",") if k.strip()}

    # Open in local dev when neither secret nor API keys are configured
    if not expected_rapid and not allowed_keys:
        return {"auth_mode": "open_dev"}

    if expected_rapid and x_rapidapi_proxy_secret == expected_rapid:
        return {"auth_mode": "rapidapi"}
    if allowed_keys and x_api_key in allowed_keys:
        return {"auth_mode": "api_key"}

    raise HTTPException(status_code=401, detail="Invalid or missing RapidAPI / API key credentials.")


def _log_usage_supabase(endpoint: str, count: int, auth_mode: str) -> None:
    sb_url = os.getenv("SUPABASE_URL", "").strip()
    sb_key = os.getenv("SUPABASE_KEY", "").strip()
    if not sb_url or not sb_key:
        return
    try:
        from supabase import create_client
        client = create_client(sb_url, sb_key)
        client.table("api_usage_logs").insert({
            "endpoint": endpoint,
            "items_returned": count,
            "auth_mode": auth_mode,
        }).execute()
    except Exception:
        pass


class PricingRequest(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=15, examples=[["https://apify.com/pricing", "https://supabase.com/pricing"]])


class RedditRequest(BaseModel):
    subreddits: list[str] = Field(default=["SaaS", "entrepreneur", "smallbusiness"], max_length=6)
    query: str = Field(default="", max_length=120)
    limit: int = Field(default=15, ge=1, le=50)


class HNRequest(BaseModel):
    query: str = Field(default="AI automation", min_length=1, max_length=120)
    days_back: int = Field(default=14, ge=1, le=90)
    limit: int = Field(default=20, ge=1, le=50)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "kael-b2b-intel-api", "ts": int(time.time())}


@app.get("/")
def root():
    return {
        "service": "Kael B2B Market & Pricing Intelligence API",
        "version": "1.0.0",
        "endpoints": [
            "GET /healthz",
            "POST /v1/saas-pricing",
            "POST /v1/reddit-painpoints",
            "POST /v1/hn-b2b-signals",
        ],
        "docs": "/docs",
    }


@app.post("/v1/saas-pricing")
def api_saas_pricing(req: PricingRequest, auth: dict = Depends(verify_access)):
    items = extract_saas_pricing(req.urls)
    _log_usage_supabase("/v1/saas-pricing", len(items), auth["auth_mode"])
    return {"count": len(items), "items": items}


@app.post("/v1/reddit-painpoints")
def api_reddit_painpoints(req: RedditRequest, auth: dict = Depends(verify_access)):
    items = mine_reddit_painpoints(req.subreddits, req.query, req.limit)
    _log_usage_supabase("/v1/reddit-painpoints", len(items), auth["auth_mode"])
    return {"count": len(items), "items": items}


@app.post("/v1/hn-b2b-signals")
def api_hn_signals(req: HNRequest, auth: dict = Depends(verify_access)):
    items = mine_hn_b2b_signals(req.query, req.days_back, req.limit)
    _log_usage_supabase("/v1/hn-b2b-signals", len(items), auth["auth_mode"])
    return {"count": len(items), "items": items}
