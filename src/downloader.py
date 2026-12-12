"""yt-dlp metadata extraction, audio track detection, and media downloading."""

import asyncio
import os
import re
import shutil
import threading
import time
from typing import Callable, Dict, List, Optional, Set

import yt_dlp

from . import config
from .cookies import get_cookie_opts
from .ffmpeg_engine import probe
from .logger import Colors, term_log
from .utils import find_file


def ytdlp_opts(sponsorblock: Optional[bool] = None) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "retries": 15,
        "fragment_retries": 15,
        "extractor_retries": 5,
        "file_access_retries": 5,
        "concurrent_fragment_downloads": config.YTDLP_CONCURRENT_FRAGMENTS,
        "throttled_rate": 100 * 1024,
        "buffersize": 65536,
        "socket_timeout": 30,
        "remote_components": ["ejs:github"],
    }
    if config.YTDLP_HTTP_CHUNK_MB > 0:
        opts["http_chunk_size"] = config.YTDLP_HTTP_CHUNK_MB * 1024 * 1024

    # Enable EJS JS runtime (Deno / Node >= 22) for fast YouTube n-sig deciphering
    if shutil.which("deno"):
        opts["js_runtimes"] = {"deno": {}}
    elif shutil.which("node"):
        opts["js_runtimes"] = {"node": {}}

    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        opts["ffmpeg_location"] = os.path.dirname(ffmpeg_path)

    use_sb = config.SPONSORBLOCK_DEFAULT if sponsorblock is None else sponsorblock
    if use_sb:
        opts["postprocessors"] = [
            {"key": "SponsorBlock", "categories": ["sponsor", "selfpromo", "interaction"]},
            {"key": "ModifyChapters", "remove_sponsor_segments": ["sponsor", "selfpromo", "interaction"]},
        ]

    proxy_url = config.get_ytdlp_proxy_url()
    if proxy_url:
        opts["proxy"] = proxy_url

    opts.update(get_cookie_opts())
    return opts


def _should_retry_without_cookies(err_msg: str, opts: dict) -> bool:
    if not ("cookiefile" in opts or "cookiesfrombrowser" in opts):
        return False
    msg = (err_msg or "").lower()
    return any(
        k in msg
        for k in (
            "requested format is not available",
            "no video formats found",
            "only images are available",
            "sign in",
            "not a bot",
            "cookies",
        )
    )


def extract_info_sync(url: str, extra_opts: Optional[dict] = None) -> dict:
    opts = ytdlp_opts()
    if extra_opts:
        opts.update(extra_opts)
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False) or {}
    except Exception as exc:
        if _should_retry_without_cookies(str(exc), opts):
            term_log("⚠️ COOKIES", "YouTube rejected cookies for info extraction, retrying without cookies...", Colors.YELLOW)
            clean_opts = dict(opts)
            clean_opts.pop("cookiefile", None)
            clean_opts.pop("cookiesfrombrowser", None)
            with yt_dlp.YoutubeDL(clean_opts) as ydl:
                return ydl.extract_info(url, download=False) or {}
        raise


async def extract_info_async(url: str, extra_opts: Optional[dict] = None) -> dict:
    """Run yt-dlp metadata extraction in a worker thread so the bot event loop never blocks."""
    return await asyncio.to_thread(extract_info_sync, url, extra_opts)


def is_shorts_url(url: str, info: Optional[dict] = None) -> bool:
    try:
        if url and "/shorts/" in url:
            return True
        if info:
            for key in ("webpage_url", "original_url", "url"):
                if "/shorts/" in str(info.get(key) or ""):
                    return True
            dur = int(info.get("duration") or 0)
            w = int(info.get("width") or 0)
            h = int(info.get("height") or 0)
            if 0 < dur <= 60 and w and h and h > w:
                return True
    except Exception:
        pass
    return False


def get_format_tier(w: int, h: int, note: str = "") -> int:
    if note:
        m = re.search(r"(\d{3,4})p", str(note), re.IGNORECASE)
        if m:
            val = int(m.group(1))
            if val in (144, 240, 360, 480, 720, 1080, 1440, 2160):
                return val

    w = int(w or 0)
    h = int(h or 0)
    if not w and not h:
        return 0

    long_side = max(w, h)
    short_side = min(w, h)
    if long_side >= 2400 or short_side >= 1350:
        return 1440
    if long_side >= 1650 or short_side >= 850:
        return 1080
    if long_side >= 1050 or short_side >= 520:
        return 720
    if long_side >= 700 or short_side >= 380:
        return 480
    if long_side >= 450 or short_side >= 280:
        return 360
    if long_side >= 300 or short_side >= 180:
        return 240
    return 144


