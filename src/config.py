"""Environment configuration, atomic .env updates, and proxy helpers."""

import os
import re
from typing import Optional, Set
from dotenv import load_dotenv

from .logger import Colors, setup_file_logging, term_log

try:
    import socks
except ImportError:
    socks = None


def _detect_env_file() -> str:
    for candidate in (".env", ".evn", ".env.txt"):
        if os.path.exists(candidate):
            return candidate
    return ".env"


ENV_FILE = _detect_env_file()
load_dotenv(ENV_FILE)


def env_str(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key, "")
    if not val:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def env_int(key: str, default: int = 0) -> int:
    val = os.getenv(key, "").strip()
    try:
        return int(val) if val else default
    except ValueError:
        return default


def env_float(key: str, default: float = 0.0) -> float:
    val = os.getenv(key, "").strip()
    try:
        return float(val) if val else default
    except ValueError:
        return default


# Telegram credentials
API_ID = env_int("API_ID", 0)
API_HASH = env_str("API_HASH", "")
BOT_TOKEN = env_str("BOT_TOKEN", "")

# Ownership & admins
OWNER_ID = env_int("OWNER_ID", 0)
ADMIN_IDS: Set[int] = {
    int(x.strip()) for x in env_str("ADMIN_IDS", "").split(",") if x.strip().isdigit()
}

_RAW_PREMIUM = env_str("PREMIUM_USERS", "")
PREMIUM_USERS: Set[int] = {
    int(x.strip()) for x in _RAW_PREMIUM.split(",") if x.strip().isdigit()
}
PREMIUM_USERNAMES: Set[str] = {
    x.strip().lower().lstrip("@")
    for x in _RAW_PREMIUM.split(",")
    if x.strip() and not x.strip().isdigit()
}

# Storage paths (isolated per process to prevent cleanup collisions)
DB_PATH = env_str("DB_PATH", "./data/bot.db")
DOWNLOAD_DIR = env_str("DOWNLOAD_DIR", "./downloads")
BOT_DOWNLOAD_DIR = os.path.join(DOWNLOAD_DIR, "bot")
MONITOR_DOWNLOAD_DIR = os.path.join(DOWNLOAD_DIR, "monitor")
LOG_FILE = env_str("LOG_FILE", "./data/bot.log")
DATA_DIR = os.path.dirname(os.path.abspath(DB_PATH)) or "./data"

for _d in (DATA_DIR, DOWNLOAD_DIR, BOT_DOWNLOAD_DIR, MONITOR_DOWNLOAD_DIR):
    os.makedirs(_d, exist_ok=True)

log = setup_file_logging(LOG_FILE)

# Runtime & UX
HEADLESS = env_bool("HEADLESS", False)
QUICK_START = env_bool("QUICK_START", False)
BOT_DEFAULT_LANG = env_str("BOT_DEFAULT_LANG", "ru").lower()
if BOT_DEFAULT_LANG not in ("en", "ru"):
    BOT_DEFAULT_LANG = "ru"

MAX_CONCURRENT_USER_TASKS = max(1, env_int("MAX_CONCURRENT_USER_TASKS", 2))
ALLOW_OTHER_PLATFORMS = env_bool("ALLOW_OTHER_PLATFORMS", False)
PROGRESS_UPDATE_INTERVAL = max(1.5, env_float("PROGRESS_UPDATE_INTERVAL", 3.5))
DEFAULT_BATCH = max(1, env_int("DEFAULT_BATCH_SIZE", 3))

# Download & Upload speed tuning
# Note: http_chunk_size (MB) is disabled (0) by default because experimental chunking can trigger
# "0 bytes read, ... more expected" drops through SOCKS5/VPN tunnels.
YTDLP_CONCURRENT_FRAGMENTS = max(1, env_int("YTDLP_CONCURRENT_FRAGMENTS", 4))
YTDLP_HTTP_CHUNK_MB = max(0, env_int("YTDLP_HTTP_CHUNK_MB", 0))
UPLOAD_CONNECTIONS = max(1, min(8, env_int("UPLOAD_CONNECTIONS", 4)))
SPONSORBLOCK_DEFAULT = env_bool("SPONSORBLOCK_DEFAULT", False)
USE_PREMIUM_EMOJI = env_bool("USE_PREMIUM_EMOJI", True)

