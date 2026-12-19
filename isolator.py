# -*- coding: utf-8 -*-
import os
import shutil
import psutil
import datetime
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, Tuple, List, Optional
import subprocess
import json
import re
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

    def prepare_launch_mode(self, online: bool) -> str:
        self._set_command_line_battleye(enabled=online)
        launcher_candidates = [
            r"C:\Program Files\Rockstar Games\Launcher\Launcher.exe",
            r"C:\Program Files (x86)\Rockstar Games\Launcher\Launcher.exe",
        ]
        launcher = next((path for path in launcher_candidates if os.path.isfile(path)), "")
        if launcher:
            try:
                subprocess.Popen(["explorer.exe", launcher], cwd=os.path.dirname(launcher))
            except OSError:
                pass
        # Story Mode is launched with -nobattleye. Online launch intentionally omits
        # it so Rockstar's normal BattlEye validation remains active.
        return "" if online else "-nobattleye"

    def _set_command_line_battleye(self, enabled: bool) -> None:
        edition = self.config_mgr.get_active_edition()
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        if not game_path or not os.path.isdir(game_path):
            return
        for name in ("commandline.txt", "args.txt"):
            path = os.path.join(game_path, name)
            try:
                lines = []
                if os.path.isfile(path):
                    with open(path, "r", encoding="utf-8", errors="ignore") as source:
                        lines = [line.strip() for line in source.read().splitlines()]
                lines = [line for line in lines if line.lower() != "-nobattleye"]
                if not enabled:
                    lines.append("-nobattleye")
                with open(path, "w", encoding="utf-8") as target:
                    target.write("\n".join(lines) + ("\n" if lines else ""))
            except OSError:
                pass

    def battleye_enabled_from_game(self) -> Optional[bool]:
        edition = self.config_mgr.get_active_edition()
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        if not game_path or not os.path.isdir(game_path):
            return None
        found = False
        disabled = False
        for name in ("args.txt", "commandline.txt"):
            path = os.path.join(game_path, name)
            if not os.path.isfile(path):
                continue
            found = True
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as source:
                    if "-nobattleye" in {
                        line.strip().lower() for line in source.read().splitlines()
                    }:
                        disabled = True
            except OSError:
                pass
        return (not disabled) if found else None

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
        fingerprint_path = os.path.join(self.config_mgr.base_dir, "clean_fingerprint.json")
        try:
            import json
            with open(fingerprint_path, "w", encoding="utf-8") as fingerprint:
                json.dump({
                    "edition": edition,
                    "game_path": game_path,
                    "whitelist": items,
                }, fingerprint, indent=4)
        except (OSError, TypeError, ValueError) as exc:
            raise OSError(f"Unable to save clean fingerprint: {exc}") from exc
        return len(items)

    def clean_fingerprint_exists(self) -> bool:
        return os.path.isfile(os.path.join(self.config_mgr.base_dir, "clean_fingerprint.json"))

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
                    forbidden = {".txt", ".md", ".pdf", ".url", ".jpg", ".jpeg", ".png"}
                    for member in archive.infolist():
                        if member.is_dir():
                            continue
                        normalized = member.filename.replace("\\", "/")
                        if os.path.splitext(normalized)[1].lower() in forbidden:
                            continue
                        destination = os.path.abspath(os.path.join(game_path, normalized))
                        if not is_path_within(destination, game_path):
                            continue
                        os.makedirs(os.path.dirname(destination), exist_ok=True)
                        with archive.open(member) as source, open(destination, "wb") as target:
                            shutil.copyfileobj(source, target)
                return True
            except (OSError, zipfile.BadZipFile):
                return False
        if extension in {".asi", ".dll", ".ytd", ".yft", ".ymt", ".ydd", ".ydr", ".ini", ".lua", ".cs", ".py"}:
            try:
                if extension == ".py":
                    destination_root = os.path.join(game_path, "scripts", "pyloader")
                    os.makedirs(destination_root, exist_ok=True)
                    shutil.copy2(archive_path, os.path.join(destination_root, os.path.basename(archive_path)))
                else:
                    shutil.copy2(archive_path, os.path.join(game_path, os.path.basename(archive_path)))
                return True
            except OSError:
                return False
        return False

    def mod_archive_contents(self, archive_path: str) -> Dict[str, Any]:
        valid_extensions = {".asi", ".dll", ".oiv", ".rpf", ".ytd", ".yft", ".ymt", ".ydd", ".ydr", ".ini", ".lua", ".cs", ".py"}
        files = []
        readme = ""
        if not archive_path or not os.path.isfile(archive_path):
            return {"files": files, "readme": readme}
        try:
            with zipfile.ZipFile(archive_path) as archive:
                for member in archive.infolist():
                    if member.is_dir():
                        continue
                    name = member.filename.replace("\\", "/")
                    lower = name.lower()
                    if os.path.basename(lower).startswith("readme.") and lower.endswith((".txt", ".md")):
                        try:
                            readme = archive.read(member).decode("utf-8", errors="replace")
                        except (OSError, UnicodeError, RuntimeError):
                            pass
                    if os.path.splitext(lower)[1] in valid_extensions:
                        if lower.endswith("dlc.rpf") or lower.endswith((".asi", ".dll", ".oiv", ".ytd", ".yft", ".ymt", ".ydd", ".ydr", ".ini", ".lua", ".cs", ".py")):
                            files.append(name)
        except (OSError, zipfile.BadZipFile):
            pass
        return {"files": sorted(set(files)), "readme": readme}

    def install_selected_mod_files(self, archive_path: str, edition: str, selected_files: List[str]) -> bool:
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        if not game_path or not os.path.isdir(game_path):
            return False
        try:
            with zipfile.ZipFile(archive_path) as archive:
                for member in archive.infolist():
                    normalized = member.filename.replace("\\", "/")
                    if normalized not in selected_files:
                        continue
                    if os.path.splitext(normalized)[1].lower() == ".py" and not normalized.lower().startswith(("scripts/", "pyloader/")):
                        normalized_destination = os.path.join("scripts", "pyloader", os.path.basename(normalized))
                    else:
                        normalized_destination = normalized
                    destination = os.path.abspath(os.path.join(game_path, normalized_destination))
                    if not is_path_within(destination, game_path):
                        continue
                    os.makedirs(os.path.dirname(destination), exist_ok=True)
                    with archive.open(member) as source, open(destination, "wb") as target:
                        shutil.copyfileobj(source, target)
                dlc_members = [name for name in selected_files if os.path.basename(name).lower() == "dlc.rpf"]
                for dlc_member in dlc_members:
                    dlc_name = os.path.basename(os.path.dirname(dlc_member)) or os.path.splitext(os.path.basename(archive_path))[0]
                    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", dlc_name).strip("._") or "addon"
                    dlc_folder = os.path.join(game_path, "mods", "update", "x64", "dlcpacks", safe_name)
                    os.makedirs(dlc_folder, exist_ok=True)
                    with archive.open(dlc_member) as source, open(os.path.join(dlc_folder, "dlc.rpf"), "wb") as target:
                        shutil.copyfileobj(source, target)
                    self.register_dlc(safe_name, edition)
            return True
        except (OSError, zipfile.BadZipFile):
            return False

    def register_dlc(self, dlc_name: str, edition: str) -> bool:
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        candidates = [
            os.path.join(game_path, "mods", "update", "update.rpf", "common", "data", "dlclist.xml"),
            os.path.join(game_path, "mods", "update", "update.rpf", "common", "data", "dlclist.xml"),
        ]
        xml_path = next((path for path in candidates if os.path.isfile(path)), "")
        if not xml_path:
            return False
        item = f"dlcpacks:/ {dlc_name}/".replace("/ ", "/")
        try:
            backup = xml_path + ".bak"
            if not os.path.exists(backup):
                shutil.copy2(xml_path, backup)
            content = open(xml_path, "r", encoding="utf-8", errors="ignore").read()
            if item not in content:
                content = content.replace("</Paths>", f"    <Item>{item}</Item>\n  </Paths>", 1)
                content = content.replace("</paths>", f"    <Item>{item}</Item>\n  </paths>", 1)
                open(xml_path, "w", encoding="utf-8").write(content)
            rpf = os.path.join(game_path, "mods", "update", "update.rpf")
            if os.path.isfile(rpf) and not os.path.exists(rpf + ".bak"):
                shutil.copy2(rpf, rpf + ".bak")
            return True
        except OSError:
            return False

    def unregister_dlc(self, dlc_name: str, edition: str) -> bool:
        game_path = self.config_mgr.get_edition_config(edition).get("game_path", "")
        xml_path = os.path.join(game_path, "mods", "update", "update.rpf", "common", "data", "dlclist.xml")
        if not os.path.isfile(xml_path):
            return False
        item = f"<Item>dlcpacks:/ {dlc_name}/</Item>".replace("/ ", "/")
        try:
            content = open(xml_path, "r", encoding="utf-8", errors="ignore").read()
            updated = re.sub(r"\s*" + re.escape(item) + r"\s*", "\n", content)
            if updated != content:
                open(xml_path, "w", encoding="utf-8").write(updated)
            return True
        except OSError:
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

    def delete_profile(self, name: str) -> bool:
        if not name or name not in self.config_mgr.get_profiles():
            return False
        profile_path = self.config_mgr.get_profile_path(name)
        if os.path.isdir(profile_path):
            shutil.rmtree(profile_path)
        self.config_mgr.remove_profile(name)
        return True

    def delete_all_profiles(self) -> bool:
        profiles = self.config_mgr.get_profiles()
        for name in profiles:
            profile_path = self.config_mgr.get_profile_path(name)
            if os.path.isdir(profile_path):
                shutil.rmtree(profile_path)
        self.config_mgr.settings["profiles"] = []
        self.config_mgr.settings["active_profile"] = ""
        self.config_mgr.save_settings()
        return True
