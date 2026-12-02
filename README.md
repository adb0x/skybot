# Bazaar Flip Board

Ranks Hypixel SkyBlock Bazaar order flips. Data comes only from the official API; nothing is sampled or fabricated.

## How it works
- `scripts/update_data.py` calls `GET https://api.hypixel.net/v2/skyblock/bazaar` (plus `/v2/resources/skyblock/items` for display names), runs `scripts/analysis.py`, and writes `docs/data/latest.json`, `history.json`, `status.json`.
- A GitHub Action runs it every 10 minutes and commits the JSON. GitHub Pages serves `docs/`. The page is static HTML/JS; no key is ever in frontend code.
- Tune weights, tax and thresholds in `scripts/config.py`.

## API notes
- `sell_summary` = open **buy orders** (bids), `buy_summary` = open **sell offers** (asks); index 0 is the best of each. Only the top 30 levels per side exist, so full depth is not available.
- `quick_status.buyMovingWeek` / `sellMovingWeek` are 7-day instant-buy / instant-sell volumes and are the only volume data; no history endpoint exists, so snapshots are stored by the Action (top 150 items, ~24h).
- The Bazaar endpoint is public. If Hypixel ever requires a key, add repo secret `HYPIXEL_API_KEY`.

## Deploy
1. Create a GitHub repo and push this folder to `main`.
2. Settings → Pages → Source: *Deploy from a branch*, `main`, folder `/docs`.
3. Settings → Actions → General → Workflow permissions: *Read and write*.
4. Actions tab → *Update Bazaar data* → *Run workflow*. After it finishes, the site is live at `https://<user>.github.io/<repo>/`.

## Limits
- Scheduled Actions can run late (5–15 min is typical); the page shows a stale warning after 30 minutes and a banner if the last run failed.
- Each run makes a commit (~144/day). Fine for a prototype; later you can move data to a `data` branch.
- Order size, queue and profit-per-cycle are estimates from aggregate volume, not guarantees.