def get_available_tiers(info: dict) -> List[int]:
    tiers: Set[int] = set()
    for f in info.get("formats", []) or []:
        if f.get("vcodec") == "none":
            continue
        t = get_format_tier(f.get("width") or 0, f.get("height") or 0, f.get("format_note") or "")
        if t > 0:
            tiers.add(t)

    top_t = get_format_tier(info.get("width") or 0, info.get("height") or 0, "")
    if top_t > 0:
        tiers.add(top_t)

    standard_tiers = [1080, 720, 480, 360]
    result: Set[int] = set()
    max_t = max(tiers) if tiers else 720
    for st in standard_tiers:
        if st <= max_t or st in tiers:
            result.add(st)

    return sorted(result or {720, 360}, reverse=True)


def estimate_size_mb(duration: int, tier: int) -> int:
    bitrates = {1080: 3500, 720: 1800, 480: 900, 360: 500}
    br = bitrates.get(tier, 1500)
    dur = max(duration, 1)
    return max(int((br * dur) / (8 * 1024)), 1)


def detect_audio_tracks(info: dict) -> Dict[str, bool]:
    formats = info.get("formats", []) or []
    has_ru = False
    has_en = False
    has_ru_dub = False

    title_str = (info.get("title") or "").strip()
    cyr_count = len(re.findall(r"[а-яА-ЯёЁ]", title_str))
    lat_count = len(re.findall(r"[a-zA-Z]", title_str))
    is_russian_by_title = cyr_count > lat_count and cyr_count >= 3

    for f in formats:
        acodec = str(f.get("acodec") or "").lower()
        if acodec in ("none", "") and f.get("vcodec") != "none":
            continue

        lang = str(f.get("language") or "").lower()
        note = str(f.get("format_note") or "").lower()
        track_id = str(f.get("audio_track_id") or "").lower()
        format_str = str(f.get("format") or "").lower()

        if (
            lang.startswith("ru")
            or any(k in note for k in ("russian", "русск", "ru-"))
            or any(k in track_id for k in ("ru.", ".ru"))
            or "русск" in format_str
        ):
            has_ru = True
            if any(k in note for k in ("dub", "auto-dub", "дубл")):
                has_ru_dub = True

        if lang.startswith("en") or "english" in note or "en." in track_id or ".en" in track_id:
            has_en = True

    if (is_russian_by_title or (has_ru and not has_en)) and not has_ru_dub:
        return {
            "is_russian": True,
            "has_official_dub": False,
            "needs_yandex_ai": False,
            "has_ru": True,
            "has_en": False,
        }

    has_official_dub = (has_en and has_ru) or has_ru_dub
    needs_yandex_ai = not has_ru and (has_en or not is_russian_by_title)
    return {
        "is_russian": is_russian_by_title and not has_official_dub,
        "has_official_dub": has_official_dub,
        "needs_yandex_ai": needs_yandex_ai,
        "has_ru": has_ru,
        "has_en": has_en,
    }


def make_progress_hook(
    video_id: str,
    cancel_token=None,
    loop: Optional[asyncio.AbstractEventLoop] = None,
    async_progress_cb: Optional[Callable] = None,
):
    """Thread-safe progress hook that logs to console and throttles live updates back to Telegram."""
    state = {"last_log": 0.0, "last_ui": 0.0}
    hook_lock = threading.Lock()

    def hook(d):
        if cancel_token and cancel_token.cancelled:
            raise ValueError("CANCELLED")

        status = d.get("status")
        if status == "downloading":
            now = time.time()
            downloaded = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            speed = d.get("speed") or 0
            pct = (downloaded / total * 100) if total else 0.0
            eta = d.get("eta")
            speed_mb = (speed / 1024 / 1024) if speed else 0.0

            do_log = False
            do_ui = False
            with hook_lock:
                if now - state["last_log"] >= 3:
                    state["last_log"] = now
                    do_log = True
                if async_progress_cb and loop and (now - state["last_ui"] >= config.PROGRESS_UPDATE_INTERVAL):
                    state["last_ui"] = now
                    do_ui = True

            if do_log:
                term_log(
                    "📥 DOWNLOAD",
                    f"[{video_id}] {pct:5.1f}% | {speed_mb:6.2f} MB/s | ETA {eta if eta is not None else '?'}s "
                    f"| {downloaded / 1024 / 1024:.1f}/{total / 1024 / 1024:.1f} MB",
                    Colors.CYAN,
                )

            if do_ui:
                asyncio.run_coroutine_threadsafe(
                    async_progress_cb(downloaded, total, speed_mb, eta if eta is not None else "?"),
                    loop,
                )

        elif status == "finished":
            term_log("✅ DOWNLOAD", f"[{video_id}] Download complete, processing...", Colors.GREEN)
        elif status == "error":
            term_log("❌ DOWNLOAD", f"[{video_id}] yt-dlp reported download error", Colors.RED)

    return hook


