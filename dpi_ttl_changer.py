"""
TTL-Chaos - Automatic TTL Rotation Tool
Changes the system TTL (Time To Live) every second to bypass DPI inspection.
Must be run as Administrator.
"""

import ctypes
import sys
import os
import time
import random
import threading
import subprocess
import datetime
import json

# Check for admin privileges
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

# Re-launch as admin if not already
if not is_admin():
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, " ".join([f'"{arg}"' for arg in sys.argv]), None, 1
    )
    sys.exit(0)

# Now import customtkinter (after admin check to avoid importing twice)
try:
    import customtkinter as ctk
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "customtkinter>=5.2.0"])
    import customtkinter as ctk


# ─── Constants ────────────────────────────────────────────────────────────────
TTL_MIN = 1
TTL_MAX = 255
DEFAULT_TTL_RANGE = (64, 128)
PRESET_TTL_VALUES = {
    "Linux Default": [64],
    "Windows Default": [128],
    "Random (1-255)": list(range(1, 256)),
    "Low Range (32-64)": list(range(32, 65)),
    "Mid Range (64-128)": list(range(64, 129)),
    "High Range (128-255)": list(range(128, 256)),
    "Common OS Mix": [32, 64, 128, 255],
    "Anti-DPI Stealth": [2, 3, 4, 5, 6, 7, 8, 64, 128],
}
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ttl_log.json")


# ─── TTL Engine ───────────────────────────────────────────────────────────────
class TTLEngine:
    """Handles reading and writing TTL values on Windows."""

    @staticmethod
    def get_current_ttl():
        """Read current default TTL from the registry."""
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
                0,
                winreg.KEY_READ
            )
            try:
                value, _ = winreg.QueryValueEx(key, "DefaultTTL")
                winreg.CloseKey(key)
                return value
            except FileNotFoundError:
                winreg.CloseKey(key)
                return 128  # Windows default
        except Exception:
            return 128

    @staticmethod
    def set_ttl(ttl_value):
        """Set the default TTL in the Windows registry."""
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
                0,
                winreg.KEY_SET_VALUE
            )
            winreg.SetValueEx(key, "DefaultTTL", 0, winreg.REG_DWORD, ttl_value)
            winreg.CloseKey(key)
            return True
        except Exception as e:
            return False

    @staticmethod
    def reset_ttl():
        """Remove the DefaultTTL registry key (restores OS default)."""
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
                0,
                winreg.KEY_SET_VALUE
            )
            try:
                winreg.DeleteValue(key, "DefaultTTL")
            except FileNotFoundError:
                pass
            winreg.CloseKey(key)
            return True
        except Exception:
            return False


# ─── Color Palette ────────────────────────────────────────────────────────────
class Colors:
    BG_DARK = "#0a0a0f"
    BG_CARD = "#12121a"
    BG_CARD_HOVER = "#1a1a25"
    ACCENT_PRIMARY = "#6c5ce7"
    ACCENT_SECONDARY = "#a29bfe"
    ACCENT_GLOW = "#8b7cf7"
    SUCCESS = "#00e676"
    DANGER = "#ff5252"
    WARNING = "#ffab40"
    TEXT_PRIMARY = "#e8e8f0"
    TEXT_SECONDARY = "#8888a0"
    TEXT_DIM = "#555570"
    BORDER = "#2a2a3a"
    BORDER_ACTIVE = "#6c5ce7"


