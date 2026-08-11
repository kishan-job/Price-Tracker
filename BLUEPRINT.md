# EcomPriceTracker — Standalone System Blueprint (Backend + Frontend)

> **Project:** A self-contained **pricetracker** system: replicated FastAPI backend + new user-friendly React dashboard.
> **Location:** `pricetracker/` (this folder) — lives beside the existing app at the workspace root, which is **kept as-is**.
> **Version:** 1.1 (added necessary features + blueprint-completion docs)
> **Status:** Blueprint (pre-implementation). Implements after approval.

---

## Table of Contents

1. [Purpose & What This Is](#1)
2. [Folder Organization (the new system)](#2)
3. [Backend Replication Plan](#3)
4. [System Context — Current System & Scenarios](#4)
   - 4.1 [System Overview](#41)
   - 4.2 [Real-World Operational Scenarios (1–10)](#42)
   - 4.3 [Configuration Modes & Runtime Matrix](#43)
   - 4.4 [Hard Constraints & Limitations](#44)
   - 4.5 [Current Dashboard — Look & Feel (wireframes)](#45)
   - 4.6 [Current Dashboard — Feature Set (as-built)](#46)
   - 4.7 [Grouped Purchases & Bundle Discounts (current)](#47)
   - 4.8 [Coupons & Discounts (current)](#48)
   - 4.9 [Success Rate Benchmarks](#49)
   - 4.10 [Current Deployment (quick reference)](#410)
5. [Frontend Implementation Plan (new React dashboard)](#5)
   - 5.1 [Goals & Non-Goals](#51)
   - 5.2 [Tech Stack](#52)
   - 5.3 [High-Level Architecture](#53)
   - 5.4 [Frontend Directory Structure](#54)
   - 5.5 [Routes & Pages](#55)
   - 5.6 [The Product Grid — Core E-commerce Experience](#56)
   - 5.7 [Scenario → Dashboard Surface Map](#57)
   - 5.8 [Component Inventory](#58)
   - 5.9 [State Management & Data Layer](#59)
   - 5.10 [Real-Time WebSocket Layer](#510)
   - 5.11 [TypeScript Data Model](#511)
   - 5.12 [API Integration Matrix](#512)
   - 5.13 [Feature Checklist](#513)
   - 5.14 [UX & Design Language](#514)
   - 5.15 [Loading / Error / Empty States](#515)
   - 5.16 [Backend Enhancements (in-tree now)](#516)
   - 5.17 [Necessary Feature Additions](#517)
6. [Implementation Phases (backend + frontend)](#6)
7. [Deferred / Out of Scope](#7)
8. [Open Questions / Decisions to Confirm](#8)
9. [Blueprint Completion — Docs, Testing, Deployment, Security, Performance, Accessibility](#9)

---

<a id="1"></a>

## 1. Purpose & What This Is

The workspace root currently holds the **original single-page app** (`server.py`, `platforms/`, `routes/`, `services/`, `public/` — the HTML/JS dashboard). That app stays **untouched**.

This blueprint defines a **new, dedicated `pricetracker/` system** that is self-contained and has a modern UX:

- **`pricetracker/backend/`** — the FastAPI backend, **replicated** from the original app so the new system owns its own copy of the API + logic (monitor, checkout, groups, coupons, storage, WebSocket). It behaves identically (same endpoints, same events, same JSON files) plus a few **small additive endpoints** for new features (§5.16/§5.17).
- **`pricetracker/frontend/`** — a brand-new **React + TypeScript** dashboard (Vite + Tailwind + React Router) that replaces the clunky single page with a navigable, e-commerce-style app.

The two are independent runtimes that talk over HTTP + WebSocket — the frontend only ever calls the backend's public API, so either can be developed/run alone.

### Why replicate instead of pointing at the old backend
1. The new system should be **portable** — copy `pricetracker/` anywhere and run it; no dependency on the workspace root.
2. The frontend needs **small additive endpoints** (catalog/compare, saved searches, accounts). Having the backend in-tree makes that trivial instead of an out-of-band change to the working app.
3. Keeps the working app as a stable reference (risk isolation) while the new system evolves.

---

<a id="2"></a>

## 2. Folder Organization (the new system)

```
E:\omni-route-workspace\
├── server.py / platforms / routes / services / public / data ...   ← ORIGINAL APP (kept as-is, unchanged)
└── pricetracker\                                                    ← NEW STANDALONE SYSTEM (this blueprint)
    ├── BLUEPRINT.md                     ← this file
    ├── README.md                        (how to run backend + frontend — §9)
    ├── backend\                         ← replicated FastAPI backend
    │   ├── requirements.txt             (copied)
    │   ├── config.json                  (copied; port tweak per §3.2)
    │   ├── server.py                    (copied; relative-path tweak per §3.2)
    │   ├── platforms\                   flipkart.py · amazon.py · myntra.py · ajio.py · base.py · registry.py
    │   ├── routes\                      config · coupon · deal · error · group · order · payment ·
    │   │                                platform · product · watchlist · wishlist · catalog · searches · accounts
    │   ├── services\                    checkout · cod_guard · deals · group_manager · monitor ·
    │   │                                notifications · storage · validators · websocket
    │   ├── utils\                       constants · helpers · logger
    │   └── data\                        products.json · orders.json · wishlist.json · searches.json ·
    │                                    errors.json · price_history.json · tokens.json   (seeded empty; gitignored)
    └── frontend\                        ← new React + TS dashboard
        ├── package.json / vite.config.ts / tsconfig.json / tailwind.config.js / index.html
        ├── .env.development             VITE_API_BASE=/api · VITE_WS_URL=/ws  (proxied to backend)
        └── src\
            ├── main.tsx / App.tsx / index.css
            ├── lib\        api.ts · ws.ts · format.ts · types.ts
            ├── context\    MonitorContext.tsx · ToastContext.tsx
            ├── hooks\      useProducts · useOrders · useWishlist · useWatchlist · useHealth ·
            │               useDeals · useConfig · useSearches · useAccounts · useCatalog · useWebSocket
            ├── components\ layout\ · product\ · orders\ · groups\ · coupons\ · compare\ · ui\ · common\
            └── pages\      Dashboard · Products · ProductDetail · Compare · Wishlist · Orders · Watchlist ·
                            Groups · Coupons · Analytics · Errors · Settings
```

### Ports & running
| Runtime | Port | How to run |
|---|---|---|
| Backend (new) | **8001** (see §3.2 — avoids clash with the original on 8000) | `cd pricetracker/backend && python server.py` |
| Frontend (new) | **5173** | `cd pricetracker/frontend && npm run dev` — proxies `/api` + `/ws` → `localhost:8001` |

The frontend's Vite proxy makes all API calls **relative** (`/api/...`, `/ws`), so no CORS handling is needed in dev (backend CORS is `*` anyway).

---

<a id="3"></a>

## 3. Backend Replication Plan

### 3.1 What gets copied (verbatim, from the original app)
```
requirements.txt     config.json        server.py
platforms/           routes/            services/          utils/
```
This brings over the **entire** proven surface the frontend depends on:

- **API routes** — products (list/add/remove/search/history/watch-restock), orders (list/summary/export/cancel), wishlist, watchlist, approve-buy, monitor controls (pause/resume/emergency-stop/test-checkout/test-notification), price-approvals, config (full/tracking/pipeline/notifications/addresses), payment (cards/offers), coupons, groups, deals, errors (summary/retry/clear), health, WebSocket `/ws`.
- **Services** — checkout engines (8-gate safe checkout), COD velocity guard, group manager, monitor + restock watcher, notification service, storage (JSON-file persistence), validators, WebSocket connection manager.
- **Platform adapters** — Flipkart/Amazon/Myntra/AJIO with their simulated catalogs (so the whole pipeline is testable offline, as today).

### 3.2 What changes (small, mechanical)
1. **Port** — `config.json → app.port` set to `8001` so the new backend can run while the original still runs on `8000`.
2. **Working directory** — `server.py` and helpers use **relative paths** (`config.json`, `data/*.json`, `logs/`). Because the copy lives at `pricetracker/backend/`, running from that directory keeps all paths correct. (The original uses paths relative to the workspace root; nothing in code hard-codes an absolute path, so this "just works" from the new CWD.)
3. **Data files** — seed `data/*.json` as empty arrays (fresh start) rather than copying the original's sample orders/products; the new system builds its own history.
4. **Package hygiene** — `__pycache__/`, `logs/`, `data/*.json` added to `.gitignore`.

### 3.3 What stays identical (behavior contract)
- Every REST endpoint and its request/response shapes.
- Every WebSocket event type and the `{type, data, timestamp}` envelope (§5.10).
- JSON file schemas (products, orders, wishlist, errors, price_history).
- Config schema (`config.json` — monitoring, pipeline, scenarios, platforms, tracking, delivery, accounts, payment, notifications, group_purchases).

> **Verification step (P0):** after the copy, run smoke checks against the new backend — health, list products, search, orders summary — and diff against the original's responses. Full test plan in §9.

### 3.4 Optional cleanups (do not change behavior)
- Pin Python deps with exact versions in `requirements.txt`.
- Add a `run.ps1` / `run.sh` convenience script (boots backend, then frontend).

---

<a id="4"></a>

## 4. System Context — Current System & Scenarios

*(Adapted from `.claude/price-system-blueprint.md`. This is the "before" picture — what the system does, why, and how the current dashboard looks. The new frontend in §5 re-implements this experience; the backend in §3 keeps all the underlying behavior.)*

<a id="41"></a>

### 4.1 System Overview

A low-cost, modular e-commerce **price tracking and automated purchasing system** for consumer hardware (Intel i5 Windows laptop). Monitors pricing across **Flipkart, Amazon, Myntra, AJIO** and can purchase when conditions are met.

**Core capabilities:** real-time price monitoring with configurable scan intervals · multi-mode operation (**AUTO_BUY** / **MANUAL_APPROVE** / **LIST_ONLY**) · historical price tracking with manipulation detection · platform-agnostic header spoofing for app-exclusive pricing · automatic fallback on service failures · full order lifecycle (purchase → track → cancel within window) · restock monitoring · lightning-deal prioritization · bundle/group purchase detection · bank-offer & coupon awareness · delivery-pin pre-checks · price-change approval gates.

**Current stack (as-built):** FastAPI + Uvicorn, JSON-file storage, single-page HTML/CSS/JS dashboard at `/dashboard`, WebSocket `/ws`.

<a id="42"></a>

### 4.2 Real-World Operational Scenarios (1–10)

The system is engineered against real shopping obstacles. **Every scenario maps to a dashboard surface** (see map in [§5.7](#57)) — the new UI must keep these visible.

**Scenario 1 — Dynamic Bundle Discounts (Buy 2 Get 1 / Basket Bundles)**
Blind spot: a product shows a big discount on search, but the deal only triggers when exactly 3 quantities are in the cart; buying 1 unit completes at full retail.
Solution — **Cart Total Gatekeeper:** `if (live_cart_total > user_target_limit) abort_checkout();`
Surface: Buy flow reports gate results; bundles surface in the Groups page.

**Scenario 2 — Broken Assortment / Phantom Stock Trap**
Blind spot: "70% Off" product only has unwearable sizes (UK-4, XXL) in stock.
Solution — **Child-Variant Inventory Check:** act only when the specific size is `"AVAILABLE"`.
Surface: product card shows **size + stock**; Buy validates the chosen variant (**size picker** — §5.17).

**Scenario 3 — 400 Bad Request Payload Lockout**
Blind spot: platform mobile APIs change signatures; scripts fail with 400/403.
Solution — **Header Spoofing Sync:** paste fresh mobile headers into config; paths update instantly, no reboot.
Surface: Settings → Platforms (health + headers/tokens).

**Scenario 4 — Third-Party Tracker Downtime**
Blind spot: free price-history DBs go down during mega sales; the script freezes.
Solution — **API Timeout Bypass:** if history DB doesn't respond in 3.0 s, skip check, use `manual_fallback_discount_percent`. Never freezes.
Surface: price-history chart still renders from stored history.

**Scenario 5 — Bank Offer / Card Discount Traps**
Blind spot: "10% extra off with HDFC Credit Card", but no such card saved → pays full price.
Solution — **Payment Method Selector with Offer Tracking:** show platform offers, mark which saved cards activate them, let the user pick.
Surface: Settings → Payment (saved cards + bank-offer reference).

**Scenario 6 — Delivery Pin Code Availability**
Blind spot: product in stock + priced right, but pin is non-serviceable → silent failure / post-purchase cancel.
Solution — **Pre-Check Delivery Availability:** query delivery API with the user's pin; check alternate sellers; abort if none deliver.
Surface: Buy flow shows delivery check (serviceable / days / seller).

**Scenario 7 — Coupons That Don't Stack**
Blind spot: multiple coupons exist but only one applies per order; assuming both → wrong final price.
Solution — **Coupon Application Tracker:** best coupon wins; losers flagged "Cannot combine with <best>".
Surface: Coupons page (available / applied / failed / calculator).

**Scenario 8 — Lightning Deals with Limited Quantities**
Blind spot: deals sell out between scan and checkout even at 1-second scanning.
Solution — **Claim % Display & Priority:** show claim progress + countdown; priority score; auto-buy above 75% claimed.
Surface: Dashboard deals strip + product-card claim-% progress.

**Scenario 9 — Price Change Mid-Checkout**
Blind spot: price ₹5,000 at scan → ₹5,500 at checkout.
Solution — **Multi-Stage Price Verification:** verify at SCAN → CART → CHECKOUT; on change offer `[ABORT] [APPROVE NEW PRICE] [NOTIFY ME]`.
Surface: approval cards over WebSocket (`PRICE_APPROVAL_REQUIRED`) + Settings toggle.

**Scenario 10 — Out-of-Stock Items (Restock Tracking)**
Blind spot: item shows "Currently Unavailable" but restocks during a sale; user misses it.
Solution — **Restock Notification Toggle:** watch items, poll ~5 min, notify on restock, optionally auto-buy.
Surface: Watchlist page (notify/auto-buy toggles).

<a id="43"></a>

### 4.3 Configuration Modes & Runtime Matrix

| Scenario | Config Mode | Scan Interval | Runtime Rules | Infra | Cost | Success Rate |
|---|---|---|---|---|---|---|
| **Mega Festival Sales** (Flipkart BBD, Amazon GIF) | `FESTIVAL_SNIPER` | 1 s | Start 30 min before midnight launch; 2–3 h window | Cloud VPS + rotating proxies | ₹400 / event week | AUTO_BUY 90–95% · MANUAL <20% · LIST <5% |
| **Live Sale Blanket Clearout** (Flat 50% / under ₹X) | `BLANKET_CLEAROUT` | 3–5 min | Continuous 3–5 day category sweep | VPS or home PC | ₹150–400 / week | LIST 80–85% · MANUAL 85% |
| **Custom Managed Scenario** (personal tracking) | Dynamic | user-defined | 24/7 or on-demand | Local i5 laptop | ₹0–600 / mo | AUTO 95%+ · MANUAL 80% · LIST 75% |
| **Short-Term Flash Sweep** (e.g. 100 sneakers) | `FLASH_SWEEP` | 12 min | Exactly 5 runs / 60 min, then stop | Free aggregator + home Wi-Fi | ₹0 | LIST 70–75% · MANUAL 75% |
| **Urgent Appliance Replacement** | `HISTORICAL_TRACKER` | single burst | One-shot live-deal verification | Free tracker API | ₹0 | MANUAL 85% · LIST 85% |

**Pipeline modes (global):** `AUTO_BUY` · `MANUAL_APPROVE` · `LIST_ONLY`.

<a id="44"></a>

### 4.4 Hard Constraints & Limitations

1. **Manual approval expiration wall** — max approval window **45–60 s**; user must click APPROVE in time.
2. **App-exclusive surcharge** — Myntra/AJIO price 5–10% lower in mobile apps; force mobile user-agent strings.
3. **COD frequency restrictions** — consecutive COD orders → shadow-ban / COD stripped; mitigate with account rotation or prepaid (backend enforces a **COD velocity guard** — surfaced in UI via §5.17 Accounts tab).
4. **Predatory price pump (TWA window)** — clear pricing logs from the 7 days *before* a sale; compare against history older than 7 days.
5. **Account validation expirations** — cookies/bearer tokens expire every 7–14 days; paste fresh tokens into config on `401`.
6. **Multi-category scaling ceiling** — engineered for **5–20 items / filtered categories, max 50 tracked items**.

<a id="45"></a>

### 4.5 Current Dashboard — Look & Feel (wireframes)

This is how the current app looks today. The new frontend (§5) replaces this experience but keeps every capability.

**Control panel (top of page)**
```
┌──────────────────────────────────────────────────────────────┐
│  🛒 EcomTracker Dashboard                          [●Live]  │
├──────────────────────────────────────────────────────────────┤
│  Scenario: [FESTIVAL_SNIPER ▼]                              │
│  Keywords: [________________] [+] Add                        │
│  Brands:   [________________] [+] Add                        │
│  Sizes:    [M] [L] [XL] [UK-8] [UK-9]                        │
│  Max Price: [______]  Min Discount: [____%]                 │
│  Mode:     ○ AUTO_BUY  ● MANUAL_APPROVE  ○ LIST_ONLY       │
│  [═════════════════ SUBMIT ═════════════════]               │
├──────────────────────────────────────────────────────────────┤
│  📋 MATCHES (Last 24h)                                       │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ Samsung Galaxy S23                                   │   │
│  │ ₹54,999 → ₹38,499 (30% off)                         │   │
│  │ Size: N/A | Stock: AVAILABLE                         │   │
│  │ [🟢 APPROVE BUY]  [👁 View]  [✕ Dismiss]             │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

**Orders section (auto-buy & grouped)**
```
┌──────────────────────────────────────────────────────────────────────────┐
│  📦 AUTO-PURCHASED ORDERS (Click to cancel within window)               │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │ Order #FK-84729103                  🟢 PLACED (2 min ago)          │ │
│  │ 🏪 Platform: Flipkart · 📱 Product: Samsung Galaxy S23 (128GB)     │ │
│  │ 💰 Price: ₹38,499 (was ₹54,999) - 30% off · 📏 Size: N/A           │ │
│  │ 💳 Payment: COD · 🚚 Delivery: Aug 12-14                           │ │
│  │ [❌ CANCEL ORDER] (Window closes in 4:58)                          │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│  ... Order #AMZ-99284712  🟢 PLACED (8 min ago)  [❌ CANCEL] (Window expired)
│  ... Order #MYN-55612344  ⚪ CANCELLED (User) · ❌ cancelled 12:34:22 · ✓ refund N/A (COD)
└──────────────────────────────────────────────────────────────────────────┘
```
Order card fields: Order ID · Platform · Product name + variant · Original price · Purchase price · Discount % · Size · Payment · Delivery estimate · Status · Timestamp ("2 min ago") · Product thumbnail (real in live mode, branded placeholder in sim).

**Cancellation flow:** click CANCEL → window open (< window) → cancel API → CANCELLED + refund info (or FAILED "contact platform"); window closed → button disabled + "Window expired". **Platform windows:** Flipkart ~5 min · Amazon ~30 min · Myntra ~15 min · AJIO ~10 min.

**Summary statistics bar**
```
📊 Orders Placed: 3   Total Spent: ₹46,498   Total Saved: ₹21,500
   ├─ PLACED: 2 · CANCELLED: 1 · FAILED: 0
   └─ by platform: Flipkart ₹38,499 · Amazon ₹7,499 · Myntra ₹1,899 (cancelled)  (31% avg discount)
```

**Quick Actions bar**
```
[⏸️ PAUSE ALL] [🛑 STOP AUTO-BUY] [🗑️ CLEAR PENDING] [📤 EXPORT] [▶️ RESUME ALL] [🔔 TEST ALERT] [🧪 TEST CHECKOUT] [⚙️ SETTINGS]
```

**Alert Settings panel** — Sound (event toggles + volume) · Desktop push (show order details/history) · Telegram/WhatsApp webhook · Price-drop threshold alerts → `[💾 SAVE] [🔄 TEST]`.

**Platform Account Health** — per-platform card: status color (🟢/🟡/🔴), token expiry, rate-limit %, last order, `[Refresh] [Configure]`.

**Failed Purchases Log** — summary (7d: total/success/failed/rate/by-reason) + per-failure cards (platform, product, reason, details) with `[🔄 RETRY] [👀 Watch] [📍 Change Address] [🗑 Clear]` + `[CLEAR ALL] [EXPORT LOG]`.

**Price History Graph** — line chart (30-day) + stats (current/highest/lowest/average, 30-day drop) + insight line ("Best time to buy!").

**Multi-Address Selector** — address cards (name/recipient/address/city-state-pin/phone) with `[✎ Edit] [🗑 Delete] [Set Default]`, `[➕ ADD NEW]`, and **platform-specific defaults** picker.

<a id="46"></a>

### 4.6 Current Dashboard — Feature Set (as-built)

Everything below already exists and is backed by the API. The new frontend re-homes these into pages (§5.5):

- **Quick Actions** — pause/resume/emergency-stop, test alert, test checkout, clear pending, export CSV, settings
- **Platform Account Health** — per-platform status/color, token expiry, rate limit, refresh/configure
- **Lightning Deal Tracker** — deal cards (claim %, countdown, priority) + priority queue
- **Restock Monitoring** — out-of-stock cards with 👁 Watch, restock queue (last-checked), watcher count
- **Control Panel** — scenario, keyword/brand/size chips, pipeline mode, product URL tracker, search & browse (Max ₹ / Min %), price thresholds, delivery pin
- **Search & Browse (buyable)** — search returns cards with 🟢 BUY NOW / ⭐ Wishlist / ➕ Track; empty query browses whole catalog; server-side filters (AND)
- **Alert Settings** — sound/desktop/telegram/webhook/threshold, event toggles, test
- **Addresses** — CRUD + per-platform defaults + change-address picker on retry
- **Payment & Bank Offers** — platform picker, offers list, COD/CARD method, saved cards (last-4 only)
- **Grouped Purchases** — group mode, pool, matching items, savings, review & checkout, pending groups
- **Coupons & Discounts** — available/applied/failed, best coupon, calculator, recalc/clear
- **Matches & Approvals** — pending approval cards (60s timer) + manual-approval grid (BUY NOW / ⭐ / ✕)
- **Wishlist** — persistent grid, all modes, auto-remove on buy
- **Orders** — summary bar, cards with image + cancel + countdown
- **Failed Purchase Log** — summary, by-reason, retry / change-address retry, clear/export
- **Price History Chart** — per-product line chart + stats + insight

**WP-23 addendum (already implemented):** order cards show product images (72px thumb; placeholder in sim) · manual-approval mode shows a buyable card grid (`POST /api/approve-buy`, full 8-gate safe checkout) · search results are buyable (`shorts` → AJIO match) · browse by price/discount (`max_price` + `min_discount_percent`, AND semantics) · wishlist is persistent (`data/wishlist.json`), survives restarts, all modes.

<a id="47"></a>

### 4.7 Grouped Purchases & Bundle Discounts (current)

Bundle deals needing multiple cart items: **Buy 2 Get 1 Free**, **Bundle coupons** (extra 10% over ₹2,000), **Category combos** (shoes + socks ₹200 off), **Multi-pack** (3 t-shirts ₹999). The system detects and groups for max savings.

```
🛒 GROUPED PURCHASE OPPORTUNITIES
  🎁 BUNDLE DEAL: Buy 2 Get 1 Free
     Items in Queue (2 of 3 needed): ✅ Nike Air Max 270 ₹7,499 · ✅ Nike Revolution 6 ₹3,499 · ⏳ need 1 more
     Potential Savings: Individual ₹10,998 → Bundle ₹7,499 (cheapest FREE!) → 💵 SAVE ₹3,499
     🎯 Matching Items: ○ Nike Downshifter 12 ₹2,999 [➕ Add to Group]
     ⚙️ Group Mode: ○ AUTO_GROUP  ● MANUAL_APPROVE_GROUP   [🛒 REVIEW & CHECKOUT] [🗑 CLEAR GROUP]
```
**Group modes:** `AUTO_GROUP` · `MANUAL_APPROVE_GROUP` · `DISABLED`.
**Manual approval flow:** items list, payment summary (subtotal → bundle discount → final → total savings %), payment method, delivery, **⏱️ approval timer**, `[🟢 APPROVE GROUP PURCHASE] [❌ DECLINE] [✏️ MODIFY]`.

**Group strategies:** Buy X Get Y · Threshold Discount · Percentage Coupon · Category Combo · Bank Offer · Multi-pack.

<a id="48"></a>

### 4.8 Coupons & Discounts (current)

```
🎫 COUPONS & DISCOUNTS
  🔍 AVAILABLE: FLAT500 ✅ ₹500 · NEWUSER20 ✅ ₹290 · HDFC10 ⚠️ needs card · FESTIVE15 ❌ min ₹5,000
  ✅ APPLIED: Coupon FLAT500 -₹500 · Bundle B2G1 -₹2,999 · Bank ICICI 5% cashback ₹575
  💰 CALCULATOR: Cart ₹14,497 − ₹500 − ₹2,999 = FINAL ₹10,998 · SAVE ₹3,499 (24%)
  [🔄 RECALCULATE] [🧹 CLEAR ALL COUPONS]
```
Coupons are evaluated server-side (`services/validators.evaluate_coupons`; best wins, losers flagged). Applied coupons are session-only (in-memory), unlike saved cards (persist in config).

<a id="49"></a>

### 4.9 Success Rate Benchmarks

| Mode | Success | Notes | | Infra | Cost | Reliability |
|---|---|---|---|---|---|---|
| `AUTO_BUY` | 90–95% | Festival sniper | | Free (home PC) | ₹0 | 70% |
| `MANUAL_APPROVE` | 75–85% | Fast human response (<60 s) | | Basic (cloud VPS) | ₹100–300/wk | 85% |
| `LIST_ONLY` | 70–85% | No purchase execution | | Premium (VPS + proxy) | ₹400+/wk | 95% |

<a id="410"></a>

### 4.10 Current Deployment (quick reference)

- Install: `pip install fastapi uvicorn httpx asyncio` (see `requirements.txt`)
- Launch: `python server.py` → `http://localhost:8000`; dashboard at `/dashboard`
- Live config: dashboard writes `config.json`; backend hot-reloads (monitor/group-manager/notifications/checkout) — **no restart required**
- Data files: `data/{products,orders,wishlist,errors,price_history,tokens}.json`

---

<a id="5"></a>

## 5. Frontend Implementation Plan (new React dashboard)

<a id="51"></a>

### 5.1 Goals & Non-Goals

**Goals**
1. **Usable by a human shopping**: browse a catalog, click a product, see price history, wishlist it, buy it, then see the order and cancel it — with clear navigation.
2. **E-commerce look**: product cards in a grid, honest price display (₹, strike-through, discount %), platform badges, stock status.
3. **Keep every capability from §4**: quick actions, health, deals, restock, coupons, groups, approvals, wishlist, orders + inline cancel, errors + retry, addresses, payment, analytics.
4. **Find the best price**: cross-platform compare, saved searches & alerts (the core tracker mission).
5. **Real-time**: order placed, price alert, restock, approval-waiting events arrive live (WebSocket) as toasts + sidebar badges.
6. **Type-safe**: TypeScript end-to-end, typed API client + domain models.
7. **Maintainable**: small reusable components, hooks for data, no giant `app.js`.

**Non-Goals (v1):** auth/multi-user · real payments (buying uses the existing simulated checkout/approval flow) · backend rewrite (replication + small additive endpoints only) · native mobile apps (responsive web only).

<a id="52"></a>

### 5.2 Tech Stack & Rationale

| Concern | Choice | Why |
|---|---|---|
| Framework | **React 18 + Vite 5** | Fast dev loop, no server; SPA hits the API. |
| Language | **TypeScript (strict)** | Type-safe models + client. |
| Routing | **React Router v6** (`createBrowserRouter`) | Multi-page nav with a shared layout. |
| Server state | **TanStack Query v5** | Caching, dedup, refetch, WS-driven invalidation. |
| UI state | Light React Context (`MonitorContext`, `ToastContext`) | Monitor status + toasts only. |
| Styling | **Tailwind CSS v3** | Utility-first e-commerce grid/cards; dark mode via `dark:`. |
| Charts | **Recharts** | React-idiomatic price-history line chart. |
| Icons | **lucide-react** | Clean, tree-shakeable. |
| HTTP | Typed `fetch` wrapper (`src/lib/api.ts`) | One place for base URL + errors. |
| WebSocket | Custom `useWebSocket` + event hub | Auto-reconnect; events → toast + invalidate. |
| Notifications | Browser `Notification` API (opt-in) | Toast-first; optional desktop push. |

**Dev topology:** backend `:8001` · frontend dev `:5173` · Vite proxy forwards `/api` + `/ws` → `:8001` so all calls are relative. Production `vite build` emits static files.

<a id="53"></a>

### 5.3 High-Level Architecture

```
┌─────────────────────────────┐        REST /api/*         ┌──────────────────────────────┐
│  pricetracker/frontend      │ ─────────────────────────► │  pricetracker/backend        │
│  (Vite :5173, React Router) │ ◄───────────────────────── │  (FastAPI :8001)             │
│                             │        WebSocket /ws       │  replicated + additive       │
└─────────────────────────────┘   {type,data,timestamp}    └──────────────────────────────┘
```

**Data flow rules:** pages never fetch directly — they use hooks on TanStack Query. Mutations invalidate queries → UI refreshes. WebSocket events trigger invalidation + toasts (§5.10).

<a id="54"></a>

### 5.4 Frontend Directory Structure

```
frontend/
├─ package.json / vite.config.ts / tsconfig.json / tailwind.config.js / index.html
├─ .env.development
└─ src/
   ├─ main.tsx / App.tsx / index.css
   ├─ lib/       api.ts · ws.ts · format.ts · types.ts
   ├─ context/   MonitorContext.tsx · ToastContext.tsx
   ├─ hooks/     useProducts · useOrders · useWishlist · useWatchlist · useHealth · useDeals ·
   │             useConfig · useSearches · useAccounts · useCatalog · useWebSocket
   ├─ components/
   │  ├─ layout/   Sidebar · TopBar · Layout · NotificationsBell
   │  ├─ product/  ProductCard · ProductGrid · ProductSkeleton · PriceHistoryChart · ProductFilters ·
   │  │            BuyNowModal (with size picker) · PlatformBadge · StockBadge
   │  ├─ orders/   OrderCard · OrderStatusStepper (fulfillment timeline) · OrderSummaryBar
   │  ├─ groups/   GroupOpportunityCard · GroupApprovalModal · GroupModePicker
   │  ├─ coupons/  CouponCard · CouponCalculator · AppliedDiscounts
   │  ├─ compare/  CompareGroup · CompareRow · BestPriceBadge
   │  ├─ ui/       Button · Badge · Card · Modal · ConfirmDialog · Stat · Spinner · Skeleton ·
   │  │            EmptyState · Tabs · Toast · Toggle · SearchInput · Select
   │  └─ common/   PageHeader · SearchInput · PlatformPicker
   └─ pages/      Dashboard · Products · ProductDetail · Compare · Wishlist · Orders · Watchlist ·
                  Groups · Coupons · Analytics · Errors · Settings
```

<a id="55"></a>

### 5.5 Routes & Pages

Layout route `<Layout/>` (sidebar + topbar) wraps all pages.

| Route | Page | Purpose / content |
|---|---|---|
| `/` | Dashboard | Stat tiles (products, orders, spent, saved), monitor status card (mode/paused/emergency-stop), quick actions bar (§4.5), platform health strip, lightning deals strip, live notification feed |
| `/products` | **Store** | **The e-commerce catalog.** Search box + **filter/sort bar that applies to BOTH tracked products AND live search results** (search "shoes" → every result is filterable by platform/category/brand/price ≤/discount ≥ and sortable by price ↑/↓, discount, newest — applied client-side on top of the server's `max_price`/`min_discount_percent`). Responsive **product grid** with `Buy Now / ⭐ / ✕` per card. `MANUAL_APPROVE`/`LIST_ONLY` → Buy Now opens manual-approve flow (`POST /api/approve-buy`). Search results buyable (WP-23). "Save search" button (§5.17). |
| `/products/:id` | Product Detail | Image, title, brand, MRP vs price, discount, platform, stock, size, **price-history chart**, Buy / Wishlist / Watch-restock. "Compare on other platforms" link (§5.17). |
| `/compare` | **Compare Prices** | Cross-platform comparison (§5.17 A1): search a product → grouped rows showing each platform's price/discount/stock side-by-side, **Best-price badge**, Buy per row, link to detail. |
| `/wishlist` | Wishlist | Grid of wishlisted items, each with **Buy Now / Remove**. Empty state |
| `/orders` | **Orders** | Summary bar, **order detail cards** — product, image, platform, prices, discount, size, payment, delivery, timestamp, **fulfillment timeline + refund** (§5.17 A4) — with **inline Cancel** + window countdown (§4.5). Status filter tabs. CSV export |
| `/watchlist` | Restock Watchlist | Items the monitor polls (Scenario 10) with notify / auto-buy toggles + remove |
| `/groups` | Grouped Purchases | Group pool, matching items, bundle opportunities, savings (§4.7), review & checkout, pending-group approvals with timer |
| `/coupons` | Coupons & Discounts | Available / applied / failed coupons, best coupon, calculator (§4.8), recalc/clear |
| `/analytics` | Analytics | Price-history charts per product, savings summary, order trend, error-rate summary |
| `/errors` | Failed Purchases | Error log, reason breakdown, retryable badges, **Retry / Change Address / Watch** (§4.5), clear/export |
| `/settings` | Settings | Tabs: **General** (mode, scenario, thresholds) · **Tracking** (categories/brands/sizes/max items) · **Notifications** · **Addresses** + platform defaults · **Payment** (Scenario 5) · **Accounts** (COD velocity, rotation — §5.17 A3) · **Platforms** (health) |

**Sidebar** (collapsible): Dashboard, Store, **Compare**, Wishlist (badge), Orders (badge), Watchlist, Groups, Coupons, Analytics, Errors, Settings. **TopBar:** search shortcut, notification bell, monitor mode badge + pause/resume.

<a id="56"></a>

### 5.6 The Product Grid — Core E-commerce Experience

Flagship piece — directly addresses "all the products in grid side by side with details below like how e-commerce sites shows."

**ProductCard (one grid cell)**
```
┌──────────────────────────────┐
│  [ platform badge ]  [ ⭐ ]  │   platform chip + wishlist toggle
│          [ image ]           │   4:3 area (branded placeholder if no url)
│  Samsung Galaxy S23 5G ...   │   title, 2-line clamp
│  ₹54,999   ₹64,999  [38%]    │   price, strike-through MRP, discount badge
│  [Samsung]  [smartphones]    │   brand · category chips
│  ● In stock  (LOW_STOCK→⚠️)  │   stock status
│  [🛒 Buy Now]  [Remove ✕]    │   action row — ALWAYS visible
└──────────────────────────────┘
```

- **Grid:** `grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5`, `gap-4`, responsive, equal-height flex cards, fixed aspect image.
- **Buy Now:** `MANUAL_APPROVE`/`LIST_ONLY` → `BuyNowModal` (confirm platform + product, **size picker** §5.17 A5) → `POST /api/approve-buy` (full 8-gate safe checkout) → toast on `NEW_ORDER`/`PURCHASE_FAILED`. `AUTO_BUY` → backend decides per pipeline.
- **Wishlist toggle (⭐):** toggles `POST /api/wishlist` / `DELETE /api/wishlist/:platform/:id`; state from `useWishlist` consistent across pages.
- **Remove (✕):** `DELETE /api/products/:id?platform=...` with confirm dialog.
- **Card click** → `/products/:id`; action buttons stop propagation.
- **Details below the grid:** below the grid a **"Details" strip** — a compact table (current price vs max price vs last-updated per product) so the grid stays visual and fine data stays one scroll down.

**Skeleton / empty / error:** loading → `ProductSkeleton` shimmer grid; no products → friendly empty state with **"Browse & add products"** CTA; API down → inline error card with retry.

<a id="57"></a>

### 5.7 Scenario → Dashboard Surface Map

| Scenario (§4.2) | Where it lives in the new app |
|---|---|
| 1 · Bundle discounts / cart gatekeeper | Groups page + Buy flow gate results |
| 2 · Phantom stock / child-variant | Product card stock+size; **Buy modal size picker** (§5.17) |
| 3 · Header lockout | Settings → Platforms (health + headers/tokens) |
| 4 · Tracker downtime | Price-history chart still renders from stored history |
| 5 · Bank-offer trap | Settings → Payment (saved cards + offers) |
| 6 · Delivery pin | Buy flow delivery check (serviceable / days / seller) |
| 7 · Non-stacking coupons | Coupons page — applied/failed/calculator |
| 8 · Lightning deals | Dashboard deals strip + card claim-% progress |
| 9 · Price change mid-checkout | Approval cards via WebSocket + Settings toggle |
| 10 · Restock | Watchlist page — notify/auto-buy toggles |

<a id="58"></a>

### 5.8 Component Inventory (summary)

**Layout:** `Layout`, `Sidebar` (nav + active highlight + badges), `TopBar` (mode badge, pause/resume, bell), `NotificationsBell` (live WS events → dropdown).

**Product:** `ProductCard`, `ProductGrid`, `ProductSkeleton`, `ProductFilters`, `ProductDetailHero`, `PriceHistoryChart` (Recharts), `BuyNowModal` (with size picker), `PlatformBadge`, `StockBadge`, `WishlistButton`, `RemoveButton`.

**Orders:** `OrderCard` (full detail + inline Cancel + **fulfillment timeline/stepper** + refund + countdown), `OrderSummaryBar`, `StatusTabs`.

**Compare:** `CompareGroup` (one product across platforms), `CompareRow` (per-platform line), `BestPriceBadge`.

**Groups:** `GroupOpportunityCard` (items, savings, matching items), `GroupApprovalModal` (timer), `GroupModePicker`.

**Coupons:** `CouponCard` (status), `CouponCalculator`, `AppliedDiscounts`.

**UI primitives:** `Button` (variants + sizes + loading), `Badge`, `Card`, `Modal`, `ConfirmDialog`, `Stat`, `Spinner`, `Skeleton`, `EmptyState`, `Tabs`, `Toast`, `Toggle`, `SearchInput`, `Select`. All support `dark:` variants.

<a id="59"></a>

### 5.9 State Management & Data Layer

- **Server state → TanStack Query.** Query keys: `['products']`, `['products','search',filters]`, `['orders']`, `['orders','summary']`, `['wishlist']`, `['watchlist']`, `['health']`, `['deals']`, `['config']`, `['errors']`, `['groups']`, `['coupons']`, `['searches']`, `['accounts']`, `['catalog','compare',q]`.
- **Mutations** (typed): `addProduct`, `removeProduct`, `buyNow`, `toggleWishlist`, `removeWishlist`, `cancelOrder`, `toggleWatchItem`, `retryError`, `saveConfig`, `addGroupItem`, `approveGroup`, `applyCoupon`, `saveSearch`, `deleteSearch`, `runSearch`, `pauseMonitor`/`resumeMonitor`/`emergencyStop`. Each invalidates its domain + toasts.
- **UI state → Context:** `MonitorContext` (mode, paused, health); `ToastContext` (toast stack). **No global store needed.**

**Typed API client (`lib/api.ts`)**
```ts
async function api<T>(path: string, init?: RequestInit): Promise<T>
// GET/POST/DELETE helpers; throws ApiError { status, detail }; relative paths via proxy.
```

<a id="510"></a>

### 5.10 Real-Time WebSocket Layer

Backend broadcasts over `/ws`: `{ "type": string, "data": any, "timestamp": string }`.

`lib/ws.ts` exposes typed `WebSocketEvent` and `on(type, handler)`; `useWebSocket()` auto-connects with **backoff reconnect** and exposes `status`.

**Event → UI mapping (backend event set, verified from source)**

| WS event | UI action |
|---|---|
| `NEW_ORDER` | Toast "Order placed", invalidate `['orders']` + summary, bump Orders badge |
| `PURCHASE_FAILED` | Error toast with reason, invalidate `['errors']`, bump Errors badge |
| `APPROVAL_REQUIRED` | Toast "Buy awaiting approval", invalidate `['products']` |
| `MANUAL_MATCH` / `PRODUCT_MATCH` | Toast, invalidate `['products']` |
| `PRICE_ALERT` | Toast price drop, invalidate `['products']` + `['analytics']` |
| `PRICE_APPROVAL_REQUIRED` / `RESOLVED` | Toast, invalidate `['products']` |
| `RESTOCK_ALERT` | Toast "Back in stock", invalidate `['watchlist']` + `['products']` |
| `NEW_LISTING` | Toast, invalidate `['products']`; **matches a saved search → search alert** (§5.17 A2) |
| `SEARCH_ALERT` (new, additive) | Toast "New match for saved search <name>", invalidate `['searches']` |
| `LIMIT_REACHED` | Warn toast (daily purchase/spend limit) |
| `GROUP_DECLINED` | Toast, invalidate `['orders']` |
| `TEST_ALERT` | Toast with which channels fired |
| `TEST_CHECKOUT` | Dedicated result panel (Dashboard quick action) |

The bell records every event into a session-local feed for history.

<a id="511"></a>

### 5.11 TypeScript Data Model (`lib/types.ts`)

```ts
export type Platform = 'flipkart' | 'amazon' | 'myntra' | 'ajio';
export type PipelineMode = 'AUTO_BUY' | 'MANUAL_APPROVE' | 'LIST_ONLY';
export type OrderStatus = 'PLACED' | 'CANCELLED' | 'FAILED' | 'PENDING';

export interface Product {
  id: string; platform: Platform; title: string; url: string | null;
  image_url?: string | null;
  current_price?: number | null; original_price?: number | null;
  max_price?: number | null; min_discount_percent?: number | null;
  discount_percent?: number | null; claim_percent?: number;
  brand?: string; category?: string; size_variant?: string | null;
  inventory_status?: string; in_stock?: boolean; lightning_deal?: boolean;
  watch_for_restock?: boolean; added_at: string;
}

export interface SearchResult { results: Product[]; count: number; filters?: {...}; }

export interface Order {
  order_id: string; platform: Platform; product_id?: string; product_name: string;
  product_url?: string | null; image_url?: string | null;
  original_price?: number; purchase_price?: number; discount_percent?: number;
  size_variant?: string | null; payment_method?: string;
  delivery_estimate?: string; status: OrderStatus;
  timestamp: string; cancellation_window_minutes?: number; cancellable?: boolean;
  refund_amount?: number; refund_note?: string; notes?: string[];
}

export interface OrderSummary { total_orders: number; placed: number; cancelled: number;
  failed: number; total_spent: number; total_saved: number;
  average_discount: number; by_platform: Record<string, {count:number; spent:number}>; }

export interface WishlistItem extends Product { wishlisted_at: string; }

export interface WatchlistItem { product_id: string; title?: string; platform: Platform;
  expected_price?: number; size_variant?: string; status?: string;
  auto_buy_on_restock?: boolean; notify?: boolean; last_checked?: string; added_at?: string; }

export interface PricePoint { price: number; timestamp: string; platform?: string; }
export interface FailureRecord { id: string; reason: string; stage?: string; message?: string;
  platform?: Platform; product_id?: string; product_name?: string; timestamp: string; retryable?: boolean; }
export interface LightningDeal { product_id: string; title: string; platform: Platform;
  current_price: number; original_price: number; discount_percent: number; claim_percent: number;
  time_remaining: number; total_time: number; priority_score: number; high_priority: boolean; }

// NEW (v1.1): compare, saved searches, accounts
export interface CatalogItem extends Product { in_stock?: boolean; }
export interface CompareGroup {
  query: string; items: CatalogItem[];           // ≥1 item per platform
  best: { platform: Platform; price: number; discount_percent?: number } | null;
}
export interface SavedSearch {
  id: string; name: string; query: string; platform?: Platform | 'all';
  max_price?: number; min_discount_percent?: number; notify: boolean;
  last_run_at?: string; last_match_count?: number;
}
export interface Account {
  name: string; platform: Platform; enabled: boolean; is_primary: boolean;
  cod_used_in_window: number; cod_window_minutes: number; cod_remaining: number;
  blocked: boolean; last_used?: string;
}

export interface AppConfig { [key: string]: unknown } // thin — typed per settings tab
export interface Health { status: string; monitor_running: boolean; monitor_paused: boolean; tracked_products: number; }
```

<a id="512"></a>

### 5.12 API Integration Matrix

| Frontend need | Endpoint | Method |
|---|---|---|
| Health / monitor state | `/api/health` | GET |
| Product catalog | `/api/products` | GET |
| Track / remove product | `/api/products` · `/api/products/{id}?platform=` | POST / DELETE |
| Search / browse catalog (buyable) | `/api/products/search` | POST |
| **Browse/compare all platforms** | **`/api/catalog` · `/api/catalog/compare?q=`** *(new)* | GET |
| Price history | `/api/products/{id}/history?days=` | GET |
| Watch restock | `/api/products/{id}/watch-restock` | POST |
| Orders list / detail / summary / cancel / export | `/api/orders` · `/api/orders/{id}` *(new)* · `/summary` · `/cancel/{order_id}` · `/export` | GET / POST |
| Wishlist list / add / remove | `/api/wishlist` · `/api/wishlist` · `/api/wishlist/{platform}/{id}` | GET / POST / DELETE |
| Restock watchlist | `/api/watchlist` · `/api/watchlist` · `/api/watchlist/{id}` · `/api/watchlist/{id}` | GET / POST / DELETE / PATCH |
| **Saved searches CRUD + run** | **`/api/searches` · `/api/searches/{id}` · `/api/searches/{id}/run`** *(new)* | GET/POST/DELETE / GET / POST |
| **Accounts + COD velocity** | **`/api/accounts`** *(new; reads config accounts[] + cod_guard)* | GET |
| **Manual buy** | `/api/approve-buy` | POST |
| Monitor pause / resume / stop | `/api/monitor/pause` · `/resume` · `/emergency-stop` | POST |
| Test checkout / notification | `/api/monitor/test-checkout` · `/api/notifications/test` | POST |
| Price approvals | `/api/price-approvals` · `/api/price-approvals/{id}/resolve` | GET / POST |
| Config read/write | `/api/config` · `/full` · `/tracking` · `/pipeline` · `/notifications` | GET / PUT |
| Addresses | `/api/config/addresses` (+ `/platform-defaults`) | GET/POST/PUT/DELETE |
| Payment / cards / offers | `/api/payment/*` | GET/POST/DELETE |
| Coupons | `/api/coupons/*` | GET/POST |
| Groups | `/api/groups/*` | GET/POST |
| Deals | `/api/deals` | GET |
| Errors list / summary / retry / clear | `/api/errors` · `/summary` · `/{id}/retry` · DELETE | GET / POST / DELETE |
| Realtime | `/ws` | WebSocket |

*(New endpoints are additive only — they never change existing behavior.)*

<a id="513"></a>

### 5.13 Feature Checklist

**Requested (all covered)**
- [x] Multi-page routing — sidebar navigation (§5.5)
- [x] Product grid, side-by-side, e-commerce style, details below (§5.6)
- [x] Card actions: Remove, Wishlist (⭐), Buy (§5.6)
- [x] Manual-mode Buy via `POST /api/approve-buy` with a modal + live result (§5.6)
- [x] Orders page lists every product with full details (§5.5 `/orders`)
- [x] Cancel order inline on the order card with confirm + countdown (§5.5 `/orders`)

**Current-app features re-homed (all kept from §4)**
- [x] Quick actions, platform health, lightning deals, restock monitoring
- [x] Search & browse (buyable) with Max ₹ / Min % filters
- [x] Matches & approvals grid + 60s approval cards (WebSocket)
- [x] Wishlist persistent grid, buyable
- [x] Orders summary bar + status + cancel window
- [x] Grouped purchases + bundle deals + group approval timer
- [x] Coupons & discount calculator
- [x] Failed-purchase log with retry / change-address retry
- [x] Price-history chart + stats + insight
- [x] Alert settings, addresses + per-platform defaults, payment + bank offers
- [x] Control panel: scenario, keywords, brands, sizes, thresholds, pin, mode

**Necessary features added (v1.1 — §5.17)**
- [x] **Cross-platform Compare** page (`/compare`) — best-price across Flipkart/Amazon/Myntra/AJIO
- [x] **Saved searches & alerts** — persist a Store filter, re-run, notify on new matches
- [x] **Accounts & COD-velocity UI** — see which account COD guard will use, remaining window, blocked state
- [x] **Order fulfillment timeline + refund info** on order cards
- [x] **Size/variant picker** in the Buy modal (Scenario 2 correctness)

**Realistic features added**
- Store search & filter bar (keyword/platform/category/brand/price/discount/sort) — **applied to live search results too** (search "shoes" → filterable + sortable result grid)
- Product detail page with price-history chart (Recharts)
- Live notification bell (real-time event feed)
- Analytics page (savings, order trend, per-product charts, error-rate)
- Dedicated Groups and Coupons pages (were buried in the old single page)
- Status stepper on order cards
- Wishlist grid as a first-class page
- Restock watchlist page with notify / auto-buy toggles
- Dark mode (Tailwind `dark:`, persisted)
- Responsive layout (collapsible sidebar)
- Skeleton loaders, empty states, inline error + retry
- Confirm dialogs on destructive actions
- Error page with Retry / Change Address
- Notifications permission prompt (opt-in)
- Platform health on Settings
- Toasts with action feedback everywhere

<a id="514"></a>

### 5.14 UX & Design Language

- **E-commerce clean:** white cards, soft shadows, 1px neutral borders; `orange-500` primary CTA (buy) — evoking Flipkart/Amazon; `emerald` success/saved; `red` danger; `amber` warnings/pending.
- **Currency:** always `₹` with Indian grouping (`1,00,000`) via `Intl.NumberFormat('en-IN', {style:'currency',currency:'INR'})`.
- **Discount badges:** green "38% off" pills; strike-through MRP in muted gray.
- **Typography:** system font stack (`Inter` if installed, else system-ui). Card title `text-sm`/`text-base`, prices `text-lg font-semibold`.
- **Dark mode:** `class` strategy; Tailwind `dark:` variants; toggle in TopBar.
- **Motion:** subtle (150 ms hover lift on cards, fade-in toasts, skeleton shimmer).
- **Empty states:** friendly + actionable (icon + one-liner + CTA).
- **Accessibility:** buttons have `aria-label`, modals trap focus + `role="dialog"`, toasts `role="status"`, color never the only signal.

<a id="515"></a>

### 5.15 Loading / Error / Empty States

- **Loading:** grid skeletons; page-level `Spinner` for detail pages; buttons inline-spinner while a mutation is pending (disabled during it).
- **Errors:** `QueryError` inline card with message + **Retry**; global route-level error boundary.
- **Empty:** no products → "Your store is empty — search a product to start tracking" + CTA · no orders → "No orders yet — buy something from the Store" · wishlist → "Nothing wishlisted yet — tap ⭐ on any product" · watchlist → "No restock items watched" · errors → "No failed purchases — nice." · compare no matches → "No matching products across platforms" · searches empty → "Save your first search to get alerts".

<a id="516"></a>

### 5.16 Backend Enhancements (in-tree now)

Because the backend now lives in `pricetracker/backend/`, the frontend can lean on small, **additive** endpoints. None change the behavior contract of existing endpoints.

1. **`GET /api/catalog`** — one-call "browse everything": runs `search_products` with an empty query across all enabled platforms (saves the Store page from firing 4 searches on first load). Supports `?q=`, `?max_price=`, `?min_discount_percent=`, `?platform=`.
2. **`GET /api/catalog/compare?q=<query>`** — powers the Compare page: searches all platforms, **normalizes titles** (lowercase, strip brand/color/trim noise) and groups same/similar products into `CompareGroup[]`, tags the best price.
3. **`GET/POST/DELETE /api/searches` + `GET /api/searches/{id}` + `POST /api/searches/{id}/run`** — persisted in `data/searches.json`; `POST /run` executes the search now and records `last_run_at` + `last_match_count`. The monitor optionally polls enabled searches on its interval and emits `SEARCH_ALERT` via WS when a new match appears.
4. **`GET /api/accounts`** — reads `config.accounts[]` and current `cod_guard` state per account (used-in-window, remaining, blocked, window) so the UI can show COD-velocity health without duplicating guard logic.
5. **`GET /api/orders/{order_id}`** — single-order fetch for the detail view.
6. **Product images (recommended)** — add a `_sim_image_url(product)` helper to platform adapters so sim-mode cards render a real-ish placeholder URL (e.g. `https://img.omni/p/FK-SAMSUNG-S23.png`), making the grid look like a real e-commerce site. Cards already support `image_url`.

<a id="517"></a>

### 5.17 Necessary Feature Additions (from gap review)

Five features added to v1.1 because they are core to the tracker mission or to correctness. Each has acceptance criteria.

**A1 · Cross-Platform Compare (`/compare`)** — *the core "find the best price" feature.*
- Backend: `/api/catalog/compare?q=` (§5.16) groups the same product across Flipkart/Amazon/Myntra/AJIO.
- Frontend: Compare page — search box → `CompareGroup` cards, one row per platform (price, strike-through MRP, discount %, stock), **Best-price badge**, Buy per row (opens BuyNowModal), link to product detail.
- Acceptance: a product present on ≥2 platforms appears in one group; best price visually flagged; Buy works from a compare row.

**A2 · Saved Searches & Alerts** — *persistent shopping intent.*
- Backend: `/api/searches` CRUD + `run` (§5.16); monitor emits `SEARCH_ALERT` (additive WS event).
- Frontend: "Save search" button on the Store page (persists current filters + a name); Settings or Store shows saved searches with last-run / match count, notify toggle, run-now. New match → toast + bell.
- Acceptance: save a search, re-run it, get a `SEARCH_ALERT` toast when a fresh match appears.

**A3 · Accounts & COD-Velocity UI (Settings → Accounts)** — *makes the COD guard understandable.*
- Backend: `GET /api/accounts` (§5.16).
- Frontend: Accounts tab — list primary/backup accounts per platform, enabled state, last used, **COD used-in-window vs remaining**, blocked indicator with cooldown, enable/disable.
- Acceptance: when the guard is near/at its window limit, the UI shows which account will be used and why COD may be blocked.

**A4 · Order Fulfillment Timeline + Refund** — *Orders feel like a real store.*
- Frontend-only derivation from existing order fields (+ `GET /api/orders/{id}` if needed): stepper Ordered → Packed → Shipped → Out-for-delivery → Delivered (status maps: `PLACED`=Ordered; `CANCELLED`/`FAILED`=terminal with reason); delivery estimate shown as ETA; **refund line on cancelled orders** (`refund_amount`/`refund_note`, "N/A (COD)" when no refund).
- Acceptance: every order card renders a timeline; cancelled orders show refund info.

**A5 · Size/Variant Picker in Buy Modal** — *Scenario 2 correctness.*
- Frontend: `BuyNowModal` lists available variants (`size_variant` + `inventory_status`) from the product; selection required before confirm; out-of-stock variants disabled; chosen size passed to `approve-buy`.
- Acceptance: a sized product cannot be bought without selecting a variant; OOS variants are disabled.

---

<a id="6"></a>

## 6. Implementation Phases (backend + frontend)

> Each phase ends runnable. Roughly 9 milestones.

| Phase | Scope | Shippable result |
|---|---|---|
| **P0 — Replicate backend** | Copy backend files → `pricetracker/backend/`, set port 8001, seed empty data, smoke-test endpoints against the original | Backend runs standalone on :8001, API parity verified (§9 testing) |
| **P1 — Scaffold frontend** | `npm create vite` (react-ts), Tailwind, React Router, TanStack Query, typed API client + types, layout shell (sidebar/topbar), health hook | App boots at :5173, sidebar navigates, live mode badge reads `/api/health` |
| **P2 — Store grid** | ProductsPage: search + filters + sort + ProductCard grid, wishlist toggle, remove, skeletons, empty states | Store page with working e-commerce grid |
| **P3 — Buy flow** | BuyNowModal (**with size picker A5**) + `approve-buy` + `NEW_ORDER`/`PURCHASE_FAILED` handling; Wishlist page | Buy works in manual mode; wishlist page live |
| **P4 — Orders** | OrdersPage: summary bar, OrderCard + **fulfillment timeline + refund (A4)** + inline cancel (confirm + countdown), status tabs, CSV export | Cancel-from-order-card works; timeline renders |
| **P5 — Realtime + Dashboard** | `useWebSocket` + event map + bell + toasts; **saved searches engine + `SEARCH_ALERT` (A2)**; Dashboard overview (quick actions, health, deals strip); Watchlist page | Live events flow; saved searches save/run/alert |
| **P6 — Groups + Coupons** | GroupsPage (pool, opportunities, approval timer) + CouponsPage (applied/failed/calculator) | Bundle + coupon UX matches §4 |
| **P7 — Compare + Accounts** | **`/api/catalog` + `/api/catalog/compare` + Compare page (A1)**; **`/api/accounts` + Accounts tab (A3)** | Compare groups with best-price badge; COD-velocity visible |
| **P8 — Settings + Errors + polish** | Settings tabs (mode/scenario/tracking/notifications/addresses/payment/platforms), Errors page w/ retry, dark mode, responsive, error boundaries, **README + docs (§9)**, final QA | Full app feature-complete |

---

<a id="7"></a>

## 7. Deferred / Out of Scope (v1)

- Auth / multi-user accounts.
- Real (non-simulated) payment processing.
- **Multi-item cart & bulk checkout** (backend is single-product today; would be a real feature later).
- **Product ratings/reviews** (cosmetic placeholder in sim; skip unless wanted).
- **Monitor activity log page** (optional visibility nicety; WS events already feed the bell).
- Notification-history persistence (bell feed is session-local).
- PWA / offline mode.
- Migrating the *original* workspace app onto the new frontend (it stays as-is; the new system is independent).

---

<a id="8"></a>

## 8. Open Questions / Decisions to Confirm

1. **Folder name** — `pricetracker` (used here). Rename is trivial now (e.g. `ecom-pricetracker`, `price-tracker-system`).
2. **Backend port** — `8001` chosen to coexist with the original on `8000`. OK, or use `8000` (run one at a time)?
3. **Backend copy strategy** — replicate as **files** (this blueprint) so the new system is portable. Alternatively symlink/JIT-import the original modules to avoid duplication (less portable, couples the two). Recommend files.
4. **Compare grouping** — title-normalization grouping (recommended) vs strict product-ID matching. The sim catalogs share product *types* (Nike shoes, Samsung) but not IDs, so grouping is what makes Compare useful in sim mode.
5. **Saved-search polling** — poll enabled saved searches on the monitor interval (recommended) vs only on manual `run`.
6. **Groups & Coupons as separate pages** — this blueprint splits them into two nav items. Confirm (recommended) vs one combined page.
7. **Scope of Settings page** — port *all* current control-panel settings (recommended) or only essentials in v1?
8. **Seed data** — start `data/*.json` empty (recommended) or copy the original's sample products/orders so the UI isn't blank on first run?

---

<a id="9"></a>

## 9. Blueprint Completion — Docs, Testing, Deployment, Security, Performance, Accessibility

A blueprint is only as good as the run/verify/secure story. These sections ship with the implementation.

### 9.1 README & Getting Started (`pricetracker/README.md`)
- **Prereqs:** Node ≥18 (npm), Python ≥3.10.
- **Backend:** `cd backend && pip install -r requirements.txt && python server.py` → `http://localhost:8001` (API at `/api/health`).
- **Frontend:** `cd frontend && npm install && npm run dev` → `http://localhost:5173`.
- **First run:** create an account/tracking config in Settings; add products from the Store; mode defaults to `LIST_ONLY` (safe).
- Troubleshooting: port conflicts (edit `config.json` → `app.port`), proxy note, where data files live.

### 9.2 Testing Strategy
- **Backend parity smoke (P0):** script hits health / products / search / orders / orders-summary / wishlist on *both* the original (:8000) and the replica (:8001) and diffs response shapes → gates the copy.
- **Backend additive endpoints:** unit tests for `/api/catalog` grouping, `/api/searches` CRUD+run, `/api/accounts` (mock cod_guard state).
- **Frontend:** Vitest + React Testing Library — component tests for `ProductCard` (price/discount/wishlist/remove), `OrderCard` (cancel + timeline), `BuyNowModal` (size picker validation), `CompareGroup` (best-price badge). Hook tests for `useWebSocket` reconnect + event mapping.
- **Per-phase verification:** each phase ships with the specific checks listed in §5.17 acceptance criteria.

### 9.3 Deployment
- **Dev:** two processes (backend :8001, Vite :5173) as above.
- **Prod (single process, recommended):** `cd frontend && npm run build` → FastAPI serves `frontend/dist/` via `StaticFiles` (mount at `/app`), backend keeps `/api/*` + `/ws`. One port (e.g. 8001) for everything.
- **Prod (split):** serve `dist/` on any static host (Netlify/Vercel/nginx), point `VITE_API_BASE` at the backend origin. Update `.env.production` accordingly.
- **Config/deploy checklist:** secrets in `backend/config.json` (never in frontend env), token refresh procedure on `401`, data files backed up before upgrades.

### 9.4 Security
- **No secrets in the frontend** — platform tokens, cookies, and bearer headers live only in `backend/config.json` (`accounts` + `platforms.<name>.headers`); the frontend never sees them.
- **Card data** — store last-4 + expiry only (already the rule); never full PAN.
- **CORS** — backend is `allow_origins=["*"]` for local dev. If exposed beyond localhost, restrict to the frontend origin and add basic auth/reverse-proxy in front of `:8001`.
- **WebSocket** — same-origin via the Vite proxy in dev; in prod, same origin (served by FastAPI).
- **Inputs** — the frontend treats every API response as untrusted; validate shapes in `lib/api.ts`; the backend's existing validators already reject malformed adds.

### 9.5 Performance
- **Search debounce** (~300 ms) on the Store search box; TanStack Query caching + background refetch for all lists.
- **Grid virtualization** if the catalog grows past ~50 items (e.g. `@tanstack/react-virtual`); the backend ceiling is 50 tracked products (§4.4), so this is a guardrail.
- **Route-level code splitting** with `React.lazy` for heavy pages (Compare, Analytics).
- **Recharts** renders only the selected window (30-day default) to keep detail-page charts light.
- **WS invalidation is targeted** — each event invalidates only its domain keys (§5.10), not the whole cache.

### 9.6 Accessibility Checklist
- Semantic landmarks: `header`, `nav`, `main`; each page has an `<h1>`.
- Keyboard: all actions reachable via Tab; modals trap focus and restore on close; Esc closes modals/dropdowns.
- `aria-label` on icon-only buttons (⭐, ✕, bell); `role="status"` + `aria-live="polite"` on toasts; `role="dialog"`/`aria-modal` on modals; `aria-current="page"` on active nav.
- Contrast: body text ≥4.5:1, muted MRP still ≥3:1; badges carry icon/text in addition to color (color is never the only signal).
- Reduced motion: respect `prefers-reduced-motion` (disable card lift / shimmer).

---

**Document Version:** 1.1  
**Sources:** `.claude/price-system-blueprint.md` (system context) · `server.py`, `routes/*`, `services/*`, `platforms/*`, `public/*` (as-built, to be replicated)
