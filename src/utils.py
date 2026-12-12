"""Shared utilities: URL extraction, timecode parsing, proxy-aware HTTP, and permissions."""

import asyncio
import html
import json
import os
import re
import socket
import urllib.parse
import urllib.request
from typing import Dict, Optional, Tuple

from telethon import TelegramClient, types

from . import config
from .database import db
from .i18n import detect_lang
from .logger import Colors, term_log

try:
    import socks
except ImportError:
    socks = None


class CancelToken:
    """Thread-safe cooperative cancellation token for downloads and uploads."""

    def __init__(self, owner_uid: int = 0):
        self.owner_uid = owner_uid
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True


def is_premium_user(uid: int, username: str = "") -> bool:
    if uid in config.PREMIUM_USERS:
        return True
    uname = (username or "").strip().lower().lstrip("@")
    if uname and uname in config.PREMIUM_USERNAMES:
        return True
    if not uname:
        uname = db.get_user_username(uid).strip().lower().lstrip("@")
    return bool(uname and uname in config.PREMIUM_USERNAMES)


def is_admin(uid: int) -> bool:
    return uid == config.OWNER_ID or uid in config.ADMIN_IDS or db.is_admin_in_db(uid)


def is_owner(uid: int) -> bool:
    return uid == config.OWNER_ID


def get_effective_lang(uid: int, tg_lang_code: str = "") -> str:
    saved = db.get_user_lang(uid)
    if saved in ("en", "ru"):
        return saved
    return detect_lang(tg_lang_code, default=config.BOT_DEFAULT_LANG)


def fmt_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def progress_bar(pct: float, length: int = 12) -> str:
    pct = max(0.0, min(100.0, pct))
    filled = int(length * pct / 100)
    return f"{'█' * filled}{'░' * (length - filled)}"


_YT_URL_RE = re.compile(
    r"(https?://(?:(?:www|m|music)\.)?"
    r"(?:youtube\.com/(?:watch\?[^\s]*v=[\w-]+[^\s]*|shorts/[\w-]+[^\s]*|live/[\w-]+[^\s]*|embed/[\w-]+[^\s]*|playlist\?[^\s]*list=[\w-]+[^\s]*)"
    r"|youtu\.be/[\w-]+[^\s]*))",
    re.IGNORECASE,
)

_OTHER_PLATFORMS_RE = re.compile(
    r"(https?://(?:www\.|vm\.|vt\.|m\.)?"
    r"(?:tiktok\.com|instagram\.com/(?:reel|reels|p|tv)|vk\.com/(?:video|clip)|clips\.twitch\.tv|twitch\.tv/videos)"
    r"/[^\s]+)",
    re.IGNORECASE,
)


def extract_url(text: str, allow_other_platforms: Optional[bool] = None) -> Optional[str]:
    """Extract a YouTube (or optionally TikTok/Instagram/VK/Twitch) URL from message text."""
    if not text:
        return None
    m = _YT_URL_RE.search(text)
    if m:
        return m.group(1).rstrip(").,;\"'")
    use_other = config.ALLOW_OTHER_PLATFORMS if allow_other_platforms is None else allow_other_platforms
    if use_other:
        m2 = _OTHER_PLATFORMS_RE.search(text)
        if m2:
            return m2.group(1).rstrip(").,;\"'")
    return None


def _parse_timestamp_seconds(ts: str) -> Optional[int]:
    parts = ts.strip().split(":")
    if not all(p.isdigit() for p in parts):
        return None
    nums = [int(p) for p in parts]
    if len(nums) == 2:
        m, s = nums
        return m * 60 + s
    if len(nums) == 3:
        h, m, s = nums
        return h * 3600 + m * 60 + s
    return None