def _download_with_resilient_retry(opts: dict, url: str, video_id: str, cancel_token=None) -> None:
    """Download via yt-dlp and fall back to cookie-free or single-stream mode on transient errors."""
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
    except Exception as exc:
        if cancel_token and cancel_token.cancelled:
            raise
        msg = str(exc).lower()
        chunk_err = any(
            k in msg for k in ("0 bytes read", "more expected", "incompleteread", "timed out", "connection", "eof")
        )
        cookie_format_err = _should_retry_without_cookies(str(exc), opts)
        if not (chunk_err or cookie_format_err):
            raise
        term_log("⚠️ YT-DLP RETRY", f"[{video_id}] Retrying safely ({str(exc)[:80]})...", Colors.YELLOW)
        safe_opts = dict(opts)
        if cookie_format_err:
            safe_opts.pop("cookiefile", None)
            safe_opts.pop("cookiesfrombrowser", None)
        if chunk_err:
            safe_opts.pop("http_chunk_size", None)
            safe_opts["concurrent_fragment_downloads"] = 1
            safe_opts["retries"] = 20
            safe_opts["fragment_retries"] = 20
        with yt_dlp.YoutubeDL(safe_opts) as ydl:
            ydl.download([url])


def download_video(
    url: str,
    quality: str,
    user_id: int,
    video_id: str,
    lang: str = "orig",
    cancel_token=None,
    target_dir: Optional[str] = None,
    loop: Optional[asyncio.AbstractEventLoop] = None,
    async_progress_cb: Optional[Callable] = None,
    sponsorblock: Optional[bool] = None,
) -> str:
    out_dir = target_dir or config.BOT_DOWNLOAD_DIR
    os.makedirs(out_dir, exist_ok=True)

    opts = ytdlp_opts(sponsorblock=sponsorblock)
    opts["noplaylist"] = True
    opts["progress_hooks"] = [make_progress_hook(video_id, cancel_token, loop, async_progress_cb)]

    file_suffix = f"_{lang}" if lang in ("ru", "en", "ya") else ""
    opts["outtmpl"] = os.path.join(out_dir, f"{user_id}_{video_id}{file_suffix}.%(ext)s")
    opts["writethumbnail"] = True
    opts["merge_output_format"] = "mp4"

    q = int(quality) if str(quality).isdigit() else 720
    max_w = {1080: 1920, 720: 1280, 480: 854, 360: 640}.get(q, 1280)

    if lang == "ru":
        opts["format_sort"] = ["hasaud", "lang:ru", f"res:{q}", "codec:h264:vp9:av1", "fps", "size", "br"]
        opts["extractor_args"] = {"youtube": {"lang": ["ru"]}}
        audio_priority = [
            "bestaudio[language^=ru]", "bestaudio[language*=ru]",
            "bestaudio[format_note*=Russian]", "bestaudio[format_note*=русск]",
            "bestaudio[format_id*=-ru]", "bestaudio[format_id*=dubbed]",
        ]
        candidates = []
        for a in audio_priority:
            candidates.append(f"bestvideo[height<={q}]+{a}")
            candidates.append(f"bestvideo[width<={max_w}]+{a}")
        candidates.extend([
            f"best[language^=ru][height<={q}][vcodec!=none]",
            f"best[format_note*=Russian][height<={q}][vcodec!=none]",
            f"bestvideo[height<={q}]+bestaudio",
            "best[vcodec!=none]",
        ])
        opts["format"] = "/".join(candidates)
    elif lang == "en":
        opts["format_sort"] = ["hasaud", "lang:en", f"res:{q}", "codec:h264:vp9:av1", "fps", "size", "br"]
        opts["extractor_args"] = {"youtube": {"lang": ["en"]}}
        audio_priority = ["bestaudio[language^=en]", "bestaudio[language*=en]", "bestaudio[format_note*=English]", "bestaudio"]
        candidates = []
        for a in audio_priority:
            candidates.append(f"bestvideo[height<={q}]+{a}")
            candidates.append(f"bestvideo[width<={max_w}]+{a}")
        candidates.extend([f"best[language^=en][height<={q}][vcodec!=none]", "best[vcodec!=none]"])
        opts["format"] = "/".join(candidates)
    else:
        opts["format_sort"] = [f"res:{q}", "fps", "codec:h264:vp9:av1", "size", "br"]
        opts["format"] = "/".join([
            f"bestvideo[height<={q}]+ba[format_note*=original]",
            f"bestvideo[width<={max_w}]+ba[format_note*=original]",
            f"bestvideo[height<={q}]+ba[format_note!*=dubbed][format_note!*=auto-dub]",
            f"bestvideo[width<={max_w}]+ba[format_note!*=dubbed][format_note!*=auto-dub]",
            f"bestvideo[height<={q}]+ba[format_id=251]",
            f"bestvideo[height<={q}]+ba[format_id=140]",
            f"bestvideo[height<={q}]+bestaudio",
            f"bestvideo[width<={max_w}]+bestaudio",
            f"best[height<={q}][format_note*=original][vcodec!=none]",
            f"best[height<={q}][vcodec!=none]",
            "bestvideo+bestaudio",
            "best[vcodec!=none]",
        ])

    term_log("📥 YT-DLP", f"[{user_id}] Downloading {video_id} ({q}p, audio={lang.upper()})...", Colors.CYAN)
    _download_with_resilient_retry(opts, url, video_id, cancel_token)

    search_key = f"{user_id}_{video_id}{file_suffix}"
    path = find_file(out_dir, search_key) or find_file(out_dir, f"{user_id}_{video_id}")
    if not path:
        raise FileNotFoundError(f"Downloaded file not found: {search_key}")

    info = probe(path)
    if info["width"] == 0 or info["height"] == 0:
        try:
            os.remove(path)
        except Exception:
            pass
        raise FileNotFoundError("Downloaded file contains no video stream (audio-only fallback).")
    return path


