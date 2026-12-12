"""Console colors, banner, and rotating file logging."""

import logging
import os
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler

if os.name == "nt":
    os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"


def cprint(text: str, color: str = Colors.RESET, bold: bool = False) -> None:
    prefix = Colors.BOLD if bold else ""
    print(f"{prefix}{color}{text}{Colors.RESET}")


def log_banner(lang: str = "ru") -> None:
    subtitle = (
        "  ⚡ Telethon + yt-dlp + FFmpeg (Direct Copy) | Движок максимальной скорости\n"
        "  🛡️ Умный кэш | Нейроозвучка Яндекс | Gemini AI | Файлы до 4 ГБ"
        if lang == "ru"
        else "  ⚡ Telethon + yt-dlp + FFmpeg (Direct Copy) | Pure Speed Engine\n"
        "  🛡️ Persistent Cache | Yandex Dubbing | Gemini Summary | 4GB Flow"
    )
    banner = f"""{Colors.CYAN}{Colors.BOLD}
██╗   ██╗████████╗    ██████╗  ██████╗ ████████╗    ██╗   ██╗██████╗
╚██╗ ██╔╝╚══██╔══╝    ██╔══██╗██╔═══██╗╚══██╔══╝    ██║   ██║╚════██╗
 ╚████╔╝    ██║       ██████╔╝██║   ██║   ██║       ██║   ██║ █████╔╝
  ╚██╔╝     ██║       ██╔══██╗██║   ██║   ██║       ╚██╗ ██╔╝██╔═══╝
   ██║      ██║       ██████╔╝╚██████╔╝   ██║        ╚████╔╝ ███████╗
   ╚═╝      ╚═╝       ╚═════╝  ╚═════╝    ╚═╝         ╚═══╝  ╚══════╝{Colors.YELLOW}
{subtitle}{Colors.RESET}
"""
    print(banner)


def get_now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def term_log(tag: str, msg: str, color: str = Colors.WHITE) -> None:
    print(f"{Colors.DIM}[{get_now()}]{Colors.RESET} {color}{Colors.BOLD}{tag:<16}{Colors.RESET} {msg}")


def setup_file_logging(log_file: str = "./data/bot.log") -> logging.Logger:
    """Configure rotating file logger without duplicating output to stdout."""
    handlers = []
    try:
        log_dir = os.path.dirname(os.path.abspath(log_file))
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
            )
        )
    except OSError as exc:
        print(f"⚠️  Unable to initialize log file {log_file}: {exc}")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
        handlers=handlers or None,
    )
    for noisy in ("yt_dlp", "telethon.errors", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    return logging.getLogger("bot")
