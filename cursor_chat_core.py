"""
Core logic: read/write Cursor agent chats from/to SQLite DBs.
Used by both export and import.
"""
from __future__ import annotations

import json
import os
import platform
import sqlite3
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterator

# -----------------------------------------------------------------------------
# Paths (user can override if Cursor moves the data in a future update)
# -----------------------------------------------------------------------------
_cursor_root_override: Path | None = None


def set_cursor_root(path: str | Path | None) -> None:
    """Set a custom Cursor data root. Pass None to use default again."""
    global _cursor_root_override
    _cursor_root_override = Path(path) if path else None


def get_cursor_root() -> Path:
    if _cursor_root_override is not None and _cursor_root_override.exists():
        return _cursor_root_override
    home = Path.home()
    system = platform.system()
    if system == "Windows":
        return home / "AppData" / "Roaming" / "Cursor"
    if system == "Darwin":
        return home / "Library" / "Application Support" / "Cursor"
    if system == "Linux":
        return home / ".config" / "Cursor"
    raise RuntimeError(f"Unsupported OS: {system}")


def get_workspace_storage_root() -> Path:
    return get_cursor_root() / "User" / "workspaceStorage"


def get_global_db() -> Path | None:
    p = get_cursor_root() / "User" / "globalStorage" / "state.vscdb"
    return p if p.exists() else None


# -----------------------------------------------------------------------------
# Read helpers
# -----------------------------------------------------------------------------
def _j(cur: sqlite3.Cursor, table: str, key: str) -> Any | None:
    cur.execute(f"SELECT value FROM {table} WHERE key=?", (key,))
    row = cur.fetchone()
    if not row:
        return None
    try:
        return json.loads(row[0])
    except Exception:
        return None


def iter_workspace_dbs() -> Iterator[tuple[str, Path]]:
    ws_root = get_workspace_storage_root()
    if not ws_root.exists():
        return
    for folder in ws_root.iterdir():
        db = folder / "state.vscdb"
        if db.exists():
            yield folder.name, db


def iter_bubbles_global(global_db: Path) -> Iterator[tuple[str, str, str]]:
    """Yield (composer_id, role, text) from global cursorDiskKV bubbleId:*."""
    try:
        con = sqlite3.connect(f"file:{global_db}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cursorDiskKV'")
        if not cur.fetchone():
            con.close()
            return
        cur.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%' ORDER BY key")
        for k, v in cur.fetchall():
            if v is None:
                continue
            try:
                b = json.loads(v)
            except Exception:
                continue
            txt = (b.get("text") or b.get("richText") or "").strip()
            if not txt:
                continue
            role = "user" if b.get("type") == 1 else "assistant"
            parts = k.split(":")
            composer_id = parts[1] if len(parts) >= 2 else "unknown"
            yield composer_id, role, txt
        con.close()
    except sqlite3.DatabaseError:
        pass


def iter_composer_data_global(global_db: Path) -> Iterator[tuple[str, dict]]:
    """Yield (composer_id, composer_dict) from global cursorDiskKV composerData:*."""
    try:
        con = sqlite3.connect(f"file:{global_db}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cursorDiskKV'")
        if not cur.fetchone():
            con.close()
            return
        cur.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%'")
        for k, v in cur.fetchall():
            if v is None:
                continue
            try:
                data = json.loads(v)
                parts = k.split(":")
                cid = parts[1] if len(parts) >= 2 else "unknown"
                yield cid, data
            except Exception:
                continue
        con.close()
    except sqlite3.DatabaseError:
        pass


def get_workspace_composer_meta(workspace_db: Path) -> dict[str, dict]:
    """Return {composerId: {title, createdAt, lastUpdatedAt}} from workspace ItemTable."""
    meta = {}
    try:
        con = sqlite3.connect(f"file:{workspace_db}?mode=ro", uri=True)
        cur = con.cursor()
        cd = _j(cur, "ItemTable", "composer.composerData") or {}
        for c in cd.get("allComposers", []):
            cid = c.get("composerId")
            if cid:
                meta[cid] = {
                    "title": c.get("name") or "(untitled)",
                    "createdAt": c.get("createdAt"),
                    "lastUpdatedAt": c.get("lastUpdatedAt"),
                }
        con.close()
    except sqlite3.DatabaseError:
        pass
    return meta


