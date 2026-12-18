# Kael B2B Market & Pricing Intelligence Factory (Plan 1)

[![M8ven Trust Score](https://m8ven.ai/badge/mcp/kiraisgod1/kael-apify-mcp-factory)](https://m8ven.ai/mcp/kiraisgod1/kael-apify-mcp-factory?s=readme)
[![Firefox Add-on](https://img.shields.io/badge/Firefox%20AMO-Kael%20SaaS%20X--Ray-FF7139?logo=firefox-browser&logoColor=white)](https://addons.mozilla.org/en-US/firefox/addon/kael-saas-xray-inspector/)

Tri-channel `$0` monetization engine:
1. **Apify Store Actor (`apify_actor/`)** — Pay-Per-Event (`$0.01/run + $0.02/pricing page + $0.005/signal`) or `$19/mo` rental. Payouts via **Payoneer / Wise / PayPal / Bank**.
2. **RapidAPI / Self-Serve REST API (`api_server.py`)** — Deploy on **Render (`render.yaml`)** + 5-min **GitHub Actions Wake-Lock**. Payouts via **PayPal / Bank**.
3. **Remote / Local MCP Server (`mcp_server.py`)** — Ready for **Smithery / Glama / mcp.so** discovery.

## Endpoints
- `GET /healthz` — Render wake-lock health check
- `POST /v1/saas-pricing` — Live pricing tier + SHA-256 change monitor
- `POST /v1/reddit-painpoints` — B2B intent-scored Reddit JSON miner
- `POST /v1/hn-b2b-signals` — HackerNews Algolia B2B & Show/Ask HN signal miner

## Suggested RapidAPI Plans
- **Basic:** `$0/mo` (`100` calls/mo — discovery funnel)
- **Pro:** `$19/mo` (`5,000` calls/mo)
- **Ultra:** `$49/mo` (`25,000` calls/mo)
- **Mega:** `$129/mo` (`100,000` calls/mo)
