"""THE EYE — Dark-Villain Desktop GUI for Online & Offline Multilingual OCR and Image Description.

Double-click `Start_The_Eye.bat` (or `the_eye.pyw`) to open THE EYE:
- READ mode     : Extract words, numbers, and symbols in Arabic, English, and Latin scripts.
- DESCRIBE mode : Detailed scene overview, exact object counts, colors, lighting, and visible text.
- Engine modes  : Auto (Online -> seamless Offline fallback), Online (Gemini Vision), or Offline (100% Local).
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from PIL import Image, ImageTk

from eye_engine import (
    EyeResult,
    READ_LANGUAGE_PROFILES,
    SUPPORTED_EXTENSIONS,
    TheEyeEngine,
    export_results_csv,
    export_results_txt,
    get_api_key,
    list_images_in_folder,
    load_image_safe,
    save_api_key,
)

# Dark-Obsidian & Crimson-Eye Villain Palette
BG_DARK = "#0c0d12"        # deep obsidian
BG_PANEL = "#151722"       # lair card
BG_INPUT = "#1d2030"       # dark slate surface
BORDER_SUBTLE = "#2b2f45"
TEXT_PRIMARY = "#f1f3f8"
TEXT_MUTED = "#9aa0b8"
CRIMSON = "#e63946"        # THE EYE primary crimson
CRIMSON_HOVER = "#c92a37"
AMBER = "#f4a261"          # accent amber
EMERALD = "#2a9d8f"        # success / ready
STEEL = "#3d5a80"          # secondary button

ENGINE_LABELS = {
    "⚡ Auto (Online → Offline)": "auto",
    "🌐 Online (Gemini Vision)": "online",
    "🔌 Offline (100% Local)": "offline",
}

DESCRIBE_LANGUAGES = ["English", "Arabic"]


class TheEyeApp:
    """Thread-safe Tkinter desktop GUI for THE EYE."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("👁️ THE EYE — All-Seeing OCR & Vision Analyzer")
        self.root.geometry("1080x720")
        self.root.minsize(920, 620)
        self.root.configure(bg=BG_DARK)

        self.engine = TheEyeEngine()
        self.ui_queue: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self.worker_thread: threading.Thread | None = None
        self.busy = False

        self.selected_paths: list[Path] = []
        self.results: list[EyeResult] = []
        self._preview_photo: ImageTk.PhotoImage | None = None

        self._build_styles()
        self._build_ui()
        self._refresh_key_badge()
        self.root.after(100, self._poll_queue)

    def _build_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Eye.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_PANEL,
            foreground=TEXT_PRIMARY,
            arrowcolor=CRIMSON,
            bordercolor=BORDER_SUBTLE,
        )
        style.configure(
            "Eye.Horizontal.TProgressbar",
            troughcolor=BG_INPUT,
            background=CRIMSON,
            bordercolor=BG_PANEL,
        )

    def _build_ui(self) -> None:
        # ---- Top Header ----
        header = tk.Frame(self.root, bg=BG_DARK, pady=12, padx=18)
        header.pack(fill=tk.X)

        title_box = tk.Frame(header, bg=BG_DARK)
        title_box.pack(side=tk.LEFT)

        tk.Label(
            title_box,
            text="👁️ THE EYE",
            font=("Segoe UI", 22, "bold"),
            fg=CRIMSON,
            bg=BG_DARK,
        ).pack(anchor="w")

        tk.Label(
            title_box,
            text="“Nothing escapes THE EYE — every word, every number, every shadow.”",
            font=("Segoe UI", 9, "italic"),
            fg=TEXT_MUTED,
            bg=BG_DARK,
        ).pack(anchor="w")

        # Top-right utility buttons (API Key + Offline Model Cache)
        top_actions = tk.Frame(header, bg=BG_DARK)
        top_actions.pack(side=tk.RIGHT)

        self.key_badge = tk.Label(
            top_actions,
            text="🔌 Offline Ready",
            font=("Segoe UI", 9, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_INPUT,
            padx=10,
            pady=5,
        )
        self.key_badge.pack(side=tk.LEFT, padx=(0, 8))

        self._make_btn(
            top_actions,
            "🔑 API Key",
            STEEL,
            "#2f4866",
            self._open_api_key_dialog,
            padx=10,
            pady=5,
        ).pack(side=tk.LEFT, padx=4)

        self.offline_prep_btn = self._make_btn(
            top_actions,
            "📦 Download Offline Models",
            "#5a3d7a",
            "#462e61",
            self._start_prepare_offline,
            padx=10,
            pady=5,
        )
        self.offline_prep_btn.pack(side=tk.LEFT, padx=(4, 0))

        # ---- Controls Bar ----
        controls = tk.Frame(self.root, bg=BG_PANEL, padx=16, pady=12, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        controls.pack(fill=tk.X, padx=18, pady=(0, 10))

        # Mode toggle (READ vs DESCRIBE)
        self.task_var = tk.StringVar(value="read")
        mode_box = tk.Frame(controls, bg=BG_PANEL)
        mode_box.pack(side=tk.LEFT, padx=(0, 16))

        tk.Label(mode_box, text="MODE:", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_PANEL).pack(side=tk.LEFT, padx=(0, 6))

        self.read_radio = tk.Radiobutton(
            mode_box,
            text="📖 READ (Extract Text)",
            variable=self.task_var,
            value="read",
            command=self._on_task_change,
            indicatoron=False,
            selectcolor=CRIMSON,
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            activebackground=CRIMSON_HOVER,
            activeforeground="white",
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.read_radio.pack(side=tk.LEFT, padx=(0, 6))

        self.describe_radio = tk.Radiobutton(
            mode_box,
            text="🔎 DESCRIBE (Analyze Scene)",
            variable=self.task_var,
            value="describe",
            command=self._on_task_change,
            indicatoron=False,
            selectcolor=CRIMSON,
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            activebackground=CRIMSON_HOVER,
            activeforeground="white",
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.describe_radio.pack(side=tk.LEFT)

        # Engine selector (Auto / Online / Offline)
        eng_box = tk.Frame(controls, bg=BG_PANEL)
        eng_box.pack(side=tk.LEFT, padx=(0, 14))
        tk.Label(eng_box, text="ENGINE:", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_PANEL).pack(side=tk.LEFT, padx=(0, 6))
        self.engine_var = tk.StringVar(value="⚡ Auto (Online → Offline)")
        self.engine_combo = ttk.Combobox(
            eng_box,
            textvariable=self.engine_var,
            values=list(ENGINE_LABELS.keys()),
            width=24,
            state="readonly",
            style="Eye.TCombobox",
            font=("Segoe UI", 9),
        )
        self.engine_combo.pack(side=tk.LEFT)

        # Language selector
        lang_box = tk.Frame(controls, bg=BG_PANEL)
        lang_box.pack(side=tk.LEFT)
        tk.Label(lang_box, text="LANGUAGE:", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_PANEL).pack(side=tk.LEFT, padx=(0, 6))
        self.lang_var = tk.StringVar(value="Auto (Arabic + English)")
        self.lang_combo = ttk.Combobox(
            lang_box,
            textvariable=self.lang_var,
            values=list(READ_LANGUAGE_PROFILES.keys()),
            width=26,
            state="readonly",
            style="Eye.TCombobox",
            font=("Segoe UI", 9),
        )
        self.lang_combo.pack(side=tk.LEFT)

        # ---- Main Split Content (Left: Image Preview & Picker | Right: Output) ----
        body = tk.Frame(self.root, bg=BG_DARK)
        body.pack(fill=tk.BOTH, expand=True, padx=18, pady=(0, 8))

        # Left Panel
        left = tk.Frame(body, bg=BG_PANEL, width=360, padx=12, pady=12, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))
        left.pack_propagate(False)

        pick_row = tk.Frame(left, bg=BG_PANEL)
        pick_row.pack(fill=tk.X, pady=(0, 10))

        self._make_btn(pick_row, "🖼️ Open Image", STEEL, "#2f4866", self._pick_image, padx=10, pady=7).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        self._make_btn(pick_row, "📁 Open Folder", STEEL, "#2f4866", self._pick_folder, padx=10, pady=7).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 0))

        self.file_label_var = tk.StringVar(value="No image selected yet.")
        tk.Label(
            left,
            textvariable=self.file_label_var,
            font=("Segoe UI", 9),
            fg=TEXT_MUTED,
            bg=BG_PANEL,
            wraplength=325,
            justify=tk.LEFT,
        ).pack(fill=tk.X, pady=(0, 8))

        preview_frame = tk.Frame(left, bg=BG_INPUT, height=310, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        preview_frame.pack_propagate(False)

        self.preview_label = tk.Label(
            preview_frame,
            text="👁️\n\nSelect an image or folder\n(PNG, JPG, WEBP, BMP, TIFF)",
            font=("Segoe UI", 10),
            fg=TEXT_MUTED,
            bg=BG_INPUT,
            justify=tk.CENTER,
        )
        self.preview_label.pack(fill=tk.BOTH, expand=True)

        self.run_btn = self._make_btn(
            left,
            "👁️ ANALYZE WITH THE EYE",
            CRIMSON,
            CRIMSON_HOVER,
            self._start_analysis,
            padx=14,
            pady=11,
            font=("Segoe UI", 11, "bold"),
        )
        self.run_btn.pack(fill=tk.X)

        # Right Panel (Output & Export)
        right = tk.Frame(body, bg=BG_PANEL, padx=12, pady=12, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        out_head = tk.Frame(right, bg=BG_PANEL)
        out_head.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            out_head,
            text="📜 Extracted Intelligence",
            font=("Segoe UI", 12, "bold"),
            fg=AMBER,
            bg=BG_PANEL,
        ).pack(side=tk.LEFT)

        self.engine_used_var = tk.StringVar(value="")
        tk.Label(
            out_head,
            textvariable=self.engine_used_var,
            font=("Segoe UI", 9, "italic"),
            fg=TEXT_MUTED,
            bg=BG_PANEL,
        ).pack(side=tk.RIGHT)

        text_wrap = tk.Frame(right, bg=BG_INPUT)
        text_wrap.pack(fill=tk.BOTH, expand=True)

        yscroll = ttk.Scrollbar(text_wrap)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.output_text = tk.Text(
            text_wrap,
            wrap=tk.WORD,
            font=("Segoe UI", 11),
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            insertbackground=CRIMSON,
            relief=tk.FLAT,
            padx=12,
            pady=10,
            yscrollcommand=yscroll.set,
        )
        self.output_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        yscroll.config(command=self.output_text.yview)

        export_row = tk.Frame(right, bg=BG_PANEL, pady=8)
        export_row.pack(fill=tk.X)

        self._make_btn(export_row, "📋 Copy", EMERALD, "#21867a", self._copy_output, padx=12, pady=6).pack(side=tk.LEFT, padx=(0, 6))
        self._make_btn(export_row, "💾 Export TXT", STEEL, "#2f4866", self._export_txt, padx=12, pady=6).pack(side=tk.LEFT, padx=6)
        self._make_btn(export_row, "📊 Export CSV", STEEL, "#2f4866", self._export_csv, padx=12, pady=6).pack(side=tk.LEFT, padx=6)
        self._make_btn(export_row, "🗑️ Clear", "#4a4e69", "#373a50", self._clear_output, padx=12, pady=6).pack(side=tk.RIGHT)

        # ---- Bottom Status & Progress Bar ----
        footer = tk.Frame(self.root, bg=BG_DARK, padx=18, pady=8)
        footer.pack(fill=tk.X)

        self.status_var = tk.StringVar(value="👁️ Ready — Pick an image and choose READ or DESCRIBE.")
        tk.Label(
            footer,
            textvariable=self.status_var,
            font=("Segoe UI", 9),
            fg=TEXT_MUTED,
            bg=BG_DARK,
        ).pack(side=tk.LEFT)

        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=180, style="Eye.Horizontal.TProgressbar")
        self.progress.pack(side=tk.RIGHT)

    @staticmethod
    def _make_btn(parent, text, bg, active_bg, command, padx=10, pady=6, font=("Segoe UI", 9, "bold")):
        return tk.Button(
            parent,
            text=text,
            bg=bg,
            activebackground=active_bg,
            fg="white",
            activeforeground="white",
            font=font,
            relief=tk.FLAT,
            padx=padx,
            pady=pady,
            cursor="hand2",
            command=command,
        )

    def _refresh_key_badge(self) -> None:
        if get_api_key():
            self.key_badge.config(text="🌐 Online Key Ready", bg=EMERALD)
        else:
            self.key_badge.config(text="🔌 Offline Mode (No Key)", bg="#5a4a2b")

    def _on_task_change(self) -> None:
        if self.task_var.get() == "read":
            vals = list(READ_LANGUAGE_PROFILES.keys())
            self.lang_combo.config(values=vals)
            if self.lang_var.get() not in vals:
                self.lang_var.set(vals[0])
        else:
            self.lang_combo.config(values=DESCRIBE_LANGUAGES)
            if self.lang_var.get() not in DESCRIBE_LANGUAGES:
                self.lang_var.set("English")

    def _pick_image(self) -> None:
        ext_pattern = " ".join(f"*{e}" for e in sorted(SUPPORTED_EXTENSIONS))
        chosen = filedialog.askopenfilename(
            title="Select an Image for THE EYE",
            filetypes=[("Image Files", ext_pattern), ("All Files", "*.*")],
        )
        if not chosen:
            return
        path = Path(chosen)
        self.selected_paths = [path]
        self.file_label_var.set(f"Selected: {path.name}")
        self._show_preview(path)
        self.status_var.set(f"Loaded {path.name} — click ANALYZE WITH THE EYE.")

    def _pick_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select a Folder of Images for Batch Scan")
        if not folder:
            return
        imgs = list_images_in_folder(folder)
        if not imgs:
            messagebox.showwarning("THE EYE", "No supported image files found in that folder.")
            return
        self.selected_paths = imgs
        self.file_label_var.set(f"Batch folder: {Path(folder).name} ({len(imgs)} images)")
        self._show_preview(imgs[0])
        self.status_var.set(f"Loaded {len(imgs)} images — click ANALYZE WITH THE EYE.")

    def _show_preview(self, path: Path) -> None:
        try:
            img = load_image_safe(path)
            img.thumbnail((320, 290))
            self._preview_photo = ImageTk.PhotoImage(img)
            self.preview_label.config(image=self._preview_photo, text="")
        except Exception as exc:
            self._preview_photo = None
            self.preview_label.config(image="", text=f"Preview unavailable:\n{exc}")

    def _set_busy(self, busy: bool, status_msg: str = "") -> None:
        self.busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        self.run_btn.config(state=state)
        self.offline_prep_btn.config(state=state)
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()
        if status_msg:
            self.status_var.set(status_msg)

    def _start_analysis(self) -> None:
        if self.busy:
            return
        if not self.selected_paths:
            messagebox.showinfo("THE EYE", "Please open an image or folder first!")
            return

        task = self.task_var.get()
        engine_mode = ENGINE_LABELS[self.engine_var.get()]
        language = self.lang_var.get()
        paths = list(self.selected_paths)

        self._set_busy(True, f"👁️ Analyzing {len(paths)} image(s)...")
        self.output_text.delete("1.0", tk.END)
        self.results.clear()

        def _worker():
            batch_results: list[EyeResult] = []
            try:
                for idx, path in enumerate(paths, start=1):
                    self.ui_queue.put(("status", f"👁️ [{idx}/{len(paths)}] Processing {path.name}..."))
                    res = self.engine.analyze(
                        image_path=path,
                        task=task,
                        engine=engine_mode,
                        language=language,
                        progress_cb=lambda msg, i=idx, n=len(paths): self.ui_queue.put(("status", f"👁️ [{i}/{n}] {msg}")),
                    )
                    batch_results.append(res)
                self.ui_queue.put(("done", batch_results))
            except Exception as exc:
                self.ui_queue.put(("error", str(exc)))

        self.worker_thread = threading.Thread(target=_worker, daemon=True)
        self.worker_thread.start()

    def _start_prepare_offline(self) -> None:
        if self.busy:
            return
        ok = messagebox.askyesno(
            "Download Offline Models",
            "THE EYE will download and cache local AI models (EasyOCR Arabic+English, BLIP captioning, and DETR object counting) "
            "so both READ and DESCRIBE work 100% offline with zero internet.\n\n"
            "This happens once (~1.5 GB total) and requires internet right now. Continue?",
        )
        if not ok:
            return
        self._set_busy(True, "📦 Downloading offline models (one-time setup)...")

        def _worker():
            try:
                log = self.engine.prepare_offline_models(
                    progress_cb=lambda msg: self.ui_queue.put(("status", f"📦 {msg}"))
                )
                self.ui_queue.put(("offline_ready", log))
            except Exception as exc:
                self.ui_queue.put(("error", f"Offline model download failed: {exc}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                if kind == "status":
                    self.status_var.set(str(payload))
                elif kind == "done":
                    self.results = list(payload)  # type: ignore[arg-type]
                    self._render_results(self.results)
                    self._set_busy(False, f"✅ Completed {len(self.results)} image(s).")
                elif kind == "offline_ready":
                    self._set_busy(False, "✅ Offline models downloaded and cached! THE EYE is ready for 100% offline use.")
                    messagebox.showinfo("THE EYE — Offline Ready", "All offline models are cached!\n\n" + "\n".join(payload))  # type: ignore[arg-type]
                elif kind == "error":
                    self._set_busy(False, f"⚠️ Error: {payload}")
                    messagebox.showerror("THE EYE Error", str(payload))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _render_results(self, results: list[EyeResult]) -> None:
        self.output_text.delete("1.0", tk.END)
        if not results:
            return
        self.engine_used_var.set(f"Engine: {results[-1].engine_used}")

        for idx, res in enumerate(results):
            if len(results) > 1:
                self.output_text.insert(tk.END, f"═══ [{idx + 1}/{len(results)}] {Path(res.image_path).name} ═══\n")
            if res.warnings:
                for w in res.warnings:
                    self.output_text.insert(tk.END, f"ℹ️ {w}\n")
                self.output_text.insert(tk.END, "\n")
            self.output_text.insert(tk.END, res.text.strip() + "\n")
            if len(results) > 1:
                self.output_text.insert(tk.END, "\n" + ("─" * 52) + "\n\n")

    def _copy_output(self) -> None:
        content = self.output_text.get("1.0", tk.END).strip()
        if not content:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.status_var.set("📋 Copied output to clipboard!")

    def _export_txt(self) -> None:
        if not self.results:
            messagebox.showinfo("THE EYE", "Analyze an image first before exporting.")
            return
        dest = filedialog.asksaveasfilename(
            title="Export Results as TXT / Markdown",
            defaultextension=".txt",
            initialfile=f"the_eye_{datetime.now():%Y%m%d_%H%M%S}.txt",
            filetypes=[("Text Files", "*.txt"), ("Markdown Files", "*.md"), ("All Files", "*.*")],
        )
        if dest:
            export_results_txt(self.results, dest)
            self.status_var.set(f"💾 Exported to {Path(dest).name}")

    def _export_csv(self) -> None:
        if not self.results:
            messagebox.showinfo("THE EYE", "Analyze an image first before exporting.")
            return
        dest = filedialog.asksaveasfilename(
            title="Export Results as Excel-Friendly CSV",
            defaultextension=".csv",
            initialfile=f"the_eye_{datetime.now():%Y%m%d_%H%M%S}.csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
        )
        if dest:
            export_results_csv(self.results, dest)
            self.status_var.set(f"📊 Exported CSV to {Path(dest).name}")

    def _clear_output(self) -> None:
        self.output_text.delete("1.0", tk.END)
        self.results.clear()
        self.engine_used_var.set("")
        self.status_var.set("🧹 Output cleared.")

    def _open_api_key_dialog(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("🔑 THE EYE — Online Gemini API Key Setup")
        win.geometry("480x240")
        win.configure(bg=BG_PANEL)
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win,
            text="Optional: Google Gemini API Key (Online Mode)",
            font=("Segoe UI", 12, "bold"),
            fg=AMBER,
            bg=BG_PANEL,
        ).pack(pady=(14, 4))

        tk.Label(
            win,
            text="Online mode uses Google Gemini Vision for ultra-accurate Arabic/English OCR\n"
                 "and rich scene descriptions. Leave empty to stay 100% Offline!",
            font=("Segoe UI", 9),
            fg=TEXT_MUTED,
            bg=BG_PANEL,
            justify=tk.CENTER,
        ).pack(pady=(0, 10))

        key_var = tk.StringVar(value=get_api_key())
        entry = tk.Entry(win, textvariable=key_var, width=52, show="•", bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=CRIMSON, relief=tk.FLAT, font=("Segoe UI", 10))
        entry.pack(pady=6, ipady=5)

        link = tk.Label(
            win,
            text="🌐 Get a free Gemini API key from Google AI Studio",
            font=("Segoe UI", 9, "underline"),
            fg="#6ec1e4",
            bg=BG_PANEL,
            cursor="hand2",
        )
        link.pack(pady=(2, 12))
        link.bind("<Button-1>", lambda _e: webbrowser.open("https://aistudio.google.com/apikey"))

        btn_row = tk.Frame(win, bg=BG_PANEL)
        btn_row.pack()

        def _save():
            save_api_key(key_var.get())
            self._refresh_key_badge()
            win.destroy()
            self.status_var.set("🔑 API key settings updated.")

        self._make_btn(btn_row, "💾 Save Key", EMERALD, "#21867a", _save, padx=16, pady=6).pack(side=tk.LEFT, padx=6)
        self._make_btn(btn_row, "Cancel", "#4a4e69", "#373a50", win.destroy, padx=14, pady=6).pack(side=tk.LEFT, padx=6)


def main() -> None:
    root = tk.Tk()
    TheEyeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
