# -*- coding: utf-8 -*-
import os
import shutil
import sys
import ctypes
import tkinter as tk
from tkinter import filedialog, messagebox


def resource_path(relative_path):
    base = getattr(sys, "_MEIPASS", os.path.dirname(__file__))
    return os.path.join(base, relative_path)


def create_shortcut(target: str, shortcut_path: str, description: str):
    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = target
        shortcut.WorkingDirectory = os.path.dirname(target)
        shortcut.Description = description
        shortcut.IconLocation = target
        shortcut.save()
        return True
    except Exception:
        return False


class InstallerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GTA V Warden by VortexModLabs Setup")
        self.geometry("620x250")
        self.resizable(False, False)
        self.install_dir = tk.StringVar(
            value=os.path.join(os.environ.get("LOCALAPPDATA", ""), "GTA V Warden")
        )
        tk.Label(
            self,
            text="GTA V Warden by VortexModLabs",
            font=("Segoe UI", 20, "bold"),
        ).pack(
            pady=(24, 10)
        )
        tk.Label(
            self,
            text="Choose the installation folder:",
            font=("Segoe UI", 11),
        ).pack(pady=(0, 8))
        row = tk.Frame(self)
        row.pack(fill="x", padx=24)
        tk.Entry(row, textvariable=self.install_dir, width=58).pack(
            side="left", fill="x", expand=True
        )
        tk.Button(row, text="Browse", command=self.browse).pack(side="left", padx=(8, 0))
        tk.Button(
            self,
            text="Install GTA V Warden",
            command=self.install,
            width=24,
            height=2,
        ).pack(pady=24)
        try:
            self.iconbitmap(resource_path("app_icon.ico"))
        except (OSError, AttributeError):
            pass

    def browse(self):
        path = filedialog.askdirectory(initialdir=self.install_dir.get())
        if path:
            self.install_dir.set(path)

    def install(self):
        target_dir = self.install_dir.get()
        try:
            os.makedirs(target_dir, exist_ok=True)
            os.makedirs(os.path.join(target_dir, "Warden_Storage"), exist_ok=True)
            source_exe = os.path.join(os.path.dirname(sys.executable), "GTA_V_Warden.exe")
            if not os.path.isfile(source_exe):
                source_exe = os.path.join(os.path.dirname(__file__), "GTA_V_Warden.exe")
            target_exe = os.path.join(target_dir, "GTA_V_Warden.exe")
            if os.path.isfile(source_exe):
                shutil.copy2(source_exe, target_exe)
            icon_source = resource_path("app_icon.ico")
            icon_target = os.path.join(target_dir, "app_icon.ico")
            if os.path.isfile(icon_source):
                shutil.copy2(icon_source, icon_target)

            desktop = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
            start_menu = os.path.join(
                os.environ.get("APPDATA", ""),
                "Microsoft",
                "Windows",
                "Start Menu",
                "Programs",
            )
            os.makedirs(start_menu, exist_ok=True)
            create_shortcut(
                target_exe,
                os.path.join(desktop, "GTA V Warden.lnk"),
                "GTA V Warden",
            )
            create_shortcut(
                target_exe,
                os.path.join(start_menu, "GTA V Warden.lnk"),
                "GTA V Warden",
            )
            messagebox.showinfo(
                "GTA V Warden by VortexModLabs",
                "Installation completed.",
            )
        except (OSError, shutil.Error) as exc:
            messagebox.showerror(
                "GTA V Warden by VortexModLabs",
                str(exc),
            )


if __name__ == "__main__":
    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "gtav.warden.setup.1"
            )
        except (AttributeError, OSError):
            pass
    InstallerApp().mainloop()
