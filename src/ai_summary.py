"""Optional Gemini API video summary & key chapters generator (Gemini 3.8 Flash)."""

import asyncio
from typing import Optional

from . import config
from .logger import Colors, term_log
from .utils import http_post_json


def is_ai_summary_enabled() -> bool:
    return bool(config.GEMINI_API_KEY.strip())


async def summarize_youtube_video(youtube_url: str, lang: str = "en") -> str:
    """Summarize a public YouTube video using Gemini Interactions API (SDK or proxy-aware REST)."""
    if not is_ai_summary_enabled():
        raise RuntimeError("GEMINI_API_KEY is not configured")

    prompt = (
        "Сделай краткий структурированный пересказ этого YouTube-видео на русском языке: "
        "1) Главная суть (2–3 предложения), 2) Ключевые тезисы (до 5 пунктов), "
        "3) Основные таймкоды (если применимо)."
        if lang == "ru"
        else "Provide a concise structured summary of this YouTube video in English: "
        "1) TL;DR (2-3 sentences), 2) Key takeaways (up to 5 bullet points), "
        "3) Key timestamps (if applicable)."
    )

    def _call() -> str:
        # Prefer official google-genai SDK when available
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=config.GEMINI_API_KEY)
            interaction = client.interactions.create(
                model=config.GEMINI_MODEL,
                input=[
                    {"type": "text", "text": prompt},
                    {"type": "video", "uri": youtube_url},
                ],
            )
            text = getattr(interaction, "output_text", None) or ""
            if text.strip():
                return text.strip()
        except ImportError:
            pass
        except Exception as exc:
            term_log("⚠️ GEMINI SDK", f"SDK call failed, trying REST: {exc}", Colors.YELLOW)

        # Proxy-aware REST fallback to Gemini Interactions API
        endpoint = "https://generativelanguage.googleapis.com/v1beta/interactions"
        data = http_post_json(
            endpoint,
            payload={
                "model": config.GEMINI_MODEL,
                "input": [
                    {"type": "text", "text": prompt},
                    {"type": "video", "uri": youtube_url},
                ],
            },
            headers={"x-goog-api-key": config.GEMINI_API_KEY},
            timeout=60,
            use_ytdlp_proxy=True,
        )
        outputs = data.get("outputs") or []
        texts = [o.get("text", "") for o in outputs if isinstance(o, dict) and o.get("text")]
        if texts:
            return "\n".join(texts).strip()
        if data.get("output_text"):
            return str(data["output_text"]).strip()
        raise RuntimeError(f"Unexpected Gemini response: {str(data)[:200]}")

    return await asyncio.to_thread(_call)