# -----------------------------------------------------------------------------
# Export: collect all chats into a single structure
# -----------------------------------------------------------------------------
def export_all_chats() -> list[dict[str, Any]]:
    """
    Collect all chats from workspace + global storage.
    Returns list of { "composerId", "title", "createdAt", "lastUpdatedAt", "workspaceId", "messages": [ { "role", "content" } ] }.
    """
    # 1) Messages from global cursorDiskKV (bubbleId) – primary source of full content
    global_db = get_global_db()
    sessions: dict[str, list[dict]] = defaultdict(list)
    composer_meta: dict[str, dict] = {}

    if global_db:
        for cid, role, text in iter_bubbles_global(global_db):
            sessions[cid].append({"role": role, "content": text})

        for cid, data in iter_composer_data_global(global_db):
            if cid not in composer_meta:
                composer_meta[cid] = {
                    "title": (data.get("name") or data.get("title") or "(untitled)"),
                    "createdAt": data.get("createdAt"),
                    "lastUpdatedAt": data.get("lastUpdatedAt") or data.get("createdAt"),
                }
            # If composer has conversation array, use it to order/merge (we already have bubbles; use for meta only)
            conv = data.get("conversation") or []
            if conv and not sessions[cid]:
                for msg in conv:
                    t = msg.get("type")
                    if t is None:
                        continue
                    role = "user" if t == 1 else "assistant"
                    content = msg.get("text") or ""
                    if content:
                        sessions[cid].append({"role": role, "content": content})

    # 2) Workspace: composer metadata + any messages from ItemTable (fallback)
    all_comp_meta: dict[str, dict] = {}
    comp_to_workspace: dict[str, str] = {}
    for ws_id, ws_db in iter_workspace_dbs():
        meta = get_workspace_composer_meta(ws_db)
        for cid, m in meta.items():
            all_comp_meta[cid] = m
            comp_to_workspace[cid] = ws_id
        # Fallback: read from ItemTable if we have composer.composerData with messages (some Cursor versions)
        try:
            con = sqlite3.connect(f"file:{ws_db}?mode=ro", uri=True)
            cur = con.cursor()
            cd = _j(cur, "ItemTable", "composer.composerData") or {}
            for comp in cd.get("allComposers", []):
                cid = comp.get("composerId")
                if not cid:
                    continue
                comp_to_workspace[cid] = ws_id
                if cid not in all_comp_meta:
                    all_comp_meta[cid] = {
                        "title": comp.get("name") or "(untitled)",
                        "createdAt": comp.get("createdAt"),
                        "lastUpdatedAt": comp.get("lastUpdatedAt"),
                    }
                msgs = comp.get("messages") or []
                if msgs and not sessions[cid]:
                    for msg in msgs:
                        role = msg.get("role", "unknown")
                        content = msg.get("content") or ""
                        if content:
                            sessions[cid].append({"role": role, "content": content})
            con.close()
        except sqlite3.DatabaseError:
            pass

    # Merge meta: global composerData can override
    for cid, m in composer_meta.items():
        all_comp_meta[cid] = m

    # Build result
    out = []
    for cid, msgs in sessions.items():
        if not msgs:
            continue
        meta = all_comp_meta.get(cid, {"title": "(untitled)", "createdAt": None, "lastUpdatedAt": None})
        out.append({
            "composerId": cid,
            "title": meta.get("title") or "(untitled)",
            "createdAt": meta.get("createdAt"),
            "lastUpdatedAt": meta.get("lastUpdatedAt"),
            "workspaceId": comp_to_workspace.get(cid, "(global)"),
            "messages": msgs,
        })
    out.sort(key=lambda x: (x.get("lastUpdatedAt") or 0), reverse=True)
    return out


# -----------------------------------------------------------------------------
# Import: write exported chats into Cursor DBs (PC-B)
# -----------------------------------------------------------------------------
def import_chats(chats: list[dict[str, Any]]) -> tuple[int, list[str]]:
    """
    Write chats into local Cursor global storage (cursorDiskKV).
    Returns (number of composers written, list of error messages).
    Cursor must be closed to avoid DB lock/corruption.
    """
    global_db = get_global_db()
    if not global_db:
        return 0, ["Cursor global storage not found."]
    if not chats:
        return 0, []

    errors = []
    written = 0
    try:
        con = sqlite3.connect(str(global_db))
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cursorDiskKV'")
        if not cur.fetchone():
            errors.append("Table cursorDiskKV not found in global storage.")
            con.close()
            return 0, errors

        for chat in chats:
            cid = chat.get("composerId")
            if not cid:
                continue
            messages = chat.get("messages") or []
            title = chat.get("title") or "(untitled)"
            created = chat.get("createdAt")
            updated = chat.get("lastUpdatedAt")

            # 1) composerData:<composerId>
            composer_payload = {
                "name": title,
                "createdAt": created,
                "lastUpdatedAt": updated,
                "conversation": [
                    {"type": 1 if m.get("role") == "user" else 2, "text": m.get("content") or ""}
                    for m in messages
                ],
            }
            try:
                cur.execute(
                    "INSERT OR REPLACE INTO cursorDiskKV (key, value) VALUES (?, ?)",
                    (f"composerData:{cid}", json.dumps(composer_payload)),
                )
            except Exception as e:
                errors.append(f"composerData {cid}: {e}")
                continue

            # 2) bubbleId:<composerId>:<bubbleUuid> for each message (Cursor uses this format)
            for m in messages:
                bubble_key = f"bubbleId:{cid}:{uuid.uuid4()}"
                bubble_value = {
                    "type": 1 if m.get("role") == "user" else 2,
                    "text": m.get("content") or "",
                }
                try:
                    cur.execute(
                        "INSERT OR REPLACE INTO cursorDiskKV (key, value) VALUES (?, ?)",
                        (bubble_key, json.dumps(bubble_value)),
                    )
                except Exception as e:
                    errors.append(f"bubble {bubble_key}: {e}")
            written += 1
        con.commit()
        con.close()
    except sqlite3.OperationalError as e:
        errors.append(f"Database locked or error: {e}. Close Cursor completely and try again.")
        return written, errors
    except Exception as e:
        errors.append(str(e))
        return written, errors
    return written, errors
