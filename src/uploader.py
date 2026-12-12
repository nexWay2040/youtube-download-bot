"""Multi-socket parallel MTProto uploader (FastTelethon-style) & 4 GB storage bridge."""

import asyncio
import math
import os
import random
import time
from typing import Callable, List, Optional

from telethon import TelegramClient, functions, types, utils
from telethon.errors import FloodWaitError
from telethon.network import MTProtoSender
from telethon.tl.alltlobjects import LAYER

from . import config
from .database import db
from .logger import Colors, term_log


async def _open_parallel_senders(client: TelegramClient, count: int) -> List[MTProtoSender]:
    """Open `count` parallel MTProto TCP connections on the home DC for maximum upload speed."""
    senders: List[MTProtoSender] = []
    dc_id = client.session.dc_id
    server = client.session.server_address
    port = client.session.port

    async def _connect_one() -> Optional[MTProtoSender]:
        sender = MTProtoSender(client.session.auth_key, loggers=client._log)
        try:
            connected = await sender.connect(
                client._connection(
                    server,
                    port,
                    dc_id,
                    loggers=client._log,
                    proxy=client._proxy,
                    local_addr=client._local_addr,
                )
            )
            if not connected:
                return None
            init_req = functions.InvokeWithoutUpdatesRequest(client._init_request)
            await sender.send(functions.InvokeWithLayerRequest(LAYER, init_req))
            return sender
        except Exception:
            try:
                await sender.disconnect()
            except Exception:
                pass
            return None

    results = await asyncio.gather(*[_connect_one() for _ in range(count)], return_exceptions=True)
    for res in results:
        if isinstance(res, MTProtoSender):
            senders.append(res)
    return senders


async def upload_file(
    client: TelegramClient,
    path: str,
    progress_cb: Optional[Callable] = None,
    cancel_token=None,
) -> types.TypeInputFile:
    """Upload a file via standard SaveFilePart (<=10 MB) or multi-socket MTProto (>10 MB)."""
    size = os.path.getsize(path)
    if size <= 10 * 1024 * 1024:
        async def _small_cb(sent: int, total: int) -> None:
            if cancel_token and cancel_token.cancelled:
                raise ValueError("CANCELLED")
            if progress_cb:
                await progress_cb(sent, total)

        return await client.upload_file(path, progress_callback=_small_cb if (progress_cb or cancel_token) else None)

    chunk = 512 * 1024
    parts = math.ceil(size / chunk)
    file_id = random.getrandbits(63)
    queue: asyncio.Queue = asyncio.Queue()
    for i in range(parts):
        queue.put_nowait(i)

    # Use multi-socket upload for files > 10 MB when UPLOAD_CONNECTIONS > 1
    parallel_senders: List[MTProtoSender] = []
    if size > 10 * 1024 * 1024 and config.UPLOAD_CONNECTIONS > 1:
        parallel_senders = await _open_parallel_senders(client, config.UPLOAD_CONNECTIONS)

    senders_pool = parallel_senders if parallel_senders else [client]
    workers_per_sender = 2 if parallel_senders else 8

    uploaded = 0
    progress_lock = asyncio.Lock()
    file_lock = asyncio.Lock()
    t0 = time.time()
    last_cb_time = [0.0]

    async def _send_part(sender_obj, req) -> None:
        if isinstance(sender_obj, MTProtoSender):
            await sender_obj.send(req)
        else:
            await sender_obj(req)

    async def worker(fh, sender_obj) -> None:
        nonlocal uploaded
        while True:
            if cancel_token and cancel_token.cancelled:
                raise ValueError("CANCELLED")
            try:
                idx = queue.get_nowait()
            except asyncio.QueueEmpty:
                break

            async with file_lock:
                fh.seek(idx * chunk)
                data = fh.read(chunk)

            req = functions.upload.SaveBigFilePartRequest(
                file_id=file_id, file_part=idx, file_total_parts=parts, bytes=data
            )

            for attempt in range(4):
                if cancel_token and cancel_token.cancelled:
                    raise ValueError("CANCELLED")
                try:
                    await _send_part(sender_obj, req)
                    break
                except FloodWaitError as fw:
                    await asyncio.sleep(min(fw.seconds + 1, 30))
                except Exception:
                    if attempt == 3:
                        if sender_obj is not client:
                            await client(req)
                            break
                        raise
                    await asyncio.sleep(0.75)

            async with progress_lock:
                uploaded += 1
                now = time.time()
                if progress_cb and (uploaded == parts or now - last_cb_time[0] >= 0.8):
                    last_cb_time[0] = now
                    await progress_cb(min(uploaded * chunk, size), size)

    try:
        with open(path, "rb") as fh:
            tasks = [
                worker(fh, s)
                for s in senders_pool
                for _ in range(workers_per_sender)
            ]
            await asyncio.gather(*tasks)

        elapsed = max(0.1, time.time() - t0)
        mb = size / (1024 * 1024)
        term_log(
            "🚀 UPLOADED",
            f"{mb:.1f} MB in {elapsed:.1f}s ({mb / elapsed:.2f} MB/s, {len(senders_pool)} socket(s))",
            Colors.GREEN,
        )
    finally:
        for ps in parallel_senders:
            try:
                await ps.disconnect()
            except Exception:
                pass

    return types.InputFileBig(id=file_id, parts=parts, name=os.path.basename(path))


