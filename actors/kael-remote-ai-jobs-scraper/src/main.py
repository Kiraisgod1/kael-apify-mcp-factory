import asyncio
import json
import os
import re
from typing import Any

import httpx

UA = {"User-Agent": "KaelJobsActor/1.0 (+https://github.com/Kiraisgod1/kael-apify-mcp-factory)"}


def _parse_salary_num(text: str) -> int:
    nums = [int(x.replace(",", "")) for x in re.findall(r"\$?(\d{2,3},\d{3})", text or "")]
    return max(nums) if nums else 0


def scrape_jobs(keywords: list[str], min_salary_usd: int = 0, limit: int = 25) -> list[dict[str, Any]]:
    kws = [k.lower().strip() for k in (keywords or ["ai", "python"]) if k.strip()]
    jobs: list[dict[str, Any]] = []
    seen: set[str] = set()

    with httpx.Client(headers=UA, follow_redirects=True, timeout=18) as client:
        # 1. RemoteOK
        try:
            r = client.get("https://remoteok.com/api")
            if r.status_code == 200:
                for row in r.json()[1:]:
                    if not isinstance(row, dict) or not row.get("position"):
                        continue
                    title = row["position"].strip()
                    tags = [str(t).lower() for t in (row.get("tags") or [])]
                    blob = f"{title.lower()} {' '.join(tags)}"
                    if kws and not any(k in blob for k in kws):
                        continue
                    s_min = int(row.get("salary_min") or 0)
                    s_max = int(row.get("salary_max") or 0)
                    if min_salary_usd and max(s_min, s_max) < min_salary_usd:
                        continue
                    url = row.get("url") or ""
                    if url in seen:
                        continue
                    seen.add(url)
                    jobs.append({
                        "source": "remoteok",
                        "title": title,
                        "company": row.get("company") or "",
                        "location": row.get("location") or "Worldwide",
                        "salary_min_usd": s_min,
                        "salary_max_usd": s_max,
                        "tags": tags[:8],
                        "url": url,
                        "published_at": row.get("date") or "",
                    })
        except Exception:
            pass

        # 2. Remotive
        try:
            r = client.get("https://remotive.com/api/remote-jobs?limit=60")
            if r.status_code == 200:
                for row in r.json().get("jobs", []):
                    title = (row.get("title") or "").strip()
                    tags = [str(t).lower() for t in (row.get("tags") or [])]
                    sal_str = (row.get("salary") or "").strip()
                    blob = f"{title.lower()} {' '.join(tags)}"
                    if kws and not any(k in blob for k in kws):
                        continue
                    sal_num = _parse_salary_num(sal_str)
                    if min_salary_usd and sal_num < min_salary_usd:
                        continue
                    url = row.get("url") or ""
                    if url in seen:
                        continue
                    seen.add(url)
                    jobs.append({
                        "source": "remotive",
                        "title": title,
                        "company": row.get("company_name") or "",
                        "location": row.get("candidate_required_location") or "Remote",
                        "salary_min_usd": sal_num,
                        "salary_max_usd": sal_num,
                        "salary_text": sal_str,
                        "tags": tags[:8],
                        "url": url,
                        "published_at": row.get("publication_date") or "",
                    })
        except Exception:
            pass

        # 3. Arbeitnow
        try:
            r = client.get("https://www.arbeitnow.com/api/job-board-api")
            if r.status_code == 200:
                for row in r.json().get("data", [])[:50]:
                    if not row.get("remote"):
                        continue
                    title = (row.get("title") or "").strip()
                    tags = [str(t).lower() for t in (row.get("tags") or [])]
                    blob = f"{title.lower()} {' '.join(tags)}"
                    if kws and not any(k in blob for k in kws):
                        continue
                    url = row.get("url") or ""
                    if url in seen:
                        continue
                    seen.add(url)
                    jobs.append({
                        "source": "arbeitnow",
                        "title": title,
                        "company": row.get("company_name") or "",
                        "location": row.get("location") or "Remote",
                        "salary_min_usd": 0,
                        "salary_max_usd": 0,
                        "tags": tags[:8],
                        "url": url,
                        "published_at": str(row.get("created_at") or ""),
                    })
        except Exception:
            pass

    jobs.sort(key=lambda x: (x.get("salary_max_usd", 0), x.get("published_at", "")), reverse=True)
    return jobs[:limit]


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
            items = scrape_jobs(
                cfg.get("keywords") or ["ai", "python", "automation"],
                int(cfg.get("minSalaryUsd", 0)),
                int(cfg.get("limit", 25)),
            )
            for it in items:
                await actor_mod.push_data(it)
            return items

    cfg = inp or {"keywords": ["ai", "python", "automation"], "minSalaryUsd": 0, "limit": 8}
    return scrape_jobs(cfg["keywords"], cfg["minSalaryUsd"], cfg["limit"])


if __name__ == "__main__":
    rows = asyncio.run(run_actor())
    print(json.dumps({"count": len(rows), "sample": rows[:2]}, ensure_ascii=False, indent=2))
