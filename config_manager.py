# -*- coding: utf-8 -*-
import os
import json
import sys
import shutil
import datetime
from typing import Dict, List, Any, Optional

APP_VERSION = "1.1.0"
SETTINGS_FILE = "settings.json"
CONFIG_LEGACY_FILE = "config_legacy.json"
CONFIG_ENHANCED_FILE = "config_enhanced.json"
QUARANTINE_LOG_FILE = "quarantine_log.json"

EDITION_EXE_MAP = {
    "legacy": "GTA5.exe",
    "enhanced": "GTA5_Enhanced.exe"
}

EDITION_DOCS_MAP = {
    "legacy": os.path.join(os.path.expanduser("~"), "Documents", "Rockstar Games", "GTA V"),
    "enhanced": os.path.join(os.path.expanduser("~"), "Documents", "Rockstar Games", "GTAV Enhanced")
}

DEFAULT_SETTINGS = {
    "language": "en",
    "active_edition": "legacy",
    "theme": "Dark",
    "blur": 1.0,
    "rgb": True,
    "ai_provider": "Google Gemini",
    "ai_model": "gemini-3.5-flash-lite",
    "ai_api_key": "",
    "gta5mods_watchlist": [],
    "gta5mods_profile": "",
    "profiles": [],
    "active_profile": "",
    "tools_paths": {
        "OpenIV": "",
        "FiveM": "",
        "Blender": "",
        "Discord": ""
    }
}

DEFAULT_EDITION_CONFIG = {
    "game_path": "",
    "documents_path": "",
    "whitelist": [],
    "mode": "online"
}


def is_path_within(path: str, root: str) -> bool:
    if not path or not root:
        return False
    try:
        normalized_path = os.path.normcase(os.path.realpath(os.path.abspath(path)))
        normalized_root = os.path.normcase(os.path.realpath(os.path.abspath(root)))
        return os.path.commonpath([normalized_path, normalized_root]) == normalized_root
    except (OSError, ValueError):
        return False


def is_safe_game_path(path: str) -> bool:
    if not path:
        return False
    normalized = os.path.normcase(os.path.realpath(os.path.abspath(path)))
    protected_roots = []
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    protected_roots.append(system_root)
    protected_roots.append(os.path.join(system_root, "System32"))
    program_data = os.environ.get("ProgramData", r"C:\ProgramData")
    protected_roots.append(program_data)
    for protected_root in protected_roots:
        if is_path_within(normalized, protected_root):
            return False
    return True


def is_safe_documents_path(path: str) -> bool:
    if not path:
        return False
    profile = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    rockstar_docs = os.path.join(profile, "Documents", "Rockstar Games")
    return is_path_within(path, rockstar_docs)


