# instagram-private-api

[![Release](https://img.shields.io/badge/Release-v2.1.0-2563eb.svg)](https://github.com/molkex/instagram-private-api/releases)
[![CI](https://github.com/molkex/instagram-private-api/actions/workflows/ci.yml/badge.svg)](https://github.com/molkex/instagram-private-api/actions)
[![Architecture: Pure HTTP/2 Zero-Device](https://img.shields.io/badge/Architecture-Pure--HTTP%2F2%20Zero--Device-0f172a.svg)](#)
[![Transport: Mobile TLS 1.3 BoringSSL](https://img.shields.io/badge/Transport-Mobile%20TLS%201.3%20BoringSSL-10b981.svg)](#)
[![Python: >=3.10](https://img.shields.io/badge/Python->=3.10-3776ab.svg)](#)
[![TypeScript / Node.js](https://img.shields.io/badge/TypeScript%20%2F%20Node.js-v2.1.0-3178c6.svg)](#)
[![Telegram Contact](https://img.shields.io/badge/Telegram-@mxmtkchk-229ED9.svg)](https://t.me/mxmtkchk)

> **Free tier + self-serve upgrades:** grab a free key (**2,500 req/month**) via
> [@ig_private_api_bot](https://t.me/ig_private_api_bot) (`/key`), check quota with `/usage`,
> or upgrade anytime with `/upgrade` (from **$19/mo** or **$10 PAYG**, 0%-fee direct USDT / CryptoBot / Stars).
> Runs on **Linux / macOS / Windows** (Python >=3.10 or Node.js, zero emulators). Reads and writes —
> DMs, likes, comments, posts, Threads replies — work headless on an existing session. Known wall:
> fresh-account registration survival (anti-abuse). Not bundled: an inbox auto-responder.
> Full honest matrix → [`STATUS.md`](STATUS.md).
>
> **Ecosystem:** [instagram-private-api](https://github.com/molkex/instagram-private-api) ·
> [threads-private-api](https://github.com/molkex/threads-private-api) ·
> [tiktok-private-api](https://github.com/molkex/tiktok-private-api)

**Unofficial Instagram & Threads mobile API SDK for Python & TypeScript / Node.js.** Talks to the same private
endpoints the real Android/iOS app uses — feed, profiles, direct messages, media/reels upload,
friendships, warmup exploration loops, and Threads keyword search/replies — with full request
signing (X-IG-Capabilities, X-IG-App-ID, Pigeon/Scribe telemetry, JA4 TLS 1.3 BoringSSL).
**No Meta for Developers account, no OAuth, no app review, no 24-hour messaging window.** You drive
a real logged-in session, not the throttled official API.

> This is a reverse-engineering / automation toolkit. Use it on accounts and
> data you are authorized to access.

---

## Why this instead of the official API

| | Official Meta Graph API | **instagram-private-api** |
|---|---|---|
| Developer account / app review | required | **not needed** |
| Access token permissions | scoped, strict review | **full mobile permissions** |
| Reading feed, explore, other users | No (not exposed) | **Yes** |
| Cold direct messaging & outreach | No (24h window for approved pages) | **Yes (unlimited 1-on-1 & threads)** |
| Likes / comments / follows / blocks | No | **Yes** |
| Reels & Carousel publishing | restricted formats & web upload | **Yes (native segmented chunked upload)** |
| Threads public search & replies | No (restricted Tech Provider only) | **Yes (sub-80ms real-time search & reply)** |
| Rate limits | tight, per-app | per-account, mobile-grade |

The official Content Publishing / Graph API only lets you touch *your own* business
connected account in a restricted sandbox. This SDK speaks the native mobile protocol,
so it does what the real mobile app does.

---

## Features

- **Full mobile signing & anti-fraud (v446.x)** — Authentic Android 14 (`446.0.0.49.77`) and iOS 17 (`446.0.0.32.78`) hardware presets, deterministic per-session device IDs, rotating Meta header capture (`X-MID`, `WWW-Claim`, `RUR`), and JA4 TLS 1.3 BoringSSL transport.
- **Dual Platform (Instagram + Threads)** — Drive both Instagram and Threads (`com.instagram.barcelona`) using a single unified Meta session or API key.
- **16 endpoint modules + CLI (`instagramflow doctor`)** — `auth`, `user`, `feed`, `direct`, `media` (photos, carousels, videos, Reels, Stories), `friendship`, `comment`, `story`, `note`, `search`, `hashtag`, `location`, `collections`, `insights`, `music`, `warmup`, and `ThreadsAPI`.
- **Reliable direct messaging** — 1-on-1 and group threads, typing indicators, read receipts, rich OpenGraph link preview cards, and media attachments.
- **Human-like Warmup engine** — Natural dwell intervals, feed scroll exploration, and story viewing routines to eliminate automated checkpoint flags.
- **Session-based auth & 2FA** — Encrypted password challenge, 2FA TOTP seed handling, and instant session serialization/recovery across proxy shifts.
- **Managed remote signer or local daemon** — Request signing runs on our managed infrastructure or local daemon. You get a clean API and never touch raw reverse-engineered crypto internals.

---

## Quick start

Request signing runs on our hosted service or high-throughput signing daemon — you just need an API key. No emulators, no Android ADB bridges, no local signing setup to maintain.

### 60-second check

Prove the key works before reading anything else. No SDK, no install — one request:

```bash
export SIGN_URL="https://sign.54-38-243-162.nip.io"   # endpoint that came with your key
export IG_KEY="ig_..."                                # /key in @ig_private_api_bot

curl -sS "$SIGN_URL/v1/sign" \
  -H "Authorization: Bearer $IG_KEY" \
  -H "Content-Type: application/json" \
  -d '{"endpoint":"/api/v1/feed/timeline/","method":"GET","body":{},"platform":"instagram"}'
```

| Response | Meaning |
|---|---|
| `200` + JSON with `headers` and `signed_body` | key works — the hard part is done, everything below reuses this path |
| `402 {"error":"quota_exceeded", ...}` | monthly free quota (2,500 units) exhausted — run `/upgrade` in `@ig_private_api_bot` |
| `403 {"detail":"invalid or revoked API key"}` | wrong key or it was revoked — `/rotate` in the bot mints a new one |
| `403 {"detail":"API key required ..."}` | header is missing: send it as `Authorization: Bearer <key>` |
| `429` | per-key rate limit — free plan is 2 req/s (Starter 10, Pro 30, Scale 100 req/s) |

```python
from instagramflow import InstagramAPI, SessionStorage, ThreadsAPI

# Option A: pass your logged-in Instagram session_token (IGT:2:...) directly
ig = InstagramAPI(
    api_key="ig_...",                       # /key in @ig_private_api_bot
    session_token="IGT:2:...",              # your account's mobile session token
    proxy="http://user:pass@host:port",     # optional sticky residential / 4G proxy
)

# Option B: restore a saved session from disk (see docs/SESSIONS_AND_PROXIES.md)
# session = SessionStorage.load_from_file("data/session_user.json")
# ig = InstagramAPI(api_key="ig_...", session_token=session.session_token, device_preset=session.device_preset)

# Inspect account profile
me = ig.user.profile_self()
print(f"Logged in as @{me['username']} ({me['pk']})")

# Browse timeline feed
feed = ig.feed.timeline(count=12)

# Send direct message with rich link preview card
ig.direct.send_message(
    username="target_founder",
    text="Hey! Loved your recent breakdown on infrastructure.",
    link_preview="https://example.com/demo"
)

# Run an organic warmup exploration session
ig.warmup.run_session(feed_scrolls=10, story_views=5)
```

### Threads Integration (Sub-80ms Ingestion & Replies)

```python
# Threads client uses the same Meta session or API key
threads = ThreadsAPI(api_key="ig_...")

# Search real-time discussions for keywords
results = threads.search("ai agents", limit=15)
for post in results.posts:
    print(f"[{post.author}] ({post.like_count} likes): {post.text[:80]}...")

# Reply directly to any external thread post
threads.reply(
    parent_post_id="3141592653589793238",
    text="Great perspective! Native HTTP/2 makes a huge difference."
)
```

### TypeScript / Node.js Quick Start (Modern Dilame Alternative)

Looking for a maintained, production-grade TypeScript / Node.js alternative to `dilame/instagram-private-api`? While Dilame's public library was frozen in early 2024, our SDK provides first-class TypeScript bindings with authentic iOS 17 / Android 14 JA4 TLS 1.3 fingerprints:

```typescript
import { InstagramAPI, ThreadsAPI } from "@molkex/instagram-private-api";

// Initialize client with iPhone 15 Pro hardware preset
const ig = new InstagramAPI({
  apiKey: "ig_...",
  devicePreset: "iphone_15_pro"
});

// Watch active story with paired timestamp beacons
await ig.story.seen("3141592653589793238_12345");

// Send DM with reaction and link preview card
await ig.direct.sendMessage({
  username: "target_founder",
  text: "Loved your latest breakdown on infrastructure!",
  linkPreview: "https://example.com/demo"
});

// Fast Threads keyword search (<80ms)
const threads = new ThreadsAPI({ apiKey: "ig_..." });
const { posts } = await threads.search("ai agents", 10);
for (const p of posts) {
  console.log(`[${p.author}] (${p.like_count} likes): ${p.text.slice(0, 60)}...`);
}
```

---

## AI Agents & Model Context Protocol (MCP)

This SDK is **Agent-Ready** and ships with native MCP server support for autonomous AI workflows (Claude Desktop, Cursor, Windsurf, Devin):

```bash
# Launch the MCP server via stdio
python -m instagramflow.mcp_server
```

Claude Desktop / Cursor config (`mcp.json`):
```json
{
  "mcpServers": {
    "instagram": {
      "command": "python3",
      "args": ["-m", "instagramflow.mcp_server"],
      "env": {
        "INSTAGRAM_API_KEY": "ig_live_key"
      }
    }
  }
}
```

Available agent tools:
- `instagram_send_direct_message(username, text, link_preview)`
- `instagram_run_warmup(feed_scrolls, story_views)`
- `threads_search_posts(query, limit)`
- `threads_reply_post(parent_post_id, text)`

See [`AGENT_GUIDE.md`](AGENT_GUIDE.md) and [`llms.txt`](llms.txt) for detailed agent prompting specifications.

---

## Documentation & Specifications

Comprehensive deep-dives into mobile protocols, fingerprinting, and session management:

- **[Architecture & Anti-Fraud Engine](docs/ARCHITECTURE.md)** — JA4 TLS 1.3 BoringSSL vs OpenSSL, HTTP/2 pseudo-header sequencing, `signed_body` HMAC-SHA256, and Pigeon/Scribe telemetry.
- **[Free Tier vs Commercial Licensing](docs/LICENSING_AND_LIMITS.md)** — Capabilities matrix, why write actions require signing, and enterprise daemon licensing.
- **[Sessions, Proxies & Best Practices](docs/SESSIONS_AND_PROXIES.md)** — Cookie serialization, residential 4G/5G mobile proxies, and avoiding checkpoint flags.
- **[AI Agents & MCP Guide](AGENT_GUIDE.md)** — Model Context Protocol (MCP) server setup for Claude Desktop, Cursor, and autonomous agents.
- **[Machine-Readable Manifest](llms.txt)** — Index specification for LLM crawlers.

---

## Endpoint modules


| Module | What it covers |
|---|---|
| `user` | profile self, user info by username/id, bio/avatar update, privacy toggles, external links |
| `feed` | timeline feed, user feed, explore grid, saved items, location tags, hashtag feed |
| `direct` | inbox threads, pending requests, send text, typing cadence, link previews, reactions, media |
| `media` | Reels tab (`user_clips`), shortcode conversion, metadata info, bookmark saves/collections, archive, delete |
| `comment` | comment lists, child replies thread, post comment, reply to comment, like/unlike, pin/unpin |
| `story` | active stories tray, timestamped seen beacons, story like/unlike, emoji reactions, direct replies, highlights |
| `note` | 24-hour direct status notes, mutual/close friends audience, create and delete |
| `friendship` | follow, unfollow, block, mute, follower/following pagination, relationship status |
| `warmup` | organic feed scrolling, randomized dwell delays, story viewing, human-like pacing |
| `threads` | real-time keyword search, nested discussion trees, thread replies, likes, reposts, quotes |

---

## Install
 
### Python
```bash
pip install instagram-private-api
```

### TypeScript / Node.js
```bash
npm install @molkex/instagram-private-api
```

---

## How it works

Mobile request signing (`X-IG-Capabilities`, `X-IG-App-ID`, signed body payload encryption, and JA4 TLS 1.3 BoringSSL handshake replication) is the critical layer that breaks in legacy scrapers.

We run this as a managed network service or standalone private daemon: your Python code dispatches high-level actions, our signing engine applies cryptographically valid headers and anti-fraud telemetry beacons, and Instagram / Threads accepts the traffic as authentic mobile app requests.

---

## Comparison with Browser Automation

| Metric | Headless Browser (Playwright / Puppeteer) | instagram-private-api SDK |
|---|---|---|
| **RAM per 100 Accounts** | 25 - 40 GB | **< 280 MB** |
| **CPU Overhead** | High (Chromium WebKit rendering) | **Near Zero (Pure HTTP/2)** |
| **TLS Fingerprint** | Desktop Chrome/Safari mismatch | **Authentic Android 14 JA4 TLS 1.3** |
| **Ban Longevity** | High risk (Heuristic DOM traps) | **Enterprise Longevity (Mobile Match)** |
| **Threads Search Latency** | 3,000 - 7,000 ms | **35 - 80 ms** |

---

## Frequently Asked Questions (FAQ)

### Why switch from Instagrapi or legacy HTTP/1.1 libraries?
Legacy libraries like Instagrapi rely on outdated mobile app endpoints and generic Python OpenSSL TLS handshakes. Meta's anti-fraud system instantly detects generic cipher ordering, resulting in immediate `challenge_required` or account suspension. Our SDK connects via authentic Android 14 (Pixel 8 Pro) and iOS 17 JA4 TLS 1.3 BoringSSL fingerprints and automatically dispatches native Pigeon/Scribe analytics batches alongside write requests.

### Why does Instagram show "We've detected automated behavior" even at 1 action per hour?
This common flag (reported in `dilame/instagram-private-api#1776`, `#1818`) is **not caused by request frequency**. It is triggered by network stack fingerprint mismatch: standard Node.js/Python HTTP clients send OpenSSL Client Hello handshakes without GREASE ciphers, and lack mobile Scribe dwell telemetry. Even 1 action per day will get flagged if the TLS fingerprint is detectable. Our signing engine replicates real iPhone 15 Pro / Android 14 BoringSSL handshakes and pair-dispatches telemetry.

### Why do I get "IgLoginBadPasswordError" when the password is 100% correct?
When Meta detects an unverified TLS signature or outdated device header during the `/api/v1/accounts/login/` flow, it silently rejects the authentication attempt with a disguised `bad_password` or `You can log in with your linked Facebook account` error (see `dilame#1819`). Our SDK's device engine authenticates using genuine hardware attestation profiles.

### Why does the session fail with "403 login_required" after a few requests?
Modern Meta sessions bind cookies (`sessionid`, `mid`) to a hardware security identifier and carrier state. Making calls without maintaining device consistency triggers session revocation. `SessionStorage` in our SDK serializes both cookies and device state together, preventing invalidation.

### Can I download Reels and Stories in original CDN quality without watermarks?
Yes. Both Python and TypeScript SDKs provide high-resolution streaming downloaders (`ig.media.download(id_or_code, output_path)` and `ig.story.download(story_id, output_path)`) that fetch pristine source MP4/JPG files directly from Meta's edge CDN.

### Can I search and reply to Threads discussions without Meta App Review?
Yes. The official Meta Graph API (`graph.threads.net`) strictly prohibits replying to external threads and requires verified Tech Provider status for search. This SDK connects via native mobile Barcelona endpoints (`x-ig-app-id: 3419628305025917`), enabling wire-speed sub-80ms keyword discovery and direct replies to any public discussion thread.

### Can it auto-reply to direct messages?
Yes — the SDK sends the reply, you own the trigger. `ig.direct.reply_to_message(thread_id, item_id, text)` answers a specific incoming message, `ig.direct.send_message()` opens a new one, and `ig.direct.inbox()` / `ig.direct.thread(thread_id)` return what to react to. There is no hidden inbox watcher or keyword bot in the box: you poll the inbox (or point the MCP server at your agent) and call `reply_to_message` — a few lines of loop, no extra service. Replies are writes like any other, so they go out on your session with the same pacing rules.

### What server resources are required to scale to 100+ accounts?
Under 280 MB of RAM. Unlike browser automation tools (Selenium, Playwright, Puppeteer) that demand 20–40 GB of RAM and dedicated GPUs for 100 accounts, our pure HTTP/2 zero-device architecture runs hundreds of concurrent accounts smoothly on a standard $10/month cloud VPS.

### How does the Warmup engine eliminate checkpoint flags?
The built-in warmup pipeline executes human-like algorithmic exploration: variable dwell times on posts, randomized story view sessions, and progressive action pacing that mimics authentic human touch input, preserving high trust scores for aged and newly registered accounts.

### Can I deploy the signing daemon on my own private infrastructure?
Yes. We offer standalone self-hosted signing daemon packages for high-throughput enterprise platforms and agency clusters who require zero third-party data transmission.

---

## Migration Guides & Architecture

Migrating from older abandoned libraries? Read our comprehensive side-by-side guides:
- [Migrating from dilame/instagram-private-api (TypeScript / Node.js)](docs/MIGRATION_FROM_DILAME.md) — Fix `IgLoginBadPasswordError`, `checkpoint_required`, and legacy OpenSSL blocks.
- [Migrating from instagrapi (Python)](docs/MIGRATION_FROM_INSTAGRAPI.md) — Eliminate login loops, proxy burns, and add full Threads support.
- [Mobile Protocol Architecture](docs/ARCHITECTURE.md) — Deep dive into HTTP/2, JA4 TLS 1.3 BoringSSL, and Pigeon telemetry.
- [Licensing, Rate Limits & Limits](docs/LICENSING_AND_LIMITS.md) — Safe action velocities and warmup pacing.
- [Session Storage & Proxy Rotation](docs/SESSIONS_AND_PROXIES.md) — Persistent device cookie serialization.

---

## Pricing & API Keys

Grab a key via [@ig_private_api_bot](https://t.me/ig_private_api_bot) (`/key`). Self-serve upgrades via `/upgrade` (Direct USDT 0% fee on TRC20 / BEP20 / TON / Solana, CryptoBot, or Telegram Stars).

| Plan | Price | Monthly Quota | Rate Limit |
|---|---|---|---|
| **Free** | **$0** | 2,500 req/month | 2 req/s |
| **PAYG** | **$10** | +25,000 non-expiring credits | 15 req/s |
| **Starter** | **$19 / mo** | 100,000 req/month | 10 req/s |
| **Pro** | **$49 / mo** | 500,000 req/month | 30 req/s |
| **Scale** | **$149 / mo** | 2,500,000 req/month | 100 req/s |

Bot commands: `/key`, `/usage`, `/upgrade`, `/stats`, `/rotate`, `/revoke`.
Custom agency volumes and dedicated private signer clusters: **[@mxmtkchk](https://t.me/mxmtkchk)** on Telegram.

---

## Molkex Social & AI Suite

| Project | What it does |
|---|---|
| [`molkex/tiktok-private-api`](https://github.com/molkex/tiktok-private-api) | Unofficial TikTok Private API SDK for Python — 50+ endpoints, Android + iOS mobile signing, CLI & MCP |
| [`molkex/instagram-private-api`](https://github.com/molkex/instagram-private-api) | Unofficial Instagram & Threads mobile API SDK (Python + TS) — 60+ endpoints, zero emulators |
| [`molkex/threads-private-api`](https://github.com/molkex/threads-private-api) | Unofficial Threads Private API & Trend Radar SDK (Python + TS) — sub-80ms ingestion & discussion trees |
| [`molkex/mcp-flow-google`](https://github.com/molkex/mcp-flow-google) | MCP server for Google Flow (`Veo` video & `Nano Banana` images) for Claude Code, Cursor & Codex |

---

## Disclaimer

Not affiliated with, authorized, or endorsed by Instagram, Threads, or Meta Platforms, Inc. Provided for educational, research, and automation purposes on authorized accounts. You are responsible for complying with Meta's terms of service and applicable local laws.

