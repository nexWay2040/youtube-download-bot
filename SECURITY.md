# Security Policy 🔒

## Sensitive Files (Never Commit)

When Userbot mode (`USE_USERBOT=true`) or cookies are enabled, the following files grant full access to your Telegram or YouTube account:

| File / Variable | Exposure Risk |
|---|---|
| `*.session` (`user_session.session`) | Full access to your personal Telegram account |
| `API_ID` + `API_HASH` | Telegram API application credentials |
| `BOT_TOKEN` / `MONITOR_BOT_TOKEN` | Full control of your Telegram bot |
| `cookies.txt` | Your Google / YouTube session |
| `GEMINI_API_KEY` | Your Gemini API quota & billing |
| `.env` | All of the above |

All sensitive patterns are listed in `.gitignore`. Double-check `git status` before pushing.

## Operational Best Practices

- Set `OWNER_ID` explicitly in `.env` so ownership isn't inferred dynamically.
- Regularly audit `/admins` and `/whitelist`.
- Use a dedicated private channel for `STORAGE_CHANNEL_ID` containing only your bot and userbot.
- Redact user IDs and tokens before sharing logs (`data/bot.log`).

## Reporting a Vulnerability

Please **do not open a public issue** for security vulnerabilities. Reach out privately via the repository owner's GitHub profile (`github.com/nexWay2040`).
