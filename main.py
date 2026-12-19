# -*- coding: utf-8 -*-
import os
import ctypes
if os.name == "nt":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "gtav.warden.app.1"
        )
    except (AttributeError, OSError):
        pass

import subprocess
import shutil
import sys
import threading
import re
import webbrowser
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageTk
from tkinter import filedialog, messagebox, simpledialog

from config_manager import APP_VERSION, ConfigManager
from translations import get_essential_guide, get_text
from isolator import WhitelistIsolator, is_game_running
from forensics import DeepCrashAnalyzer
from quarantine_manager import QuarantineManager
from watcher import ProcessWatcher, set_high_process_priority


LANGUAGE_CODES = {
    "English": "en",
    "العربية": "ar",
    "Русский": "ru",
    "Español": "es",
    "Português": "pt",
    "Français": "fr",
    "हिन्दी": "hi",
}

AI_MODELS = {
    "Google Gemini": ["gemini-3.5-flash-lite", "gemini-2.5-pro", "gemini-2.5-flash"],
    "Groq": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"],
    "OpenAI": ["gpt-4o-mini", "gpt-4o", "o3-mini"],
    "OpenRouter": [
        "deepseek/deepseek-chat",
        "anthropic/claude-3.5-sonnet",
        "meta-llama/llama-3.3-70b-instruct",
    ],
}

MAC_LIGHT_BG = "#F2F2F7"
MAC_DARK_BG = "#161618"
MAC_LIGHT_CARD = "#FFFFFF"
MAC_DARK_CARD = "#222225"
MAC_LIGHT_BORDER = "#E5E5EA"
MAC_DARK_BORDER = "#48484A"
MAC_BLUE = "#0A84FF"
MAC_GREEN = "#30D158"
MAC_PURPLE = "#5E5CE6"
MAC_RED = "#FF453A"
MAC_PRESSED_BLUE = "#0066CC"
MAC_PRESSED_GREEN = "#248A3D"
MAC_PRESSED_PURPLE = "#3A36A8"
MAC_PRESSED_RED = "#C72C20"


def resource_path(relative_path):
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(__file__))
    return os.path.join(base_path, relative_path)


def apply_app_icon(window) -> None:
    icon_path = resource_path("app_icon.ico")
    try:
        window.iconbitmap(icon_path)
        window.wm_iconbitmap(icon_path)
    except (OSError, AttributeError, TypeError) as exc:
        print(f"Unable to apply application icon: {exc}")