class ConfigManager:
    def __init__(self, base_dir: Optional[str] = None):
        if base_dir is None:
            if getattr(sys, 'frozen', False):
                self.base_dir = os.path.dirname(sys.executable)
            else:
                self.base_dir = os.path.abspath(os.path.dirname(__file__))
        else:
            self.base_dir = base_dir

        self.settings_path = os.path.join(self.base_dir, SETTINGS_FILE)
        self.config_legacy_path = os.path.join(self.base_dir, CONFIG_LEGACY_FILE)
        self.config_enhanced_path = os.path.join(self.base_dir, CONFIG_ENHANCED_FILE)
        self.quarantine_log_path = os.path.join(self.base_dir, QUARANTINE_LOG_FILE)

        self.settings = self._load_json(self.settings_path, DEFAULT_SETTINGS)
        if isinstance(self.settings.get("blur"), bool) or "blur" not in self.settings:
            self.settings["blur"] = float(self.settings.get("brightness", 1.0))
        self.settings.pop("brightness", None)
        self.settings.pop("blur_intensity", None)
        self.settings.pop("custom_colors", None)
        self.config_legacy = self._load_json(self.config_legacy_path, DEFAULT_EDITION_CONFIG.copy())
        self.config_enhanced = self._load_json(self.config_enhanced_path, DEFAULT_EDITION_CONFIG.copy())
        self.quarantine_log = self._load_json(self.quarantine_log_path, [])

        if not self.config_legacy.get("documents_path"):
            self.config_legacy["documents_path"] = EDITION_DOCS_MAP["legacy"]
        if not self.config_enhanced.get("documents_path"):
            self.config_enhanced["documents_path"] = EDITION_DOCS_MAP["enhanced"]

    def _load_json(self, path: str, default: Any) -> Any:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, json.JSONDecodeError, UnicodeError) as e:
                print(f"Error loading {path}: {e}")
        return default

    def _save_json(self, path: str, data: Any):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        except (OSError, TypeError, ValueError) as exc:
            raise OSError(f"Unable to save configuration file {path}: {exc}") from exc
    def get_language(self) -> str:
        return self.settings.get("language", "en")

    def set_language(self, lang: str):
        self.settings["language"] = lang
        self.save_settings()

    def get_theme(self) -> str:
        return "Light" if self.settings.get("theme") == "Light" else "Dark"

    def set_theme(self, theme: str):
        self.settings["theme"] = "Light" if theme == "Light" else "Dark"
        self.save_settings()

    def get_blur(self) -> float:
        value = float(self.settings.get("blur", 1.0))
        if value > 1:
            value /= 100
        return max(0.45, min(1.0, value))

    def set_blur(self, value: float):
        self.settings["blur"] = max(0.45, min(1.0, float(value)))
        self.save_settings()

    def get_rgb(self) -> bool:
        return bool(self.settings.get("rgb", True))

    def set_rgb(self, enabled: bool):
        self.settings["rgb"] = bool(enabled)
        self.save_settings()

    def get_ai_provider(self) -> str:
        return self.settings.get("ai_provider", "Google Gemini")

    def set_ai_provider(self, provider: str):
        self.settings["ai_provider"] = provider
        self.save_settings()

    def get_ai_model(self) -> str:
        return self.settings.get("ai_model", "gemini-3.5-flash-lite")

    def set_ai_model(self, model: str):
        self.settings["ai_model"] = model.strip()
        self.save_settings()

    def get_ai_api_key(self) -> str:
        return self.settings.get("ai_api_key", "")

    def set_ai_api_key(self, api_key: str):
        self.settings["ai_api_key"] = api_key.strip()
        self.save_settings()

    def get_profiles(self) -> List[str]:
        profiles = self.settings.get("profiles", [])
        return profiles if isinstance(profiles, list) else []

    def get_active_profile(self) -> str:
        return self.settings.get("active_profile", "")

    def set_active_profile(self, profile: str):
        self.settings["active_profile"] = profile
        self.save_settings()

    def add_profile(self, name: str) -> bool:
        profiles = self.get_profiles()
        if len(profiles) >= 10 or name in profiles:
            return False
        profiles.append(name)
        self.settings["profiles"] = profiles
        self.save_settings()
        return True

    def rename_profile(self, old_name: str, new_name: str) -> bool:
        profiles = self.get_profiles()
        if old_name not in profiles or new_name in profiles:
            return False
        profiles[profiles.index(old_name)] = new_name
        self.settings["profiles"] = profiles
        if self.get_active_profile() == old_name:
            self.settings["active_profile"] = new_name
        self.save_settings()
        return True

    def remove_profile(self, name: str):
        profiles = [profile for profile in self.get_profiles() if profile != name]
        self.settings["profiles"] = profiles
        if self.get_active_profile() == name:
            self.settings["active_profile"] = ""
        self.save_settings()

    def get_active_edition(self) -> str:
        return self.settings.get("active_edition", "legacy")

    def set_active_edition(self, edition: str):
        if edition in ["legacy", "enhanced"]:
            self.settings["active_edition"] = edition
            self.save_settings()

    def get_edition_config(self, edition: Optional[str] = None) -> Dict[str, Any]:
        ed = edition or self.get_active_edition()
        if ed == "enhanced":
            return self.config_enhanced
        return self.config_legacy

    def get_game_exe(self, edition: Optional[str] = None) -> str:
        ed = edition or self.get_active_edition()
        return EDITION_EXE_MAP.get(ed, "GTA5.exe")

    def get_documents_path(self, edition: Optional[str] = None) -> str:
        ed = edition or self.get_active_edition()
        cfg = self.get_edition_config(ed)
        return cfg.get("documents_path") or EDITION_DOCS_MAP.get(ed, "")

    def get_storage_path(self, edition: Optional[str] = None) -> str:
        ed = edition or self.get_active_edition()
        edition_name = "Enhanced_Isolated_Mods" if ed == "enhanced" else "Legacy_Isolated_Mods"
        return os.path.join(self.base_dir, "Warden_Storage", edition_name)

    def get_quarantine_path(self, edition: Optional[str] = None) -> str:
        return os.path.join(self.base_dir, "Warden_Storage", "Quarantined_Mods")

    def get_save_backup_path(self) -> str:
        return os.path.join(self.base_dir, "Warden_Storage", "Save_Backups")

    def get_profiles_root(self) -> str:
        return os.path.join(self.base_dir, "Warden_Storage", "Profiles")

    def get_profile_path(self, profile_name: str) -> str:
        safe_name = "".join(
            char if char.isalnum() or char in " _-" else "_"
            for char in profile_name
        ).strip() or "Profile"
        return os.path.join(self.get_profiles_root(), safe_name)

    def backup_saves(self, edition: str) -> Optional[str]:
        cfg = self.get_edition_config(edition)
        documents_path = cfg.get("documents_path", "")
        profiles_path = os.path.join(documents_path, "Profiles")
        if (
            not documents_path
            or not is_safe_documents_path(documents_path)
            or not os.path.isdir(profiles_path)
            or not is_path_within(profiles_path, documents_path)
        ):
            return None

        edition_root = os.path.join(self.get_save_backup_path(), edition)
        os.makedirs(edition_root, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(edition_root, timestamp)
        shutil.copytree(profiles_path, backup_path)

        backups = [
            os.path.join(edition_root, name)
            for name in os.listdir(edition_root)
            if os.path.isdir(os.path.join(edition_root, name))
        ]
        backups.sort(key=os.path.getmtime, reverse=True)
        for old_backup in backups[5:]:
            shutil.rmtree(old_backup)
        return backup_path

    def restore_latest_save_backup(self, edition: str) -> bool:
        cfg = self.get_edition_config(edition)
        documents_path = cfg.get("documents_path", "")
        profiles_path = os.path.join(documents_path, "Profiles")
        edition_root = os.path.join(self.get_save_backup_path(), edition)
        if (
            not documents_path
            or not is_safe_documents_path(documents_path)
            or not os.path.isdir(edition_root)
        ):
            return False

        backups = [
            os.path.join(edition_root, name)
            for name in os.listdir(edition_root)
            if os.path.isdir(os.path.join(edition_root, name))
        ]
        if not backups:
            return False
        latest = max(backups, key=os.path.getmtime)
        os.makedirs(profiles_path, exist_ok=True)
        for name in os.listdir(latest):
            source = os.path.join(latest, name)
            destination = os.path.join(profiles_path, name)
            if os.path.isdir(source):
                shutil.copytree(source, destination, dirs_exist_ok=True)
            else:
                shutil.copy2(source, destination)
        return True

    def validate_game_path(self, path: str, edition: Optional[str] = None) -> bool:
        if not path or not os.path.isdir(path) or not is_safe_game_path(path):
            return False
        exe_name = self.get_game_exe(edition)
        return os.path.exists(os.path.join(path, exe_name))

    def is_app_inside_game_path(self, game_path: str) -> bool:
        if not game_path:
            return False
        try:
            return is_path_within(self.base_dir, game_path)
        except (OSError, ValueError):
            pass
        return False

    def auto_detect_game_path(self, edition: str) -> Optional[str]:
        exe_name = EDITION_EXE_MAP[edition]
        drives = [f"{chr(code)}:" for code in range(ord("C"), ord("Z") + 1)]
        possible_subpaths = [
            r"Program Files (x86)\Steam\steamapps\common\Grand Theft Auto V",
            r"SteamLibrary\steamapps\common\Grand Theft Auto V",
            r"Program Files\Epic Games\GTAV",
            r"Program Files\Rockstar Games\Grand Theft Auto V",
            r"Program Files\Rockstar Games\Grand Theft Auto V Legacy",
            r"Program Files\Rockstar Games\Grand Theft Auto V Enhanced",
            r"Program Files\Rockstar Games\GTAV",
            r"Games\Grand Theft Auto V",
            r"Games\GTAV",
            r"Grand Theft Auto V",
            r"GTAV"
        ]

        for d in drives:
            for sub in possible_subpaths:
                candidate = os.path.join(d + os.sep, sub)
                if (
                    is_safe_game_path(candidate)
                    and os.path.isfile(os.path.join(candidate, exe_name))
                ):
                    return os.path.abspath(candidate)
        return None

    def save_settings(self):
        self._save_json(self.settings_path, self.settings)

    def save_edition_config(self, edition: str):
        if edition == "legacy":
            self._save_json(self.config_legacy_path, self.config_legacy)
        elif edition == "enhanced":
            self._save_json(self.config_enhanced_path, self.config_enhanced)

    def save_quarantine_log(self):
        self._save_json(self.quarantine_log_path, self.quarantine_log)

    def get_tool_path(self, tool_name: str) -> str:
        tools = self.settings.get("tools_paths", {})
        if isinstance(tools, dict):
            path = tools.get(tool_name, "")
            if path and os.path.isfile(path):
                return path
        return ""

    def set_tool_path(self, tool_name: str, path: str):
        if "tools_paths" not in self.settings or not isinstance(self.settings["tools_paths"], dict):
            self.settings["tools_paths"] = {}
        self.settings["tools_paths"][tool_name] = path
        self.save_settings()

    def get_watchlist(self) -> List[str]:
        value = self.settings.get("gta5mods_watchlist", [])
        return value if isinstance(value, list) else []

    def set_watchlist(self, urls: List[str]):
        self.settings["gta5mods_watchlist"] = urls
        self.save_settings()

    def get_5mod_profile(self) -> str:
        return str(self.settings.get("gta5mods_profile", ""))

    def set_5mod_profile(self, profile: str):
        self.settings["gta5mods_profile"] = profile.strip()
        self.save_settings()

    def _registry_executable_paths(self, executable_name: str) -> List[str]:
        if os.name != "nt":
            return []
        try:
            import winreg
        except ImportError:
            return []
        paths = []
        roots = (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE)
        keys = (
            r"Software\Microsoft\Windows\CurrentVersion\App Paths",
            r"Software\Microsoft\Windows\CurrentVersion\Uninstall",
        )
        for root in roots:
            for key_name in keys:
                try:
                    with winreg.OpenKey(root, key_name) as key:
                        count = winreg.QueryInfoKey(key)[0]
                        for i in range(count):
                            subname = winreg.EnumKey(key, i)
                            if not subname.lower().startswith(executable_name[:-4].lower()):
                                continue
                            try:
                                with winreg.OpenKey(key, subname) as subkey:
                                    value = winreg.QueryValueEx(subkey, None)[0]
                            except OSError:
                                continue
                            if isinstance(value, str) and value.lower().endswith(executable_name.lower()):
                                paths.append(value)
                except OSError:
                    pass
        return paths

    def detect_tool_path(self, tool_name: str) -> str:
        executable_map = {
            "OpenIV": "OpenIV.exe",
            "FiveM": "FiveM.exe",
            "Blender": "blender.exe",
            "Discord": "Discord.exe",
        }
        executable = executable_map.get(tool_name)
        if not executable:
            return ""
        saved = self.get_tool_path(tool_name)
        if saved:
            return saved

        candidates = list(self._registry_executable_paths(executable))
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        program_files = os.environ.get("ProgramFiles", "")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", "")
        candidates.extend([
            os.path.join(local_app_data, tool_name, executable),
            os.path.join(local_app_data, "Programs", tool_name, executable),
            os.path.join(program_files, tool_name, executable),
            os.path.join(program_files_x86, tool_name, executable),
        ])
        for candidate in candidates:
            if candidate and os.path.isfile(candidate):
                self.set_tool_path(tool_name, candidate)
                return candidate

        shortcut_roots = [
            os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu"),
            os.path.join(os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")),
        ]
        try:
            import win32com.client
            shell = win32com.client.Dispatch("WScript.Shell")
            for root in shortcut_roots:
                if not root or not os.path.isdir(root):
                    continue
                for current, _, files in os.walk(root):
                    for name in files:
                        if not name.lower().endswith(".lnk"):
                            continue
                        try:
                            target = shell.CreateShortCut(os.path.join(current, name)).Targetpath
                        except Exception:
                            continue
                        if os.path.basename(target).lower() == executable.lower() and os.path.isfile(target):
                            self.set_tool_path(tool_name, target)
                            return target
        except (ImportError, OSError):
            pass

        # Restricted root-drive scan; known application folders are fast, then exact-name
        # descendants are searched under C:..F: to cover custom installations.
        for drive_letter in "CDEFG":
            drive = drive_letter + ":\\"
            if not os.path.isdir(drive):
                continue
            for current, dirs, files in os.walk(drive):
                dirs[:] = [d for d in dirs if d.lower() not in {
                    "windows", "programdata", "$recycle.bin", "node_modules", ".git",
                }]
                if executable.lower() in (name.lower() for name in files):
                    candidate = os.path.join(current, executable)
                    if os.path.isfile(candidate):
                        self.set_tool_path(tool_name, candidate)
                        return candidate
                if current.count(os.sep) - drive.count(os.sep) > 5:
                    dirs[:] = []
        return ""
