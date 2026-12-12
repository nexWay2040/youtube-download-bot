# -*- coding: utf-8 -*-
import asyncio
import getpass
import os
import re
import socket
import sys

try:
    import qrcode
except ImportError:
    print("❌ Установи qrcode: python -m pip install qrcode")
    sys.exit(1)

try:
    import socks
except ImportError:
    print("❌ Установи pysocks: python -m pip install pysocks")
    sys.exit(1)

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from src import config


def _is_port_open(host: str, port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _parse_proxy_url(url: str):
    # Поддержка socks5://user:pass@host:port или socks5://host:port
    m = re.match(r"^socks5h?://(?:([^:@]+):([^@]+)@)?([^:/]+):(\d+)", url.strip(), re.IGNORECASE)
    if not m:
        return None
    user, pwd, host, port = m.groups()
    if user and pwd:
        return (socks.SOCKS5, host, int(port), True, user, pwd)
    return (socks.SOCKS5, host, int(port))


def auto_detect_proxy():
    # 1. Пробуем штатный метод из config
    p = config.get_telethon_proxy()
    if p:
        return p

    # 2. Читаем .env напрямую в корне проекта
    env_vars = {}
    if os.path.exists(".env"):
        with open(".env", "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env_vars[k.strip()] = v.strip().strip('"').strip("'")

    # Проверяем URL-формат прокси в .env
    for key in ("TELEGRAM_PROXY", "TG_PROXY", "SOCKS5_PROXY", "PROXY_URL", "PROXY"):
        val = env_vars.get(key) or os.getenv(key)
        if val and "://" in val:
            parsed = _parse_proxy_url(val)
            if parsed:
                return parsed

    # Проверяем раздельные поля HOST / PORT / USER / PASS
    host = (
        env_vars.get("TG_PROXY_HOST")
        or env_vars.get("PROXY_HOST")
        or env_vars.get("SOCKS5_HOST")
        or getattr(config, "PROXY_HOST", None)
    )
    port = (
        env_vars.get("TG_PROXY_PORT")
        or env_vars.get("PROXY_PORT")
        or env_vars.get("SOCKS5_PORT")
        or getattr(config, "PROXY_PORT", None)
    )
    user = (
        env_vars.get("TG_PROXY_USER")
        or env_vars.get("PROXY_USER")
        or env_vars.get("SOCKS5_USER")
        or getattr(config, "PROXY_USER", None)
    )
    pwd = (
        env_vars.get("TG_PROXY_PASS")
        or env_vars.get("PROXY_PASS")
        or env_vars.get("SOCKS5_PASS")
        or getattr(config, "PROXY_PASS", None)
    )

    if host and port:
        if user and pwd:
            return (socks.SOCKS5, str(host), int(port), True, str(user), str(pwd))
        return (socks.SOCKS5, str(host), int(port))

    # 3. Автопоиск открытого локального SOCKS5-порта от VPN-клиента на ПК
    for local_port in (10808, 1080, 2080, 7890, 10809, 9050, 9150):
        if _is_port_open("127.0.0.1", local_port):
            return (socks.SOCKS5, "127.0.0.1", local_port)

    return None


async def main() -> None:
    os.makedirs(config.DATA_DIR, exist_ok=True)
    user_session = os.path.join(config.DATA_DIR, "user_session")

    # Удаляем старую битую/неавторизованную сессию, если она осталась
    for suffix in (".session", ".session-journal"):
        old_file = user_session + suffix
        if os.path.exists(old_file):
            try:
                os.remove(old_file)
            except OSError:
                pass

    proxy = auto_detect_proxy()
    if proxy:
        print(f"🔌 Найден прокси: {proxy[1]}:{proxy[2]}")
    else:
        print("🌐 Прокси не найден, подключаюсь напрямую (убедись, что включён системный VPN на ПК)...")

    client = TelegramClient(
        user_session,
        config.API_ID,
        config.API_HASH,
        proxy=proxy,
        timeout=15,
        connection_retries=2,
        device_model="Desktop",
        system_version="Windows 10",
        app_version="5.9.0 x64",
    )

    try:
        await client.connect()
    except Exception as exc:
        print(f"\n❌ Не удалось подключиться к Telegram: {exc}")
        print("👉 Включи VPN на ПК (если используешь системный VPN) или проверь прокси в .env и запусти снова.")
        return

    print("✅ Соединение с Telegram установлено!\n")
    print("📱 Открой Telegram на телефоне:")
    print("   Настройки -> Устройства -> Подключить устройство")
    print("   Наведи камеру на QR-код ниже:\n")

    while True:
        qr = await client.qr_login()
        qr_img = qrcode.QRCode(border=1)
        qr_img.add_data(qr.url)
        qr_img.print_ascii(invert=True)

        try:
            await qr.wait(timeout=30)
            break
        except asyncio.TimeoutError:
            print("\n🔄 QR-код обновился, сканируй новый:\n")
        except SessionPasswordNeededError:
            pw = getpass.getpass("\n🔐 Введи облачный пароль (2FA) и нажми Enter: ")
            await client.sign_in(password=pw)
            break

    me = await client.get_me()
    print(f"\n🎉 ГОТОВО! Вход выполнен: {me.first_name} (ID: {me.id})")
    print(f"💾 Сессия сохранена: {user_session}.session")
    await client.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Отменено.")