import asyncio
import json
import os
import re
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup
import httpx

try:
    from curl_cffi import requests as cf_requests
except Exception:
    cf_requests = None

TECH_SIGNATURES = {
    "Next.js": r"__next|_next/static",
    "React": r"react|__react",
    "Vue / Nuxt": r"__nuxt|_nuxt/",
    "Tailwind CSS": r"tailwindcss|tw-",
    "Cloudflare": r"cloudflare|cf-ray|challenges\.cloudflare",
    "Supabase": r"supabase\.co|supabase\.com",
    "Stripe": r"js\.stripe\.com|stripe\.com",
    "Paddle": r"cdn\.paddle\.com|paddle\.js",
    "Google Analytics 4": r"googletagmanager\.com|gtag\(",
    "Segment": r"cdn\.segment\.com|analytics\.js",
    "HubSpot": r"js\.hs-scripts\.com|hubspot",
    "Intercom": r"widget\.intercom\.io|intercom",
    "Shopify": r"cdn\.shopify\.com|Shopify\.theme",
    "WordPress": r"wp-content|wp-includes",
    "PostHog": r"app\.posthog\.com|posthog",
    "Sentry": r"sentry\.io|Sentry\.init",
}

PRICE_RE = re.compile(r"(?:(?:US)?\$|€|£)\s?\d{1,5}(?:[,\.]\d{2,3})?(?:\s*/\s*(?:mo|month|yr|year|seat))?", re.I)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def _get_html(url: str) -> tuple[int, str, dict]:
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"}
    if cf_requests is not None:
        try:
            r = cf_requests.get(url, headers=hdrs, impersonate="chrome124", timeout=18)
            if r.status_code < 500:
                return r.status_code, r.text, dict(r.headers)
        except Exception:
            pass
    with httpx.Client(follow_redirects=True, timeout=18, headers=hdrs) as client:
        r = client.get(url)
        return r.status_code, r.text, dict(r.headers)


def audit_urls(urls: list[str]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for raw in (urls or [])[:25]:
        u = raw.strip()
        if not u.startswith(("http://", "https://")):
            u = "https://" + u
        rec: dict[str, Any] = {
            "url": u,
            "domain": urlparse(u).netloc,
            "status_code": None,
            "title": "",
            "meta_description": "",
            "h1_count": 0,
            "has_json_ld": False,
            "has_og_image": False,
            "tech_stack": [],
            "prices_detected": [],
            "public_emails": [],
            "social_links": [],
            "error": None,
        }
        try:
            st, html_raw, hdrs = _get_html(u)
            rec["status_code"] = st
            soup = BeautifulSoup(html_raw, "lxml")
            rec["title"] = (soup.title.string or "").strip()[:140] if soup.title and soup.title.string else ""
            md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
            if md and md.get("content"):
                rec["meta_description"] = md["content"].strip()[:240]
            rec["h1_count"] = len(soup.find_all("h1"))
            rec["has_json_ld"] = bool(soup.find("script", attrs={"type": "application/ld+json"}))
            rec["has_og_image"] = bool(soup.find("meta", attrs={"property": "og:image"}))

            hdr_blob = " ".join(f"{k}:{v}" for k, v in hdrs.items())
            full_blob = html_raw[:150000] + " " + hdr_blob
            rec["tech_stack"] = [name for name, pat in TECH_SIGNATURES.items() if re.search(pat, full_blob, re.I)]

            text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
            prices = []
            for p in PRICE_RE.findall(text[:40000]):
                np = re.sub(r"\s+", " ", p).strip()
                if np not in prices:
                    prices.append(np)
            rec["prices_detected"] = prices[:12]

            emails = []
            for em in EMAIL_RE.findall(text[:40000]):
                if not em.endswith((".png", ".jpg", ".svg")) and em not in emails:
                    emails.append(em)
            rec["public_emails"] = emails[:5]

            socials = []
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if any(s in href.lower() for s in ("github.com/", "twitter.com/", "x.com/", "linkedin.com/", "discord.gg/", "t.me/")):
                    if href not in socials:
                        socials.append(href)
            rec["social_links"] = socials[:8]
        except Exception as exc:
            rec["error"] = str(exc)[:180]
        results.append(rec)
    return results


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
            items = audit_urls(cfg.get("urls") or ["https://apify.com", "https://supabase.com"])
            for it in items:
                await actor_mod.push_data(it)
            return items

    cfg = inp or {"urls": ["https://apify.com", "https://supabase.com"]}
    return audit_urls(cfg["urls"])


if __name__ == "__main__":
    rows = asyncio.run(run_actor())
    print(json.dumps({"count": len(rows), "sample": rows[:2]}, ensure_ascii=False, indent=2))
