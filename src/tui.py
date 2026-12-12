"""Bilingual interactive console TUI menu with headless / non-TTY bypass support."""

import os
import sys
import time
from typing import Optional

from . import config
from .i18n import ct
from .logger import Colors, cprint, log_banner

COOKIES_MAP = {"1": "chrome", "2": "firefox", "3": "edge", "4": "brave", "0": ""}


def _clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _pause() -> None:
    input(f"\n  {Colors.DIM}{ct('press_enter', config.BOT_DEFAULT_LANG)}{Colors.RESET}")


def wait_key(timeout: int = 5) -> bool:
    try:
        import msvcrt

        end = time.time() + timeout
        while time.time() < end:
            if msvcrt.kbhit():
                msvcrt.getch()
                return True
            time.sleep(0.1)
        return False
    except Exception:
        time.sleep(timeout)
        return False


def should_skip_menu(argv: list) -> bool:
    """Skip interactive TUI when --headless is passed, HEADLESS=true, or no TTY is attached."""
    if any(a in ("--headless", "-H", "--no-menu") for a in argv):
        return True
    if config.HEADLESS:
        return True
    if not sys.stdin.isatty():
        return True
    return False


def run_menu() -> bool:
    while True:
        lang = config.BOT_DEFAULT_LANG
        _clear()
        log_banner(lang)

        user_session_file = os.path.join(config.DATA_DIR, "user_session.session")
        has_session = os.path.exists(user_session_file)
        ub_state = (
            f"{Colors.GREEN}{ct('enabled', lang)}{Colors.RESET}"
            if config.USE_USERBOT
            else f"{Colors.RED}{ct('disabled', lang)}{Colors.RESET}"
        )
        ub_note = (
            f" {Colors.GREEN}{ct('session_ok', lang)}{Colors.RESET}"
            if (config.USE_USERBOT and has_session)
            else (f" {Colors.YELLOW}{ct('session_prompt', lang)}{Colors.RESET}" if config.USE_USERBOT else "")
        )
        admin_state = (
            f"{Colors.GREEN}ID {config.OWNER_ID}{Colors.RESET}"
            if config.OWNER_ID
            else f"{Colors.RED}{ct('not_set', lang)}{Colors.RESET}"
        )

        def _cookie_status(path: str) -> Optional[str]:
            if not os.path.isfile(path):
                return None
            age_h = (time.time() - os.path.getmtime(path)) / 3600
            if age_h <= config.COOKIE_MAX_AGE_HOURS:
                return f"{Colors.GREEN}{os.path.basename(path)} 🟢 ({age_h:.1f}h){Colors.RESET}"
            return f"{Colors.YELLOW}{os.path.basename(path)} ⚠️ ({age_h:.1f}h){Colors.RESET}"

        cookie_status = (
            (config.COOKIE_FILE and _cookie_status(config.COOKIE_FILE))
            or _cookie_status(os.path.join(config.DATA_DIR, "www.youtube.com_cookies.txt"))
            or _cookie_status(os.path.join(config.DATA_DIR, "cookies.txt"))
            or _cookie_status("www.youtube.com_cookies.txt")
            or _cookie_status("cookies.txt")
            or (
                f"{Colors.CYAN}{config.BROWSER_COOKIES}{Colors.RESET}"
                if config.BROWSER_COOKIES
                else f"{Colors.RED}{ct('not_set_simple', lang)}{Colors.RESET}"
            )
        )

        tg_proxy_state = f"{ct('enabled', lang)} 🟢" if config.USE_PROXY else f"{ct('disabled', lang)} 🔴"
        yt_proxy_state = f"{ct('enabled', lang)} 🟢" if config.YTDLP_USE_PROXY else f"{ct('disabled', lang)} 🔴"
        qs_state = ct("enabled", lang) if config.QUICK_START else ct("disabled", lang)
        lang_label = "🇷🇺 Русский (ru)" if lang == "ru" else "🇬🇧 English (en)"

        cprint(ct("menu_title", lang), Colors.CYAN, bold=True)
        cprint(f"  {Colors.BOLD}[1]{Colors.RESET} ▶️  {ct('m_start', lang)}", Colors.WHITE, bold=True)
        print(f"  {Colors.BOLD}[2]{Colors.RESET} 💎 {ct('m_userbot', lang):<28} [{ub_state}]{ub_note}")
        print(f"  {Colors.BOLD}[3]{Colors.RESET} 🚀 {ct('m_engine', lang):<28} [{Colors.GREEN}Direct Copy (0% CPU){Colors.RESET}]")
        print(f"  {Colors.BOLD}[4]{Colors.RESET} 🌐 {ct('m_tg_proxy', lang):<28} [{tg_proxy_state}]")
        print(f"  {Colors.BOLD}[C]{Colors.RESET} 📡 {ct('m_yt_proxy', lang):<28} [{yt_proxy_state}]")
        print(f"  {Colors.BOLD}[5]{Colors.RESET} 📦 {ct('m_batch', lang):<28} [{Colors.MAGENTA}{ct('videos_unit', lang, n=config.DEFAULT_BATCH)}{Colors.RESET}]")
        print(f"  {Colors.BOLD}[6]{Colors.RESET} 🍪 {ct('m_cookies', lang):<28} [{cookie_status}]")
        print(f"  {Colors.BOLD}[7]{Colors.RESET} ⚡ {ct('m_quickstart', lang):<28} [{qs_state}]")
        print(f"  {Colors.BOLD}[8]{Colors.RESET} 🗑️  {ct('m_reset_ub', lang)}")
        print(f"  {Colors.BOLD}[9]{Colors.RESET} 👑 {ct('m_owner', lang):<28} [{admin_state}]")
        print(f"  {Colors.BOLD}[A]{Colors.RESET} 🔧 {ct('m_admins', lang):<28} [{Colors.CYAN}{len(config.ADMIN_IDS)}{Colors.RESET}]")
        print(f"  {Colors.BOLD}[B]{Colors.RESET} 🌐 {ct('m_lang', lang):<28} [{Colors.CYAN}{lang_label}{Colors.RESET}]")
        print(f"  {Colors.BOLD}[0]{Colors.RESET} ❌ {ct('m_exit', lang)}")
        print(f"{Colors.CYAN}{'═' * 66}{Colors.RESET}")
        choice = input(f"  👉 {Colors.BOLD}{ct('prompt_choice', lang)}{Colors.RESET} ").strip().upper()

        if choice == "1":
            return True
        if choice == "2":
            config.USE_USERBOT = not config.USE_USERBOT
            config.update_env("USE_USERBOT", str(config.USE_USERBOT).lower())
            _pause()
        elif choice == "3":
            print(f"\n  {Colors.GREEN}{ct('engine_note', lang)}{Colors.RESET}")
            _pause()
        elif choice == "4":
            config.USE_PROXY = not config.USE_PROXY
            config.update_env("USE_PROXY", str(config.USE_PROXY).lower())
            if not config.env_str("YTDLP_USE_PROXY", ""):
                config.YTDLP_USE_PROXY = config.USE_PROXY
            _pause()
        elif choice == "C":
            config.YTDLP_USE_PROXY = not config.YTDLP_USE_PROXY
            config.update_env("YTDLP_USE_PROXY", str(config.YTDLP_USE_PROXY).lower())
            state_txt = ct("enabled", lang) if config.YTDLP_USE_PROXY else ct("disabled", lang)
            print(f"\n  {Colors.CYAN}{ct('yt_proxy_note', lang, state=state_txt)}{Colors.RESET}")
            _pause()
        elif choice == "5":
            n = input(f"\n  {ct('batch_prompt', lang)} ").strip()
            if n.isdigit() and int(n) > 0:
                config.DEFAULT_BATCH = int(n)
                config.update_env("DEFAULT_BATCH_SIZE", str(config.DEFAULT_BATCH))
            _pause()
        elif choice == "6":
            print(f"\n  {ct('browser_list', lang)}")
            c = input(f"  {ct('browser_prompt', lang)} ").strip()
            if c in COOKIES_MAP:
                config.BROWSER_COOKIES = COOKIES_MAP[c]
                config.update_env("BROWSER_COOKIES", config.BROWSER_COOKIES)
            _pause()
        elif choice == "7":
            config.QUICK_START = not config.QUICK_START
            config.update_env("QUICK_START", str(config.QUICK_START).lower())
            _pause()
        elif choice == "8":
            for suffix in ("user_session.session", "user_session.session-journal"):
                for base_dir in (config.DATA_DIR, "."):
                    path = os.path.join(base_dir, suffix)
                    if os.path.exists(path):
                        try:
                            os.remove(path)
                        except Exception:
                            pass
            cprint(f"  ✅ {ct('ub_removed', lang)}", Colors.GREEN)
            _pause()
        elif choice == "9":
            v = input(f"\n  {ct('owner_prompt', lang)} ").strip()
            if v.isdigit() and int(v) > 0:
                config.OWNER_ID = int(v)
                config.update_env("OWNER_ID", str(config.OWNER_ID))
            _pause()
        elif choice == "A":
            print(f"\n  {Colors.CYAN}{ct('admins_list', lang)}{Colors.RESET}")
            for uid in sorted(config.ADMIN_IDS):
                print(f"    • ID: {uid}")
            print(f"\n  {ct('admins_hint', lang)}")
            _pause()
        elif choice == "B":
            config.BOT_DEFAULT_LANG = "en" if config.BOT_DEFAULT_LANG == "ru" else "ru"
            config.update_env("BOT_DEFAULT_LANG", config.BOT_DEFAULT_LANG)
            cprint(f"  ✅ {ct('lang_switched', config.BOT_DEFAULT_LANG)}", Colors.GREEN)
            _pause()
        elif choice == "0":
            return False
