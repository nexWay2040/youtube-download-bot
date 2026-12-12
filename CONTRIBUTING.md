# Contributing 🤝

Thank you for helping improve **YouTube Download Bot**! Every contribution counts — from typos and bug reports to new features.

## Local Development Setup

```bash
git clone https://github.com/nexWay2040/youtube-download-bot.git
cd youtube-download-bot
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
python bot.py
```

## Running Checks Before a Pull Request

```bash
python -m py_compile bot.py channel_monitor.py
ruff check src tests bot.py channel_monitor.py
python -m unittest discover -s tests -v
```

## Project Structure

- `bot.py` & `channel_monitor.py` — thin CLI entrypoints
- `src/config.py` & `src/database.py` — configuration and thread-safe SQLite WAL persistence
- `src/downloader.py` & `src/ffmpeg_engine.py` — yt-dlp wrapper and Direct Copy FFmpeg engine
- `src/handlers/` — Telegram user, admin, callback, and inline handlers
- `src/monitor/` — optional YouTube channel monitor & tagger
- `tests/` — unit tests

## Guidelines

1. Open an [Issue](../../issues) first for major architectural changes.
2. Keep pull requests focused and atomic.
3. Never commit `.env`, `*.session`, `cookies.txt`, or `*.db` files.
4. Document any new environment variable in `.env.example` and `README.md`.