class GTAVModShieldApp(ctk.CTk):
    def __init__(self):
        set_high_process_priority()
        super().__init__()
        self.config_mgr = ConfigManager()
        self.isolator = WhitelistIsolator(self.config_mgr)
        self.quarantine_mgr = QuarantineManager(self.config_mgr)
        self.lang = self.config_mgr.get_language()
        self.theme = self.config_mgr.get_theme()
        self.blur = self.config_mgr.get_blur()
        self.rgb_enabled = self.config_mgr.get_rgb()
        self.edition = self.config_mgr.get_active_edition()
        self.last_forensics_report = None
        self._mod_snapshot = {}
        self._rgb_running = self.rgb_enabled
        self._rgb_index = 0
        self._button_original_border_widths = {}
        self._status_pulse_running = True
        self._status_dot_phase = 0
        self._tab_names = {
            "Dashboard": "Dashboard",
            "Crash Analyzer": "Crash Analyzer",
            "Quarantine": "Quarantine",
            "5mod Watchlist": "5mod Watchlist",
            "Settings": "Settings",
        }

        ctk.set_appearance_mode(self.theme)
        ctk.set_default_color_theme("blue")
        self.configure(fg_color=(MAC_LIGHT_BG, MAC_DARK_BG))
        self.geometry("1120x760")
        self.minsize(980, 680)

        active_cfg = self.config_mgr.get_edition_config(self.edition)
        game_path = active_cfg.get("game_path", "")
        if game_path and self.config_mgr.is_app_inside_game_path(game_path):
            messagebox.showerror("Security Error", get_text("app_in_game_folder_err", self.lang))
            sys.exit(1)

        self.watcher = ProcessWatcher(
            self.config_mgr.get_game_exe(self.edition),
            self.on_crash_or_kill_detected,
        )
        self._build_ui()
        self.bind_all("<MouseWheel>", self._on_global_mousewheel)
        self._bind_all_apple_buttons()
        self._update_ui_texts()
        self.after(500, self._auto_capture_clean_fingerprint)
        self._pulse_status_dot()
        if self.rgb_enabled:
            self._start_rgb_border_animation()
        self.after(200, lambda: apply_app_icon(self))
        self.after(200, self._apply_blur)
        self._mod_snapshot = self.isolator.live_mod_snapshot(self.edition)
        self.after(3000, self._live_mod_check)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        self.header = ctk.CTkFrame(
            self,
            bg_color="transparent",
            corner_radius=20,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        self.header.pack(fill="x", padx=20, pady=(8, 8))

        title_box = ctk.CTkFrame(
            self.header, bg_color="transparent", fg_color="transparent"
        )
        title_box.pack(side="left", fill="x", expand=True, padx=18, pady=8)
        self.title_label = ctk.CTkLabel(
            title_box, text="", font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold")
        )
        self.title_label.pack(anchor="w")
        self.subtitle_label = ctk.CTkLabel(
            title_box, text="", font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.subtitle_label.pack(anchor="w", pady=(4, 0))

        controls = ctk.CTkFrame(
            self.header, bg_color="transparent", fg_color="transparent"
        )
        controls.pack(side="right", padx=18, pady=12)

        icon_image = Image.open(resource_path("app_icon.ico")).convert("RGBA")
        self.app_icon_image = ctk.CTkImage(
            light_image=icon_image,
            dark_image=icon_image,
            size=(40, 40),
        )
        self.icon_btn = ctk.CTkButton(
            controls,
            bg_color="transparent",
            text="",
            image=self.app_icon_image,
            command=self.show_icon_info,
            width=44,
            height=34,
            fg_color="transparent",
            hover_color=MAC_BLUE,
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
            corner_radius=14,
        )
        self.icon_btn.pack(side="left", padx=(0, 10))
        self._set_taskbar_icon(icon_image)

        self.edition_segmented = ctk.CTkSegmentedButton(
            controls,
            bg_color="transparent",
            values=["legacy", "enhanced"],
            command=self.on_edition_changed,
            height=36,
            corner_radius=14,
            selected_color=MAC_BLUE,
            selected_hover_color=MAC_PRESSED_BLUE,
            unselected_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            unselected_hover_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
            border_width=1,
        )
        self.edition_segmented.set(self.edition)
        self.edition_segmented.pack(side="left", padx=(0, 10))

        self.lang_var = ctk.StringVar(value=self._language_name(self.lang))
        self.language_menu = ctk.CTkOptionMenu(
            controls,
            bg_color="transparent",
            values=list(LANGUAGE_CODES.keys()),
            variable=self.lang_var,
            command=self.on_language_changed,
            width=150,
            height=36,
            corner_radius=14,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            button_color=MAC_BLUE,
            button_hover_color=MAC_PRESSED_BLUE,
            dropdown_fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            dropdown_hover_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        self.language_menu.pack(side="left", padx=(0, 10))

        self.theme_btn = ctk.CTkButton(
            controls,
            bg_color="transparent",
            text="",
            command=self.toggle_theme,
            width=118,
            height=36,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
            border_width=0,
        )
        self.theme_btn.pack(side="left", padx=(0, 10))

        self.rgb_btn = ctk.CTkButton(
            controls,
            bg_color="transparent",
            text="",
            command=self.toggle_rgb,
            width=118,
            height=36,
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
            border_width=0,
        )
        self.rgb_btn.pack(side="left", padx=(10, 0))

        quick_bar = ctk.CTkFrame(
            self.header, fg_color="transparent", bg_color="transparent"
        )
        quick_bar.pack(fill="x", padx=18, pady=(0, 10))
        self.top_fingerprint_btn = ctk.CTkButton(
            quick_bar, text="", command=self.on_save_whitelist, height=34,
            corner_radius=12, fg_color=MAC_BLUE, hover_color=MAC_PRESSED_BLUE,
        )
        self.top_fingerprint_btn.pack(side="left", padx=(0, 8))
        self.top_fingerprint_status = ctk.CTkLabel(
            quick_bar, text="", font=ctk.CTkFont(size=12, weight="bold")
        )
        self.top_fingerprint_status.pack(side="left", padx=(0, 18))
        self.top_battleye_status = ctk.CTkLabel(
            quick_bar,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#F5A623",
        )
        self.top_battleye_status.pack(side="left")

        self.dynamic_nav_frame = ctk.CTkFrame(
            self,
            bg_color="transparent",
            fg_color="#0A0A0C",
            corner_radius=24,
            border_width=1,
            border_color="#2C2C2E",
        )
        self.dynamic_nav_frame.pack(anchor="n", pady=(0, 12))
        self.dynamic_nav_segmented = ctk.CTkSegmentedButton(
            self.dynamic_nav_frame,
            bg_color="transparent",
            values=["Dashboard", "Crash Analyzer", "Quarantine", "5mod Watchlist", "Settings"],
            command=self.on_dynamic_nav_changed,
            height=38,
            corner_radius=18,
            fg_color="#0A0A0C",
            selected_color=MAC_BLUE,
            selected_hover_color=MAC_PRESSED_BLUE,
            unselected_color="#0A0A0C",
            unselected_hover_color="#2C2C2E",
            text_color="#FFFFFF",
            text_color_disabled="#A1A1A6",
            border_width=0,
        )
        self.dynamic_nav_segmented.set(get_text("tab_dashboard", self.lang))
        self.dynamic_nav_segmented.pack(padx=8, pady=8)
        self._dynamic_nav_lookup = {
            get_text("tab_dashboard", self.lang): "Dashboard",
            get_text("tab_forensics", self.lang): "Crash Analyzer",
            get_text("tab_quarantine", self.lang): "Quarantine",
            get_text("tab_watchlist", self.lang): "5mod Watchlist",
            "متابعة تحديثات 5mod": "5mod Watchlist",
            get_text("tab_settings", self.lang): "Settings",
        }

        self.tabview = ctk.CTkTabview(
            self,
            bg_color="transparent",
            corner_radius=18,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            segmented_button_fg_color=(MAC_LIGHT_BG, MAC_DARK_BG),
            segmented_button_selected_color=MAC_BLUE,
            segmented_button_selected_hover_color=MAC_PRESSED_BLUE,
            segmented_button_unselected_color=(MAC_LIGHT_BG, MAC_DARK_BG),
            segmented_button_unselected_hover_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
            command=self._on_tab_changed,
        )
        self.tabview.pack(fill="both", expand=True, padx=20, pady=(0, 8))
        self.tab_dashboard = self.tabview.add("Dashboard")
        self.tab_forensics = self.tabview.add("Crash Analyzer")
        self.tab_quarantine = self.tabview.add("Quarantine")
        self.tab_watchlist = self.tabview.add("5mod Watchlist")
        self.tab_settings = self.tabview.add("Settings")
        self.tabview._segmented_button.grid_forget()

        self._build_dashboard_tab()
        self._build_forensics_tab()
        self._build_quarantine_tab()
        self._build_watchlist_tab()
        self._build_settings_tab()

    def _on_global_mousewheel(self, event):
        try:
            root = event.widget.winfo_toplevel()
        except (AttributeError, tk.TclError):
            return
        candidates = []

        def visit(widget):
            try:
                canvas = getattr(widget, "_parent_canvas", None)
                if canvas is not None and widget.winfo_toplevel() == root:
                    candidates.append(canvas)
            except (AttributeError, tk.TclError):
                pass
            try:
                for child in widget.winfo_children():
                    visit(child)
            except (AttributeError, tk.TclError):
                pass

        visit(root)
        for canvas in candidates:
            try:
                if canvas.winfo_viewable():
                    canvas.yview_scroll(int(-1 * (event.delta / 120) * 12), "units")
                    break
            except (AttributeError, tk.TclError):
                pass

    def _build_watchlist_tab(self):
        tab_scroll = ctk.CTkScrollableFrame(self.tab_watchlist, fg_color="transparent")
        tab_scroll.pack(fill="both", expand=True)
        tab = tab_scroll
        card = ctk.CTkFrame(tab, corner_radius=18)
        card.pack(fill="both", expand=True, padx=16, pady=(6, 8))
        self.watchlist_title_label = ctk.CTkLabel(card, text=get_text("watchlist_title", self.lang),
                     font=ctk.CTkFont(size=16, weight="bold"))
        self.watchlist_title_label.pack(anchor="w", padx=16, pady=(4, 4))
        self.watch_profile_entry = ctk.CTkEntry(card, placeholder_text=get_text("watchlist_profile_placeholder", self.lang))
        self.watch_profile_entry.pack(fill="x", padx=16, pady=4)
        self.watch_profile_entry.insert(0, self.config_mgr.get_5mod_profile())
        self.watchlist_sync_btn = ctk.CTkButton(card, text=get_text("watchlist_sync", self.lang), command=self.on_sync_5mod_profile)
        self.watchlist_sync_btn.pack(anchor="w", padx=16, pady=2)
        self.watchlist_check_btn = ctk.CTkButton(card, text=get_text("watchlist_check", self.lang), command=self.on_check_watchlist)
        self.watchlist_check_btn.pack(anchor="w", padx=16, pady=2)
        self.watch_status = ctk.CTkScrollableFrame(card)
        self.watch_status.pack(fill="both", expand=True, padx=16, pady=(2, 4))
        ctk.CTkLabel(self.watch_status, text="\n".join(self.config_mgr.get_watchlist()) or get_text("watchlist_empty", self.lang)).pack(anchor="w")

    def on_sync_5mod_profile(self):
        import urllib.request
        import urllib.parse
        import re
        value = self.watch_profile_entry.get().strip()
        if not value:
            return
        if value.startswith("http"):
            profile_url = value
        else:
            profile_url = f"https://www.gta5-mods.com/users/{urllib.parse.quote(value)}"
        try:
            request = urllib.request.Request(profile_url, headers={"User-Agent": "GTA-V-Warden/1.1"})
            with urllib.request.urlopen(request, timeout=15) as response:
                page = response.read(2 * 1024 * 1024).decode("utf-8", errors="ignore")
            links = set(re.findall(r'href=["\']([^"\']*(?:/mods/|/users/)[^"\']*)["\']', page, re.I))
            urls = [urllib.parse.urljoin(profile_url, link) for link in links]
            self.config_mgr.set_watchlist(urls)
            self.config_mgr.set_5mod_profile(profile_url)
            for widget in self.watch_status.winfo_children():
                widget.destroy()
            ctk.CTkLabel(self.watch_status, text="\n".join(urls) or get_text("watchlist_empty", self.lang)).pack(anchor="w")
        except Exception as exc:
            self._show_error(str(exc))

    def on_check_watchlist(self):
        import urllib.request
        import html
        from PIL import Image
        from io import BytesIO
        urls = self.config_mgr.get_watchlist()
        for widget in self.watch_status.winfo_children():
            widget.destroy()
        for url in urls:
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "GTA-V-Warden/1.1"})
                with urllib.request.urlopen(request, timeout=12) as response:
                    page = response.read(1024 * 512).decode("utf-8", errors="ignore")
                def meta(name):
                    match = re.search(r'<meta[^>]+(?:property|name)=["\']' + re.escape(name) + r'["\'][^>]+content=["\']([^"\']+)["\']', page, re.I)
                    if not match:
                        match = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']' + re.escape(name) + r'["\']', page, re.I)
                    return html.unescape(match.group(1).strip()) if match else ""
                title = meta("og:title") or (re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S).group(1) if re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S) else "Tracked 5mod item")
                author = meta("author") or meta("og:author") or "5mod author"
                version_match = re.search(r"(?:version|v)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+){1,3}(?:[-\w.]*)?)", page, re.I)
                version = version_match.group(1) if version_match else "Version: Unknown"
                image_url = meta("og:image")
                if not image_url:
                    image_match = re.search(r'<img[^>]+(?:src|data-src)=["\']([^"\']+)["\']', page, re.I)
                    image_url = image_match.group(1) if image_match else ""
                notification = ctk.CTkFrame(self.watch_status, corner_radius=14)
                notification.pack(fill="x", padx=8, pady=8)
                image_widget = ctk.CTkLabel(notification, text="5mod")
                if image_url:
                    try:
                        with urllib.request.urlopen(urllib.request.Request(image_url, headers={"User-Agent": "GTA-V-Warden/1.1"}), timeout=12) as image_response:
                            image = Image.open(BytesIO(image_response.read())).convert("RGBA")
                        image.thumbnail((96, 54))
                        image_widget.configure(text="", image=ctk.CTkImage(light_image=image, dark_image=image, size=(96, 54)))
                    except Exception:
                        pass
                image_widget.pack(side="left", padx=10, pady=10)
                ctk.CTkLabel(notification, text=f"{html.unescape(title)}\nAuthor: {html.unescape(author)}\n{version}", justify="left").pack(side="left", padx=10)
                ctk.CTkButton(notification, text=get_text("watchlist_open_page", self.lang), command=lambda u=url: webbrowser.open(u)).pack(side="right", padx=10)
            except Exception as exc:
                ctk.CTkLabel(self.watch_status, text=f"{url}: check failed ({exc})").pack(anchor="w", padx=8, pady=4)
        if not urls:
            ctk.CTkLabel(self.watch_status, text=get_text("watchlist_empty", self.lang)).pack(anchor="w")

    def _build_dashboard_tab(self):
        dashboard_scroll = ctk.CTkScrollableFrame(
            self.tab_dashboard,
            fg_color="transparent",
            scrollbar_fg_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
            scrollbar_button_color=(MAC_BLUE, MAC_BLUE),
        )
        dashboard_scroll.pack(fill="both", expand=True)
        tab = dashboard_scroll
        try:
            canvas = dashboard_scroll._parent_canvas
            pass
        except (AttributeError, TypeError):
            pass
        path_card = ctk.CTkFrame(
            tab,
            bg_color="transparent",
            corner_radius=18,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        path_card.pack(fill="x", padx=16, pady=(6, 6))
        self.path_title = ctk.CTkLabel(
            path_card, text="", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.path_title.pack(anchor="w", padx=16, pady=(4, 2))
        self.path_label = ctk.CTkLabel(path_card, text="", font=ctk.CTkFont(size=12))
        self.path_label.pack(anchor="w", padx=16)
        self.docs_label = ctk.CTkLabel(path_card, text="", font=ctk.CTkFont(size=11))
        self.docs_label.pack(anchor="w", padx=16, pady=(4, 10))

        path_actions = ctk.CTkFrame(
            path_card,
            bg_color="transparent",
            fg_color="transparent",
        )
        path_actions.pack(fill="x", padx=16, pady=(0, 8))
        self.autodetect_btn = ctk.CTkButton(
            path_actions,
            bg_color="transparent",
            text="",
            command=self.on_autodetect_path,
            height=38,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.autodetect_btn.pack(side="left", padx=(0, 8))
        self.change_path_btn = ctk.CTkButton(
            path_actions,
            bg_color="transparent",
            text="",
            command=self.on_change_path,
            height=38,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.change_path_btn.pack(side="left")

        status_card = ctk.CTkFrame(
            tab,
            bg_color="transparent",
            corner_radius=18,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        status_card.pack(fill="x", padx=16, pady=(0, 10))
        self.status_title = ctk.CTkLabel(
            status_card, text="", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.status_title.pack(anchor="w", padx=16, pady=(4, 2))
        status_row = ctk.CTkFrame(
            status_card, bg_color="transparent", fg_color="transparent"
        )
        status_row.pack(anchor="w", padx=16, pady=(0, 6))
        self.status_dot = ctk.CTkLabel(
            status_row,
            text="●",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=MAC_GREEN,
        )
        self.status_dot.pack(side="left", padx=(0, 8))
        self.status_label = ctk.CTkLabel(
            status_row, text="", font=ctk.CTkFont(size=13, weight="bold")
        )
        self.status_label.pack(side="left")
        ctk.CTkLabel(
            status_row,
            text=f"v{APP_VERSION}",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=MAC_BLUE,
        ).pack(side="left", padx=(10, 0))

        profile_card = ctk.CTkFrame(
            tab,
            bg_color="transparent",
            corner_radius=18,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        profile_card.pack(fill="x", padx=16, pady=(0, 10))
        self.profile_title_label = ctk.CTkLabel(
            profile_card, text="", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.profile_title_label.pack(anchor="w", padx=16, pady=(6, 6))
        self.profile_var = ctk.StringVar()
        self.profile_menu = ctk.CTkOptionMenu(
            profile_card,
            values=[],
            variable=self.profile_var,
            command=self.on_profile_changed,
            corner_radius=14,
        )
        self.profile_menu.pack(fill="x", padx=16, pady=(0, 8))
        profile_actions = ctk.CTkFrame(
            profile_card, bg_color="transparent", fg_color="transparent"
        )
        profile_actions.pack(fill="x", padx=16, pady=(0, 6))
        for column in range(3):
            profile_actions.grid_columnconfigure(
                column, weight=1, uniform="profile_actions"
            )
        self.profile_create_btn = ctk.CTkButton(
            profile_actions, text="", command=self.on_create_profile,
            corner_radius=14, fg_color=MAC_BLUE, hover_color=MAC_PRESSED_BLUE,
        )
        self.profile_create_btn.grid(row=0, column=0, sticky="ew", padx=4)
        self.profile_save_btn = ctk.CTkButton(
            profile_actions, text="", command=self.on_save_profile,
            corner_radius=14, fg_color=MAC_GREEN, hover_color=MAC_PRESSED_GREEN,
        )
        self.profile_save_btn.grid(row=0, column=1, sticky="ew", padx=4)
        self.profile_rename_btn = ctk.CTkButton(
            profile_actions, text="", command=self.on_rename_profile,
            corner_radius=14, fg_color=MAC_PURPLE, hover_color=MAC_PRESSED_PURPLE,
        )
        self.profile_rename_btn.grid(row=0, column=2, sticky="ew", padx=4)
        self.profile_delete_btn = ctk.CTkButton(
            profile_actions, text="", command=self.on_delete_profile,
            corner_radius=14, fg_color=MAC_RED, hover_color=MAC_PRESSED_RED,
        )
        self.profile_delete_btn.grid(row=1, column=0, sticky="ew", padx=4, pady=(8, 0))
        self.profile_delete_all_btn = ctk.CTkButton(
            profile_actions, text="", command=self.on_delete_all_profiles,
            corner_radius=14, fg_color=MAC_RED, hover_color=MAC_PRESSED_RED,
        )
        self.profile_delete_all_btn.grid(row=1, column=1, sticky="ew", padx=4, pady=(8, 0))
        self.profile_limit_label = ctk.CTkLabel(
            profile_card, text="", font=ctk.CTkFont(size=11)
        )
        self.profile_limit_label.pack(anchor="w", padx=16, pady=(0, 6))

        modes_card = ctk.CTkFrame(
            tab,
            bg_color="transparent",
            corner_radius=18,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        modes_card.pack(fill="x", padx=16, pady=(0, 10))
        self.modes_title = ctk.CTkLabel(
            modes_card, text="", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.modes_title.pack(anchor="w", padx=16, pady=(6, 8))
        grid = ctk.CTkFrame(
            modes_card, bg_color="transparent", fg_color="transparent"
        )
        grid.pack(fill="x", padx=16, pady=(0, 6))
        self.mode_buttons = {}
        mode_specs = [
            ("pure", MAC_BLUE, MAC_PRESSED_BLUE, self.on_pure_clean),
            ("online", MAC_GREEN, MAC_PRESSED_GREEN, self.on_gta_online),
            ("fivem", MAC_PURPLE, MAC_PRESSED_PURPLE, self.on_fivem),
            ("mods", MAC_RED, MAC_PRESSED_RED, self.on_single_player_mods),
        ]
        for index, (key, fg, hover, command) in enumerate(mode_specs):
            cell = ctk.CTkFrame(
                grid, bg_color="transparent", fg_color="transparent"
            )
            cell.grid(
                row=index // 2,
                column=index % 2,
                sticky="ew",
                padx=(0 if index % 2 == 0 else 6, 6 if index % 2 == 0 else 0),
                pady=(0, 8),
            )
            button = ctk.CTkButton(
                cell,
                bg_color="transparent",
                text="",
                command=command,
                fg_color=fg,
                hover_color=hover,
                height=62,
                corner_radius=14,
                font=ctk.CTkFont(size=13, weight="bold"),
            )
            button.pack(side="left", fill="x", expand=True)
            self.mode_buttons[key] = button
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        actions = ctk.CTkFrame(
            tab, bg_color="transparent", fg_color="transparent"
        )
        actions.pack(fill="x", padx=16, pady=(0, 8))
        for column in range(4):
            actions.grid_columnconfigure(column, weight=1, uniform="dashboard_actions")
        self.save_whitelist_btn = ctk.CTkButton(
            actions,
            bg_color="transparent",
            text="",
            command=self.on_save_whitelist,
            height=40,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.save_whitelist_btn.grid(row=0, column=0, sticky="ew", padx=4)
        self.uninstall_mod_btn = ctk.CTkButton(
            actions, text="",
            command=self.on_uninstall_mod_by_files, height=36, corner_radius=14,
            fg_color=MAC_RED, hover_color=MAC_PRESSED_RED,
        )
        self.uninstall_mod_btn.grid(row=1, column=0, columnspan=2, sticky="ew", padx=4, pady=(6, 0))
        self.clean_fingerprint_badge = ctk.CTkLabel(
            actions, text="", font=ctk.CTkFont(size=12, weight="bold")
        )
        self.clean_fingerprint_badge.grid(row=1, column=1, columnspan=2, sticky="w", padx=4, pady=(8, 0))
        self.launch_btn = ctk.CTkButton(
            actions,
            bg_color="transparent",
            text="",
            command=self.on_launch_current_mode,
            height=36,
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.launch_btn.grid(row=0, column=0, sticky="ew", padx=4)
        self.launch_fivem_dashboard_btn = ctk.CTkButton(
            actions, text="", command=self.on_launch_fivem_dashboard,
            height=36, corner_radius=14, fg_color=MAC_PURPLE, hover_color=MAC_PRESSED_PURPLE,
        )
        self.launch_fivem_dashboard_btn.grid(row=0, column=2, sticky="ew", padx=4)
        self.launch_discord_dashboard_btn = ctk.CTkButton(
            actions, text="", command=self.on_launch_discord_dashboard,
            height=36, corner_radius=14, fg_color=MAC_BLUE, hover_color=MAC_PRESSED_BLUE,
        )
        self.launch_discord_dashboard_btn.grid(row=0, column=3, sticky="ew", padx=4)
        self.battleye_status_label = ctk.CTkLabel(
            actions, text="", font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#F5A623",
        )
        self.battleye_status_label.grid_remove()
        self.essential_mods_btn = ctk.CTkButton(
            actions,
            text="",
            command=self.open_essential_mods_guide,
            height=36,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.essential_mods_btn.grid(row=1, column=2, columnspan=2, sticky="ew", padx=4, pady=(6, 0))
        self.force_kill_btn = ctk.CTkButton(
            actions,
            bg_color="transparent",
            text="",
            command=self.on_force_kill,
            height=36,
            corner_radius=14,
            fg_color=MAC_RED,
            hover_color=MAC_PRESSED_RED,
        )
        self.force_kill_btn.grid(row=0, column=1, sticky="ew", padx=4)

        # Clean fingerprint and Rockstar/BattlEye controls are pinned in the
        # top bar; remove their dashboard duplicates.
        self.save_whitelist_btn.grid_remove()
        self.clean_fingerprint_badge.grid_remove()
    def open_essential_mods_guide(self):
        popup = ctk.CTkToplevel(self)
        popup.title("Essential Mods & Stability Guide")
        popup.geometry("760x620")
        popup.transient(self)
        popup.grab_set()
        scroll = ctk.CTkScrollableFrame(popup, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=16, pady=(6, 8))
        try:
            pass
        except (AttributeError, TypeError):
            pass
        guide = get_essential_guide(self.lang)
        title = ctk.CTkLabel(scroll, text=guide["title"], font=ctk.CTkFont(size=18, weight="bold"))
        title.pack(anchor="w", pady=(0, 12))
        for heading, body in guide["sections"]:
            ctk.CTkLabel(scroll, text=heading, font=ctk.CTkFont(size=14, weight="bold"),
                         wraplength=680, justify="left").pack(anchor="w", pady=(8, 2))
            ctk.CTkLabel(scroll, text=body, wraplength=680, justify="left").pack(anchor="w", pady=(0, 6))

    def on_launch_fivem_dashboard(self):
        self._launch_fivem()

    def on_launch_discord_dashboard(self):
        path = self.config_mgr.detect_tool_path("Discord")
        if not path:
            path = filedialog.askopenfilename(
                title="تحديد المسار يدوياً / Browse",
                filetypes=[("Discord.exe", "Discord.exe"), ("Executable", "*.exe")],
            )
            if path:
                self.config_mgr.set_tool_path("Discord", path)
        if path and os.path.isfile(path):
            try:
                subprocess.Popen([path], cwd=os.path.dirname(path))
            except OSError as exc:
                self._show_error(str(exc))

    def _update_battleye_status(self, online=None):
        if online is None:
            detected = self.isolator.battleye_enabled_from_game()
            if detected is None:
                mode = self._active_config().get("operational_mode", "")
                online = mode in {"clean", "pure", "online"}
            else:
                online = detected
        if hasattr(self, "battleye_status_label"):
            self.battleye_status_label.configure(
                text=("⚠️ لا تنسى إطفاء BattlEye عندما تريد اللعب بالمودات" if self.lang == "ar"
                      else "⚠️ Don't forget to disable BattlEye when playing with mods"),
                text_color="#F5A623",
            )
        if hasattr(self, "top_battleye_status"):
            self.top_battleye_status.configure(
                text=("⚠️ لا تنسى إطفاء BattlEye عندما تريد اللعب بالمودات" if self.lang == "ar"
                      else "⚠️ Don't forget to disable BattlEye when playing with mods"),
                text_color="#F5A623",
            )

    def _build_forensics_tab(self):
        scroll = ctk.CTkScrollableFrame(
            self.tab_forensics, fg_color="transparent",
            scrollbar_fg_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        scroll.pack(fill="both", expand=True)
        tab = scroll
        top = ctk.CTkFrame(
            tab, bg_color="transparent", fg_color="transparent"
        )
        top.pack(fill="x", padx=16, pady=(6, 8))
        action_row = ctk.CTkFrame(
            top, bg_color="transparent", fg_color="transparent"
        )
        action_row.pack(fill="x")
        for column in range(4):
            action_row.grid_columnconfigure(
                column, weight=1, uniform="forensics_action_row"
            )
        self.scan_crash_btn = ctk.CTkButton(
            action_row,
            bg_color="transparent",
            text="",
            command=self.on_manual_scan_crash,
            height=40,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.scan_crash_btn.grid(row=0, column=0, sticky="ew", padx=4, pady=4)
        self.quarantine_suspect_btn = ctk.CTkButton(
            action_row,
            bg_color="transparent",
            text="",
            command=self.on_quarantine_suspect,
            height=40,
            corner_radius=14,
            fg_color=MAC_RED,
            hover_color=MAC_PRESSED_RED,
        )
        self.quarantine_suspect_btn.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        self.copy_report_btn = ctk.CTkButton(
            action_row,
            bg_color="transparent",
            text="",
            command=self.copy_crash_report,
            height=40,
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.copy_report_btn.grid(row=0, column=2, sticky="ew", padx=4, pady=4)
        self.ai_diagnosis_btn = ctk.CTkButton(
            action_row,
            bg_color="transparent",
            text="",
            command=self.on_ai_diagnosis,
            height=40,
            corner_radius=14,
            fg_color=MAC_PURPLE,
            hover_color=MAC_PRESSED_PURPLE,
        )
        self.ai_diagnosis_btn.grid(row=0, column=3, sticky="ew", padx=4, pady=4)
        self.repair_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="", command=self.on_auto_repair,
            height=40, corner_radius=14, fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.repair_btn.grid(row=1, column=0, sticky="ew", padx=4, pady=4)
        self.reinstall_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="", command=self.on_clean_reinstall,
            height=40, corner_radius=14, fg_color=MAC_PURPLE,
            hover_color=MAC_PRESSED_PURPLE,
        )
        self.reinstall_btn.grid(row=1, column=1, sticky="ew", padx=4, pady=4)
        self.isolate_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="", command=self.on_isolate_all_branches,
            height=40, corner_radius=14, fg_color=MAC_RED,
            hover_color=MAC_PRESSED_RED,
        )
        self.isolate_btn.grid(row=1, column=2, sticky="ew", padx=4, pady=4)
        self.openiv_installer_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="", command=lambda: self.on_install_mod("openiv"),
            height=40, corner_radius=14, fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.openiv_installer_btn.grid(row=1, column=3, sticky="ew", padx=4, pady=4)
        self.general_installer_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="", command=lambda: self.on_install_mod("general"),
            height=40, corner_radius=14, fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.general_installer_btn.grid(row=2, column=3, sticky="ew", padx=4, pady=4)
        self.isolate_file_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="",
            command=self.on_isolate_suspect_file, height=40, corner_radius=14,
            fg_color=MAC_RED, hover_color=MAC_PRESSED_RED,
        )
        self.isolate_file_btn.grid(row=2, column=0, sticky="ew", padx=4, pady=4)
        self.isolate_mod_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="",
            command=self.on_isolate_all_branches, height=40, corner_radius=14,
            fg_color=MAC_RED, hover_color=MAC_PRESSED_RED,
        )
        self.isolate_mod_btn.grid(row=2, column=1, sticky="ew", padx=4, pady=4)
        self.repair_file_btn = ctk.CTkButton(
            action_row, bg_color="transparent", text="",
            command=self.on_auto_repair, height=40, corner_radius=14,
            fg_color=MAC_GREEN, hover_color=MAC_PRESSED_GREEN,
        )
        self.repair_file_btn.grid(row=2, column=2, sticky="ew", padx=4, pady=4)

        tools_row = ctk.CTkFrame(
            top, bg_color="transparent", fg_color="transparent"
        )
        tools_row.pack(fill="x", pady=(8, 0))
        for column in range(4):
            tools_row.grid_columnconfigure(
                column, weight=1, uniform="tools_row"
            )
        self.risk_scan_btn = ctk.CTkButton(
            tools_row, bg_color="transparent", text="", command=self.on_risk_scan,
            height=40, corner_radius=14, fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.risk_scan_btn.grid(row=0, column=0, sticky="ew", padx=4)
        self.openiv_btn = ctk.CTkButton(
            tools_row, bg_color="transparent", text="", command=self.on_open_openiv,
            height=40, corner_radius=14, fg_color=MAC_PURPLE,
            hover_color=MAC_PRESSED_PURPLE,
        )
        self.openiv_btn.grid(row=0, column=1, sticky="ew", padx=4)
        self.blender_btn = ctk.CTkButton(
            tools_row, bg_color="transparent", text="", command=self.on_open_blender,
            height=40, corner_radius=14, fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.blender_btn.grid(row=0, column=2, sticky="ew", padx=4)
        self.official_btn = ctk.CTkButton(
            tools_row, bg_color="transparent", text="", command=self.on_official_source,
            height=40, corner_radius=14, fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.official_btn.grid(row=0, column=3, sticky="ew", padx=4)
        self.forensics_textbox = ctk.CTkTextbox(
            tab,
            bg_color="transparent",
            corner_radius=18,
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
            font=ctk.CTkFont(family="Segoe UI", size=15),
        )
        self.forensics_textbox.pack(fill="both", expand=True, padx=16, pady=(0, 8))

    def _build_quarantine_tab(self):
        tab = self.tab_quarantine
        self.quarantine_header = ctk.CTkLabel(
            tab, text="", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.quarantine_header.pack(anchor="w", padx=16, pady=(6, 6))
        self.quarantine_scroll = ctk.CTkScrollableFrame(
            tab,
            bg_color="transparent",
            corner_radius=18,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        self.quarantine_scroll.pack(fill="both", expand=True, padx=16, pady=(0, 8))

    def _build_settings_tab(self):
        scroll = ctk.CTkScrollableFrame(
            self.tab_settings, fg_color="transparent",
            scrollbar_fg_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        scroll.pack(fill="both", expand=True)
        tab = scroll
        card = ctk.CTkFrame(
            tab,
            bg_color="transparent",
            corner_radius=18,
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        card.pack(fill="x", padx=16, pady=(4, 6))
        self.settings_header = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(size=15, weight="bold")
        )
        self.settings_header.pack(anchor="w", padx=16, pady=(4, 4))
        self.hotkey_info = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=12))
        self.hotkey_info.pack(anchor="w", padx=16, pady=(0, 8))
        self.threshold_info = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=12))
        self.threshold_info.pack(anchor="w", padx=16, pady=(0, 6))
        self.isolation_path_label = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(size=11), wraplength=850
        )
        self.isolation_path_label.pack(anchor="w", padx=16, pady=(0, 4))
        self.quarantine_path_label = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(size=11), wraplength=850
        )
        self.quarantine_path_label.pack(anchor="w", padx=16, pady=(0, 4))
        self.save_backup_path_label = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(size=11), wraplength=850
        )
        self.save_backup_path_label.pack(anchor="w", padx=16, pady=(0, 4))
        self.blur_label = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(size=12)
        )
        self.blur_label.pack(anchor="w", padx=16, pady=(0, 4))
        self.blur_slider = ctk.CTkSlider(
            card,
            bg_color="transparent",
            from_=0.45,
            to=1.0,
            number_of_steps=60,
            command=self.on_blur_changed,
            height=18,
            corner_radius=14,
            progress_color=MAC_BLUE,
            button_color=MAC_BLUE,
            button_hover_color=MAC_PRESSED_BLUE,
        )
        self.blur_slider.set(self.blur)
        self.blur_slider.pack(fill="x", padx=16, pady=(0, 6))

        tools_browse = ctk.CTkFrame(card, fg_color="transparent")
        tools_browse.pack(fill="x", padx=16, pady=(0, 6))
        ctk.CTkLabel(tools_browse, text=get_text("browse_paths", self.lang), font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 6)
        )
        for column in range(4):
            tools_browse.grid_columnconfigure(column, weight=1)
        for index, (label, tool) in enumerate((
            ("OpenIV", "OpenIV"), ("Blender", "Blender"), ("FiveM", "FiveM"), ("Discord", "Discord")
        )):
            ctk.CTkButton(
                tools_browse, text=f"{label} Browse", height=34,
                command=lambda t=tool: self.on_browse_tool(t),
            ).grid(row=1, column=index, sticky="ew", padx=3)

        ai_header = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(size=14, weight="bold")
        )
        ai_header.pack(anchor="w", padx=16, pady=(8, 6))
        self.ai_header_label = ai_header
        self.ai_provider_var = ctk.StringVar(value=self.config_mgr.get_ai_provider())
        self.ai_provider_menu = ctk.CTkOptionMenu(
            card,
            values=["Google Gemini", "Groq", "OpenRouter", "OpenAI"],
            variable=self.ai_provider_var,
            command=self.on_ai_provider_changed,
            corner_radius=14,
        )
        self.ai_provider_menu.pack(fill="x", padx=16, pady=(0, 6))
        self.ai_model_var = ctk.StringVar(value=self.config_mgr.get_ai_model())
        self.ai_model_menu = ctk.CTkOptionMenu(
            card,
            values=AI_MODELS.get(self.config_mgr.get_ai_provider(), []),
            variable=self.ai_model_var,
            corner_radius=14,
        )
        self.ai_model_menu.pack(fill="x", padx=16, pady=(0, 6))
        ai_key_row = ctk.CTkFrame(
            card, bg_color="transparent", fg_color="transparent"
        )
        ai_key_row.pack(fill="x", padx=16, pady=(0, 6))
        ai_key_row.grid_columnconfigure(0, weight=1)
        self.ai_key_entry = ctk.CTkEntry(ai_key_row, show="•", corner_radius=14)
        self.ai_key_entry.configure(font=ctk.CTkFont(family="Segoe UI", size=14))
        self.ai_key_entry.insert(0, self.config_mgr.get_ai_api_key())
        self.ai_key_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.get_api_key_btn = ctk.CTkButton(
            ai_key_row,
            text="",
            command=self.on_get_api_key,
            corner_radius=14,
            fg_color=MAC_PURPLE,
            hover_color=MAC_PRESSED_PURPLE,
        )
        self.get_api_key_btn.grid(row=0, column=1, sticky="ew")
        self.ai_save_key_btn = ctk.CTkButton(
            card,
            text="",
            command=self.on_save_ai_settings,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.ai_save_key_btn.pack(anchor="w", padx=16, pady=(0, 12))
        self.ai_saved_badge = ctk.CTkLabel(
            card, text="", text_color=MAC_GREEN, font=ctk.CTkFont(size=12, weight="bold")
        )
        self.ai_saved_badge.pack(anchor="w", padx=16, pady=(0, 12))
        buttons = ctk.CTkFrame(
            tab, bg_color="transparent", fg_color="transparent"
        )
        buttons.pack(fill="x", padx=16, pady=(0, 8))
        for column in range(3):
            buttons.grid_columnconfigure(column, weight=1, uniform="settings_actions")
        self.open_storage_btn = ctk.CTkButton(
            buttons,
            bg_color="transparent",
            text="",
            command=self.open_storage_folder,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.open_storage_btn.grid(row=0, column=0, sticky="ew", padx=4, pady=4)
        self.open_isolation_btn = ctk.CTkButton(
            buttons,
            bg_color="transparent",
            text="",
            command=self.open_isolation_folder,
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        )
        self.open_isolation_btn.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        self.open_quarantine_btn = ctk.CTkButton(
            buttons,
            bg_color="transparent",
            text="",
            command=self.open_quarantine_folder,
            corner_radius=14,
            fg_color=MAC_PURPLE,
            hover_color=MAC_PRESSED_PURPLE,
        )
        self.open_quarantine_btn.grid(row=0, column=2, sticky="ew", padx=4, pady=4)
        self.open_game_btn = ctk.CTkButton(
            buttons,
            bg_color="transparent",
            text="",
            command=self.open_game_folder,
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.open_game_btn.grid(row=1, column=0, sticky="ew", padx=4, pady=4)
        self.restore_save_backup_btn = ctk.CTkButton(
            buttons,
            bg_color="transparent",
            text="",
            command=self.on_restore_save_backup,
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.restore_save_backup_btn.grid(row=1, column=1, sticky="ew", padx=4, pady=4)
        self.open_save_backup_btn = ctk.CTkButton(
            buttons,
            bg_color="transparent",
            text="",
            command=self.open_save_backup_folder,
            corner_radius=14,
            fg_color=MAC_PURPLE,
            hover_color=MAC_PRESSED_PURPLE,
        )
        self.open_save_backup_btn.grid(row=1, column=2, sticky="ew", padx=4, pady=4)
        self.backup_save_now_btn = ctk.CTkButton(
            buttons,
            bg_color="transparent",
            text="",
            command=self.on_backup_save_now,
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        )
        self.backup_save_now_btn.grid(row=2, column=0, sticky="ew", padx=4, pady=4)

    def on_browse_tool(self, tool_name):
        executable = {
            "OpenIV": "OpenIV.exe",
            "Blender": "blender.exe",
            "FiveM": "FiveM.exe",
            "Discord": "Discord.exe",
        }.get(tool_name, "*.exe")
        path = filedialog.askopenfilename(
            title="تحديد المسار يدوياً / Browse",
            filetypes=[(executable, executable), ("Executable", "*.exe")],
        )
        if path:
            self.config_mgr.set_tool_path(tool_name, path)
            messagebox.showinfo(get_text("app_title", self.lang), f"{tool_name}: {path}")

    def _language_name(self, code):
        for name, value in LANGUAGE_CODES.items():
            if value == code:
                return name
        return "English"

    def _mask_username(self, path: str) -> str:
        if not path:
            return get_text("path_not_set", self.lang)
        normalized = os.path.normpath(path)
        parts = normalized.split(os.sep)
        try:
            users_index = parts.index("Users")
            if users_index + 1 < len(parts):
                parts[users_index + 1] = "User"
        except ValueError:
            pass
        return os.sep.join(parts)

    def _button_hex(self, value):
        if isinstance(value, tuple):
            value = value[1 if self.theme == "Dark" else 0]
        if isinstance(value, str) and value.startswith("#") and len(value) == 7:
            return value
        return None

    def _darken_hex(self, color: str) -> str:
        try:
            value = color.lstrip("#")
            red, green, blue = (
                int(value[0:2], 16),
                int(value[2:4], 16),
                int(value[4:6], 16),
            )
            return "#{:02x}{:02x}{:02x}".format(
                max(0, int(red * 0.72)),
                max(0, int(green * 0.72)),
                max(0, int(blue * 0.72)),
            )
        except (ValueError, TypeError):
            return color

    def _mix_hex(self, start: str, end: str, ratio: float) -> str:
        try:
            start_rgb = tuple(int(start[i:i + 2], 16) for i in (1, 3, 5))
            end_rgb = tuple(int(end[i:i + 2], 16) for i in (1, 3, 5))
            mixed = tuple(
                int(start_value + (end_value - start_value) * ratio)
                for start_value, end_value in zip(start_rgb, end_rgb)
            )
            return "#{:02x}{:02x}{:02x}".format(*mixed)
        except (ValueError, TypeError):
            return end

    def _animate_button_color(self, button, start: str, end: str, step: int = 0):
        if step > 5:
            button.configure(fg_color=end)
            return
        color = self._mix_hex(start, end, step / 5)
        button.configure(fg_color=color)
        self.after(16, lambda: self._animate_button_color(button, start, end, step + 1))

    def _bind_apple_button(self, button):
        normal = self._button_hex(button.cget("fg_color"))
        hover = self._button_hex(button.cget("hover_color"))
        if not normal or not hover:
            return
        pressed = self._darken_hex(normal)
        button.configure(hover_color=hover)
        button.bind(
            "<Enter>",
            lambda _event: self._animate_button_color(button, normal, hover),
        )
        button.bind(
            "<Leave>",
            lambda _event: self._animate_button_color(button, hover, normal),
        )
        button.bind(
            "<ButtonPress-1>",
            lambda _event: button.configure(fg_color=pressed),
        )
        button.bind(
            "<ButtonRelease-1>",
            lambda _event: self._animate_button_color(button, pressed, normal),
        )

    def _bind_all_apple_buttons(self):
        for widget in self._all_widgets():
            if isinstance(widget, ctk.CTkButton):
                self._bind_apple_button(widget)

    def _pulse_status_dot(self):
        if not self._status_pulse_running or not hasattr(self, "status_dot"):
            return
        base = getattr(self, "_status_dot_color", MAC_GREEN)
        if base == MAC_GREEN:
            light = "#A8E6B3"
        elif base == MAC_BLUE:
            light = "#8CC8FF"
        elif base == MAC_PURPLE:
            light = "#C9C7FF"
        else:
            light = "#FFB4AE"
        self._status_dot_phase = 1 - self._status_dot_phase
        self.status_dot.configure(text_color=light if self._status_dot_phase else base)
        self.after(900, self._pulse_status_dot)

    def _on_tab_changed(self):
        self.after(60, self._update_ui_texts)

    def on_dynamic_nav_changed(self, value):
        internal_name = self._dynamic_nav_lookup.get(value)
        if internal_name:
            self.tabview.set(self._tab_names[internal_name])
            self.after(60, self._update_ui_texts)

    def _animate_mode_transition(self, key: str):
        button = self.mode_buttons.get(key)
        if not button:
            return
        normal = self._button_hex(button.cget("fg_color"))
        if not normal:
            return
        pressed = self._darken_hex(normal)
        self._animate_button_color(button, normal, pressed)
        self.after(120, lambda: self._animate_button_color(button, pressed, normal))
        self.after(80, self._update_ui_texts)

    def on_language_changed(self, name):
        code = LANGUAGE_CODES.get(name, "en")
        self.lang = code
        self.config_mgr.set_language(code)
        self._update_ui_texts()

    def on_ai_provider_changed(self, provider):
        models = AI_MODELS.get(provider, [])
        self.ai_model_menu.configure(values=models)
        if models:
            self.ai_model_var.set(models[0])

    def on_get_api_key(self):
        urls = {
            "Google Gemini": "https://aistudio.google.com/app/apikey",
            "Groq": "https://console.groq.com/keys",
            "OpenRouter": "https://openrouter.ai/keys",
            "OpenAI": "https://platform.openai.com/api-keys",
        }
        webbrowser.open(urls.get(self.ai_provider_var.get(), urls["Google Gemini"]))

    def on_save_ai_settings(self):
        self.config_mgr.set_ai_provider(self.ai_provider_var.get())
        self.config_mgr.set_ai_model(self.ai_model_var.get())
        self.config_mgr.set_ai_api_key(self.ai_key_entry.get())
        self.ai_saved_badge.configure(
            text=f"✓ {get_text('ai_settings_saved', self.lang)}"
        )
        self.after(2500, lambda: self.ai_saved_badge.configure(text=""))

    def on_create_profile(self):
        name = simpledialog.askstring(
            get_text("profile_create_title", self.lang),
            get_text("profile_name_prompt", self.lang),
            parent=self,
        )
        if not name:
            return
        if len(self.config_mgr.get_profiles()) >= 10:
            self._show_error(get_text("profile_limit_notice", self.lang))
            return
        if self.isolator.create_profile(name.strip(), self.edition):
            self._refresh_profiles_ui()
        else:
            self._show_error(get_text("profile_create_failed", self.lang))

    def on_save_profile(self):
        active = self.config_mgr.get_active_profile()
        if not active:
            self._show_error(get_text("profile_none_active", self.lang))
            return
        if self.isolator.save_profile(active, self.edition):
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("profile_saved", self.lang),
            )

    def on_rename_profile(self):
        old_name = self.config_mgr.get_active_profile()
        if not old_name:
            self._show_error(get_text("profile_none_active", self.lang))
            return
        new_name = simpledialog.askstring(
            get_text("profile_rename_title", self.lang),
            get_text("profile_name_prompt", self.lang),
            initialvalue=old_name,
            parent=self,
        )
        if new_name and self.isolator.rename_profile(old_name, new_name.strip(), self.edition):
            self._refresh_profiles_ui()

    def on_delete_profile(self):
        name = self.config_mgr.get_active_profile()
        if not name:
            self._show_error(get_text("profile_none_active", self.lang))
            return
        if messagebox.askyesno("GTA V Warden", f"Delete profile '{name}'?"):
            if self.isolator.delete_profile(name):
                self._refresh_profiles_ui()

    def on_delete_all_profiles(self):
        if not self.config_mgr.get_profiles():
            return
        if messagebox.askyesno("GTA V Warden", "Delete all profiles?"):
            if self.isolator.delete_all_profiles():
                self._refresh_profiles_ui()

    def on_profile_changed(self, value):
        clean_label = get_text("profile_clean", self.lang)
        profile_name = "" if value == clean_label else value
        if self.isolator.switch_profile(profile_name, self.edition):
            self._refresh_profiles_ui()
            self._update_ui_texts()

    def _refresh_profiles_ui(self):
        profiles = self.config_mgr.get_profiles()
        clean_label = get_text("profile_clean", self.lang)
        values = [clean_label] + profiles
        self.profile_menu.configure(values=values)
        active = self.config_mgr.get_active_profile()
        self.profile_var.set(active or clean_label)
        self.profile_limit_label.configure(
            text=f"{get_text('profile_limit_notice', self.lang)} "
            f"({len(profiles)} / 10)"
        )

    def on_ai_diagnosis(self):
        api_key = self.config_mgr.get_ai_api_key()
        if not api_key:
            self._show_error(get_text("ai_key_required", self.lang))
            return
        report = self.last_forensics_report or {}
        snippet = "\n".join(report.get("log_evidence", [])[:20])
        snippet = re.sub(r"[A-Za-z]:\\\\Users\\\\[^\\\\]+", r"C:\\Users\\User", snippet)
        analyzer = DeepCrashAnalyzer(
            self._active_config().get("game_path", ""),
            self._active_config().get("documents_path", ""),
        )
        diagnosis = analyzer.ai_deep_diagnosis(
            self.config_mgr.get_ai_provider(),
            self.config_mgr.get_ai_model(),
            api_key,
            snippet,
            self.lang,
        )
        self.forensics_textbox.insert("end", f"\n\nAI Diagnosis:\n{diagnosis}")

    def _suspect_path(self):
        report = self.last_forensics_report or {}
        return report.get("suspect_file_path", "")

    def on_auto_repair(self):
        path = self._suspect_path()
        if not path:
            self._show_error(get_text("no_suspect", self.lang))
            return
        success = self.isolator.repair_branch(path, self.edition)
        messagebox.showinfo(
            get_text("app_title", self.lang),
            get_text("repair_success" if success else "repair_failed", self.lang),
        )

    def on_clean_reinstall(self):
        path = self._suspect_path()
        if path:
            self.isolator.isolate_mod_branches(path, self.edition)
        self.on_install_mod()

    def on_isolate_all_branches(self):
        path = self._suspect_path()
        moved = self.isolator.isolate_mod_branches(path, self.edition)
        messagebox.showinfo(
            get_text("app_title", self.lang),
            get_text("branches_isolated", self.lang, count=moved),
        )

    def on_isolate_suspect_file(self):
        path = self._suspect_path()
        if not path:
            self._show_error(get_text("no_suspect", self.lang))
            return
        result = self.quarantine_mgr.quarantine_file(path, self.edition, "Crash forensics suspect")
        messagebox.showinfo(
            get_text("app_title", self.lang),
            "File isolated." if result else "Could not isolate the file.",
        )

    def _openiv_mod_destination(self, source_root: str, source_file: str) -> str:
        game_path = self._active_config().get("game_path", "")
        mods_root = os.path.join(game_path, "mods")
        name = os.path.basename(source_file)
        lower_name = name.lower()
        # Tier 2: README/assembly instructions and nested mod layout.
        for current, _, files in os.walk(source_root):
            for instruction_name in files:
                ilower = instruction_name.lower()
                if ilower not in ("readme.txt", "readme.md", "assembly.xml"):
                    continue
                instruction_path = os.path.join(current, instruction_name)
                try:
                    with open(instruction_path, "r", encoding="utf-8", errors="ignore") as source:
                        instruction = source.read()
                    match = re.search(r"(mods[/\\\\][^\r\n\"<>]+)", instruction, re.I)
                    if match:
                        relative = match.group(1).replace("/", os.sep).replace("\\", os.sep)
                        if relative.lower().startswith("mods" + os.sep):
                            relative = relative[len("mods" + os.sep):]
                        return os.path.join(mods_root, relative, name)
                except OSError:
                    pass
        # Tier 1: best-effort official 5mod search; unavailable/offline falls through.
        try:
            import urllib.parse
            import urllib.request
            query = urllib.parse.quote(os.path.basename(source_root))
            request = urllib.request.Request(
                f"https://www.gta5-mods.com/search?search={query}",
                headers={"User-Agent": "GTA-V-Warden/1.1"},
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                page = response.read(512 * 1024).decode("utf-8", errors="ignore")
            match = re.search(r"(mods[/\\\\][A-Za-z0-9_. /\\\\-]+)", page, re.I)
            if match:
                relative = match.group(1).replace("/", os.sep).replace("\\", os.sep)
                relative = re.sub(r"^mods" + re.escape(os.sep), "", relative, flags=re.I)
                return os.path.join(mods_root, relative, name)
        except Exception:
            pass
        valid = (".ytd", ".yft", ".ymt", ".ydd", ".ydr", ".meta", ".xml")
        if lower_name.endswith(valid):
            for current, dirs, files in os.walk(game_path):
                dirs[:] = [d for d in dirs if d.lower() != "mods"]
                if name in files:
                    rel = os.path.relpath(os.path.join(current, name), game_path)
                    if rel.lower().endswith(valid):
                        return os.path.join(mods_root, rel)
        rel = os.path.relpath(source_file, source_root).replace("/", os.sep)
        # README/assembly/nested folders are preserved so mods/update/x64/dlcpacks
        # and RPF mirrors remain usable.
        if rel.lower().startswith(("update\\", "x64e.rpf\\", "dlcpacks\\")):
            return os.path.join(mods_root, rel)
        return os.path.join(mods_root, rel)

    def _openiv_install_modal(self, source_root: str):
        valid_ext = (".ytd", ".yft", ".ymt", ".ydd", ".ydr", ".meta", ".xml",
                     ".rpf", ".oiv", ".ini", ".asi", ".dll")
        files = []
        for current, _, names in os.walk(source_root):
            for name in names:
                if name.lower().endswith(valid_ext):
                    source = os.path.join(current, name)
                    destination = self._openiv_mod_destination(source_root, source)
                    files.append((source, destination))
        if not files:
            self._show_error(get_text("install_failed", self.lang))
            return
        popup = ctk.CTkToplevel(self)
        popup.title(get_text("openiv_installer", self.lang))
        popup.geometry("760x520")
        popup.transient(self)
        frame = ctk.CTkScrollableFrame(popup)
        frame.pack(fill="both", expand=True, padx=16, pady=16)
        variables = {}
        for source, destination in files:
            var = ctk.BooleanVar(value=True)
            variables[source] = (var, destination)
            ctk.CTkCheckBox(
                frame,
                text=f"{os.path.relpath(source, source_root)} -> mods\\{os.path.relpath(destination, os.path.join(self._active_config().get('game_path', ''), 'mods'))}",
                variable=var,
            ).pack(anchor="w", pady=3)

        def set_all(value):
            for var, _ in variables.values():
                var.set(value)

        controls = ctk.CTkFrame(popup, fg_color="transparent")
        controls.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(controls, text=get_text("select_all", self.lang), command=lambda: set_all(True), width=120).pack(side="left", padx=4)
        ctk.CTkButton(controls, text=get_text("deselect_all", self.lang), command=lambda: set_all(False), width=120).pack(side="left", padx=4)

        def install_selected():
            for source, (var, destination) in variables.items():
                if not var.get():
                    continue
                os.makedirs(os.path.dirname(destination), exist_ok=True)
                shutil.copy2(source, destination)
            popup.destroy()
            messagebox.showinfo(get_text("app_title", self.lang), get_text("install_success", self.lang))

        ctk.CTkButton(popup, text=get_text("install_selected", self.lang), command=install_selected).pack(pady=(0, 12))

    def on_install_mod(self, installer_type="general"):
        path = filedialog.askopenfilename(
            title=get_text("install_mod_title", self.lang),
            filetypes=[("Mod archives", "*.zip *.rar *.7z *.tar *.gz *.tgz *.oiv"),
                       ("Mod files", "*.asi *.dll *.ytd *.yft *.ymt *.ydd *.ydr *.ini *.lua *.cs *.py"),
                       ("All files", "*.*")],
        )
        if not path and installer_type == "openiv":
            path = filedialog.askdirectory(title=get_text("openiv_installer", self.lang))
        if installer_type == "openiv" and path:
            if os.path.isdir(path):
                self._openiv_install_modal(path)
                return
            try:
                from installer import extract_mod_archive
                extracted = extract_mod_archive(path)
                self._openiv_install_modal(extracted)
            except (OSError, subprocess.SubprocessError) as exc:
                self._show_error(str(exc))
            return
        if path:
            if path.lower().endswith((".rar", ".7z", ".tar", ".tar.gz", ".tgz", ".gz")):
                try:
                    from installer import extract_mod_archive
                    extracted = extract_mod_archive(path)
                    for current, _, files in os.walk(extracted):
                        for name in files:
                            if name.lower().endswith((".txt", ".md", ".pdf", ".url", ".jpg", ".png")):
                                continue
                            source = os.path.join(current, name)
                            relative = os.path.relpath(source, extracted)
                            destination = os.path.join(self._active_config().get("game_path", ""), relative)
                            os.makedirs(os.path.dirname(destination), exist_ok=True)
                            shutil.copy2(source, destination)
                    messagebox.showinfo(get_text("app_title", self.lang), get_text("install_success", self.lang))
                except (OSError, subprocess.SubprocessError) as exc:
                    self._show_error(str(exc))
                return
            if path.lower().endswith((".zip", ".oiv")):
                contents = self.isolator.mod_archive_contents(path)
                if not contents["files"]:
                    self._show_error(get_text("install_failed", self.lang))
                    return
                popup = ctk.CTkToplevel(self)
                popup.title("Mod files checklist")
                popup.geometry("620x420")
                popup.transient(self)
                frame = ctk.CTkScrollableFrame(popup)
                frame.pack(fill="both", expand=True, padx=16, pady=16)
                if contents["readme"]:
                    ctk.CTkLabel(frame, text="README", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
                    readme_box = ctk.CTkTextbox(frame, height=90)
                    readme_box.pack(fill="x")
                    readme_box.insert("1.0", contents["readme"][:4000])
                    readme_box.configure(state="disabled")
                variables = {}
                for name in contents["files"]:
                    var = ctk.BooleanVar(value=True)
                    variables[name] = var
                    ctk.CTkCheckBox(frame, text=name, variable=var).pack(anchor="w", pady=2)

                def install_selected():
                    selected = [name for name, var in variables.items() if var.get()]
                    success = self.isolator.install_selected_mod_files(path, self.edition, selected)
                    popup.destroy()
                    messagebox.showinfo(
                        get_text("app_title", self.lang),
                        get_text("install_success" if success else "install_failed", self.lang),
                    )

                ctk.CTkButton(popup, text="Install selected", command=install_selected).pack(pady=(0, 16))
                return
            success = self.isolator.install_mod_archive(path, self.edition)
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("install_success" if success else "install_failed", self.lang),
            )

    def on_risk_scan(self):
        path = filedialog.askopenfilename(
            title=get_text("risk_scan_title", self.lang),
            filetypes=[("Mod files", "*.asi *.dll *.zip *.oiv"), ("All files", "*.*")],
        )
        if not path:
            return
        analyzer = DeepCrashAnalyzer(
            self._active_config().get("game_path", ""),
            self._active_config().get("documents_path", ""),
        )
        result = analyzer.scan_mod_risk(path)
        self.forensics_textbox.delete("1.0", "end")
        self.forensics_textbox.insert(
            "1.0",
            f"{get_text('risk_label', self.lang)} {result['risk']}%\n"
            + "\n".join(result["issues"]),
        )

    def on_open_openiv(self):
        path = self.config_mgr.detect_tool_path("OpenIV")
        if not path:
            path = filedialog.askopenfilename(
                title="Browse / حدد المسار يدوياً",
                filetypes=[("OpenIV.exe", "OpenIV.exe"), ("Executable", "*.exe")],
            )
            if path:
                self.config_mgr.set_tool_path("OpenIV", path)
        if path:
            subprocess.Popen([path], cwd=os.path.dirname(path))
            return
        messagebox.showinfo(get_text("app_title", self.lang), get_text("openiv_missing", self.lang))

    def on_open_blender(self):
        path = self.config_mgr.detect_tool_path("Blender")
        if not path:
            path = filedialog.askopenfilename(
                title="Browse / حدد المسار يدوياً",
                filetypes=[("blender.exe", "blender.exe"), ("Executable", "*.exe")],
            )
            if path:
                self.config_mgr.set_tool_path("Blender", path)
        if path:
            subprocess.Popen([path], cwd=os.path.dirname(path))
            return
        messagebox.showinfo(get_text("app_title", self.lang), get_text("blender_missing", self.lang))

    def on_official_source(self):
        webbrowser.open("https://www.gta5-mods.com/")

    def _live_mod_check(self):
        snapshot = self.isolator.live_mod_snapshot(self.edition)
        if snapshot != self._mod_snapshot:
            self._mod_snapshot = snapshot
            self._update_status()
            self._refresh_quarantine_tab()
        self.after(3000, self._live_mod_check)

    def toggle_theme(self):
        self.theme = "Light" if self.theme == "Dark" else "Dark"
        ctk.set_appearance_mode(self.theme)
        self.config_mgr.set_theme(self.theme)
        self._update_ui_texts()
        self.after(250, self._apply_window_effects)

    def toggle_rgb(self):
        self.rgb_enabled = not self.rgb_enabled
        self.config_mgr.set_rgb(self.rgb_enabled)
        if self.rgb_enabled:
            self._rgb_running = True
            self._start_rgb_border_animation()
        else:
            self._rgb_running = False
            self._restore_button_borders()
        self._update_ui_texts()

    def on_blur_changed(self, value):
        self.blur = max(0.45, min(1.0, float(value)))
        self.config_mgr.set_blur(self.blur)
        self.attributes("-alpha", self.blur)
        if hasattr(self, "blur_label"):
            self.blur_label.configure(
                text=f"{get_text('blur_label', self.lang)} "
                f"{int(round(self.blur * 100))}%"
            )

    def _set_taskbar_icon(self, icon_image):
        apply_app_icon(self)
        try:
            photo = ImageTk.PhotoImage(icon_image)
            self.iconphoto(True, photo)
            self._taskbar_icon_photo = photo
        except (OSError, TypeError, AttributeError) as exc:
            print(f"Unable to set taskbar icon photo: {exc}")

    def _apply_window_effects(self):
        apply_app_icon(self)
        self._apply_blur()

    def show_icon_info(self):
        popup = ctk.CTkToplevel(self)
        popup.title(get_text("about_title", self.lang))
        apply_app_icon(popup)
        popup.geometry("520x300")
        popup.resizable(False, False)
        self._force_popup_top(popup)
        card = ctk.CTkFrame(
            popup,
            bg_color="transparent",
            fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
            corner_radius=18,
            border_width=1,
            border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
        )
        card.pack(fill="both", expand=True, padx=20, pady=20)
        ctk.CTkLabel(
            card,
            text=get_text("about_title", self.lang),
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(padx=24, pady=(24, 8))
        ctk.CTkLabel(
            card,
            text=get_text("about_version", self.lang),
            font=ctk.CTkFont(size=13),
        ).pack(padx=24, pady=(0, 4))
        ctk.CTkLabel(
            card,
            text=get_text("about_developer", self.lang),
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=MAC_BLUE,
        ).pack(padx=24, pady=(0, 18))
        links = ctk.CTkFrame(
            card, bg_color="transparent", fg_color="transparent"
        )
        links.pack(fill="x", padx=24)
        for column in range(4):
            links.grid_columnconfigure(column, weight=1, uniform="about_links")
        ctk.CTkButton(
            links,
            text=get_text("github_btn", self.lang),
            command=lambda: webbrowser.open("https://github.com/VortexModLabs"),
            corner_radius=14,
            fg_color=MAC_BLUE,
            hover_color=MAC_PRESSED_BLUE,
        ).grid(row=0, column=0, sticky="ew", padx=4)
        ctk.CTkButton(
            links,
            text=get_text("youtube_btn", self.lang),
            command=lambda: webbrowser.open("https://www.youtube.com/@VortexModLabs"),
            corner_radius=14,
            fg_color=MAC_RED,
            hover_color=MAC_PRESSED_RED,
        ).grid(row=0, column=1, sticky="ew", padx=4)
        ctk.CTkButton(
            links,
            text=get_text("official_source_btn", self.lang),
            command=self.on_official_source,
            corner_radius=14,
            fg_color=MAC_PURPLE,
            hover_color=MAC_PRESSED_PURPLE,
        ).grid(row=0, column=2, sticky="ew", padx=4)
        ctk.CTkButton(
            links,
            text="TikTok",
            command=lambda: webbrowser.open(
                "https://www.tiktok.com/@VortexModLabs"
            ),
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        ).grid(row=0, column=3, sticky="ew", padx=4)
        ctk.CTkButton(
            card,
            text=get_text("close_btn", self.lang),
            command=popup.destroy,
            corner_radius=14,
            fg_color=MAC_GREEN,
            hover_color=MAC_PRESSED_GREEN,
        ).pack(pady=(20, 0))

    def _force_popup_top(self, popup):
        popup.transient(self)
        popup.attributes("-topmost", True)
        popup.lift()
        popup.focus_force()
        popup.grab_set()

    def _apply_blur(self):
        self.configure(fg_color=(MAC_LIGHT_BG, MAC_DARK_BG))
        self.attributes("-alpha", self.blur)

    def _start_rgb_border_animation(self):
        self._rgb_colors = ("#55D6FF", "#4BE19A", "#FFD666")
        self._rgb_running = True
        self.after(160, self._animate_rgb_borders)

    def _animate_rgb_borders(self):
        if not self._rgb_running:
            return
        try:
            color = self._rgb_colors[self._rgb_index]
            self._rgb_index = (self._rgb_index + 1) % len(self._rgb_colors)
            for widget in self._all_widgets():
                if isinstance(widget, ctk.CTkButton):
                    if widget not in self._button_original_border_widths:
                        self._button_original_border_widths[widget] = (
                            widget.cget("border_width"),
                            widget.cget("border_color"),
                        )
                    widget.configure(border_width=2, border_color=color)
            self.after(160, self._animate_rgb_borders)
        except (OSError, TypeError, AttributeError) as exc:
            print(f"Unable to animate RGB button borders: {exc}")

    def _restore_button_borders(self):
        for widget in self._all_widgets():
            if isinstance(widget, ctk.CTkButton):
                original_width, original_color = (
                    self._button_original_border_widths.get(widget, (0, None))
                )
                options = {"border_width": original_width}
                if original_color is not None:
                    options["border_color"] = original_color
                widget.configure(**options)

    def _all_widgets(self):
        widgets = []
        pending = [self]
        while pending:
            widget = pending.pop()
            widgets.append(widget)
            pending.extend(widget.winfo_children())
        return widgets

    def on_edition_changed(self, value):
        if value == get_text("edition_legacy", self.lang):
            value = "legacy"
        elif value == get_text("edition_enhanced", self.lang):
            value = "enhanced"
        self.edition = value
        self.config_mgr.set_active_edition(value)
        self.watcher.set_target_exe(self.config_mgr.get_game_exe(value))
        self._apply_mode_watch_state()
        self._update_ui_texts()

    def _update_ui_texts(self):
        lang = self.lang
        if hasattr(self, "watchlist_title_label"):
            self.watchlist_title_label.configure(text=get_text("watchlist_title", lang))
            self.watch_profile_entry.configure(placeholder_text=get_text("watchlist_profile_placeholder", lang))
            self.watchlist_sync_btn.configure(text=get_text("watchlist_sync", lang))
            self.watchlist_check_btn.configure(text=get_text("watchlist_check", lang))
        if hasattr(self, "isolate_file_btn"):
            self.isolate_file_btn.configure(text=get_text("isolate_this_file", lang))
            self.isolate_mod_btn.configure(text=get_text("isolate_entire_mod", lang))
            self.repair_file_btn.configure(text=get_text("repair_file", lang))
        self._update_clean_fingerprint_badge()
        self._update_battleye_status()
        if hasattr(self, "top_fingerprint_btn"):
            self.top_fingerprint_btn.configure(text=get_text("save_fingerprint", lang))
        if hasattr(self, "launch_fivem_dashboard_btn"):
            self.launch_fivem_dashboard_btn.configure(text=get_text("launch_fivem", lang))
            self.launch_discord_dashboard_btn.configure(text=get_text("launch_discord", lang))
            self.essential_mods_btn.configure(text="📚 " + get_text("essential_guide", lang))
            self.uninstall_mod_btn.configure(text="🗑️ " + get_text("uninstall_mod", lang))
        self.title(f"{get_text('app_title', lang)} v{APP_VERSION}")
        self.title_label.configure(text=get_text("app_title", lang))
        self.subtitle_label.configure(text=get_text("app_subtitle", lang))
        self.subtitle_label.configure(
            text=f"{get_text('app_subtitle', lang)} • VortexModLabs"
        )
        self.theme_btn.configure(
            text=f"☀️ {get_text('theme_light', lang)}"
            if self.theme == "Dark"
            else f"🌙 {get_text('theme_dark', lang)}"
        )
        self.rgb_btn.configure(
            text=f"🌈 {get_text('rgb_on' if self.rgb_enabled else 'rgb_off', lang)}"
        )
        self.blur_label.configure(
            text=f"{get_text('blur_label', lang)} "
            f"{int(round(self.blur * 100))}%"
        )
        self.ai_header_label.configure(text=get_text("ai_panel_header", lang))
        self.ai_save_key_btn.configure(text=get_text("ai_save_settings", lang))
        self.get_api_key_btn.configure(text=get_text("get_api_key_btn", lang))
        self.ai_key_entry.configure(
            placeholder_text=get_text("ai_api_key_placeholder", lang)
        )
        self.ai_provider_var.set(self.config_mgr.get_ai_provider())
        models = AI_MODELS.get(self.config_mgr.get_ai_provider(), [])
        self.ai_model_menu.configure(values=models)
        current_model = self.config_mgr.get_ai_model()
        self.ai_model_var.set(current_model if current_model in models else (models[0] if models else ""))
        self.ai_saved_badge.configure(text="")
        self._refresh_profiles_ui()
        self.profile_title_label.configure(text=get_text("profile_title", lang))
        self.profile_create_btn.configure(text=get_text("profile_create_btn", lang))
        self.profile_save_btn.configure(text=get_text("profile_save_btn", lang))
        self.profile_rename_btn.configure(text=get_text("profile_rename_btn", lang))
        self.profile_delete_btn.configure(text=get_text("profile_delete_btn", lang))
        self.profile_delete_all_btn.configure(text=get_text("profile_delete_all_btn", lang))
        self.edition_segmented.configure(
            values=[
                get_text("edition_legacy", lang),
                get_text("edition_enhanced", lang),
            ]
        )
        self.edition_segmented.set(
            get_text("edition_legacy" if self.edition == "legacy" else "edition_enhanced", lang)
        )
        self.lang_var.set(self._language_name(lang))

        dynamic_values = [
            get_text("tab_dashboard", lang),
            get_text("tab_forensics", lang),
            get_text("tab_quarantine", lang),
            get_text("tab_watchlist", lang),
            get_text("tab_settings", lang),
        ]
        self.dynamic_nav_segmented.configure(values=dynamic_values)
        self._dynamic_nav_lookup = {
            get_text("tab_dashboard", lang): "Dashboard",
            get_text("tab_forensics", lang): "Crash Analyzer",
            get_text("tab_quarantine", lang): "Quarantine",
            get_text("tab_watchlist", lang): "5mod Watchlist",
            get_text("tab_settings", lang): "Settings",
        }
        current_name = self.tabview.get()
        current_internal = next(
            (
                key
                for key, name in self._tab_names.items()
                if name == current_name
            ),
            None,
        )
        current_translation_key = {
            "Dashboard": "tab_dashboard",
            "Crash Analyzer": "tab_forensics",
            "Quarantine": "tab_quarantine",
            "5mod Watchlist": "tab_watchlist",
            "Settings": "tab_settings",
        }.get(current_internal)
        if current_translation_key:
            self.dynamic_nav_segmented.set(get_text(current_translation_key, lang))

        cfg = self._active_config()
        path = cfg.get("game_path", "")
        self.path_title.configure(text=get_text("game_path_label", lang))
        self.path_label.configure(
            text=path or get_text("path_not_set", lang),
            text_color="#3fd97d" if self.config_mgr.validate_game_path(path, self.edition) else "#ff5555",
        )
        self.docs_label.configure(
            text=f"{get_text('documents_path_label', lang)} {cfg.get('documents_path', '')}"
        )
        self.autodetect_btn.configure(text=f"🔎 {get_text('autodetect_btn', lang)}")
        self.change_path_btn.configure(text=f"📁 {get_text('change_path', lang)}")
        self.status_title.configure(text=get_text("status_label", lang))
        self._update_status()

        self.modes_title.configure(text=get_text("modes_header", lang))
        for key, button in self.mode_buttons.items():
            button.configure(text=get_text(f"mode_{key}_btn", lang))
        self.save_whitelist_btn.configure(text=f"🛡️ {get_text('save_whitelist_btn', lang)}")
        self.launch_btn.configure(text=f"▶️ {get_text('launch_current_btn', lang)}")
        self.force_kill_btn.configure(text=f"⛔ {get_text('force_kill_btn', lang)}")
        self.scan_crash_btn.configure(text=f"🔍 {get_text('scan_crash_btn', lang)}")
        self.quarantine_suspect_btn.configure(
            text=f"🧰 {get_text('quarantine_suspect_btn', lang)}"
        )
        self.copy_report_btn.configure(
            text=f"📋 {get_text('copy_report_btn', lang)}"
        )
        self.ai_diagnosis_btn.configure(
            text=f"🤖 {get_text('ai_diagnosis_btn', lang)}"
        )
        self.repair_btn.configure(text=get_text("repair_btn", lang))
        self.reinstall_btn.configure(text=get_text("reinstall_btn", lang))
        self.isolate_btn.configure(text=get_text("isolate_btn", lang))
        if hasattr(self, "openiv_installer_btn"):
            self.openiv_installer_btn.configure(text=get_text("openiv_installer", lang))
            self.general_installer_btn.configure(text=get_text("general_installer", lang))
        self.risk_scan_btn.configure(text=get_text("risk_scan_btn", lang))
        self.openiv_btn.configure(text=get_text("openiv_btn", lang))
        self.blender_btn.configure(text=get_text("blender_btn", lang))
        self.official_btn.configure(text=get_text("official_source_btn", lang))
        self.quarantine_header.configure(
            text=get_text("quarantined_items_header", lang)
        )
        self.settings_header.configure(text=get_text("settings_header", lang))
        self.hotkey_info.configure(text=get_text("hotkey_info", lang))
        self.threshold_info.configure(text=get_text("freeze_threshold_info", lang))
        self.isolation_path_label.configure(
            text=f"{get_text('isolation_path_label', lang)} "
            f"{self._mask_username(self.config_mgr.get_storage_path(self.edition))}"
        )
        self.quarantine_path_label.configure(
            text=f"{get_text('quarantine_path_label', lang)} "
            f"{self._mask_username(self.config_mgr.get_quarantine_path(self.edition))}"
        )
        self.save_backup_path_label.configure(
            text=f"{get_text('save_backup_path_label', lang)} "
            f"{self._mask_username(self.config_mgr.get_save_backup_path())}"
        )
        self.open_storage_btn.configure(text=f"📂 {get_text('open_storage_btn', lang)}")
        self.open_isolation_btn.configure(
            text=f"📁 {get_text('open_isolation_btn', lang)}"
        )
        self.open_quarantine_btn.configure(
            text=f"🗃️ {get_text('open_quarantine_btn', lang)}"
        )
        self.open_game_btn.configure(text=f"🎮 {get_text('open_game_btn', lang)}")
        self.restore_save_backup_btn.configure(
            text=f"⏪ {get_text('restore_save_backup_btn', lang)}"
        )
        self.open_save_backup_btn.configure(
            text=f"📁 {get_text('open_save_backup_btn', lang)}"
        )
        self.backup_save_now_btn.configure(
            text=f"💾 {get_text('backup_save_now_btn', lang)}"
        )
        tab_names = [
            ("Dashboard", "tab_dashboard"),
            ("Crash Analyzer", "tab_forensics"),
            ("Quarantine", "tab_quarantine"),
            ("Settings", "tab_settings"),
        ]
        for internal_name, key in tab_names:
            old_name = self._tab_names[internal_name]
            new_name = get_text(key, lang)
            if old_name != new_name:
                try:
                    self.tabview.rename(old_name, new_name)
                except ValueError:
                    pass
            self._tab_names[internal_name] = new_name

        if self.last_forensics_report:
            self._display_forensics_report(self.last_forensics_report)
        else:
            self.forensics_textbox.delete("1.0", "end")
            self.forensics_textbox.insert("1.0", get_text("scan_prompt", lang))
        self._refresh_quarantine_tab()

    def _update_status(self):
        cfg = self._active_config()
        path = cfg.get("game_path", "")
        running, _ = is_game_running()
        if not path or not self.config_mgr.validate_game_path(path, self.edition):
            text, color = get_text("status_unconfigured", self.lang), "#ff5555"
        elif running:
            text, color = get_text("status_running", self.lang), MAC_BLUE
        elif cfg.get("operational_mode") == "mods":
            text, color = get_text("status_mods", self.lang), MAC_PURPLE
        else:
            text, color = get_text("status_clean", self.lang), MAC_GREEN
        self.status_label.configure(text=text, text_color=color)
        self._status_dot_color = color
        self.status_dot.configure(text_color=color)

    def _active_config(self):
        return self.config_mgr.get_edition_config(self.edition)

    def _show_error(self, message):
        messagebox.showerror(get_text("app_title", self.lang), message)

    def on_autodetect_path(self):
        path = self.config_mgr.auto_detect_game_path(self.edition)
        if path:
            self._active_config()["game_path"] = path
            self.config_mgr.save_edition_config(self.edition)
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("autodetect_success", self.lang, path=path),
            )
            self._update_ui_texts()
            return
        messagebox.showwarning(
            get_text("app_title", self.lang),
            get_text("autodetect_fail", self.lang),
        )
        self.on_change_path()

    def on_change_path(self):
        path = filedialog.askdirectory(title=get_text("change_path", self.lang))
        if not path:
            return
        if not self.config_mgr.validate_game_path(path, self.edition):
            self._show_error(
                get_text(
                    "game_not_found_err",
                    self.lang,
                    exe=self.config_mgr.get_game_exe(self.edition),
                )
            )
            return
        self._active_config()["game_path"] = path
        self.config_mgr.save_edition_config(self.edition)
        self._update_ui_texts()

    def _prepare_clean_state(self):
        if not self._active_config().get("whitelist"):
            raise RuntimeError(get_text("whitelist_required", self.lang))
        moved = self.isolator.switch_to_online_mode(self.edition)
        self.watcher.stop()
        if not self.isolator.verify_clean_state(self.edition):
            raise RuntimeError(get_text("clean_verify_failed", self.lang))
        self._active_config()["operational_mode"] = "clean"
        self.config_mgr.save_edition_config(self.edition)
        return moved

    def on_pure_clean(self):
        try:
            moved = self._prepare_clean_state()
            self._active_config()["operational_mode"] = "pure"
            self.config_mgr.save_edition_config(self.edition)
            self.isolator.prepare_launch_mode(online=True)
            self._update_battleye_status(True)
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("mode_pure_success", self.lang, count=moved),
            )
            self._animate_mode_transition("pure")
        except (RuntimeError, OSError, ValueError) as exc:
            self._show_error(str(exc))

    def on_gta_online(self):
        try:
            moved = self._prepare_clean_state()
            self._active_config()["operational_mode"] = "online"
            self.config_mgr.save_edition_config(self.edition)
            self.isolator.prepare_launch_mode(online=True)
            self._update_battleye_status(True)
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("mode_online_success", self.lang, count=moved),
            )
            self._animate_mode_transition("online")
        except (RuntimeError, OSError, ValueError) as exc:
            self._show_error(str(exc))

    def on_fivem(self):
        try:
            moved = self._prepare_clean_state()
            self._active_config()["operational_mode"] = "fivem"
            self.config_mgr.save_edition_config(self.edition)
            self.isolator.prepare_launch_mode(online=False)
            self._update_battleye_status(False)
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("mode_fivem_success", self.lang, count=moved),
            )
            self._animate_mode_transition("fivem")
            self._launch_fivem()
        except (RuntimeError, OSError, ValueError) as exc:
            self._show_error(str(exc))

    def on_single_player_mods(self):
        try:
            self.config_mgr.backup_saves(self.edition)
            restored = self.isolator.switch_to_mods_mode(self.edition)
            self._active_config()["operational_mode"] = "mods"
            self.config_mgr.save_edition_config(self.edition)
            self.isolator.prepare_launch_mode(online=False)
            self._update_battleye_status(False)
            self.watcher.start()
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("mode_mods_success", self.lang, count=restored),
            )
            self._animate_mode_transition("mods")
        except (RuntimeError, OSError, ValueError) as exc:
            self._show_error(str(exc))

    def _apply_mode_watch_state(self):
        cfg = self._active_config()
        if cfg.get("operational_mode") == "mods":
            self.watcher.start()
        else:
            self.watcher.stop()

    def on_launch_current_mode(self):
        mode = self._active_config().get("operational_mode", "pure")
        if mode == "fivem":
            self._launch_fivem()
        elif mode == "mods":
            self._launch_story()
        elif mode == "online":
            self._launch_story(online=True)
        else:
            self._show_error(get_text("pure_no_launch", self.lang))

    def _launch_story(self, online=False):
        cfg = self._active_config()
        path = cfg.get("game_path", "")
        exe = os.path.join(path, self.config_mgr.get_game_exe(self.edition))
        if not path or not os.path.isfile(exe):
            self._show_error(get_text("game_not_found_err", self.lang, exe=os.path.basename(exe)))
            return
        try:
            battl_eye_arg = self.isolator.prepare_launch_mode(online)
            args = [exe, "-online"] if online else [exe]
            if battl_eye_arg:
                args.append(battl_eye_arg)
            subprocess.Popen(args, cwd=path)
        except OSError as exc:
            self._show_error(str(exc))

    def _launch_fivem(self):
        path = self.config_mgr.detect_tool_path("FiveM")
        if not path:
            path = filedialog.askopenfilename(
                title=get_text("select_fivem", self.lang),
                filetypes=[("FiveM", "FiveM.exe"), ("Executable", "*.exe")],
            )
            if path:
                self.config_mgr.set_tool_path("FiveM", path)
        if not path:
            self._show_error(get_text("fivem_not_found", self.lang))
            return
        try:
            subprocess.Popen([path], cwd=os.path.dirname(path))
            discord = self.config_mgr.detect_tool_path("Discord")
            if not discord:
                discord = filedialog.askopenfilename(
                    title="Browse Discord / حدد مسار Discord يدوياً",
                    filetypes=[("Discord.exe", "Discord.exe"), ("Executable", "*.exe")],
                )
                if discord:
                    self.config_mgr.set_tool_path("Discord", discord)
            if discord and os.path.isfile(discord):
                subprocess.Popen([discord], cwd=os.path.dirname(discord))
        except OSError as exc:
            self._show_error(str(exc))

    def on_save_whitelist(self):
        try:
            count = self.isolator.save_clean_fingerprint(self.edition)
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("whitelist_saved_success", self.lang, count=count),
            )
            self._update_clean_fingerprint_badge()
        except (RuntimeError, OSError, ValueError) as exc:
            self._show_error(str(exc))

    def _auto_capture_clean_fingerprint(self):
        cfg = self._active_config()
        if not cfg.get("game_path"):
            self._update_clean_fingerprint_badge()
            return
        if cfg.get("whitelist") and not self.isolator.clean_fingerprint_exists():
            try:
                self.isolator.save_clean_fingerprint(self.edition)
            except (RuntimeError, OSError, ValueError):
                pass
            self._update_clean_fingerprint_badge()
            return
        if self.isolator.clean_fingerprint_exists():
            self._update_clean_fingerprint_badge()
            return
        game_path = cfg.get("game_path", "")
        if not self.config_mgr.validate_game_path(game_path, self.edition):
            self._update_clean_fingerprint_badge()
            return
        suspicious_roots = ("scripts", "plugins")
        suspicious = any(
            os.path.isdir(os.path.join(game_path, name))
            and os.listdir(os.path.join(game_path, name))
            for name in suspicious_roots
        )
        suspicious = suspicious or any(
            name.lower().endswith((".asi", ".dll", ".oiv"))
            for name in os.listdir(game_path)
        )
        if suspicious:
            self._update_clean_fingerprint_badge()
            return
        try:
            self.isolator.save_clean_fingerprint(self.edition)
        except (RuntimeError, OSError, ValueError):
            pass
        self._update_clean_fingerprint_badge()

    def on_uninstall_mod_by_files(self):
        target = filedialog.askopenfilename(
            title="Uninstall Specific Mod by Files",
            filetypes=[("Mod package", "*.zip *.rar *.7z *.oiv"), ("All files", "*.*")],
        )
        if not target:
            target = filedialog.askdirectory(title="Select extracted mod folder")
        if not target:
            return
        cleanup_target = None
        if os.path.isfile(target) and target.lower().endswith((".rar", ".7z", ".oiv")):
            import tempfile
            cleanup_target = tempfile.mkdtemp(prefix="warden_uninstall_")
            try:
                if target.lower().endswith(".oiv"):
                    import zipfile
                    with zipfile.ZipFile(target) as archive:
                        archive.extractall(cleanup_target)
                elif target.lower().endswith(".7z"):
                    import importlib
                    try:
                        py7zr = importlib.import_module("py7zr")
                    except ImportError as exc:
                        raise RuntimeError("7z support requires the optional 'py7zr' package") from exc
                    with py7zr.SevenZipFile(target, "r") as archive:
                        archive.extractall(cleanup_target)
                else:
                    import importlib
                    try:
                        rarfile = importlib.import_module("rarfile")
                    except ImportError as exc:
                        raise RuntimeError("RAR support requires the optional 'rarfile' package") from exc
                    with rarfile.RarFile(target) as archive:
                        archive.extractall(cleanup_target)
                target = cleanup_target
            except Exception as exc:
                shutil.rmtree(cleanup_target, ignore_errors=True)
                cleanup_target = None
                self._show_error(f"Could not extract target package: {exc}")
                return
        protected = {
            "scripthookv.dll", "dinput8.dll", "openiv.asi", "openrpf.asi",
            "heapadjuster.asi", "packfilelimitadjuster.asi", "gameconfig.xml",
            "dlclist.xml", "update.rpf",
        }
        candidates = []
        if os.path.isdir(target):
            for current, _, files in os.walk(target):
                for name in files:
                    full = os.path.join(current, name)
                    candidates.append((os.path.relpath(full, target), full))
        elif target.lower().endswith(".zip"):
            import zipfile
            with zipfile.ZipFile(target) as archive:
                for name in archive.namelist():
                    if not name.endswith("/"):
                        candidates.append((name.replace("\\", "/"), name))
        game_path = self._active_config().get("game_path", "")
        matches = []
        for rel, source in candidates:
            base = os.path.basename(rel).lower()
            if base in protected or base.startswith("scripthookvdotnet"):
                continue
            target_path = os.path.join(game_path, rel)
            if os.path.isfile(target_path):
                matches.append((rel, target_path))
        preview = "\n".join(rel for rel, _ in matches[:200]) or "No unique matching installed files found."
        if not messagebox.askyesno("Surgical Uninstaller Preview", preview + "\n\nDelete these files?"):
            return
        deleted = 0
        for _, path in matches:
            try:
                os.remove(path)
                deleted += 1
            except OSError:
                pass
        if cleanup_target:
            shutil.rmtree(cleanup_target, ignore_errors=True)
        messagebox.showinfo(get_text("app_title", self.lang), f"Deleted {deleted} matching mod file(s).")

    def _update_clean_fingerprint_badge(self):
        saved = self.isolator.clean_fingerprint_exists() or bool(self._active_config().get("whitelist"))
        if hasattr(self, "clean_fingerprint_badge"):
            self.clean_fingerprint_badge.configure(
                text=get_text("fingerprint_saved" if saved else "fingerprint_missing", self.lang),
                text_color=MAC_GREEN if saved else "#F5A623",
            )
        if hasattr(self, "top_fingerprint_status"):
            self.top_fingerprint_status.configure(
                text=get_text("fingerprint_saved" if saved else "fingerprint_missing", self.lang),
                text_color=MAC_GREEN if saved else "#F5A623",
            )

    def on_force_kill(self):
        killed = self.watcher.force_kill_target_process()
        messagebox.showinfo(
            get_text("app_title", self.lang),
            get_text("force_kill_success" if killed else "force_kill_none", self.lang),
        )

    def on_crash_or_kill_detected(self, reason):
        self.after(0, lambda: self._handle_crash(reason))

    def _handle_crash(self, reason):
        self.forensics_textbox.delete("1.0", "end")
        self.forensics_textbox.insert(
            "1.0", f"{get_text('crash_detected', self.lang)}: {reason}\n\n"
        )
        self._run_forensics_scan()

    def on_manual_scan_crash(self):
        self.forensics_textbox.delete("1.0", "end")
        self.forensics_textbox.insert("1.0", get_text("scanning", self.lang))
        threading.Thread(target=self._run_forensics_scan, daemon=True).start()

    def copy_crash_report(self):
        report = self.last_forensics_report
        if not report:
            self._show_error(get_text("no_report", self.lang))
            return
        edition_name = get_text(
            "edition_legacy" if self.edition == "legacy" else "edition_enhanced",
            self.lang,
        )
        cause = self._translate_root_cause(report.get("root_cause", ""))
        suspect = report.get("suspect_file_path", "")
        recent_logs = report.get("log_evidence", [])
        warning = report.get("script_hook_warning", "")
        summary_lines = [
            f"Game Edition: {edition_name}",
            f"Crash Cause: {cause}",
            f"Suspect File Path: {suspect}",
        ]
        if warning:
            summary_lines.append(f"ScriptHookV Warning: {warning}")
        summary_lines.append("Recent Logs:")
        summary_lines.extend(recent_logs[:10])
        summary = "\n".join(summary_lines)
        self.clipboard_clear()
        self.clipboard_append(summary)
        self.update()
        messagebox.showinfo(
            get_text("app_title", self.lang),
            get_text("report_copied", self.lang),
        )

    def _run_forensics_scan(self):
        cfg = self._active_config()
        report = DeepCrashAnalyzer(
            cfg.get("game_path", ""), cfg.get("documents_path", "")
        ).analyze_crash()
        self.after(0, lambda: self._display_forensics_report(report))

    def _display_forensics_report(self, report):
        self.last_forensics_report = report
        lines = [
            f"{get_text('timestamp', self.lang)}: {report.get('timestamp', '')}",
            f"{get_text('root_cause_label', self.lang)} "
            f"{self._translate_root_cause(report.get('root_cause', ''))}",
            f"{get_text('suspect_file_found', self.lang, file=report.get('suspect_filename', ''))}",
            f"{get_text('path_label', self.lang)} {report.get('suspect_file_path', '')}",
            f"Recommended Solution: {report.get('recommended_solution', '')}",
            f"Crash Probability: {report.get('crash_probability', 0)}%",
            "",
            get_text("log_evidence_label", self.lang),
        ]
        if report.get("missing_essentials"):
            lines.append("Missing Essentials: " + ", ".join(report["missing_essentials"]))
        lines.extend(report.get("log_evidence", []))
        if report.get("script_hook_warning"):
            lines.append("")
            lines.append(report["script_hook_warning"])
        self.forensics_textbox.delete("1.0", "end")
        self.forensics_textbox.insert("1.0", "\n".join(lines))

    def _translate_root_cause(self, root_cause):
        lower = root_cause.lower()
        if "script log error" in lower:
            key = "root_cause_script"
        elif "0xc0000005" in lower or "access violation" in lower:
            key = "root_cause_access"
        elif "memory heap" in lower or "embeddedalloc" in lower:
            key = "root_cause_heap"
        elif "directx" in lower or "d3d" in lower:
            key = "root_cause_directx"
        elif "illegal instruction" in lower or "0xc000001d" in lower:
            key = "root_cause_illegal"
        elif "recently added" in lower or "modified mod" in lower:
            key = "root_cause_recent"
        elif "launcher" in lower or "engine error" in lower:
            key = "root_cause_launcher"
        elif "windows application" in lower or "event" in lower:
            key = "root_cause_windows"
        elif "non-responsive" in lower or "forced closed" in lower:
            key = "root_cause_unknown"
        else:
            key = "root_cause_unknown"
        return get_text(key, self.lang)

    def on_quarantine_suspect(self):
        report = self.last_forensics_report
        suspect = report.get("suspect_file_path", "") if report else ""
        if not suspect or not os.path.isfile(suspect):
            self._show_error(get_text("no_suspect", self.lang))
            return
        item = self.quarantine_mgr.quarantine_file(
            suspect, self.edition, report.get("root_cause", "")
        )
        if item:
            messagebox.showinfo(
                get_text("app_title", self.lang),
                get_text("quarantine_success", self.lang),
            )
            self._refresh_quarantine_tab()
        else:
            self._show_error(get_text("quarantine_failed", self.lang))

    def _refresh_quarantine_tab(self):
        if not hasattr(self, "quarantine_scroll"):
            return
        for widget in self.quarantine_scroll.winfo_children():
            widget.destroy()
        items = self.quarantine_mgr.get_quarantine_items(self.edition)
        if not items:
            ctk.CTkLabel(
                self.quarantine_scroll, text=get_text("quarantine_empty", self.lang)
            ).pack(padx=12, pady=12)
            return
        for item in items:
            row = ctk.CTkFrame(
                self.quarantine_scroll,
                bg_color="transparent",
                corner_radius=18,
                fg_color=(MAC_LIGHT_CARD, MAC_DARK_CARD),
                border_width=1,
                border_color=(MAC_LIGHT_BORDER, MAC_DARK_BORDER),
            )
            row.pack(fill="x", padx=6, pady=5)
            ctk.CTkLabel(row, text=item.get("filename", ""), anchor="w").pack(
                side="left", padx=12
            )
            ctk.CTkButton(
                row,
                bg_color="transparent",
                text=get_text("delete_quarantine_btn", self.lang),
                width=100,
                corner_radius=14,
                fg_color=MAC_RED,
                hover_color=MAC_PRESSED_RED,
                command=lambda item_id=item["id"]: self._delete_quarantined(item_id),
            ).pack(side="right", padx=5, pady=6)
            ctk.CTkButton(
                row,
                bg_color="transparent",
                text=get_text("restore_mod_btn", self.lang),
                width=100,
                corner_radius=14,
                fg_color=MAC_BLUE,
                hover_color=MAC_PRESSED_BLUE,
                command=lambda item_id=item["id"]: self._restore_quarantined(item_id),
            ).pack(side="right", padx=5, pady=6)

    def _restore_quarantined(self, item_id):
        if not self.quarantine_mgr.restore_file(item_id):
            self._show_error(get_text("restore_failed", self.lang))
        self._refresh_quarantine_tab()

    def _delete_quarantined(self, item_id):
        if not self.quarantine_mgr.delete_file(item_id):
            self._show_error(get_text("delete_failed", self.lang))
        self._refresh_quarantine_tab()

    def open_storage_folder(self):
        self._open_folder(self.config_mgr.get_storage_path(self.edition))

    def open_isolation_folder(self):
        self._open_folder(self.config_mgr.get_storage_path(self.edition))

    def open_quarantine_folder(self):
        self._open_folder(self.config_mgr.get_quarantine_path(self.edition))

    def open_save_backup_folder(self):
        self._open_folder(self.config_mgr.get_save_backup_path())

    def on_restore_save_backup(self):
        try:
            restored = self.config_mgr.restore_latest_save_backup(self.edition)
            if restored:
                messagebox.showinfo(
                    get_text("app_title", self.lang),
                    get_text("save_backup_restored", self.lang),
                )
            else:
                self._show_error(get_text("save_backup_missing", self.lang))
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))

    def on_backup_save_now(self):
        try:
            backup_path = self.config_mgr.backup_saves(self.edition)
            if backup_path:
                messagebox.showinfo(
                    get_text("app_title", self.lang),
                    get_text("save_backup_created", self.lang),
                )
            else:
                self._show_error(get_text("save_backup_failed", self.lang))
        except (OSError, shutil.Error, ValueError) as exc:
            self._show_error(str(exc))

    def open_game_folder(self):
        self._open_folder(self._active_config().get("game_path", ""))

    def _open_folder(self, path):
        if not path:
            self._show_error(get_text("folder_missing", self.lang))
            return
        os.makedirs(path, exist_ok=True)
        os.startfile(path)

    def on_close(self):
        self._status_pulse_running = False
        self._rgb_running = False
        self.watcher.stop()
        self.destroy()


if __name__ == "__main__":
    app = GTAVModShieldApp()
    app.mainloop()
