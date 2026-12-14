import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote_plus, urlparse

from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as cf_requests
except Exception:
    cf_requests = None

import httpx

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

INTENT_PATTERNS = [
    ("alternative to", 25),
    ("looking for", 20),
    ("willing to pay", 30),
    ("pay for", 20),
    ("recommend", 15),
    ("automate", 18),
    ("pricing", 15),
    ("too expensive", 25),
    ("frustrated", 20),
    ("replace", 18),
    ("need a tool", 25),
    ("api", 12),
    ("scraper", 15),
    ("workflow", 12),
]

PRICE_RE = re.compile(
    r"(?:(?:US)?\$|€|£|AED\s?)\s?\d{1,5}(?:[,\.]\d{2,3})?(?:\s*/\s*(?:mo|month|yr|year|user|seat|mes))?",
    re.IGNORECASE,
)


def _fetch_text(url: str, timeout: int = 15, headers: dict[str, str] | None = None) -> tuple[int, str]:
    hdrs = {"User-Agent": DEFAULT_UA, "Accept-Language": "en-US,en;q=0.9"}
    if headers:
        hdrs.update(headers)
    if cf_requests is not None:
        try:
            resp = cf_requests.get(url, headers=hdrs, impersonate="chrome124", timeout=timeout)
            if resp.status_code < 500:
                return resp.status_code, resp.text
        except Exception:
            pass
    with httpx.Client(follow_redirects=True, timeout=timeout, headers=hdrs) as client:
        resp = client.get(url)
        return resp.status_code, resp.text


def _score_b2b_intent(text: str) -> tuple[int, list[str]]:
    low = (text or "").lower()
    score = 10
    matched: list[str] = []
    for kw, pts in INTENT_PATTERNS:
        if kw in low:
            score += pts
            matched.append(kw)
    return min(score, 100), matched


def extract_saas_pricing(urls: list[str]) -> list[dict[str, Any]]:
    """Fetch public SaaS pricing pages and extract tiers, price points, and change hashes."""
    results: list[dict[str, Any]] = []
    for raw_url in urls[:15]:
        url = raw_url.strip()
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        record: dict[str, Any] = {
            "url": url,
            "domain": urlparse(url).netloc,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "status_code": None,
            "title": "",
            "prices_detected": [],
            "tiers_detected": [],
            "has_free_tier": False,
            "has_free_trial": False,
            "has_annual_billing": False,
            "has_enterprise_tier": False,
            "content_sha256": "",
            "error": None,
        }
        try:
            status, html = _fetch_text(url, timeout=18)
            record["status_code"] = status
            soup = BeautifulSoup(html, "lxml")
            for tag in soup(["script", "style", "noscript", "svg"]):
                tag.decompose()
            record["title"] = (soup.title.string or "").strip()[:140] if soup.title and soup.title.string else ""
            text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
            low = text.lower()

            prices_raw = PRICE_RE.findall(text[:40000])
            seen_p: list[str] = []
            for p in prices_raw:
                norm = re.sub(r"\s+", " ", p).strip()
                if norm not in seen_p:
                    seen_p.append(norm)
                if len(seen_p) >= 20:
                    break
            record["prices_detected"] = seen_p

            tiers: list[str] = []
            for hdr in soup.find_all(["h1", "h2", "h3", "h4"]):
                ht = re.sub(r"\s+", " ", hdr.get_text(" ", strip=True))
                if 2 <= len(ht) <= 40 and any(
                    k in ht.lower()
                    for k in ("free", "starter", "basic", "pro", "plus", "growth", "scale", "team", "business", "enterprise", "hobby", "creator")
                ):
                    if ht not in tiers:
                        tiers.append(ht)
            record["tiers_detected"] = tiers[:12]
            record["has_free_tier"] = any(k in low for k in ("free plan", "free forever", "$0", "free tier", "start for free"))
            record["has_free_trial"] = "free trial" in low or "day trial" in low
            record["has_annual_billing"] = any(k in low for k in ("billed annually", "billed yearly", "save 20%", "annual", "/year"))
            record["has_enterprise_tier"] = "enterprise" in low or "contact sales" in low

            fingerprint_basis = json.dumps({"prices": seen_p, "tiers": tiers[:12]}, sort_keys=True)
            record["content_sha256"] = hashlib.sha256(fingerprint_basis.encode("utf-8")).hexdigest()[:16]
        except Exception as exc:
            record["error"] = str(exc)[:180]
        results.append(record)
    return results


