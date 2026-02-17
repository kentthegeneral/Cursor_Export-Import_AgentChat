"""
Cursor Chat Transfer — High user-friendly UI.
Export all Agent chats to a folder; import on another PC for exactly the same chats.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Ensure we can import cursor_chat_core when run as script or from exe
if getattr(sys, "frozen", False):
    _base = Path(sys.executable).parent
else:
    _base = Path(__file__).resolve().parent
if str(_base) not in sys.path:
    sys.path.insert(0, str(_base))

from cursor_chat_core import export_all_chats, get_cursor_root, import_chats, set_cursor_root

# "Cursor data" path section was removed: end users don't need to see where Cursor
# stores data internally; it's technical, can cause confusion, and doesn't help
# them complete Export/Import. The app uses the default path automatically.

EXPORT_CHATS_DIR = "chats"
EXPORT_FOLDER_PREFIX = "CursorChatExport_"

# UI design constants — single font and color set for consistent UX
FONT_FAMILY = "Segoe UI"
FONT_TITLE = (FONT_FAMILY, 14, "bold")
FONT_SECTION = (FONT_FAMILY, 11, "bold")
FONT_BODY = (FONT_FAMILY, 10)
FONT_SMALL = (FONT_FAMILY, 9)
COLOR_BG = "#f8f9fa"
COLOR_CARD = "#ffffff"
COLOR_TEXT = "#212529"
COLOR_TEXT_MUTED = "#495057"
COLOR_PRIMARY = "#0d6efd"
COLOR_PRIMARY_HOVER = "#0b5ed7"
COLOR_SUCCESS = "#198754"
COLOR_SUCCESS_HOVER = "#157347"
COLOR_WARNING = "#856404"
COLOR_DANGER = "#dc3545"
COLOR_BTN_SECONDARY_BG = "#e9ecef"
COLOR_BTN_SECONDARY_FG = COLOR_TEXT
# Tighter layout: ~50% less horizontal, ~30% less vertical blank area
PAD_X = 10
PAD_Y_SM = 2
PAD_Y_MD = 4
PAD_Y_LG = 6
CONTENT_MAX_WIDTH = 480


def do_export(target_dir: str) -> tuple[int, str]:
    """Export all chats to target_dir. Returns (count, error_msg or empty)."""
    try:
        chats = export_all_chats()
        if not chats:
            return 0, "No chats found.\n\nMake sure you have used Cursor Agent on this PC and try again."
        root = Path(target_dir)
        root.mkdir(parents=True, exist_ok=True)
        chats_dir = root / EXPORT_CHATS_DIR
        chats_dir.mkdir(exist_ok=True)
        manifest = []
        for c in chats:
            msgs = c.get("messages") or []
            manifest.append({
                "composerId": c["composerId"],
                "title": c["title"],
                "createdAt": c["createdAt"],
                "lastUpdatedAt": c["lastUpdatedAt"],
                "workspaceId": c["workspaceId"],
                "messageCount": len(msgs),
            })
            (chats_dir / f"{c['composerId']}.json").write_text(
                json.dumps(c, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        manifest_payload = {
            "version": 1,
            "exportedAt": datetime.now().isoformat(),
            "chatCount": len(chats),
            "chats": manifest,
        }
        (root / "manifest.json").write_text(
            json.dumps(manifest_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return len(chats), ""
    except Exception as e:
        return 0, str(e)


def do_import(source_dir: str) -> tuple[int, list[str]]:
    """Import from source_dir. Returns (count, list of errors)."""
    root = Path(source_dir)
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        return 0, [f"This folder is not a valid export.\nMissing: {manifest_path.name}"]
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest = raw.get("chats", raw) if isinstance(raw, dict) else raw
    except Exception as e:
        return 0, [f"Invalid manifest: {e}"]
    chats_dir = root / EXPORT_CHATS_DIR
    chats = []
    for entry in manifest:
        cid = entry.get("composerId")
        if not cid:
            continue
        path = chats_dir / f"{cid}.json"
        if not path.exists():
            continue
        try:
            chats.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    if not chats:
        return 0, ["No chat files found in the chats folder."]
    return import_chats(chats)


def open_folder(path: str) -> None:
    """Open folder in system file manager."""
    p = Path(path)
    if not p.exists():
        return
    if sys.platform == "win32":
        os.startfile(p)
    elif sys.platform == "darwin":
        subprocess.run(["open", p], check=False)
    else:
        subprocess.run(["xdg-open", p], check=False)


def _make_btn(parent, text, command, style: str, **kwargs):
    """Standardized button: 'primary' = blue, 'success' = green, 'secondary' = gray; same font/size."""
    if style == "primary":
        bg, fg, hover = COLOR_PRIMARY, "white", COLOR_PRIMARY_HOVER
    elif style == "success":
        bg, fg, hover = COLOR_SUCCESS, "white", COLOR_SUCCESS_HOVER
    else:
        bg, fg, hover = COLOR_BTN_SECONDARY_BG, COLOR_BTN_SECONDARY_FG, "#dee2e6"
    btn = tk.Button(
        parent,
        text=text,
        font=FONT_BODY,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover,
        activeforeground=fg,
        relief=tk.FLAT,
        padx=16,
        pady=6,
        cursor="hand2",
        **kwargs,
    )
    return btn


def run_ui():
    win = tk.Tk()
    win.title("Cursor Chat Transfer")
    win.configure(bg=COLOR_BG)
    # Single fixed layout: not resizable, no minimize (tool window on Windows = only close button)
    win.resizable(False, False)
    try:
        win.attributes("-toolwindow", 1)  # Windows: removes minimize/maximize, keeps close
    except Exception:
        pass
    # Fixed size to fit all content; height increased so full layout is visible (incl. Cursor path section)
    win.geometry("520x560")
    win.update_idletasks()

    main = tk.Frame(win, bg=COLOR_BG, padx=PAD_X, pady=PAD_Y_LG)
    main.pack(fill=tk.BOTH, expand=True)

    # ---------- Header (compact) ----------
    tk.Label(
        main,
        text="Cursor Chat Transfer",
        font=FONT_TITLE,
        bg=COLOR_BG,
        fg=COLOR_TEXT,
    ).pack(anchor=tk.W, pady=(0, PAD_Y_SM))
    tk.Label(
        main,
        text="Export all Agent chats from this PC → copy the folder to another PC → Import there. Chats will be exactly the same.",
        font=FONT_BODY,
        bg=COLOR_BG,
        fg=COLOR_TEXT_MUTED,
        wraplength=CONTENT_MAX_WIDTH - 20,
        justify=tk.LEFT,
    ).pack(anchor=tk.W, pady=(0, PAD_Y_LG))

    # ---------- Export card (compact) ----------
    export_card = tk.Frame(main, bg=COLOR_CARD, relief=tk.FLAT)
    export_card.pack(fill=tk.X, pady=(0, PAD_Y_MD))
    tk.Label(
        export_card,
        text="Export (this PC)",
        font=FONT_SECTION,
        bg=COLOR_CARD,
        fg=COLOR_TEXT,
    ).pack(anchor=tk.W, padx=PAD_X, pady=(PAD_Y_MD, PAD_Y_SM))
    tk.Label(
        export_card,
        text="Step 1: Choose a folder where the export will be saved.  Step 2: Click Export. A new dated folder will be created with all your chats.",
        font=FONT_BODY,
        bg=COLOR_CARD,
        fg=COLOR_TEXT_MUTED,
        wraplength=CONTENT_MAX_WIDTH - 40,
        justify=tk.LEFT,
    ).pack(anchor=tk.W, padx=PAD_X, pady=(0, PAD_Y_SM))
    export_row = tk.Frame(export_card, bg=COLOR_CARD)
    export_row.pack(fill=tk.X, padx=PAD_X, pady=PAD_Y_SM)
    export_dir_var = tk.StringVar()
    tk.Entry(
        export_row,
        textvariable=export_dir_var,
        font=FONT_BODY,
        width=36,
        relief=tk.SOLID,
        bd=1,
    ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
    _make_btn(
        export_row,
        "Browse…",
        lambda: _choose_dir(export_dir_var, "Choose folder to save export"),
        "secondary",
    ).pack(side=tk.RIGHT)
    export_progress = ttk.Progressbar(export_card, mode="indeterminate", length=220)
    export_btn = _make_btn(export_card, "Export all chats", None, "primary")
    export_btn.pack(anchor=tk.W, padx=PAD_X, pady=(PAD_Y_SM, PAD_Y_MD))
    export_status = tk.Label(
        export_card,
        text="",
        font=FONT_SMALL,
        bg=COLOR_CARD,
        fg=COLOR_TEXT_MUTED,
        wraplength=CONTENT_MAX_WIDTH - 40,
        justify=tk.LEFT,
    )
    export_status.pack(anchor=tk.W, padx=PAD_X, pady=(0, PAD_Y_MD))

    # ---------- Import card (compact) ----------
    import_card = tk.Frame(main, bg=COLOR_CARD, relief=tk.FLAT)
    import_card.pack(fill=tk.X, pady=(0, PAD_Y_MD))
    tk.Label(
        import_card,
        text="Import (this PC)",
        font=FONT_SECTION,
        bg=COLOR_CARD,
        fg=COLOR_TEXT,
    ).pack(anchor=tk.W, padx=PAD_X, pady=(PAD_Y_MD, PAD_Y_SM))
    tk.Label(
        import_card,
        text="Step 1: Close Cursor completely.  Step 2: Choose the exported folder (the one that contains manifest.json).  Step 3: Click Import, then restart Cursor.",
        font=FONT_BODY,
        bg=COLOR_CARD,
        fg=COLOR_TEXT_MUTED,
        wraplength=CONTENT_MAX_WIDTH - 40,
        justify=tk.LEFT,
    ).pack(anchor=tk.W, padx=PAD_X, pady=(0, PAD_Y_SM))
    tk.Label(
        import_card,
        text="Important: Close Cursor before importing.",
        font=FONT_SMALL,
        bg=COLOR_CARD,
        fg=COLOR_DANGER,
    ).pack(anchor=tk.W, padx=PAD_X, pady=(0, PAD_Y_SM))
    import_row = tk.Frame(import_card, bg=COLOR_CARD)
    import_row.pack(fill=tk.X, padx=PAD_X, pady=PAD_Y_SM)
    import_dir_var = tk.StringVar()
    tk.Entry(
        import_row,
        textvariable=import_dir_var,
        font=FONT_BODY,
        width=36,
        relief=tk.SOLID,
        bd=1,
    ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
    _make_btn(
        import_row,
        "Browse…",
        lambda: _choose_dir(import_dir_var, "Choose exported folder (contains manifest.json)"),
        "secondary",
    ).pack(side=tk.RIGHT)
    import_progress = ttk.Progressbar(import_card, mode="indeterminate", length=220)
    import_btn = _make_btn(import_card, "Import all chats", None, "success")
    import_btn.pack(anchor=tk.W, padx=PAD_X, pady=(PAD_Y_SM, PAD_Y_MD))
    import_status = tk.Label(
        import_card,
        text="",
        font=FONT_SMALL,
        bg=COLOR_CARD,
        fg=COLOR_TEXT_MUTED,
        wraplength=CONTENT_MAX_WIDTH - 40,
        justify=tk.LEFT,
    )
    import_status.pack(anchor=tk.W, padx=PAD_X, pady=(0, PAD_Y_MD))

    # ---------- Cursor data location (if Cursor moves data in a future update) ----------
    path_card = tk.Frame(main, bg=COLOR_CARD, relief=tk.FLAT)
    path_card.pack(fill=tk.X, pady=(PAD_Y_MD, 0))
    tk.Label(
        path_card,
        text="If export/import fails (e.g. after a Cursor update): set Cursor data folder",
        font=FONT_SMALL,
        bg=COLOR_CARD,
        fg=COLOR_TEXT_MUTED,
        wraplength=CONTENT_MAX_WIDTH - 40,
        justify=tk.LEFT,
    ).pack(anchor=tk.W, padx=PAD_X, pady=(PAD_Y_MD, PAD_Y_SM))
    cursor_path_var = tk.StringVar(value=str(get_cursor_root()))
    path_row = tk.Frame(path_card, bg=COLOR_CARD)
    path_row.pack(fill=tk.X, padx=PAD_X, pady=PAD_Y_SM)
    path_entry = tk.Entry(
        path_row,
        textvariable=cursor_path_var,
        font=FONT_SMALL,
        width=42,
        relief=tk.SOLID,
        bd=1,
    )
    path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
    def _set_custom_cursor_path():
        d = filedialog.askdirectory(title="Select Cursor data folder (contains User/globalStorage)")
        if d:
            cursor_path_var.set(d)
            set_cursor_root(d)
    def _reset_default_cursor_path():
        set_cursor_root(None)
        cursor_path_var.set(str(get_cursor_root()))
    _make_btn(path_row, "Set custom…", _set_custom_cursor_path, "secondary").pack(side=tk.RIGHT, padx=(0, 4))
    _make_btn(path_row, "Use default", _reset_default_cursor_path, "secondary").pack(side=tk.RIGHT)
    tk.Label(
        path_card,
        text="Default: Windows %APPDATA%\\Cursor  |  macOS: ~/Library/Application Support/Cursor  |  Linux: ~/.config/Cursor",
        font=(FONT_FAMILY, 8),
        bg=COLOR_CARD,
        fg=COLOR_TEXT_MUTED,
        wraplength=CONTENT_MAX_WIDTH - 40,
        justify=tk.LEFT,
    ).pack(anchor=tk.W, padx=PAD_X, pady=(0, PAD_Y_MD))

    def _choose_dir(var: tk.StringVar, title: str):
        d = filedialog.askdirectory(title=title)
        if d:
            var.set(d)

    def _apply_cursor_path():
        p = cursor_path_var.get().strip()
        if p and Path(p).exists():
            set_cursor_root(p)
        else:
            set_cursor_root(None)

    def run_export():
        _apply_cursor_path()
        d = export_dir_var.get().strip()
        if not d:
            messagebox.showwarning("Export", "Please choose a folder first.")
            return
        export_btn.config(state=tk.DISABLED)
        export_status.config(text="Exporting…", fg=COLOR_TEXT_MUTED)
        export_progress.pack(anchor=tk.W, padx=PAD_X, pady=PAD_Y_SM)
        export_progress.start(8)
        win.update()
        try:
            target = os.path.join(d, EXPORT_FOLDER_PREFIX + datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
            count, err = do_export(target)
            export_progress.stop()
            export_progress.pack_forget()
            export_btn.config(state=tk.NORMAL)
            if err:
                export_status.config(text="")
                messagebox.showerror("Export failed", err)
            else:
                export_status.config(text=f"Exported {count} chat(s).", fg=COLOR_SUCCESS)
                msg = f"Exported {count} chat(s) to:\n{target}"
                if messagebox.askyesno("Export done", msg + "\n\nOpen this folder now?"):
                    open_folder(target)
        except Exception as e:
            export_progress.stop()
            export_progress.pack_forget()
            export_btn.config(state=tk.NORMAL)
            export_status.config(text="")
            messagebox.showerror("Error", str(e))

    def run_import():
        _apply_cursor_path()
        d = import_dir_var.get().strip()
        if not d:
            messagebox.showwarning("Import", "Please choose the exported folder first.")
            return
        if not messagebox.askyesno(
            "Before you continue",
            "Is Cursor fully closed?\n\nIf not, close it now and then click Yes.",
        ):
            return
        import_btn.config(state=tk.DISABLED)
        import_status.config(text="Importing…", fg=COLOR_TEXT_MUTED)
        import_progress.pack(anchor=tk.W, padx=PAD_X, pady=PAD_Y_SM)
        import_progress.start(8)
        win.update()
        try:
            count, errors = do_import(d)
            import_progress.stop()
            import_progress.pack_forget()
            import_btn.config(state=tk.NORMAL)
            if errors:
                import_status.config(text=f"Imported {count} with some errors.", fg=COLOR_WARNING)
                messagebox.showwarning(
                    "Import finished",
                    f"Imported {count} chat(s).\n\nErrors:\n" + "\n".join(errors[:6]),
                )
            else:
                import_status.config(text=f"Imported {count} chat(s). Restart Cursor to see them.", fg=COLOR_SUCCESS)
                messagebox.showinfo(
                    "Import done",
                    f"Imported {count} chat(s).\n\nRestart Cursor to see your chats in Agent.",
                )
        except Exception as e:
            import_progress.stop()
            import_progress.pack_forget()
            import_btn.config(state=tk.NORMAL)
            import_status.config(text="")
            messagebox.showerror("Error", str(e))

    export_btn.config(command=run_export)
    import_btn.config(command=run_import)

    win.mainloop()


if __name__ == "__main__":
    run_ui()
