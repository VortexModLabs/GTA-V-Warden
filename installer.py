# -*- coding: utf-8 -*-
import os
import shutil
import sys
import ctypes
import tkinter as tk
from tkinter import filedialog, messagebox
import tempfile
import zipfile
import tarfile
import subprocess
import importlib


def extract_mod_archive(archive_path: str, destination: str = "") -> str:
    """Extract supported mod archives; returns extraction directory or raises."""
    if not archive_path or not os.path.isfile(archive_path):
        raise OSError("Archive not found.")
    destination = destination or tempfile.mkdtemp(prefix="gta_v_warden_mod_")
    os.makedirs(destination, exist_ok=True)
    lower = archive_path.lower()
    try:
        if lower.endswith(".zip") or lower.endswith(".oiv"):
            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(destination)
            return destination
        if lower.endswith((".tar", ".tar.gz", ".tgz", ".gz")):
            mode = "r:gz" if lower.endswith((".gz", ".tgz")) else "r:"
            with tarfile.open(archive_path, mode) as archive:
                archive.extractall(destination)
            return destination
        if lower.endswith((".7z", ".rar")):
            try:
                py7zr = importlib.import_module("py7zr")
                if lower.endswith(".7z"):
                    with py7zr.SevenZipFile(archive_path, "r") as archive:
                        archive.extractall(destination)
                    return destination
            except (ImportError, OSError):
                pass
            try:
                rarfile = importlib.import_module("rarfile")
                with rarfile.RarFile(archive_path) as archive:
                    archive.extractall(destination)
                return destination
            except Exception:
                pass
            candidates = [r"C:\Program Files\7-Zip\7z.exe",
                          r"C:\Program Files (x86)\7-Zip\7z.exe",
                          r"C:\Program Files\WinRAR\Rar.exe"]
            extractor = next((path for path in candidates if os.path.isfile(path)), "")
            if extractor:
                command = [extractor, "x", "-y", f"-o{destination}", archive_path]
                if os.path.basename(extractor).lower() == "rar.exe":
                    command = [extractor, "x", "-y", archive_path, destination + os.sep]
                subprocess.run(command, check=True, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
                return destination
    except (OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
        raise OSError(f"Unable to extract archive: {exc}") from exc
    raise OSError("No supported archive extractor is available.")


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