async def deliver_file(
    bot_client: TelegramClient,
    user_client: Optional[TelegramClient],
    uid: int,
    owner_id: int,
    bot_username: str,
    file_path: str,
    caption: str,
    thumb: Optional[str],
    attributes: list,
    vid: str,
    quality: str,
    lang_code: str,
    title_clean: str,
    cache_enabled: bool = True,
    progress_cb: Optional[Callable] = None,
    cancel_token=None,
) -> None:
    """Upload and deliver media via Bot API (<=2 GB) or Userbot + Storage Bridge (<=4 GB)."""
    size_mb = os.path.getsize(file_path) / (1024 * 1024)
    use_ub = bool(size_mb > 1950 and user_client is not None)
    sender = user_client if use_ub else bot_client

    uploaded = await upload_file(sender, file_path, progress_cb=progress_cb, cancel_token=cancel_token)
    if cancel_token and cancel_token.cancelled:
        raise ValueError("CANCELLED")

    if use_ub and config.STORAGE_CHANNEL_ID:
        try:
            bridge_msg = await user_client.send_file(
                config.STORAGE_CHANNEL_ID,
                uploaded,
                caption=caption,
                thumb=thumb,
                attributes=attributes,
                supports_streaming=True,
            )
            bot_msg = await bot_client.get_messages(config.STORAGE_CHANNEL_ID, ids=bridge_msg.id)
            if bot_msg and bot_msg.document:
                packed_id = utils.pack_bot_file_id(bot_msg.document)
                if cache_enabled:
                    db.set_cache(vid, quality, lang_code, packed_id, title_clean)
                    term_log("💾 CACHE SAVED", f"[{uid}] Cached 4GB file via bridge: {vid} [{quality}_{lang_code}]", Colors.GREEN)
                await bot_client.send_file(uid, bot_msg.document, caption=caption)
                return
        except Exception as exc:
            term_log("⚠️ BRIDGE", f"Storage channel bridge failed, falling back to direct send: {exc}", Colors.YELLOW)

    if sender == user_client and uid == owner_id:
        target_peer = bot_username or (await bot_client.get_me()).id
    else:
        target_peer = uid

    sent = await sender.send_file(
        target_peer,
        uploaded,
        caption=caption,
        thumb=thumb,
        attributes=attributes,
        supports_streaming=True,
    )

    if cache_enabled and sender == bot_client and sent and sent.document:
        try:
            packed_id = utils.pack_bot_file_id(sent.document)
            db.set_cache(vid, quality, lang_code, packed_id, title_clean)
            term_log("💾 CACHE SAVED", f"[{uid}] Cached: {vid} [{quality}_{lang_code}]", Colors.GREEN)
        except Exception as exc:
            term_log("⚠️ CACHE ERROR", f"Failed to cache file_id: {exc}", Colors.YELLOW)
