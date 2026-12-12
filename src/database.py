"""Thread-safe SQLite3 persistence layer with WAL mode and bounded LRU metadata cache."""

from collections import OrderedDict
import functools
import json
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from .config import ADMIN_IDS, DB_PATH


def _sync(fn):
    """Serialize all SQLite access across asyncio worker threads."""

    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self.lock:
            return fn(self, *args, **kwargs)

    return wrapper


class DB:
    def __init__(self, path: str = DB_PATH, meta_cache_limit: int = 500, meta_ttl_seconds: int = 86400):
        self.path = path
        self.meta_cache_limit = meta_cache_limit
        self.meta_ttl_seconds = meta_ttl_seconds
        self._meta_mem: OrderedDict[str, Tuple[float, Dict[str, Any]]] = OrderedDict()

        self.conn = sqlite3.connect(path, check_same_thread=False)
        try:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
        except sqlite3.Error:
            pass

        self.lock = threading.RLock()
        self.c = self.conn.cursor()
        self._init_schema()
        self._sync_admins()

    def _init_schema(self) -> None:
        self.c.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_banned INTEGER DEFAULT 0,
                total_videos INTEGER DEFAULT 0,
                total_mb REAL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY,
                lang TEXT DEFAULT 'en',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS cache (
                video_id TEXT,
                quality TEXT,
                file_id TEXT,
                title TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (video_id, quality)
            );
            CREATE TABLE IF NOT EXISTS video_meta (
                video_id TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS monitor_videos (
                video_id TEXT PRIMARY KEY,
                channel_name TEXT,
                title TEXT,
                posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS monitor_channels (
                channel_key TEXT PRIMARY KEY,
                bootstrapped INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS monitor_failures (
                video_id TEXT PRIMARY KEY,
                attempts INTEGER DEFAULT 0,
                last_error TEXT,
                last_attempt TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS custom_emoji_cache (
                emoticon TEXT PRIMARY KEY,
                document_id INTEGER NOT NULL
            );
            """
        )
        self.conn.commit()

        for col, decl in [
            ("name", "TEXT"),
            ("url", "TEXT"),
            ("hashtag", "TEXT"),
            ("active", "INTEGER DEFAULT 1"),
            ("added_at", "TIMESTAMP"),
            ("target_channel", "TEXT"),
        ]:
            try:
                self.c.execute(f"ALTER TABLE monitor_channels ADD COLUMN {col} {decl}")
                self.conn.commit()
            except sqlite3.OperationalError as exc:
                if "duplicate column" not in str(exc).lower():
                    print(f"[DB MIGRATE WARNING] monitor_channels.{col}: {exc}")

        try:
            self.c.execute("ALTER TABLE user_settings ADD COLUMN sponsorblock INTEGER")
            self.conn.commit()
        except sqlite3.OperationalError as exc:
            if "duplicate column" not in str(exc).lower():
                print(f"[DB MIGRATE WARNING] user_settings.sponsorblock: {exc}")

    @_sync
    def _sync_admins(self) -> None:
        try:
            self.c.execute("SELECT user_id FROM admins")
            for row in self.c.fetchall():
                ADMIN_IDS.add(row[0])
        except sqlite3.Error:
            pass

    # ── Video metadata (bounded LRU + SQLite persistence across restarts) ──
    @_sync
    def set_video_meta(self, key: str, payload: Dict[str, Any]) -> None:
        now = time.time()
        self._meta_mem[key] = (now, payload)
        self._meta_mem.move_to_end(key)
        while len(self._meta_mem) > self.meta_cache_limit:
            self._meta_mem.popitem(last=False)

        self.c.execute(
            "INSERT INTO video_meta (video_id, payload_json, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(video_id) DO UPDATE SET payload_json=excluded.payload_json, updated_at=excluded.updated_at",
            (key, json.dumps(payload, ensure_ascii=False), now),
        )
        self.conn.commit()

    @_sync
    def get_video_meta(self, key: str) -> Optional[Dict[str, Any]]:
        now = time.time()
        entry = self._meta_mem.get(key)
        if entry:
            ts, payload = entry
            if now - ts <= self.meta_ttl_seconds:
                self._meta_mem.move_to_end(key)
                return payload
            self._meta_mem.pop(key, None)

        self.c.execute("SELECT payload_json, updated_at FROM video_meta WHERE video_id=?", (key,))
        row = self.c.fetchone()
        if not row:
            return None
        payload_json, updated_at = row
        if now - float(updated_at) > self.meta_ttl_seconds:
            self.c.execute("DELETE FROM video_meta WHERE video_id=?", (key,))
            self.conn.commit()
            return None

        try:
            payload = json.loads(payload_json)
        except json.JSONDecodeError:
            return None

        self._meta_mem[key] = (float(updated_at), payload)
        self._meta_mem.move_to_end(key)
        while len(self._meta_mem) > self.meta_cache_limit:
            self._meta_mem.popitem(last=False)
        return payload

    @_sync
    def purge_expired_video_meta(self) -> int:
        cutoff = time.time() - self.meta_ttl_seconds
        self.c.execute("DELETE FROM video_meta WHERE updated_at < ?", (cutoff,))
        removed = self.c.rowcount
        self.conn.commit()
        return removed

    # ── Users & localization ──
    @_sync
    def register_user(self, uid: int, uname: str = "") -> None:
        self.c.execute(
            "INSERT INTO users (user_id, username) VALUES (?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username "
            "WHERE excluded.username != ''",
            (uid, uname or ""),
        )
        self.conn.commit()

    @_sync
    def get_user_username(self, uid: int) -> str:
        self.c.execute("SELECT username FROM users WHERE user_id=?", (uid,))
        row = self.c.fetchone()
        return row[0] if row and row[0] else ""

    @_sync
    def get_user_lang(self, uid: int) -> Optional[str]:
        self.c.execute("SELECT lang FROM user_settings WHERE user_id=?", (uid,))
        row = self.c.fetchone()
        return row[0] if row and row[0] else None

    @_sync
    def set_user_lang(self, uid: int, lang: str) -> None:
        self.c.execute(
            "INSERT INTO user_settings (user_id, lang, updated_at) VALUES (?,?,CURRENT_TIMESTAMP) "
            "ON CONFLICT(user_id) DO UPDATE SET lang=excluded.lang, updated_at=CURRENT_TIMESTAMP",
            (uid, lang),
        )
        self.conn.commit()

    @_sync
    def get_user_sponsorblock(self, uid: int) -> Optional[bool]:
        self.c.execute("SELECT sponsorblock FROM user_settings WHERE user_id=?", (uid,))
        row = self.c.fetchone()
        if row is None or row[0] is None:
            return None
        return bool(row[0])

    @_sync
    def set_user_sponsorblock(self, uid: int, enabled: bool) -> None:
        self.c.execute(
            "INSERT INTO user_settings (user_id, sponsorblock, updated_at) VALUES (?,?,CURRENT_TIMESTAMP) "
            "ON CONFLICT(user_id) DO UPDATE SET sponsorblock=excluded.sponsorblock, updated_at=CURRENT_TIMESTAMP",
            (uid, int(enabled)),
        )
        self.conn.commit()

    @_sync
    def is_banned(self, uid: int) -> bool:
        self.c.execute("SELECT is_banned FROM users WHERE user_id=?", (uid,))
        row = self.c.fetchone()
        return bool(row[0]) if row else False

    @_sync
    def set_ban(self, uid: int, banned: bool) -> bool:
        self.c.execute(
            "INSERT INTO users (user_id, is_banned) VALUES (?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET is_banned=excluded.is_banned",
            (uid, int(banned)),
        )
        self.conn.commit()
        return True

    @_sync
    def add_stats(self, uid: int, mb: float) -> None:
        self.c.execute(
            "UPDATE users SET total_videos=total_videos+1, total_mb=total_mb+? WHERE user_id=?",
            (mb, uid),
        )
        self.conn.commit()

    @_sync
    def get_user_stats(self, uid: int) -> Tuple[int, float]:
        self.c.execute("SELECT total_videos, total_mb FROM users WHERE user_id=?", (uid,))
        row = self.c.fetchone()
        return (row[0] or 0, row[1] or 0.0) if row else (0, 0.0)

    @_sync
    def all_users(self) -> List[int]:
        self.c.execute("SELECT user_id FROM users WHERE is_banned=0")
        return [r[0] for r in self.c.fetchall()]

    @_sync
    def get_users_list(self, limit: int = 50) -> list:
        self.c.execute(
            "SELECT user_id, username, is_banned, total_videos FROM users ORDER BY joined_at DESC LIMIT ?",
            (limit,),
        )
        return self.c.fetchall()

    @_sync
    def find_user_by_name(self, uname: str) -> Optional[int]:
        clean = uname.strip().lower().lstrip("@")
        self.c.execute("SELECT user_id FROM users WHERE LOWER(username)=?", (clean,))
        row = self.c.fetchone()
        return row[0] if row else None

    # ── Video file_id cache ──
    @_sync
    def get_cache(self, vid: str, quality: str, lang: str = "orig") -> Optional[Tuple[str, str]]:
        q_key = f"{quality}_{lang}"
        self.c.execute("SELECT file_id, title FROM cache WHERE video_id=? AND quality=?", (vid, q_key))
        row = self.c.fetchone()
        if row and row[0]:
            return row[0], row[1] or ""
        return None

    @_sync
    def set_cache(self, vid: str, quality: str, lang: str, file_id: str, title: str = "") -> None:
        q_key = f"{quality}_{lang}"
        clean_title = (title or "").strip()
        if not clean_title or clean_title.lower() in ("none", "без названия", "unknown"):
            clean_title = f"YouTube {vid}"
        self.c.execute(
            "INSERT OR REPLACE INTO cache (video_id, quality, file_id, title) VALUES (?,?,?,?)",
            (vid, q_key, file_id, clean_title),
        )
        self.conn.commit()

    @_sync
    def update_title_if_needed(self, vid: str, title: str) -> None:
        if not title or title.lower() in ("none", "без названия", "unknown"):
            return
        self.c.execute(
            "UPDATE cache SET title=? WHERE video_id=? AND (title IS NULL OR title='' OR title='Без названия')",
            (title, vid),
        )
        self.conn.commit()

    @_sync
    def del_cache(self, vid: str, quality_key: str = "") -> int:
        deleted_rows = 0
        if quality_key:
            self.c.execute("DELETE FROM cache WHERE video_id=? AND quality=?", (vid, str(quality_key)))
            deleted_rows += self.c.rowcount
            base_q = quality_key.split("_")[0] if "_" in quality_key else quality_key
            self.c.execute(
                "DELETE FROM cache WHERE video_id=? AND (quality=? OR quality LIKE ?)",
                (vid, str(base_q), f"{base_q}_%"),
            )
            deleted_rows += self.c.rowcount
        else:
            self.c.execute("DELETE FROM cache WHERE video_id=?", (vid,))
            deleted_rows += self.c.rowcount
        self.conn.commit()
        return deleted_rows

    @_sync
    def clear_all_cache(self) -> int:
        self.c.execute("DELETE FROM cache")
        count = self.c.rowcount
        self.conn.commit()
        return count

    @_sync
    def search_cache(self, query: str, limit: int = 15) -> list:
        if not query:
            self.c.execute(
                "SELECT video_id, quality, title, created_at, file_id FROM cache ORDER BY rowid DESC LIMIT ?",
                (limit,),
            )
            return self.c.fetchall()

        q_low = query.casefold()
        self.c.execute(
            "SELECT video_id, quality, title, created_at, file_id FROM cache ORDER BY rowid DESC"
        )
        matched = []
        for row in self.c.fetchall():
            vid, _q, title, _created, _fid = row
            if q_low in (title or "").casefold() or q_low in (vid or "").casefold():
                matched.append(row)
                if len(matched) >= limit:
                    break
        return matched

    @_sync
    def get_cache_page(self, page: int = 1, page_size: int = 5) -> Tuple[list, int]:
        self.c.execute("SELECT COUNT(*) FROM cache")
        total = self.c.fetchone()[0]
        offset = (page - 1) * page_size
        self.c.execute(
            "SELECT video_id, quality, title, created_at, file_id FROM cache ORDER BY rowid DESC LIMIT ? OFFSET ?",
            (page_size, offset),
        )
        return self.c.fetchall(), total

    # ── Admins & stats ──
    @_sync
    def add_admin(self, uid: int, uname: str = "") -> None:
        self.c.execute("INSERT OR REPLACE INTO admins (user_id, username) VALUES (?,?)", (uid, uname or ""))
        self.conn.commit()
        ADMIN_IDS.add(uid)

    @_sync
    def del_admin(self, uid: int) -> None:
        self.c.execute("DELETE FROM admins WHERE user_id=?", (uid,))
        self.conn.commit()
        ADMIN_IDS.discard(uid)

    @_sync
    def is_admin_in_db(self, uid: int) -> bool:
        self.c.execute("SELECT user_id FROM admins WHERE user_id=?", (uid,))
        return bool(self.c.fetchone())

    @_sync
    def stats(self) -> dict:
        self.c.execute("SELECT COUNT(*), SUM(total_videos), SUM(total_mb) FROM users")
        u, v, mb = self.c.fetchone()
        self.c.execute("SELECT COUNT(*) FROM cache")
        c = self.c.fetchone()[0]
        return {"users": u or 0, "videos": v or 0, "gb": (mb or 0) / 1024, "cache": c or 0}

    # ── Channel monitor tables ──
    @_sync
    def monitor_is_posted(self, video_id: str) -> bool:
        self.c.execute("SELECT 1 FROM monitor_videos WHERE video_id=?", (video_id,))
        return self.c.fetchone() is not None

    @_sync
    def monitor_mark_posted(self, video_id: str, channel_name: str, title: str) -> None:
        self.c.execute(
            "INSERT OR IGNORE INTO monitor_videos (video_id, channel_name, title) VALUES (?,?,?)",
            (video_id, channel_name, title),
        )
        self.conn.commit()

    @_sync
    def monitor_forget(self, video_id: str) -> bool:
        self.c.execute("DELETE FROM monitor_videos WHERE video_id=?", (video_id,))
        self.conn.commit()
        return self.c.rowcount > 0

    @_sync
    def monitor_is_bootstrapped(self, channel_key: str) -> bool:
        self.c.execute("SELECT bootstrapped FROM monitor_channels WHERE channel_key=?", (channel_key,))
        row = self.c.fetchone()
        return bool(row and row[0])

    @_sync
    def monitor_set_bootstrapped(self, channel_key: str) -> None:
        self.c.execute(
            "INSERT INTO monitor_channels (channel_key, bootstrapped) VALUES (?,1) "
            "ON CONFLICT(channel_key) DO UPDATE SET bootstrapped=1",
            (channel_key,),
        )
        self.conn.commit()

    @_sync
    def monitor_add_channel(self, key: str, name: str, url: str, hashtag: str, target_channel: Optional[str] = None) -> None:
        self.c.execute(
            "INSERT INTO monitor_channels (channel_key, name, url, hashtag, target_channel, active, bootstrapped, added_at) "
            "VALUES (?,?,?,?,?,1,0,CURRENT_TIMESTAMP) "
            "ON CONFLICT(channel_key) DO UPDATE SET name=excluded.name, url=excluded.url, "
            "hashtag=excluded.hashtag, target_channel=excluded.target_channel, active=1",
            (key, name, url, hashtag, target_channel),
        )
        self.conn.commit()

    @_sync
    def monitor_remove_channel(self, key: str) -> bool:
        self.c.execute("DELETE FROM monitor_channels WHERE channel_key=?", (key,))
        self.conn.commit()
        return self.c.rowcount > 0

    @_sync
    def monitor_set_hashtag(self, key: str, hashtag: str) -> bool:
        self.c.execute("UPDATE monitor_channels SET hashtag=? WHERE channel_key=?", (hashtag, key))
        self.conn.commit()
        return self.c.rowcount > 0

    @_sync
    def monitor_set_target(self, key: str, target_channel: Optional[str]) -> bool:
        self.c.execute("UPDATE monitor_channels SET target_channel=? WHERE channel_key=?", (target_channel, key))
        self.conn.commit()
        return self.c.rowcount > 0

    @_sync
    def monitor_list_channels(self, active_only: bool = True) -> list:
        q = "SELECT channel_key, name, url, hashtag, bootstrapped, active, target_channel FROM monitor_channels"
        if active_only:
            q += " WHERE active=1"
        q += " ORDER BY rowid"
        self.c.execute(q)
        return [
            {
                "key": r[0],
                "name": r[1],
                "url": r[2],
                "hashtag": r[3],
                "bootstrapped": bool(r[4]),
                "active": bool(r[5]),
                "target_channel": r[6],
            }
            for r in self.c.fetchall()
        ]

    @_sync
    def monitor_get_channel(self, key: str) -> Optional[dict]:
        self.c.execute(
            "SELECT channel_key, name, url, hashtag, bootstrapped, active, target_channel "
            "FROM monitor_channels WHERE channel_key=?",
            (key,),
        )
        r = self.c.fetchone()
        if not r:
            return None
        return {
            "key": r[0],
            "name": r[1],
            "url": r[2],
            "hashtag": r[3],
            "bootstrapped": bool(r[4]),
            "active": bool(r[5]),
            "target_channel": r[6],
        }

    @_sync
    def monitor_get_failure_count(self, video_id: str) -> int:
        self.c.execute("SELECT attempts FROM monitor_failures WHERE video_id=?", (video_id,))
        row = self.c.fetchone()
        return row[0] if row else 0

    @_sync
    def monitor_record_failure(self, video_id: str, error: Any) -> int:
        self.c.execute(
            "INSERT INTO monitor_failures (video_id, attempts, last_error, last_attempt) VALUES (?,1,?,CURRENT_TIMESTAMP) "
            "ON CONFLICT(video_id) DO UPDATE SET attempts=attempts+1, last_error=excluded.last_error, last_attempt=CURRENT_TIMESTAMP",
            (video_id, str(error)[:500]),
        )
        self.conn.commit()
        self.c.execute("SELECT attempts FROM monitor_failures WHERE video_id=?", (video_id,))
        row = self.c.fetchone()
        return row[0] if row else 1

    @_sync
    def monitor_clear_failure(self, video_id: str) -> None:
        self.c.execute("DELETE FROM monitor_failures WHERE video_id=?", (video_id,))
        self.conn.commit()

    # ── Custom animated emoji cache ──
    @_sync
    def get_emoji_map(self) -> Dict[str, int]:
        self.c.execute("SELECT emoticon, document_id FROM custom_emoji_cache")
        return {r[0]: int(r[1]) for r in self.c.fetchall()}

    @_sync
    def save_emoji_map(self, mapping: Dict[str, int]) -> None:
        for emo, doc_id in mapping.items():
            self.c.execute(
                "INSERT OR REPLACE INTO custom_emoji_cache (emoticon, document_id) VALUES (?,?)",
                (emo, int(doc_id)),
            )
        self.conn.commit()

    @_sync
    def clear_emoji_map(self) -> None:
        self.c.execute("DELETE FROM custom_emoji_cache")
        self.conn.commit()

    def close(self) -> None:
        with self.lock:
            self.conn.close()


db = DB()
