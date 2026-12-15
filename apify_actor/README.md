# B2B SaaS Pricing Monitor, Reddit Pain-Point & HN Signal Miner

Extract live B2B SaaS pricing tiers with SHA-256 change detection hashes, mine high-intent Reddit SaaS buying pain points, and pull recent Hacker News B2B automation leads in clean JSON.

## What This Actor Does
- **SaaS Pricing Monitor:** Fetches public pricing pages, detects tier prices (`$`, `€`, `£`), free-tier availability, and emits a SHA-256 tier hash for change tracking.
- **Reddit Pain-Point Signal Miner:** Extracts recent founder/buyer complaints and tool-seeking threads across target SaaS subreddits.
- **Hacker News B2B Lead Miner:** Queries Algolia HN API for high-signal B2B automation, MCP, and SaaS opportunities.

## Output Schema
All extracted items are stored in the default Apify Dataset with structured JSON fields (`url`, `title`, `prices_detected`, `has_free_tier`, `sha256`, `points`, `comments`, `source`).

## Links
- Interactive Hub: [Kael MCP & B2B Hub](https://kiraisgod1.github.io/kael-mcp-hub/)
- GitHub Source: [Kiraisgod1/kael-apify-mcp-factory](https://github.com/Kiraisgod1/kael-apify-mcp-factory)