# Userbot & 4GB storage channel bridge
USE_USERBOT = env_bool("USE_USERBOT", False)
STORAGE_CHANNEL_ID = env_int("STORAGE_CHANNEL_ID", 0)

# Proxy settings
USE_PROXY = env_bool("USE_PROXY", False)
PROXY_HOST = env_str("PROXY_HOST", "127.0.0.1")
PROXY_PORT = env_int("PROXY_PORT", 10808)

_ytdlp_proxy_env = env_str("YTDLP_USE_PROXY", "")
YTDLP_USE_PROXY = (_ytdlp_proxy_env.strip().lower() == "true") if _ytdlp_proxy_env else USE_PROXY
YTDLP_PROXY_HOST = env_str("YTDLP_PROXY_HOST", "") or PROXY_HOST
YTDLP_PROXY_PORT = env_int("YTDLP_PROXY_PORT", PROXY_PORT)

# Cookies
BROWSER_COOKIES = env_str("BROWSER_COOKIES", "")
COOKIE_FILE = env_str("COOKIE_FILE", "")
COOKIE_MAX_AGE_HOURS = env_float("COOKIE_MAX_AGE_HOURS", 12.0)
BROWSER_COOKIE_CACHE_TTL = env_float("BROWSER_COOKIE_CACHE_TTL_SECONDS", 900.0)
BROWSER_COOKIE_CACHE_PATH = os.path.join(DATA_DIR, "_browser_cookies_cache.txt")

# Maintenance intervals
COOKIE_CHECK_INTERVAL_HOURS = max(0.25, env_float("COOKIE_CHECK_INTERVAL_HOURS", 6.0))
YTDLP_CHECK_INTERVAL_HOURS = max(0.25, env_float("YTDLP_CHECK_INTERVAL_HOURS", 24.0))

# Optional Gemini AI summary
GEMINI_API_KEY = env_str("GEMINI_API_KEY", "")
GEMINI_MODEL = env_str("GEMINI_MODEL", "gemini-3.8-flash")


def update_env(key: str, value: str) -> None:
    """Atomically update KEY=VALUE in the active .env file."""
    os.environ[key] = str(value)
    tmp = f"{ENV_FILE}.tmp.{os.getpid()}"
    try:
        lines = []
        if os.path.exists(ENV_FILE):
            with open(ENV_FILE, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        replaced = False
        pat = re.compile(rf"^\s*{re.escape(key)}\s*=")
        for idx, ln in enumerate(lines):
            if pat.match(ln) and not ln.lstrip().startswith("#"):
                lines[idx] = f"{key}={value}"
                replaced = True
                break
        if not replaced:
            lines.append(f"{key}={value}")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(tmp, ENV_FILE)
    except Exception as exc:
        term_log("⚠️ ENV", f"Failed to save {key} to {ENV_FILE}: {exc}", Colors.YELLOW)
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def save_premium_list() -> None:
    all_premium = [str(uid) for uid in sorted(PREMIUM_USERS)]
    all_premium += [f"@{uname}" for uname in sorted(PREMIUM_USERNAMES)]
    update_env("PREMIUM_USERS", ",".join(all_premium))


def save_admin_list() -> None:
    update_env("ADMIN_IDS", ",".join(str(uid) for uid in sorted(ADMIN_IDS)))


def get_telethon_proxy():
    if not USE_PROXY:
        return None
    if socks is not None and hasattr(socks, "SOCKS5"):
        return (socks.SOCKS5, PROXY_HOST, PROXY_PORT)
    return {"proxy_type": "socks5", "addr": PROXY_HOST, "port": PROXY_PORT}


def get_ytdlp_proxy_url() -> Optional[str]:
    if not YTDLP_USE_PROXY:
        return None
    return f"socks5://{YTDLP_PROXY_HOST}:{YTDLP_PROXY_PORT}"
