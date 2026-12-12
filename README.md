<div align="center">

<img src="assets/social-preview.svg" alt="YouTube Download Bot v2 Banner" width="760">

# YouTube Download Bot

**Self-hosted Telegram YouTube downloader: Direct Copy (0% CPU), 4 GB Dual-Contour uploads, AI Dubbing, Timecode Clipping, and Smart SQLite Cache**

<p>
  <a href="https://github.com/nexWay2040/youtube-download-bot/actions/workflows/ci.yml"><img src="https://github.com/nexWay2040/youtube-download-bot/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="#-quick-start-docker"><img src="https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10-3.12"></a>
  <a href="https://docs.telethon.dev/"><img src="https://img.shields.io/badge/Telegram-Telethon-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white" alt="Telethon MTProto"></a>
  <a href="https://github.com/yt-dlp/yt-dlp"><img src="https://img.shields.io/badge/Downloader-yt--dlp-FF0000?style=for-the-badge&logo=youtube&logoColor=white" alt="yt-dlp"></a>
  <a href="#-architecture"><img src="https://img.shields.io/badge/Engine-Direct%20Copy%20(0%25%20CPU)-2ECC71?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg Direct Copy"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-F7DF1E?style=for-the-badge" alt="MIT License"></a>
</p>

**🇺🇸 English** | **[🇷🇺 Русский (README.ru.md)](README.ru.md)**

