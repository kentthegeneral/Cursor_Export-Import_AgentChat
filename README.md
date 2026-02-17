# Cursor Chat Transfer

**User-friendly export and import of all Cursor Agent chats** between PCs. Transfer from one PC to another and get **exactly the same** chats in Cursor Agent.

- **Export (PC-A):** Save every Agent chat to a single folder (manifest + one JSON per chat).
- **Import (PC-B):** Load that folder into Cursor on the other PC — same chats, same messages.

## For end users: use the executable

1. Copy **`dist\CursorExport_Import_AgentChat.exe`** to your PC (or to a USB drive to run on both PCs).
2. Double-click the .exe — no Python or other install needed.
3. Follow the on-screen steps: **Export** on PC-A, copy the export folder to PC-B, then **Import** on PC-B (with Cursor closed).
4. See **HOW_TO_USE.txt** in this folder for a printable step-by-step guide.

## Quick start (developers: run from source)

### Run with Python (no install)

1. Install Python 3.10+ if needed.
2. Open a terminal in this folder and run:
   ```bash
   python run_app.py
   ```
3. Use the UI to choose a folder and click **Export all chats** or **Import all chats**.

### Build a single .exe (optional)

1. `pip install pyinstaller`
2. `pyinstaller build_exe.spec`
3. Run `dist\CursorExport_Import_AgentChat.exe` (no Python required).

## Export folder format

The app creates a folder like `CursorChatExport_2026-02-17_23-45-00/` containing:

- **manifest.json** – List of chats (id, title, dates, message count).
- **chats/** – One `<composerId>.json` per chat with full messages.

You can copy this entire folder to PC-B (USB, cloud, etc.) and run **Import** there.

## Important for Import (PC-B)

- **Close Cursor completely** before importing (so the database is not locked).
- After import, restart Cursor; your imported chats should appear in the Agent panel.

## “Exactly the same” outcome

- **Export** reads from Cursor’s local databases (workspace + global storage, including full content from `cursorDiskKV`). So you get all chats we can read.
- **Import** writes into the same storage format. Outcome is intended to match PC-A as closely as Cursor’s internal format allows. If Cursor changes how it stores data in a future version, import may need an update.

## Requirements

- Windows / macOS / Linux.
- Python 3.10+ (only if running from source; the .exe needs no Python).
- Cursor must be installed; the app uses the default Cursor data path.
