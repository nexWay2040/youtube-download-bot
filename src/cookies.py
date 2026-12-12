"""YouTube cookies resolution with browser cache materialization and health check."""

import os
import threading
import time
from typing import Optional

import yt_dlp

from . import config
from .logger import Colors, term_log

_browser_cookie_lock = threading.Lock()


def materialize_browser_cookies() -> bool:
    """Extract browser cookies to a local Netscape file under lock to avoid PermissionError crashes."""
    with _browser_cookie_lock:
        tmp_path = config.BROWSER_COOKIE_CACHE_PATH + ".tmp"
        try:
            with yt_dlp.YoutubeDL(
                {
                    "quiet": True,
                    "no_warnings": True,
                    "noprogress": True,
                    "cookiesfrombrowser": (config.BROWSER_COOKIES,),
                }
            ) as ydl:
                ydl.cookiejar.save(tmp_path, ignore_discard=True, ignore_expires=True)
            os.replace(tmp_path, config.BROWSER_COOKIE_CACHE_PATH)
            return True
        except PermissionError:
            term_log(
                "⚠️ COOKIES",
                f"Browser '{config.BROWSER_COOKIES}' holds a DB lock — close it or export cookies.txt",
                Colors.YELLOW,
            )
        except Exception as exc:
            term_log("⚠️ COOKIES", f"Failed to extract cookies from '{config.BROWSER_COOKIES}': {exc}", Colors.YELLOW)
        finally:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
        return False


def get_cookie_opts() -> dict:
    """Return yt-dlp cookiefile option prioritizing fresh files, then cached browser cookies."""
    candidates = []
    if config.COOKIE_FILE:
        candidates.append(config.COOKIE_FILE)
    candidates.extend([
        os.path.join(config.DATA_DIR, "www.youtube.com_cookies.txt"),
        os.path.join(config.DATA_DIR, "cookies.txt"),
        "www.youtube.com_cookies.txt",
        "cookies.txt",
    ])

    for path in candidates:
        if path and os.path.isfile(path):
            age_hours = (time.time() - os.path.getmtime(path)) / 3600
            if age_hours <= config.COOKIE_MAX_AGE_HOURS:
                return {"cookiefile": path}
            term_log(
                "⚠️ COOKIES",
                f"Cookie file {path} expired ({age_hours:.1f}h > {config.COOKIE_MAX_AGE_HOURS}h)",
                Colors.YELLOW,
            )

    if config.BROWSER_COOKIES and config.BROWSER_COOKIES.lower() not in ("none", "false", "0", ""):
        cache_path = config.BROWSER_COOKIE_CACHE_PATH
        cache_exists = os.path.exists(cache_path)
        cache_age = (time.time() - os.path.getmtime(cache_path)) if cache_exists else float("inf")

        if cache_exists and cache_age <= config.BROWSER_COOKIE_CACHE_TTL:
            return {"cookiefile": cache_path}

        if materialize_browser_cookies():
            return {"cookiefile": cache_path}

        if cache_exists and cache_age <= config.COOKIE_MAX_AGE_HOURS:
            term_log(
                "⚠️ COOKIES",
                f"Browser locked, falling back to cached cookies ({cache_age / 60:.0f}m old)",
                Colors.YELLOW,
            )
            return {"cookiefile": cache_path}

        term_log("⚠️ COOKIES", "No working cookies available — continuing anonymously", Colors.YELLOW)

    return {}


TEST_VIDEO_URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


def check_cookies_broken(ytdlp_opts_fn) -> Optional[str]:
    """Probe a permanent public YouTube video to verify cookies are still accepted."""
    try:
        opts = ytdlp_opts_fn()
        opts["skip_download"] = True
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(TEST_VIDEO_URL, download=False)
        return None
    except Exception as exc:
        msg = str(exc)
        if any(s in msg for s in ("Sign in", "confirm you're not a bot", "cookies", "age", "private")):
            cookie_opt = get_cookie_opts()
            source = cookie_opt.get("cookiefile") or "none"
            return (
                f"🍪 YouTube cookies check failed (source: `{source}`).\n"
                f"Refresh cookies.txt or sign in to YouTube in `{config.BROWSER_COOKIES or 'browser'}`.\n"
                f"Error: `{msg[:150]}`"
            )
        return None