# ─── Main Application ────────────────────────────────────────────────────────
class DPIApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # ── State ──
        self.is_running = False
        self.ttl_thread = None
        self.stop_event = threading.Event()
        self.current_ttl = TTLEngine.get_current_ttl()
        self.ttl_values = list(range(64, 129))
        self.change_count = 0
        self.ttl_history = []
        self.interval = 1.0  # seconds
        self.log_data = []

        # ── Window Setup ──
        self.title("⚡ TTL-Chaos")
        self.geometry("820x700")
        self.minsize(720, 600)
        self.configure(fg_color=Colors.BG_DARK)

        # Set icon if available
        try:
            self.iconbitmap(default="")
        except:
            pass

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self._build_ui()
        self._update_ttl_display()

    # ── UI Construction ───────────────────────────────────────────────────────
    def _build_ui(self):
        # Main container with padding
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=20, pady=20)

        # ── Header ──
        self._build_header(main)

        # ── Body (two columns) ──
        body = ctk.CTkFrame(main, fg_color="transparent")
        body.pack(fill="both", expand=True, pady=(15, 0))
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)

        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self._build_control_panel(left)
        self._build_preset_panel(left)
        self._build_status_panel(right)
        self._build_log_panel(right)

        # ── Footer ──
        self._build_footer(main)

    def _build_header(self, parent):
        header = ctk.CTkFrame(parent, fg_color=Colors.BG_CARD, corner_radius=16, height=80)
        header.pack(fill="x")
        header.pack_propagate(False)

        inner = ctk.CTkFrame(header, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=20)

        title_frame = ctk.CTkFrame(inner, fg_color="transparent")
        title_frame.pack(side="left", fill="y", expand=False)

        ctk.CTkLabel(
            title_frame, text="⚡ TTL-Chaos",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=Colors.ACCENT_SECONDARY
        ).pack(anchor="w", pady=(15, 0))

        ctk.CTkLabel(
            title_frame, text="Automatic TTL rotation for DPI bypass",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=Colors.TEXT_SECONDARY
        ).pack(anchor="w")

        # Current TTL badge
        badge_frame = ctk.CTkFrame(inner, fg_color="transparent")
        badge_frame.pack(side="right", fill="y", expand=False)

        self.ttl_badge = ctk.CTkLabel(
            badge_frame,
            text=f"TTL: {self.current_ttl}",
            font=ctk.CTkFont(family="Consolas", size=28, weight="bold"),
            text_color=Colors.SUCCESS,
            width=140
        )
        self.ttl_badge.pack(anchor="e", pady=18)

    def _build_control_panel(self, parent):
        card = ctk.CTkFrame(parent, fg_color=Colors.BG_CARD, corner_radius=14)
        card.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            card, text="🎛️  Controls",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=Colors.TEXT_PRIMARY
        ).pack(anchor="w", padx=18, pady=(15, 10))

        # Interval control
        interval_frame = ctk.CTkFrame(card, fg_color="transparent")
        interval_frame.pack(fill="x", padx=18, pady=5)

        ctk.CTkLabel(
            interval_frame, text="Interval (seconds):",
            font=ctk.CTkFont(size=13),
            text_color=Colors.TEXT_SECONDARY
        ).pack(side="left")

        self.interval_var = ctk.StringVar(value="1.0")
        self.interval_entry = ctk.CTkEntry(
            interval_frame, textvariable=self.interval_var,
            width=80, height=32,
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=Colors.BG_DARK, border_color=Colors.BORDER,
            text_color=Colors.TEXT_PRIMARY
        )
        self.interval_entry.pack(side="right")

        # TTL Range
        range_frame = ctk.CTkFrame(card, fg_color="transparent")
        range_frame.pack(fill="x", padx=18, pady=5)

        ctk.CTkLabel(
            range_frame, text="TTL Range:",
            font=ctk.CTkFont(size=13),
            text_color=Colors.TEXT_SECONDARY
        ).pack(side="left")

        self.range_max_var = ctk.StringVar(value="128")
        self.range_min_var = ctk.StringVar(value="64")

        ctk.CTkEntry(
            range_frame, textvariable=self.range_max_var,
            width=60, height=32,
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=Colors.BG_DARK, border_color=Colors.BORDER,
            text_color=Colors.TEXT_PRIMARY
        ).pack(side="right")

        ctk.CTkLabel(
            range_frame, text=" – ",
            font=ctk.CTkFont(size=13), text_color=Colors.TEXT_SECONDARY
        ).pack(side="right")

        ctk.CTkEntry(
            range_frame, textvariable=self.range_min_var,
            width=60, height=32,
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=Colors.BG_DARK, border_color=Colors.BORDER,
            text_color=Colors.TEXT_PRIMARY
        ).pack(side="right")

        # Buttons
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.pack(fill="x", padx=18, pady=(10, 15))

        self.start_btn = ctk.CTkButton(
            btn_frame, text="▶  START",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=Colors.ACCENT_PRIMARY,
            hover_color=Colors.ACCENT_GLOW,
            corner_radius=10, height=42,
            command=self._toggle_engine
        )
        self.start_btn.pack(side="left", expand=True, fill="x", padx=(0, 5))

        self.reset_btn = ctk.CTkButton(
            btn_frame, text="↺  RESET",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=Colors.DANGER,
            hover_color="#ff7070",
            corner_radius=10, height=42,
            command=self._reset_ttl
        )
        self.reset_btn.pack(side="right", expand=True, fill="x", padx=(5, 0))

    def _build_preset_panel(self, parent):
        card = ctk.CTkFrame(parent, fg_color=Colors.BG_CARD, corner_radius=14)
        card.pack(fill="both", expand=True, pady=(0, 0))

        ctk.CTkLabel(
            card, text="📋  Presets",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=Colors.TEXT_PRIMARY
        ).pack(anchor="w", padx=18, pady=(15, 10))

        preset_scroll = ctk.CTkScrollableFrame(
            card, fg_color="transparent",
            scrollbar_button_color=Colors.BORDER,
            scrollbar_button_hover_color=Colors.ACCENT_PRIMARY
        )
        preset_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        for name, values in PRESET_TTL_VALUES.items():
            btn = ctk.CTkButton(
                preset_scroll, text=f"  {name}",
                font=ctk.CTkFont(size=12),
                fg_color=Colors.BG_DARK,
                hover_color=Colors.BG_CARD_HOVER,
                border_width=1, border_color=Colors.BORDER,
                corner_radius=8, height=34, anchor="w",
                command=lambda v=values, n=name: self._apply_preset(v, n)
            )
            btn.pack(fill="x", pady=2, padx=5)

    def _build_status_panel(self, parent):
        card = ctk.CTkFrame(parent, fg_color=Colors.BG_CARD, corner_radius=14)
        card.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            card, text="📊  Status",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=Colors.TEXT_PRIMARY
        ).pack(anchor="w", padx=18, pady=(15, 10))

        status_inner = ctk.CTkFrame(card, fg_color="transparent")
        status_inner.pack(fill="x", padx=18, pady=(0, 15))

        # Status indicator
        self.status_label = ctk.CTkLabel(
            status_inner, text="● STOPPED",
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold"),
            text_color=Colors.DANGER
        )
        self.status_label.pack(anchor="w", pady=3)

        self.change_count_label = ctk.CTkLabel(
            status_inner, text="Changes: 0",
            font=ctk.CTkFont(family="Consolas", size=13),
            text_color=Colors.TEXT_SECONDARY
        )
        self.change_count_label.pack(anchor="w", pady=3)

        self.range_label = ctk.CTkLabel(
            status_inner, text="Range: 64 – 128",
            font=ctk.CTkFont(family="Consolas", size=13),
            text_color=Colors.TEXT_SECONDARY
        )
        self.range_label.pack(anchor="w", pady=3)

        self.interval_label = ctk.CTkLabel(
            status_inner, text="Interval: 1.0s",
            font=ctk.CTkFont(family="Consolas", size=13),
            text_color=Colors.TEXT_SECONDARY
        )
        self.interval_label.pack(anchor="w", pady=3)

        # TTL Progress bar (visual indicator)
        self.ttl_progress = ctk.CTkProgressBar(
            status_inner,
            progress_color=Colors.ACCENT_PRIMARY,
            fg_color=Colors.BG_DARK,
            corner_radius=6, height=8
        )
        self.ttl_progress.pack(fill="x", pady=(10, 5))
        self.ttl_progress.set(self.current_ttl / 255)

        self.ttl_progress_label = ctk.CTkLabel(
            status_inner,
            text=f"{self.current_ttl} / 255",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=Colors.TEXT_DIM
        )
        self.ttl_progress_label.pack(anchor="e")

    def _build_log_panel(self, parent):
        card = ctk.CTkFrame(parent, fg_color=Colors.BG_CARD, corner_radius=14)
        card.pack(fill="both", expand=True)

        ctk.CTkLabel(
            card, text="📜  Live Log",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=Colors.TEXT_PRIMARY
        ).pack(anchor="w", padx=18, pady=(15, 10))

        self.log_textbox = ctk.CTkTextbox(
            card,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=Colors.BG_DARK,
            text_color=Colors.TEXT_SECONDARY,
            corner_radius=8,
            border_width=1,
            border_color=Colors.BORDER,
            wrap="word"
        )
        self.log_textbox.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._log("Application started. Waiting for command...")
        self._log(f"Current system TTL: {self.current_ttl}")

    def _build_footer(self, parent):
        footer = ctk.CTkFrame(parent, fg_color="transparent", height=30)
        footer.pack(fill="x", pady=(10, 0))
        footer.pack_propagate(False)

        ctk.CTkLabel(
            footer,
            text="⚠ Run as Administrator  │  Changes apply to new connections  │  Reset before closing",
            font=ctk.CTkFont(size=11),
            text_color=Colors.TEXT_DIM
        ).pack(side="left")

        ctk.CTkLabel(
            footer,
            text="v1.0",
            font=ctk.CTkFont(size=11),
            text_color=Colors.TEXT_DIM
        ).pack(side="right")

    # ── Engine Logic ──────────────────────────────────────────────────────────
    def _toggle_engine(self):
        if self.is_running:
            self._stop_engine()
        else:
            self._start_engine()

    def _start_engine(self):
        # Parse settings
        try:
            self.interval = float(self.interval_var.get())
            if self.interval < 0.1:
                self.interval = 0.1
                self.interval_var.set("0.1")
        except ValueError:
            self.interval = 1.0
            self.interval_var.set("1.0")

        try:
            ttl_min = int(self.range_min_var.get())
            ttl_max = int(self.range_max_var.get())
            ttl_min = max(TTL_MIN, min(TTL_MAX, ttl_min))
            ttl_max = max(TTL_MIN, min(TTL_MAX, ttl_max))
            if ttl_min > ttl_max:
                ttl_min, ttl_max = ttl_max, ttl_min
            self.ttl_values = list(range(ttl_min, ttl_max + 1))
            self.range_min_var.set(str(ttl_min))
            self.range_max_var.set(str(ttl_max))
        except ValueError:
            self.ttl_values = list(range(64, 129))

        self.is_running = True
        self.stop_event.clear()
        self.change_count = 0

        # Update UI
        self.start_btn.configure(text="⏸  STOP", fg_color=Colors.WARNING, hover_color="#ffc570")
        self.status_label.configure(text="● RUNNING", text_color=Colors.SUCCESS)
        self.range_label.configure(text=f"Range: {min(self.ttl_values)} – {max(self.ttl_values)}")
        self.interval_label.configure(text=f"Interval: {self.interval}s")

        # Disable inputs
        self.interval_entry.configure(state="disabled")

        self._log("━" * 40)
        self._log(f"▶ Engine STARTED")
        self._log(f"  Range: {min(self.ttl_values)} – {max(self.ttl_values)}")
        self._log(f"  Interval: {self.interval}s")
        self._log(f"  Pool size: {len(self.ttl_values)} values")
        self._log("━" * 40)

        # Start worker thread
        self.ttl_thread = threading.Thread(target=self._ttl_worker, daemon=True)
        self.ttl_thread.start()

    def _stop_engine(self):
        self.is_running = False
        self.stop_event.set()

        self.start_btn.configure(text="▶  START", fg_color=Colors.ACCENT_PRIMARY, hover_color=Colors.ACCENT_GLOW)
        self.status_label.configure(text="● STOPPED", text_color=Colors.DANGER)
        self.interval_entry.configure(state="normal")

        self._log("━" * 40)
        self._log(f"⏸ Engine STOPPED  (Total changes: {self.change_count})")
        self._log("━" * 40)

    def _ttl_worker(self):
        """Background thread that changes TTL at the configured interval."""
        while not self.stop_event.is_set():
            new_ttl = random.choice(self.ttl_values)

            success = TTLEngine.set_ttl(new_ttl)

            if success:
                self.current_ttl = new_ttl
                self.change_count += 1
                timestamp = datetime.datetime.now().strftime("%H:%M:%S")

                # Update UI from thread (schedule on main thread)
                self.after(0, self._update_ttl_display)
                self.after(0, lambda t=timestamp, ttl=new_ttl, c=self.change_count:
                    self._log(f"[{t}]  #{c:04d}  TTL → {ttl:3d}  ✓"))

                # Save to log data
                self.log_data.append({
                    "time": timestamp,
                    "ttl": new_ttl,
                    "count": self.change_count
                })
            else:
                self.after(0, lambda: self._log("  ✗ Failed to set TTL (permission error?)"))

            # Wait for interval or stop signal
            self.stop_event.wait(self.interval)

    def _update_ttl_display(self):
        """Update all TTL-related display elements."""
        self.ttl_badge.configure(text=f"TTL: {self.current_ttl}")
        self.change_count_label.configure(text=f"Changes: {self.change_count}")
        self.ttl_progress.set(self.current_ttl / 255)
        self.ttl_progress_label.configure(text=f"{self.current_ttl} / 255")

    def _apply_preset(self, values, name):
        """Apply a preset TTL configuration."""
        if len(values) > 1:
            self.range_min_var.set(str(min(values)))
            self.range_max_var.set(str(max(values)))
        else:
            self.range_min_var.set(str(values[0]))
            self.range_max_var.set(str(values[0]))

        self.ttl_values = values
        self._log(f"📋 Preset applied: {name}  ({len(values)} values)")

        if self.is_running:
            self.range_label.configure(text=f"Range: {min(values)} – {max(values)}")

    def _reset_ttl(self):
        """Reset TTL to system default."""
        if self.is_running:
            self._stop_engine()

        success = TTLEngine.reset_ttl()
        if success:
            self.current_ttl = 128
            self._update_ttl_display()
            self._log("↺ TTL reset to system default (128)")
        else:
            self._log("✗ Failed to reset TTL")

    def _log(self, message):
        """Append a message to the log textbox."""
        self.log_textbox.insert("end", message + "\n")
        self.log_textbox.see("end")

    def _save_log(self):
        """Save log data to file."""
        try:
            with open(LOG_FILE, "w") as f:
                json.dump(self.log_data, f, indent=2)
        except:
            pass

    def on_closing(self):
        """Handle window close."""
        if self.is_running:
            self._stop_engine()
        # Reset TTL on exit
        TTLEngine.reset_ttl()
        self._save_log()
        self.destroy()


# ─── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = DPIApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
