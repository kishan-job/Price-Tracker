# PriceTracker — standalone auto-buy & deal-monitoring system

A complete, self-contained price-tracking system for Indian e-commerce
(Flipkart, Amazon, Myntra, AJIO). A FastAPI backend monitors products, runs a
validated 8-gate checkout, groups bundle deals, applies coupons/bank offers,
and broadcasts every event over WebSocket. The new **React + TypeScript** frontend
is a navigable, e-commerce-style dashboard — product grids, live search,
cross-platform compare, inline order cancellation, and much more.

```
pricetracker/
├── BLUEPRINT.md        # Full design spec: scenario → surface map, routes, API
├── backend/            # FastAPI :8001  (replicated + additive endpoints)
│   ├── server.py
│   ├── config.json     # hot-reloaded; pipeline starts in MANUAL_APPROVE
│   ├── platforms/      # flipkart, amazon, myntra, ajio (simulated catalogs)
│   ├── routes/         # products, orders, wishlist, watchlist, catalog,
│   │                   #   searches, accounts, coupons, groups, price-approvals…
│   ├── services/       # monitor, checkout, cod_guard, notifications, group_manager
│   └── data/           # JSON-file storage (seeded empty; git-ignored)
└── frontend/           # Vite + React + TS + Tailwind :5173
    └── src/
        ├── lib/        # types, api, format, events, ws, filter-sort engine
        ├── context/    # ToastContext, MonitorContext
        ├── components/ # product grid, filter bar, order cards, compare, …
        └── pages/      # 15 routed pages
```

## How to run it

**The easy way — ONE command starts everything.**

Open a terminal in the `pricetracker` folder and run:

```bash
python start.py
```

or on Windows just **double-click `start.bat`**.

The launcher installs missing dependencies (first run only), starts the backend
(:8001) and frontend (:5173) at the same time, and opens the dashboard in your
browser automatically. Press **Ctrl+C** to stop both.

---

**The manual way — two terminals (if you prefer to run each part yourself).**

You need two things installed once, then two commands to start the app.

**Step 0 — Prerequisites (install once)**

| Tool | Why | Check it's installed |
|---|---|---|
| **Python 3.12+** | runs the backend | `python --version` |
| **Node.js 18+** (includes npm) | runs the frontend | `node --version` |

If a version number prints, you're good. If you get "not recognized" /
"command not found", install Python from python.org and Node from nodejs.org.

**Step 1 — Start the backend** (open a terminal / command prompt)

```bash
cd pricetracker/backend
pip install -r requirements.txt
python server.py
```

You should see a message like `Uvicorn running on http://127.0.0.1:8001`.
**Keep this window open** — closing it stops the backend.

**Step 2 — Start the frontend** (open a *second* terminal / command prompt)

```bash
cd pricetracker/frontend
npm install
npm run dev
```

You should see `Local: http://localhost:5173/`. Again, keep this window open.

**Step 3 — Open the app**

Go to your browser and open:

```
http://localhost:5173
```

That's it. Use the **Store** page and search for something like "shoes" to see
products. The **Buy** button works out of the box (Manual mode is the default).

> To stop the app later, press `Ctrl+C` in each terminal window.

### Troubleshooting

| Problem | Fix |
|---|---|
| `Address already in use` / port 8001 busy | Another copy is already running — close it, or kill the process on port 8001. |
| Port 5173 busy | Change it in `frontend/vite.config.ts` → `server.port`. |
| Browser shows an error instead of the dashboard | The backend window must be running **before** you open the site. |
| You're already inside the `pricetracker` folder | Skip the `pricetracker/` part — run `cd backend` / `cd frontend`. |

> The original app at the workspace root is **untouched** — this repo is fully
> standalone and portable.

## What you can do

| Page | Highlights |
|---|---|
| **Dashboard** | Stats, monitor status, quick actions, lightning-deal strip, platform health |
| **Store** | Big search across all platforms + **filter/sort bar that applies to BOTH tracked products and live search results** (platform, category, brand, max ₹, min %, in-stock, sort by price/discount/newest) |
| **Compare Prices** | Search a product → grouped rows per platform, best-price badge, buy per row |
| **Wishlist** | Star to save; buy or remove from the grid |
| **Orders** | Every order with full detail and **inline Cancel** + live window countdown, refund info, CSV export |
| **Restock Watch** | Notify / auto-buy toggles for out-of-stock items |
| **Saved Searches** | Re-run searches on a schedule; alert on new matches (`SEARCH_ALERT`) |
| **Lightning Deals** | Time-limited deals with claim countdown |
| **Group Buys** | Bundle deals auto-grouped; approve/decline pending groups |
| **Coupons** | Best coupon / bank-offer calculator per platform |
| **Accounts** | COD-velocity guard state per account |
| **Analytics** | Price-history charts, spend by platform, checkout reliability |
| **Failed Log** | Error reasons, retryable badges, one-click retry |
| **Settings** | Pipeline mode (Auto / **Manual** / List-only), price & discount thresholds |

Buying works in **Manual mode** (`MANUAL_APPROVE`, the shipped default): every
product card and compare row has a **Buy** button that runs the same validated
checkout as auto-buy and reports success/failure live.

## API (all under `/api`)

The backend exposes the full original API plus **additive** endpoints:

- `GET /catalog` · `GET /catalog/compare?query=` — browse & cross-platform compare
- `GET|POST|DELETE /searches` · `POST /searches/{id}/run` — saved searches
- `GET /accounts` — accounts + COD velocity state
- `GET /orders/{order_id}` — single-order detail with refund fields
- `GET /products/{platform}/{product_id}` — live product detail + price history
- Existing: `/products`, `/orders`, `/wishlist`, `/watchlist`, `/deals`,
  `/coupons/*`, `/groups/*`, `/price-approvals/*`, `/monitor/*`,
  `/approve-buy`, `/config/*`, `/errors/*`, `/notifications/test`

Real-time events over WebSocket `/ws` (`{type, data, timestamp}`): NEW_ORDER,
PURCHASE_FAILED, APPROVAL_REQUIRED, PRICE_ALERT, RESTOCK_ALERT, LIMIT_REACHED,
GROUP_DECLINED, SEARCH_ALERT, and more.

## Data & config

- All state lives in `backend/data/*.json` (git-ignored; seeded empty).
- `backend/config.json` hot-reloads on save — no restart required.
- Pipeline modes: `AUTO_BUY`, `MANUAL_APPROVE` (default), `LIST_ONLY`.

Full design rationale, operational scenarios (1–10) and the scenario → dashboard
surface map live in **[BLUEPRINT.md](BLUEPRINT.md)**.
