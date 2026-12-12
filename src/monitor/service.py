"""Channel polling, history sync, and video auto-posting service."""

import asyncio
from datetime import datetime
import json
import os
import re
import time
from typing import Optional

import yt_dlp
from telethon import TelegramClient
from telethon.tl.types import DocumentAttributeVideo

from .. import config
from ..database import db
from ..downloader import download_video, ytdlp_opts
from ..ffmpeg_engine import make_thumb, probe, process_video_direct
from ..logger import Colors, term_log
from ..uploader import upload_file
from ..utils import cleanup_files_by_prefix, hashtag, rm
from .tagging import build_video_caption, detect_video_tags

MONITOR_BOT_TOKEN = config.env_str("MONITOR_BOT_TOKEN", "")
TARGET_CHANNEL = config.env_str("TARGET_CHANNEL", "@your_channel")
POLL_INTERVAL_MINUTES = config.env_float("MONITOR_POLL_INTERVAL_MINUTES", 15.0)
VIDEOS_PER_CHANNEL_CHECK = config.env_int("MONITOR_VIDEOS_PER_CHECK", 15)
MONITOR_VIDEO_QUALITY = config.env_str("MONITOR_VIDEO_QUALITY", "720")
MONITOR_MAX_AGE_HOURS = config.env_float("MONITOR_MAX_AGE_HOURS", 48.0)
MONITOR_BOOTSTRAP_LOOKBACK_HOURS = config.env_float("MONITOR_BOOTSTRAP_LOOKBACK_HOURS", 24.0)
MONITOR_BOOTSTRAP_FRESH_CHECK = config.env_int("MONITOR_BOOTSTRAP_FRESH_CHECK", 3)
LEGACY_CHANNELS_FILE = config.env_str("MONITOR_CHANNELS_FILE", "channels.json")

_mon_ub = config.env_str("MONITOR_USE_USERBOT", "")
MONITOR_USE_USERBOT = (_mon_ub.lower() == "true") if _mon_ub else config.USE_USERBOT
MONITOR_USER_SESSION = config.env_str("MONITOR_USER_SESSION", "monitor_user_session")
BOT_API_FILE_LIMIT_MB = 1990
MAX_RETRY_ATTEMPTS = config.env_int("MONITOR_MAX_RETRY", 2)

check_lock = asyncio.Lock()
videos_in_progress: set = set()
user_client: Optional[TelegramClient] = None

YT_ID_IN_TEXT_RE = re.compile(
    r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^\s]*&)?v=|shorts/|embed/|live/))([A-Za-z0-9_-]{11})"
)


def extract_youtube_ids_from_message(msg) -> set:
    """Extract all YouTube video IDs from message text and hyperlink URL entities."""
    found = set()
    if msg is None:
        return found
    for attr in ("raw_text", "text", "message"):
        txt = getattr(msg, attr, None)
        if txt:
            found.update(YT_ID_IN_TEXT_RE.findall(str(txt)))
    for ent in getattr(msg, "entities", None) or []:
        url = getattr(ent, "url", None)
        if url:
            found.update(YT_ID_IN_TEXT_RE.findall(str(url)))
    return found


def get_video_age_hours(meta: dict) -> Optional[float]:
    ts = meta.get("timestamp") or meta.get("release_timestamp")
    if ts:
        try:
            return (time.time() - float(ts)) / 3600.0
        except Exception:
            pass
    ud = meta.get("upload_date")
    if ud and len(ud) == 8 and ud.isdigit():
        try:
            return (time.time() - datetime.strptime(ud, "%Y%m%d").timestamp()) / 3600.0
        except Exception:
            pass
    return None


def get_ytdlp_opts_ru() -> dict:
    opts = ytdlp_opts()
    headers = dict(opts.get("http_headers") or {})
    headers["Accept-Language"] = "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"
    opts["http_headers"] = headers

    ea = dict(opts.get("extractor_args") or {})
    if isinstance(ea.get("youtube"), dict):
        ea["youtube"]["lang"] = ["ru"]
    elif isinstance(ea.get("youtube"), list):
        ea["youtube"] = [x for x in ea["youtube"] if not x.startswith("lang=")] + ["lang=ru"]
    else:
        ea["youtube"] = {"lang": ["ru"]}

    ea["youtubetab"] = {"skip": ["authcheck"], "lang": ["ru"]}
    opts["extractor_args"] = ea
    return opts


def slugify(text: str) -> str:
    key = re.sub(r"\s+", "_", (text or "").strip().lower())
    key = re.sub(r"[^\w]", "", key, flags=re.UNICODE) or f"ch{int(time.time())}"
    base, n = key, 2
    while db.monitor_get_channel(key):
        key = f"{base}_{n}"
        n += 1
    return key


