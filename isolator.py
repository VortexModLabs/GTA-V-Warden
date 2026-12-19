# -*- coding: utf-8 -*-
import os
import shutil
import psutil
import datetime
import zipfile
import xml.etree.ElementTree as ET
from typing import Tuple, List
from config_manager import ConfigManager, is_path_within


def is_game_running() -> Tuple[bool, List[str]]:
    """Check if GTA5.exe, GTA5_Enhanced.exe, or FiveM.exe is running."""
    running_executables = []
    target_exes = {"gta5.exe", "gta5_enhanced.exe", "fivem.exe"}
    for proc in psutil.process_iter(['name']):
        try:
            name = proc.info['name']
            if name and name.lower() in target_exes:
                running_executables.append(name)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    return len(running_executables) > 0, running_executables


class WhitelistIsolator:
    def __init__(self, config_mgr: ConfigManager):
        self.config_mgr = config_mgr

    def save_clean_fingerprint(self, edition: str) -> int:
        """Scan game root directory and save clean whitelist."""
        cfg = self.config_mgr.get_edition_config(edition)
        game_path = cfg.get("game_path", "")
        if not game_path or not os.path.isdir(game_path) or not self.config_mgr.validate_game_path(game_path, edition):
            raise ValueError("Invalid game directory path.")

        items = []
        for item in os.listdir(game_path):
            # Ignore storage or quarantine folders if located inside
            item_lower = item.lower()
            if "gta_mods_storage" in item_lower or "gta_quarantine" in item_lower:
                continue
            items.append(item)

        cfg["whitelist"] = items
        self.config_mgr.save_edition_config(edition)
        return len(items)

    def verify_clean_state(self, edition: str) -> bool:
        cfg = self.config_mgr.get_edition_config(edition)
        game_path = cfg.get("game_path", "")
        if not game_path or not os.path.isdir(game_path) or not self.config_mgr.validate_game_path(game_path, edition):
            return False
        whitelist = set(cfg.get("whitelist", []))
        for item in os.listdir(game_path):
            item_lower = item.lower()
            if "gta_mods_storage" in item_lower or "gta_quarantine" in item_lower:
                continue
            if item not in whitelist:
                return False
        return True

    def switch_to_online_mode(self, edition: str) -> int:
        """Move all non-whitelisted files/folders into app-owned isolated storage."""
        running, exes = is_game_running()
        if running:
            raise RuntimeError(f"Game process active: {', '.join(exes)}")

        cfg = self.config_mgr.get_edition_config(edition)
        game_path = cfg.get("game_path", "")
        if not game_path or not os.path.isdir(game_path) or not self.config_mgr.validate_game_path(game_path, edition):
            raise ValueError("Invalid game directory path.")

        whitelist = set(cfg.get("whitelist", []))
        if not whitelist:
            raise RuntimeError("Save a clean whitelist before switching to a clean mode.")
        storage_path = self.config_mgr.get_storage_path(edition)
        if not storage_path or not is_path_within(storage_path, self.config_mgr.base_dir):
            raise RuntimeError("Isolation storage path is outside the application directory.")
        os.makedirs(storage_path, exist_ok=True)

        moved_count = 0
        move_errors = []
        for item in os.listdir(game_path):
            if item in whitelist:
                continue
            item_lower = item.lower()
            if "gta_mods_storage" in item_lower or "gta_quarantine" in item_lower:
                continue

            src = os.path.join(game_path, item)
            dst = os.path.join(storage_path, item)

            if not is_path_within(src, game_path) or not is_path_within(dst, storage_path):
                move_errors.append(f"Blocked unsafe path: {src}")
                continue
            try:
                if os.path.exists(dst):
                    if os.path.isdir(dst):
                        shutil.rmtree(dst, ignore_errors=True)
                    else:
                        os.remove(dst)
                shutil.move(src, dst)
                moved_count += 1
            except (OSError, shutil.Error) as exc:
                move_errors.append(f"{src}: {exc}")

        if move_errors:
            raise RuntimeError("Isolation failed: " + "; ".join(move_errors))

        cfg["mode"] = "online"
        self.config_mgr.save_edition_config(edition)
        return moved_count

    def switch_to_mods_mode(self, edition: str) -> int:
        """Move all files/folders from app-owned storage back into the game root."""
        running, exes = is_game_running()
        if running:
            raise RuntimeError(f"Game process active: {', '.join(exes)}")

        cfg = self.config_mgr.get_edition_config(edition)
        game_path = cfg.get("game_path", "")
        if not game_path or not os.path.isdir(game_path) or not self.config_mgr.validate_game_path(game_path, edition):
            raise ValueError("Invalid game directory path.")

        storage_path = self.config_mgr.get_storage_path(edition)
        if not storage_path or not is_path_within(storage_path, self.config_mgr.base_dir):
            raise RuntimeError("Isolation storage path is outside the application directory.")
        if not os.path.exists(storage_path):
            cfg["mode"] = "mods"
            self.config_mgr.save_edition_config(edition)
            return 0

        restored_count = 0
        restore_errors = []
        for item in os.listdir(storage_path):
            src = os.path.join(storage_path, item)
            dst = os.path.join(game_path, item)

            if not is_path_within(src, storage_path) or not is_path_within(dst, game_path):
                restore_errors.append(f"Blocked unsafe path: {src}")
                continue
            try:
                if os.path.exists(dst):
                    if os.path.isdir(dst):
                        shutil.rmtree(dst, ignore_errors=True)
                    else:
                        os.remove(dst)
                shutil.move(src, dst)
                restored_count += 1
            except (OSError, shutil.Error) as exc:
                restore_errors.append(f"{src}: {exc}")

        if restore_errors:
            raise RuntimeError("Mod restoration failed: " + "; ".join(restore_errors))

        cfg["mode"] = "mods"
        self.config_mgr.save_edition_config(edition)
        return restored_count

    def repair_branch(self, branch_path: str, edition: str) -> bool:
        if not branch_path or not os.path.isfile(branch_path):
            return False
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        if not is_path_within(branch_path, game_path):
            return False
        backup_root = os.path.join(self.config_mgr.base_dir, "Warden_Storage", "Repair_Backups")
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(backup_root, timestamp, os.path.basename(branch_path))
        os.makedirs(os.path.dirname(backup_path), exist_ok=True)
        shutil.copy2(branch_path, backup_path)
        try:
            if branch_path.lower().endswith(".ini"):
                lines = []
                with open(branch_path, "r", encoding="utf-8", errors="ignore") as source:
                    for line in source:
                        if "=" in line and not line.lstrip().startswith((";", "#")):
                            key, value = line.split("=", 1)
                            lines.append(f"{key.strip()}={value.strip()}\n")
                        else:
                            lines.append(line)
                with open(branch_path, "w", encoding="utf-8") as target:
                    target.writelines(lines)
            elif branch_path.lower().endswith((".xml", ".meta")):
                ET.parse(branch_path)
            return True
        except (OSError, ET.ParseError):
            shutil.copy2(backup_path, branch_path)
            return False

    def isolate_mod_branches(self, suspect_path: str, edition: str) -> int:
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        quarantine = self.config_mgr.get_quarantine_path(edition)
        if not suspect_path or not is_path_within(suspect_path, game_path):
            return 0
        os.makedirs(quarantine, exist_ok=True)
        stem = os.path.splitext(os.path.basename(suspect_path))[0].lower()
        moved = 0
        for current, dirs, files in os.walk(game_path):
            for name in list(files):
                source = os.path.join(current, name)
                if stem in name.lower() or name.lower().endswith((".ini", ".log")):
                    target = os.path.join(quarantine, f"{datetime.datetime.now():%Y%m%d_%H%M%S}_{name}")
                    try:
                        shutil.move(source, target)
                        moved += 1
                    except (OSError, shutil.Error):
                        pass
        return moved

    def install_mod_archive(self, archive_path: str, edition: str) -> bool:
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        if not archive_path or not os.path.isfile(archive_path) or not game_path:
            return False
        extension = os.path.splitext(archive_path)[1].lower()
        if extension == ".zip":
            try:
                with zipfile.ZipFile(archive_path) as archive:
                    archive.extractall(game_path)
                return True
            except (OSError, zipfile.BadZipFile):
                return False
        if extension == ".asi":
            try:
                shutil.copy2(archive_path, os.path.join(game_path, os.path.basename(archive_path)))
                return True
            except OSError:
                return False
        return False

    def live_mod_snapshot(self, edition: str) -> Dict[str, float]:
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        snapshot = {}
        if not game_path:
            return snapshot
        for relative in ("", "scripts", "plugins", "mods"):
            root = os.path.join(game_path, relative)
            if not os.path.isdir(root):
                continue
            for current, _, files in os.walk(root):
                for name in files:
                    path = os.path.join(current, name)
                    try:
                        snapshot[path] = os.path.getmtime(path)
                    except OSError:
                        pass
        return snapshot

    def _move_item(self, source: str, destination: str):
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        try:
            os.replace(source, destination)
        except OSError:
            shutil.move(source, destination)

    def create_profile(self, name: str, edition: str) -> bool:
        if not name or not self.config_mgr.add_profile(name):
            return False
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        profile_path = self.config_mgr.get_profile_path(name)
        os.makedirs(profile_path, exist_ok=True)
        if game_path and os.path.isdir(game_path):
            whitelist = set(self.config_mgr.get_edition_config(edition).get("whitelist", []))
            for item in os.listdir(game_path):
                if item in whitelist:
                    continue
                source = os.path.join(game_path, item)
                destination = os.path.join(profile_path, item)
                if os.path.isfile(source) or os.path.isdir(source):
                    try:
                        self._move_item(source, destination)
                    except (OSError, shutil.Error):
                        pass
        self.config_mgr.set_active_profile(name)
        return True

    def save_profile(self, name: str, edition: str) -> bool:
        if name not in self.config_mgr.get_profiles():
            return False
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        profile_path = self.config_mgr.get_profile_path(name)
        if not game_path or not os.path.isdir(game_path):
            return False
        os.makedirs(profile_path, exist_ok=True)
        whitelist = set(self.config_mgr.get_edition_config(edition).get("whitelist", []))
        for item in os.listdir(game_path):
            if item in whitelist:
                continue
            source = os.path.join(game_path, item)
            destination = os.path.join(profile_path, item)
            if os.path.isfile(source) or os.path.isdir(source):
                try:
                    self._move_item(source, destination)
                except (OSError, shutil.Error):
                    pass
        self.config_mgr.set_active_profile(name)
        return True

    def switch_profile(self, name: str, edition: str) -> bool:
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        if not game_path or not os.path.isdir(game_path):
            return False
        current = self.config_mgr.get_active_profile()
        if current and current != name:
            self.save_profile(current, edition)
        if name:
            profile_path = self.config_mgr.get_profile_path(name)
            if not os.path.isdir(profile_path):
                return False
            for item in os.listdir(profile_path):
                source = os.path.join(profile_path, item)
                destination = os.path.join(game_path, item)
                try:
                    self._move_item(source, destination)
                except (OSError, shutil.Error):
                    return False
        self.config_mgr.set_active_profile(name)
        return True

    def rename_profile(self, old_name: str, new_name: str, edition: str) -> bool:
        if not self.config_mgr.rename_profile(old_name, new_name):
            return False
        old_path = self.config_mgr.get_profile_path(old_name)
        new_path = self.config_mgr.get_profile_path(new_name)
        if os.path.isdir(old_path):
            os.rename(old_path, new_path)
        return True
