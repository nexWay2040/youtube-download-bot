# Changelog

## [2.0.0] - 2026-11-12

### Added
- **Modular architecture (`src/`)**: Split 3,000-line monolith into clean packages (`config`, `database`, `downloader`, `ffmpeg_engine`, `dubbing`, `ai_summary`, `uploader`, `handlers`, `monitor`).
- **Docker & Compose**: Added `Dockerfile` (Python 3.12 + FFmpeg + Node.js + `vot-cli-live`) and `docker-compose.yml` with `--profile monitor`.
- **Headless mode**: Added `--headless` CLI flag, `HEADLESS=true` env var, and automatic non-TTY detection for VPS/Docker deployments.
- **Bilingual UI (`EN` / `RU`)**: Auto-detection from Telegram `lang_code` plus `/lang` command.
- **Timecode clipping**: Append `MM:SS-MM:SS` to any YouTube URL to trim clips with FFmpeg Direct Copy.
- **4 GB Storage Channel Bridge (`STORAGE_CHANNEL_ID`)**: Caches 2–4 GB userbot uploads so repeat requests deliver instantaneously.
- **Live download progress & concurrency guard**: Real-time `yt-dlp` progress bars in Telegram chat and per-user active download limits.
- **Inline mode (`@botname query`)**: Instant cached video search from any Telegram chat.
- **Optional Gemini 3.8 Flash AI Summary**: One-click video TL;DR and timestamps via `GEMINI_API_KEY`.
- **CI & Unit Tests**: Added GitHub Actions workflow and `tests/` suite covering URL parsing, SQLite concurrency, audio track detection, i18n, and monitor tagging.

### Fixed
- Resolved leftover merge-conflict markers and naming mismatches in `README.md`.
- Moved all `yt-dlp` metadata extraction, FFmpeg probing, and thumbnail generation off the `asyncio` event loop via `asyncio.to_thread`.
- Serialized all SQLite cursor accesses behind `DB.lock` (including `is_premium_user`, `resolve_user`, and monitor failure tracking).
- Replaced unbounded in-memory `video_meta` dict with bounded LRU + SQLite persistence (buttons survive restarts).
- Isolated `downloads/bot` and `downloads/monitor` directories so concurrent processes never delete each other's active files.
- Routed title translation, Yandex voiceover MP3 downloads, and PyPI version checks through configured SOCKS5 proxy.
- Added owner authorization check on download cancellation callbacks and thread-safe file read locking in `upload_file`.
- Fixed `.gitignore` broken `.DS_Store` line and removed hardcoded personal channel from `.env.example`.