def normalize_channel_url(raw: str) -> str:
    raw = (raw or "").strip()
    if raw.startswith("@"):
        raw = f"https://www.youtube.com/{raw}"
    if "youtube.com" not in raw and "youtu.be" not in raw:
        return ""
    if not raw.startswith("http"):
        raw = "https://" + raw
    if "/videos" not in raw:
        raw = raw.rstrip("/") + "/videos"
    return raw


def migrate_legacy_channels_json() -> None:
    if not os.path.exists(LEGACY_CHANNELS_FILE):
        return
    try:
        with open(LEGACY_CHANNELS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        term_log("⚠️ MONITOR", f"Failed to read {LEGACY_CHANNELS_FILE}: {exc}", Colors.YELLOW)
        return

    imported = 0
    for entry in data:
        key = entry.get("key") or slugify(entry.get("name", ""))
        existing = db.monitor_get_channel(key)
        if existing and existing.get("url"):
            continue
        name = entry.get("name") or key
        db.monitor_add_channel(key, name, entry.get("url", ""), hashtag(name))
        if entry.get("bootstrapped"):
            db.monitor_set_bootstrapped(key)
        imported += 1

    if imported:
        term_log("📦 MONITOR", f"Imported {imported} channel(s) from {LEGACY_CHANNELS_FILE}", Colors.CYAN)
    try:
        done_path = LEGACY_CHANNELS_FILE + ".imported"
        if os.path.exists(done_path):
            os.remove(done_path)
        os.rename(LEGACY_CHANNELS_FILE, done_path)
    except Exception:
        pass


def fetch_latest_videos(channel_url: str, limit: int) -> list:
    opts = get_ytdlp_opts_ru()
    opts["extract_flat"] = True
    opts["playlistend"] = limit
    opts["skip_download"] = True
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(channel_url, download=False) or {}
    except Exception as exc:
        term_log("⚠️ MONITOR", f"Failed to list {channel_url}: {exc}", Colors.YELLOW)
        return []

    videos = []
    for e in info.get("entries") or []:
        if e and e.get("id"):
            vid = e["id"]
            videos.append({
                "id": vid,
                "title": e.get("title") or f"Video {vid}",
                "url": e.get("url") or f"https://www.youtube.com/watch?v={vid}",
            })
    return videos


async def post_video(client: TelegramClient, channel: dict, video: dict) -> None:
    vid, url, title, name = video["id"], video["url"], video["title"], channel["name"]
    author_tag = channel.get("hashtag") or hashtag(name)
    if not author_tag.startswith("#"):
        author_tag = "#" + author_tag.lstrip("#")

    raw_target = channel.get("target_channel") or TARGET_CHANNEL
    targets = [t.strip() for t in raw_target.split(",") if t.strip()] or [TARGET_CHANNEL]

    if vid in videos_in_progress:
        return

    fail_count = db.monitor_get_failure_count(vid)
    if fail_count >= MAX_RETRY_ATTEMPTS:
        db.monitor_mark_posted(vid, name, title)
        db.monitor_clear_failure(vid)
        if config.OWNER_ID:
            try:
                await client.send_message(
                    config.OWNER_ID,
                    f"⚠️ Skipped «{title}» ({vid}) from «{name}» after {fail_count} failed attempts.",
                )
            except Exception:
                pass
        return

    videos_in_progress.add(vid)
    task_prefix = f"mon_{vid}"
    try:
        meta = {}
        try:
            opts_meta = get_ytdlp_opts_ru()
            opts_meta["skip_download"] = True
            with yt_dlp.YoutubeDL(opts_meta) as ydl:
                meta = await asyncio.to_thread(ydl.extract_info, url, download=False) or {}
        except Exception:
            pass

        fresh_title = meta.get("title") or meta.get("fulltitle")
        if fresh_title and fresh_title.strip():
            title = fresh_title.strip()

        age_hours = get_video_age_hours(meta)
        if age_hours is not None and age_hours > MONITOR_MAX_AGE_HOURS:
            db.monitor_mark_posted(vid, name, title)
            return

        tags_list = detect_video_tags(meta, title)
        path = await asyncio.to_thread(
            download_video, url, MONITOR_VIDEO_QUALITY, 0, vid, "orig", None, config.MONITOR_DOWNLOAD_DIR
        )
        fast_path = os.path.join(config.MONITOR_DOWNLOAD_DIR, f"0_{vid}_fast.mp4")
        ok_remux, err_remux = await asyncio.to_thread(process_video_direct, path, fast_path)
        if ok_remux and os.path.exists(fast_path) and os.path.getsize(fast_path) > 0:
            await rm(path)
            send_path = fast_path
        else:
            if err_remux:
                term_log("⚠️ MONITOR", f"[{name}] {vid} faststart skipped: {err_remux[:80]}", Colors.YELLOW)
            send_path = path

        thumb = await asyncio.to_thread(make_thumb, config.MONITOR_DOWNLOAD_DIR, f"0_{vid}")
        info = await asyncio.to_thread(probe, send_path)
        if not info["width"]:
            raise ValueError("Downloaded file has no video stream")

        caption = build_video_caption(
            title=title,
            uploader=name,
            video_id=vid,
            tags_list=tags_list,
            author_tag=author_tag,
            is_youtube=True,
        )

        file_size_mb = os.path.getsize(send_path) / (1024 * 1024)
        send_client = client
        if file_size_mb > BOT_API_FILE_LIMIT_MB:
            if user_client:
                send_client = user_client
            else:
                raise ValueError(f"File {file_size_mb:.0f} MB exceeds Bot API limit ({BOT_API_FILE_LIMIT_MB} MB)")

        uploaded = await upload_file(send_client, send_path)
        attrs = [
            DocumentAttributeVideo(
                duration=info["duration"],
                w=info["width"],
                h=info["height"],
                supports_streaming=True,
            )
        ]
        first_sent = None
        for target in targets:
            payload = uploaded if first_sent is None else first_sent.media
            sent_msg = await send_client.send_file(
                target,
                payload,
                caption=caption,
                thumb=thumb if first_sent is None else None,
                attributes=attrs,
                supports_streaming=True,
            )
            if first_sent is None:
                first_sent = sent_msg

        db.monitor_mark_posted(vid, name, title)
        db.monitor_clear_failure(vid)
        term_log("✅ MONITOR", f"[{name}] Published: {title}", Colors.GREEN)
    except Exception as exc:
        attempts = db.monitor_record_failure(vid, exc)
        term_log("❌ MONITOR", f"[{name}] {vid} attempt {attempts}/{MAX_RETRY_ATTEMPTS}: {exc}", Colors.RED)
    finally:
        videos_in_progress.discard(vid)
        cleanup_files_by_prefix(config.MONITOR_DOWNLOAD_DIR, f"0_{vid}")
        cleanup_files_by_prefix(config.MONITOR_DOWNLOAD_DIR, task_prefix)


async def sync_all_target_channels(limit: int = 500) -> int:
    if not user_client:
        return 0
    targets = {TARGET_CHANNEL}
    for ch in db.monitor_list_channels():
        for t in (ch.get("target_channel") or "").split(","):
            if t.strip():
                targets.add(t.strip())

    total = 0
    for target in targets:
        try:
            async for msg in user_client.iter_messages(target, limit=limit):
                for vid in extract_youtube_ids_from_message(msg):
                    if not db.monitor_is_posted(vid):
                        db.monitor_mark_posted(vid, "synced_from_channel", "")
                        total += 1
        except Exception as exc:
            term_log("⚠️ MONITOR", f"Failed to scan {target}: {exc}", Colors.YELLOW)
    return total


async def check_channel(client: TelegramClient, channel: dict) -> None:
    key, name, url = channel["key"], channel["name"], channel["url"]
    videos = await asyncio.to_thread(fetch_latest_videos, url, VIDEOS_PER_CHANNEL_CHECK)
    if not videos:
        return

    if not channel.get("bootstrapped"):
        fresh_to_post = []
        for i, v in enumerate(videos):
            is_fresh = False
            if i < MONITOR_BOOTSTRAP_FRESH_CHECK:
                meta = {}
                try:
                    opts_meta = get_ytdlp_opts_ru()
                    opts_meta["skip_download"] = True
                    with yt_dlp.YoutubeDL(opts_meta) as ydl:
                        meta = await asyncio.to_thread(ydl.extract_info, v["url"], download=False) or {}
                except Exception:
                    pass
                if meta.get("title"):
                    v["title"] = meta["title"].strip()
                age_h = get_video_age_hours(meta)
                if age_h is not None and age_h <= MONITOR_BOOTSTRAP_LOOKBACK_HOURS:
                    is_fresh = True
            if is_fresh:
                fresh_to_post.append(v)
            else:
                db.monitor_mark_posted(v["id"], name, v["title"])

        db.monitor_set_bootstrapped(key)
        for v in reversed(fresh_to_post):
            await post_video(client, channel, v)
            await asyncio.sleep(3)
        return

    new_videos = [v for v in videos if not db.monitor_is_posted(v["id"])]
    for v in reversed(new_videos):
        await post_video(client, channel, v)
        await asyncio.sleep(3)


async def run_all_channels(client: TelegramClient) -> None:
    async with check_lock:
        try:
            synced = await sync_all_target_channels(limit=60)
            if synced:
                term_log("🔄 MONITOR", f"Synced {synced} recent channel post(s)", Colors.CYAN)
        except Exception as exc:
            term_log("⚠️ MONITOR", f"Pre-poll channel sync skipped: {exc}", Colors.YELLOW)

        for channel in db.monitor_list_channels():
            try:
                await check_channel(client, channel)
            except Exception as exc:
                term_log("❌ MONITOR", f"Channel error ({channel.get('name')}): {exc}", Colors.RED)


async def poll_loop(client: TelegramClient) -> None:
    while True:
        await run_all_channels(client)
        await asyncio.sleep(POLL_INTERVAL_MINUTES * 60)