def download_mp3(
    url: str,
    user_id: int,
    video_id: str,
    lang: str = "orig",
    cancel_token=None,
    target_dir: Optional[str] = None,
    loop: Optional[asyncio.AbstractEventLoop] = None,
    async_progress_cb: Optional[Callable] = None,
    sponsorblock: Optional[bool] = None,
) -> str:
    out_dir = target_dir or config.BOT_DOWNLOAD_DIR
    os.makedirs(out_dir, exist_ok=True)

    opts = ytdlp_opts(sponsorblock=sponsorblock)
    opts["noplaylist"] = True
    opts["writethumbnail"] = True
    opts["progress_hooks"] = [make_progress_hook(video_id, cancel_token, loop, async_progress_cb)]

    file_suffix = f"_{lang}" if lang in ("ru", "en") else ""
    opts["outtmpl"] = os.path.join(out_dir, f"{user_id}_{video_id}{file_suffix}.%(ext)s")

    if lang == "ru":
        opts["format_sort"] = ["lang:ru", "size", "br"]
        opts["format"] = "bestaudio[language^=ru]/bestaudio[format_note*=Russian]/bestaudio/best"
    elif lang == "en":
        opts["format_sort"] = ["lang:en", "size", "br"]
        opts["format"] = "bestaudio[language^=en]/bestaudio[format_note*=English]/bestaudio/best"
    else:
        opts["format_sort"] = ["size", "br"]
        opts["format"] = (
            "ba[format_note*=original]/ba[format_note!*=dubbed][format_note!*=auto-dub]/"
            "ba[format_id=251]/ba[format_id=140]/ba/best"
        )

    opts.setdefault("postprocessors", []).extend([
        {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"},
        {"key": "FFmpegThumbnailsConvertor", "format": "jpg"},
        {"key": "EmbedThumbnail"},
        {"key": "FFmpegMetadata"},
    ])

    term_log("🎵 YT-DLP", f"[{user_id}] Downloading MP3: {video_id} ({lang.upper()})...", Colors.YELLOW)
    _download_with_resilient_retry(opts, url, video_id, cancel_token)

    path = os.path.join(out_dir, f"{user_id}_{video_id}{file_suffix}.mp3")
    if not os.path.exists(path):
        path = find_file(out_dir, f"{user_id}_{video_id}{file_suffix}")
    if not path:
        raise FileNotFoundError("MP3 output not found")
    return path