def format_seconds(sec: int) -> str:
    h, rem = divmod(max(0, sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def parse_time_range(text: str) -> Optional[Tuple[int, int]]:
    """Parse an optional `MM:SS-MM:SS` or `HH:MM:SS-HH:MM:SS` clip interval from text."""
    if not text:
        return None
    # Strip URLs first so numbers inside query strings don't match
    cleaned = re.sub(r"https?://\S+", " ", text)
    m = re.search(r"\b(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–—]\s*(\d{1,2}:\d{2}(?::\d{2})?)\b", cleaned)
    if not m:
        return None
    start = _parse_timestamp_seconds(m.group(1))
    end = _parse_timestamp_seconds(m.group(2))
    if start is None or end is None or end <= start:
        return None
    return start, end


def hashtag(name: str) -> str:
    clean = re.sub(r"[^\w\s]", "", name or "").strip()
    return "#" + re.sub(r"\s+", "_", clean).lower() if clean else "#unknown"


def user_link(uid: int, username: str = "") -> str:
    name = html.escape(f"@{username}") if username else f"User {uid}"
    return f'<a href="tg://user?id={uid}">{name}</a>'


def _socks5_urlopen(req: urllib.request.Request, timeout: int = 10, use_proxy: bool = False,
                    proxy_host: str = "127.0.0.1", proxy_port: int = 10808) -> bytes:
    """Perform an HTTP request optionally routed through a SOCKS5 proxy without mutating global socket."""
    if not use_proxy or socks is None:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()

    import http.client

    parsed = urllib.parse.urlparse(req.full_url)
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = parsed.path or "/"
    if parsed.query:
        path += f"?{parsed.query}"

    sock = socks.socksocket()
    sock.set_proxy(socks.SOCKS5, proxy_host, proxy_port)
    sock.settimeout(timeout)
    sock.connect((host, port))

    if parsed.scheme == "https":
        import ssl
        ctx = ssl.create_default_context()
        sock = ctx.wrap_socket(sock, server_hostname=host)

    class _PreConnectedHTTP(http.client.HTTPConnection):
        def connect(self):
            self.sock = sock

    conn = _PreConnectedHTTP(host, port, timeout=timeout)
    try:
        headers = dict(req.header_items())
        conn.request(req.get_method(), path, body=req.data, headers=headers)
        resp = conn.getresponse()
        return resp.read()
    finally:
        conn.close()


def http_get_bytes(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 15,
                   use_ytdlp_proxy: bool = True) -> bytes:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    use_proxy = config.YTDLP_USE_PROXY if use_ytdlp_proxy else config.USE_PROXY
    host = config.YTDLP_PROXY_HOST if use_ytdlp_proxy else config.PROXY_HOST
    port = config.YTDLP_PROXY_PORT if use_ytdlp_proxy else config.PROXY_PORT
    return _socks5_urlopen(req, timeout=timeout, use_proxy=use_proxy, proxy_host=host, proxy_port=port)


def http_post_json(url: str, payload: dict, headers: Optional[Dict[str, str]] = None, timeout: int = 30,
                   use_ytdlp_proxy: bool = True) -> dict:
    body = json.dumps(payload).encode("utf-8")
    merged_headers = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    if headers:
        merged_headers.update(headers)
    req = urllib.request.Request(url, data=body, headers=merged_headers, method="POST")
    use_proxy = config.YTDLP_USE_PROXY if use_ytdlp_proxy else config.USE_PROXY
    host = config.YTDLP_PROXY_HOST if use_ytdlp_proxy else config.PROXY_HOST
    port = config.YTDLP_PROXY_PORT if use_ytdlp_proxy else config.PROXY_PORT
    raw = _socks5_urlopen(req, timeout=timeout, use_proxy=use_proxy, proxy_host=host, proxy_port=port)
    return json.loads(raw.decode("utf-8"))


async def translate_title_to_ru(text: str) -> Optional[str]:
    if not text or not re.search(r"[a-zA-Z]", text):
        return None
    try:
        url = "https://translate.googleapis.com/translate_a/single"
        params = {"client": "gtx", "sl": "auto", "tl": "ru", "dt": "t", "dj": "1", "q": text}
        full_url = f"{url}?{urllib.parse.urlencode(params)}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        }

        def _fetch() -> str:
            raw = http_get_bytes(full_url, headers=headers, timeout=6, use_ytdlp_proxy=True)
            data = json.loads(raw.decode("utf-8"))
            sentences = [s.get("trans", "") for s in data.get("sentences", []) if "trans" in s]
            return "".join(sentences).strip()

        trans = await asyncio.to_thread(_fetch)
        if trans and trans.strip().lower() != text.strip().lower():
            return trans.strip()
    except Exception:
        pass
    return None


async def resolve_user(client: TelegramClient, user_input: str) -> Tuple[Optional[int], Optional[str], Optional[str]]:
    clean = user_input.strip()
    if clean.isdigit():
        uid = int(clean)
        known = db.get_user_username(uid)
        if known:
            return uid, known, None
        try:
            entity = await client.get_entity(uid)
            if isinstance(entity, types.User):
                uname = getattr(entity, "username", "") or ""
                db.register_user(entity.id, uname)
                return entity.id, uname, None
        except Exception:
            return uid, "", None

    uname = clean.lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", uname):
        return None, None, "❌ Invalid username format."

    found_uid = db.find_user_by_name(uname)
    if found_uid:
        return found_uid, uname, None

    try:
        entity = await client.get_entity(uname)
        if isinstance(entity, types.User):
            real_uname = getattr(entity, "username", "") or uname
            db.register_user(entity.id, real_uname)
            return entity.id, real_uname, None
        return None, None, f"❌ `@{uname}` is a channel or group, not a user."
    except Exception:
        return None, None, f"❌ User `@{uname}` not found on Telegram."


async def rm(path: Optional[str]) -> None:
    if not path or not os.path.exists(path):
        return
    for _ in range(5):
        try:
            os.remove(path)
            return
        except PermissionError:
            await asyncio.sleep(0.5)
        except Exception:
            return


def cleanup_dir_on_boot(target_dir: str) -> Tuple[int, float]:
    """Clean leftover temp files in an isolated directory (bot or monitor)."""
    removed, freed_mb = 0, 0.0
    try:
        for f in os.listdir(target_dir):
            fp = os.path.join(target_dir, f)
            if not os.path.isfile(fp):
                continue
            try:
                freed_mb += os.path.getsize(fp) / (1024 * 1024)
                os.remove(fp)
                removed += 1
            except Exception:
                pass
    except Exception:
        pass
    return removed, freed_mb


def cleanup_files_by_prefix(target_dir: str, prefix: str) -> int:
    """Delete files starting with an exact task prefix inside target_dir."""
    removed = 0
    try:
        for f in os.listdir(target_dir):
            if f.startswith(prefix):
                p = os.path.join(target_dir, f)
                try:
                    if os.path.isfile(p):
                        os.remove(p)
                        removed += 1
                except Exception:
                    pass
    except Exception:
        pass
    return removed


def find_file(target_dir: str, prefix_key: str) -> Optional[str]:
    prefix = f"{prefix_key}."
    for f in os.listdir(target_dir):
        if f.startswith(prefix) and not f.endswith((".jpg", ".webp", ".png", ".part", ".ytdl")):
            return os.path.join(target_dir, f)
    return None