[Features](#-features) • [Quick Start (Docker)](#-quick-start-docker) • [Manual Setup](#-manual-setup) • [Commands](#-commands) • [Architecture](#-architecture) • [FAQ](#-troubleshooting)

</div>

---

Send a YouTube link to your self-hosted Telegram bot and receive the video **without re-encoding or quality loss**. The bot remuxes streams into fast-start MP4 in 1–2 seconds (**Direct Copy — 0% CPU/GPU usage**), caches the Telegram `file_id` in SQLite, and serves repeat requests in **0.1 seconds**.

---

## ✨ Features

| Feature | Description |
|---|---|
| ⚡ **Direct Copy Engine** | Remuxes video + audio into fast-start MP4 with `-c:v copy` — zero quality loss, ~0% CPU load |
| 🚀 **Multi-Socket Transfers** | Parallel MTProto TCP upload connections (`UPLOAD_CONNECTIONS=4`) + tuned 10 MB `yt-dlp` chunks (`8` concurrent fragments, EJS `n-sig` solver, auto-recovery on throttling) |
| 💎 **Up to 4 GB Uploads** | **Dual-Contour** hybrid (Bot + Telegram Premium Userbot) with an optional private `STORAGE_CHANNEL_ID` bridge for caching 2–4 GB files |
| ✂️ **Timecode Clipping & SponsorBlock** | Append `01:20-02:45` after any link to clip a segment, or toggle `/sponsorblock` to automatically cut ad segments |
| 🌐 **Audio Track Switcher** | Choose Original, Official Dub (RU/EN), or **Yandex AI Russian neural voiceover** (`vot-cli-live`) directly via inline buttons |
| 📝 **Optional AI Summary** | Set `GEMINI_API_KEY` to enable one-click video summaries & key timestamps via **Gemini 3.8 Flash** |
| ⚡ **Smart Cache & Inline Mode** | Instant 0.1s re-sends + `/cache` admin browser + inline `@yourbot query` search in any chat |
| 📊 **Live Progress & Queueing** | Real-time download and upload progress bars in Telegram, plus per-user concurrency limits and instant cancellation |
| 🍪 **Resilient Cookies** | Priority chain: fresh `cookies.txt` → cached browser cookies (avoids Windows file locks) → background health alerts |
| 🌍 **EN / RU Interface** | Auto-detects user's Telegram language and supports `/lang` switching |
| 📢 **Channel Monitor** | Optional `channel_monitor.py` watches YouTube channels and auto-posts new uploads with game/genre hashtags |

---

## 🐳 Quick Start (Docker)

The fastest way to deploy on any VPS or local machine (includes Python, FFmpeg, Node.js, and `vot-cli-live`):

```bash
git clone https://github.com/nexWay2040/youtube-download-bot.git
cd youtube-download-bot

cp .env.example .env
# Fill API_ID, API_HASH, BOT_TOKEN, and OWNER_ID in .env

docker compose up -d --build
```

To also run the optional YouTube channel auto-poster (`channel_monitor.py`):

```bash
docker compose --profile monitor up -d --build
```

---

## 🚀 Manual Setup

> **Prerequisites:** Python `3.10+`, [FFmpeg](https://ffmpeg.org/download.html) on `PATH`, and a Telegram account.
> *(Optional for Yandex AI dubbing: Node.js + `npm install -g vot-cli-live`)*

```bash
git clone https://github.com/nexWay2040/youtube-download-bot.git
cd youtube-download-bot

pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env

# Interactive TUI menu:
python bot.py

# Headless / VPS / systemd mode (no interactive prompts):
python bot.py --headless
```

Where to get Telegram credentials:
- `API_ID` & `API_HASH` → [my.telegram.org/apps](https://my.telegram.org/apps)
- `BOT_TOKEN` → [@BotFather](https://t.me/BotFather) (`/newbot`)
- `OWNER_ID` → [@userinfobot](https://t.me/userinfobot)

---

## 🏗 Architecture

```mermaid
flowchart LR
    U[Telegram User] -->|YouTube URL + optional MM:SS-MM:SS| B[Telethon Bot]
    B -->|Cache Hit| DB[(SQLite WAL)]
    DB -->|file_id 0.1s| U
    B -->|Cache Miss| Y[yt-dlp Worker Thread]
    Y -->|Optional Dub| V[vot-cli-live]
    Y --> F[FFmpeg Direct Copy]
    V --> F
    F -->|<= 2 GB| B
    F -->|2-4 GB| UB[Premium Userbot]
    UB -->|Storage Bridge| SC[(Private Channel)]
    SC -->|Cached file_id| B
    B -->|Streaming MP4 / MP3| U
```

### Project Layout

```text
youtube-download-bot/
├── bot.py                      # Main bot entrypoint (--headless / TUI)
├── channel_monitor.py          # Optional YouTube channel auto-poster
├── Dockerfile & docker-compose.yml
├── requirements.txt
├── .env.example
├── src/
│   ├── config.py               # Typed env loader & atomic .env updates
│   ├── database.py             # Thread-safe SQLite WAL + LRU meta cache
│   ├── i18n.py                 # English & Russian UI strings
│   ├── downloader.py           # Async yt-dlp wrapper & audio track detector
│   ├── ffmpeg_engine.py        # Direct Copy remuxing, clipping, audio mixing
│   ├── dubbing.py              # Yandex AI voiceover (vot-cli-live)
│   ├── ai_summary.py           # Optional Gemini 3.8 Flash video summaries
│   ├── uploader.py             # Parallel MTProto uploader & 4 GB bridge
│   ├── cookies.py              # Cookie file + browser cache materialization
│   ├── handlers/               # User, admin, inline & callback handlers
│   └── monitor/                # Channel monitor polling, sync & game tagger
└── tests/                      # Unit tests (unittest / pytest)
```

---

## 📋 Commands

| Role | Command | Description |
|---|---|---|
| **User** | `/start` | Welcome message, file limit & reply menu |
| **User** | `/lang` | Switch interface language (`EN` / `RU`) |
| **User** | `@botname <query>` | Inline search across cached videos in any chat |
| **Admin** | `/admin` | Interactive inline admin dashboard |
| **Admin** | `/cache [page \| query]` | Browse, preview, or search cached videos |
| **Admin** | `/users`, `/whitelist` | Recent users & 4 GB premium whitelist |
| **Admin** | `/addpremium`, `/delpremium` | Grant or revoke 4 GB upload access |
| **Admin** | `/ban`, `/unban`, `/broadcast` | Moderation & global announcements |
| **Owner** | `/addadmin`, `/deladmin` | Promote or demote administrators |
| **Owner** | `/delcache`, `/clearcache` | Remove specific or all cached items |

---

## 🍪 Cookies & Proxy Notes

- **YouTube bot-checks ("Sign in to confirm you're not a bot"):** Export cookies via *Get cookies.txt LOCALLY* into `data/cookies.txt` (or `cookies.txt` next to `bot.py`), or set `BROWSER_COOKIES=chrome|firefox|edge`. The bot materializes browser cookies to a local cache file so an open browser never triggers `PermissionError` during downloads.
- **Separate proxies:** Set `USE_PROXY=true` for Telegram (Telethon) and `YTDLP_USE_PROXY` for YouTube/yt-dlp so rotating VPN IPs don't invalidate your YouTube cookies.

---

## ❓ Troubleshooting

<details>
<summary><b>«FFmpeg not found on PATH»</b></summary>

Install FFmpeg (`apt install ffmpeg` on Linux, `brew install ffmpeg` on macOS, or `conda install -c conda-forge ffmpeg` on Windows) and verify `ffmpeg -version`.
</details>

<details>
<summary><b>«Sign in to confirm you're not a bot»</b></summary>

Provide fresh `cookies.txt` or set `BROWSER_COOKIES` in `.env`, then update `yt-dlp`: `pip install -U yt-dlp`.
</details>

<details>
<summary><b>Files over 2 GB fail to upload</b></summary>

Standard Telegram Bot API caps uploads at 2 GB. Enable `USE_USERBOT=true` with a Telegram Premium account, whitelist the user with `/addpremium`, and optionally set `STORAGE_CHANNEL_ID` so 2–4 GB files are cached too.
</details>

---

## 🤝 Contributing & License

Contributions, bug reports, and feature ideas are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

Licensed under the [MIT License](LICENSE).

<div align="center">

### ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=nexWay2040/youtube-download-bot&type=Date)](https://star-history.com/#nexWay2040/youtube-download-bot&Date)

**If this project saved you time, please give it a ⭐!**

</div>