def mine_reddit_painpoints(
    subreddits: list[str] | None = None,
    query: str = "",
    limit: int = 15,
) -> list[dict[str, Any]]:
    """Mine public Reddit JSON feeds for high-intent B2B pain points and software requests."""
    subs = subreddits or ["SaaS", "entrepreneur", "smallbusiness"]
    per_sub = max(3, min(25, limit))
    items: list[dict[str, Any]] = []
    headers = {"User-Agent": "KaelMarketIntelBot/1.0 (public research aggregator)"}

    for sub in subs[:6]:
        clean_sub = re.sub(r"[^A-Za-z0-9_]", "", sub)
        if not clean_sub:
            continue
        if query.strip():
            url = f"https://www.reddit.com/r/{clean_sub}/search.json?q={quote_plus(query)}&restrict_sr=1&sort=new&limit={per_sub}"
        else:
            url = f"https://www.reddit.com/r/{clean_sub}/new.json?limit={per_sub}"
        try:
            status, body = _fetch_text(url, timeout=15, headers=headers)
            if status != 200:
                continue
            payload = json.loads(body)
            children = payload.get("data", {}).get("children", [])
            for ch in children:
                d = ch.get("data", {})
                title = (d.get("title") or "").strip()
                selftext = (d.get("selftext") or "").strip()
                combined = f"{title}\n{selftext[:600]}"
                score, signals = _score_b2b_intent(combined)
                items.append({
                    "source": "reddit",
                    "subreddit": clean_sub,
                    "post_id": d.get("id"),
                    "title": title,
                    "excerpt": selftext[:350],
                    "url": "https://www.reddit.com" + (d.get("permalink") or ""),
                    "upvotes": d.get("ups", 0),
                    "num_comments": d.get("num_comments", 0),
                    "created_utc": d.get("created_utc"),
                    "intent_score": score,
                    "intent_signals": signals,
                })
        except Exception:
            continue

    items.sort(key=lambda x: (x["intent_score"], x["upvotes"] + x["num_comments"]), reverse=True)
    if not items:
        # Resilient open-API fallback (DEV.to + Lobsters) when Reddit rate-limits datacenter IPs
        for tag in ("saas", "automation", "ai", "productivity")[:3]:
            try:
                st, body = _fetch_text(f"https://dev.to/api/articles?tag={tag}&per_page=10", timeout=12)
                if st == 200:
                    for art in json.loads(body):
                        title = (art.get("title") or "").strip()
                        desc = (art.get("description") or "").strip()
                        combined = f"{title} {desc}"
                        if query.strip() and query.lower() not in combined.lower():
                            continue
                        score, signals = _score_b2b_intent(combined)
                        items.append({
                            "source": "dev.to",
                            "subreddit": tag,
                            "post_id": str(art.get("id")),
                            "title": title,
                            "excerpt": desc[:350],
                            "url": art.get("url") or "",
                            "upvotes": art.get("public_reactions_count") or 0,
                            "num_comments": art.get("comments_count") or 0,
                            "created_utc": art.get("published_timestamp"),
                            "intent_score": score,
                            "intent_signals": signals,
                        })
            except Exception:
                continue
        items.sort(key=lambda x: (x["intent_score"], x["upvotes"] + x["num_comments"]), reverse=True)
    return items[:limit]


def mine_hn_b2b_signals(
    query: str = "AI automation",
    days_back: int = 14,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Query HackerNews Algolia API for recent Ask HN / Show HN / B2B tooling signals."""
    cutoff = int((datetime.now(timezone.utc) - timedelta(days=max(1, min(90, days_back)))).timestamp())
    hits_per_page = max(5, min(50, limit))
    url = (
        f"https://hn.algolia.com/api/v1/search_by_date?"
        f"query={quote_plus(query)}&tags=story&numericFilters=created_at_i>{cutoff}&hitsPerPage={hits_per_page}"
    )
    status, body = _fetch_text(url, timeout=15)
    if status != 200:
        raise RuntimeError(f"HN Algolia returned HTTP {status}")

    data = json.loads(body)
    results: list[dict[str, Any]] = []
    for h in data.get("hits", []):
        title = (h.get("title") or "").strip()
        story_text = re.sub(r"<[^>]+>", " ", h.get("story_text") or "")
        combined = f"{title} {story_text[:500]}"
        score, signals = _score_b2b_intent(combined)
        ext_url = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
        results.append({
            "source": "hackernews",
            "object_id": h.get("objectID"),
            "title": title,
            "author": h.get("author"),
            "url": ext_url,
            "domain": urlparse(ext_url).netloc,
            "hn_discussion_url": f"https://news.ycombinator.com/item?id={h.get('objectID')}",
            "points": h.get("points") or 0,
            "num_comments": h.get("num_comments") or 0,
            "created_at": h.get("created_at"),
            "intent_score": score,
            "intent_signals": signals,
        })

    results.sort(key=lambda x: (x["intent_score"], x["points"] + x["num_comments"]), reverse=True)
    return results[:limit]
