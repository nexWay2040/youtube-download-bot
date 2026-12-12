"""Handler registration entrypoint."""

from telethon import TelegramClient

from .admin import register_admin_handlers
from .callbacks import register_callback_handlers
from .inline import register_inline_handlers
from .user import register_user_handlers


def setup_handlers(client: TelegramClient) -> None:
    register_admin_handlers(client)
    register_user_handlers(client)
    register_callback_handlers(client)
    register_inline_handlers(client)
