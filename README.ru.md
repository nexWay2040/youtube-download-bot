<div align="center">

<img src="assets/social-preview.svg" alt="YouTube Download Bot v2" width="760">

# 🎥 YouTube Download Bot (v2)

**Telegram-загрузчик YouTube: Direct Copy (0% CPU), файлы до 4 ГБ (Dual-Contour), AI-озвучка, нарезка по таймкодам и умный кэш**

**[🇺🇸 English (README.md)](README.md)** | **🇷🇺 Русский**

</div>

---

Отправь боту ссылку на YouTube — получишь видео в Telegram **без потери качества и без перекодирования**. Бот скачивает ролик, переупаковывает в MP4 с `+faststart` за 1–2 секунды (**Direct Copy — 0% нагрузки на CPU/GPU**), запоминает `file_id` в SQLite и при повторном запросе отдаёт файл за **0.1 секунды**.

---

## ✨ Возможности

- ⚡ **Direct Copy движок** — мгновенная перепаковка в MP4 без потери качества и нагрузки на CPU.
- 🚀 **Максимальная скорость** — многопоточная выгрузка в Telegram через несколько параллельных MTProto-сокетов (`UPLOAD_CONNECTIONS=4`) + 10 МБ чанки `yt-dlp` (`8` фрагментов, EJS для расшифровки `n-sig` и автовосстановление при троттлинге).
- 💎 **Файлы до 4 ГБ (Dual-Contour + Storage Bridge)** — гибрид бота и Premium-юзербота, плюс поддержка приватного `STORAGE_CHANNEL_ID` для кэширования 2–4 ГБ роликов.
- ✂️ **Нарезка по таймкодам и SponsorBlock** — допишите `01:20-02:45` к ссылке для вырезки фрагмента, либо включите `/sponsorblock` для автоудаления рекламных вставок.
- 🌐 **Выбор озвучки + Яндекс AI** — переключение между оригиналом, официальным дубляжом и нейропереводом (`vot-cli-live`).
- 📝 **Опциональный AI-пересказ (Gemini 3.8 Flash)** — кнопка краткого саммари и таймкодов при указании `GEMINI_API_KEY`.
- 📊 **Живой прогресс в чате** — процент, скорость и ETA как на этапе скачивания с YouTube, так и при загрузке в Telegram.
- 🔍 **Inline-режим (`@botname запрос`)** — поиск и отправка закэшированных роликов в любом чате.
- 🐳 **Docker & Headless** — запуск одной командой без консольного TUI-меню (`--headless`).
- 📢 **Монитор каналов (`channel_monitor.py`)** — автопостинг новых роликов в Telegram-канал с хештегами игр и жанров.

---

## 🐳 Быстрый старт (Docker)

```bash
git clone https://github.com/nexWay2040/youtube-download-bot.git
cd youtube-download-bot

cp .env.example .env
# Заполните API_ID, API_HASH, BOT_TOKEN и OWNER_ID

docker compose up -d --build
```

С автопостером каналов (`channel_monitor.py`):

```bash
docker compose --profile monitor up -d --build
```

---

## 🚀 Ручная установка

> Требуется: Python `3.10+`, [FFmpeg](https://ffmpeg.org/download.html) в `PATH`, аккаунт Telegram.
> *(Для нейроозвучки Яндекс дополнительно нужен Node.js и `npm install -g vot-cli-live`)*

```bash
git clone https://github.com/nexWay2040/youtube-download-bot.git
cd youtube-download-bot

pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env

python bot.py                 # Интерактивное TUI-меню
python bot.py --headless      # Фоновый запуск для VPS/systemd
```

Где взять ключи:
- `API_ID` / `API_HASH` → [my.telegram.org/apps](https://my.telegram.org/apps)
- `BOT_TOKEN` → [@BotFather](https://t.me/BotFather) → `/newbot`
- `OWNER_ID` → [@userinfobot](https://t.me/userinfobot)

---

## 🌐 Прокси и Cookies (для РФ)

- **Cookies:** положите `cookies.txt` рядом с ботом (или в `./data/cookies.txt`), либо укажите `BROWSER_COOKIES=chrome|edge|firefox`. Бот кэширует браузерные куки в отдельный файл, чтобы запущенный браузер не вызывал `PermissionError`.
- **Раздельные прокси:** `USE_PROXY=true` отвечает за Telegram, а `YTDLP_USE_PROXY` — за YouTube, перевод заголовков, скачивание озвучки и проверку обновлений `yt-dlp`.

---

## ⚖️ Лицензия

[MIT License](LICENSE)
