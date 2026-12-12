"""Yandex AI neural voiceover integration via vot-cli-live."""

import asyncio
import os
import random
import re
import shutil
import subprocess
from typing import Optional

from . import config
from .logger import Colors, term_log
from .utils import http_get_bytes


def find_vot_binary() -> Optional[str]:
    return shutil.which("vot-cli-live.cmd") or shutil.which("vot-cli-live") or shutil.which("vot-cli")


async def fetch_yandex_voiceover(youtube_url: str, duration: int, cancel_token=None) -> Optional[str]:
    """Fetch Russian neural voiceover MP3 via vot-cli-live (with proxy-aware audio download)."""
    vot_bin = find_vot_binary()
    if not vot_bin:
        term_log(
            "⚠️ YANDEX AI",
            "vot-cli-live not found on PATH. Install Node.js and run: npm i -g vot-cli-live",
            Colors.YELLOW,
        )
        return None

    m_id = re.search(r"(?:v=|\.be/|/shorts/|/live/|^)([a-zA-Z0-9_-]{11})", youtube_url)
    clean_url = f"https://www.youtube.com/watch?v={m_id.group(1)}" if m_id else youtube_url

    term_log("🤖 YANDEX AI", f"Requesting translation via {os.path.basename(vot_bin)}: {clean_url}", Colors.CYAN)
    tmp_filename = f"ya_{random.getrandbits(32)}.mp3"
    tmp_mp3 = os.path.join(config.BOT_DOWNLOAD_DIR, tmp_filename)

    try:
        def _run() -> str:
            res = subprocess.run(
                [vot_bin, clean_url],
                capture_output=True,
                text=True,
                timeout=120,
                shell=(os.name == "nt" and not os.path.isabs(vot_bin)),
                encoding="utf-8",
                errors="replace",
            )
            return (res.stdout or "") + "\n" + (res.stderr or "")

        output_text = await asyncio.to_thread(_run)
        if cancel_token and cancel_token.cancelled:
            raise ValueError("CANCELLED")

        m = re.search(r'(https://vtrans\.s3-private\.mds\.yandex\.net[^\s"\'\)]+)', output_text)
        if not m:
            m = re.search(r'(https://[^\s"\'\)]+vtrans[^\s"\'\)]+)', output_text)

        if m:
            audio_url = m.group(1).strip()
            term_log("✅ YANDEX AI", f"Audio link received, downloading MP3...", Colors.GREEN)

            def _download() -> None:
                data = http_get_bytes(audio_url, timeout=30, use_ytdlp_proxy=True)
                with open(tmp_mp3, "wb") as f:
                    f.write(data)

            await asyncio.to_thread(_download)
            if os.path.exists(tmp_mp3) and os.path.getsize(tmp_mp3) > 1024:
                term_log("✅ YANDEX AI", f"Voiceover saved: {tmp_filename}", Colors.GREEN)
                return tmp_mp3

        term_log("⚠️ YANDEX AI", "No audio URL found in vot-cli-live output", Colors.YELLOW)
    except ValueError:
        raise
    except Exception as exc:
        term_log("❌ YANDEX AI", f"vot-cli-live error: {exc}", Colors.RED)
    return None
