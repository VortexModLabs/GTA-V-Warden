# -*- coding: utf-8 -*-
import os
import shutil
import time
import datetime
from typing import Dict, Any, List, Optional
from config_manager import ConfigManager, is_path_within


class QuarantineManager:
    def __init__(self, config_mgr: ConfigManager):
        self.config_mgr = config_mgr

    def get_quarantine_items(self, edition: Optional[str] = None) -> List[Dict[str, Any]]:
        log = self.config_mgr.quarantine_log
        if edition:
            return [item for item in log if item.get("edition") == edition]
        return log

    def quarantine_file(self, suspect_abs_path: str, edition: str, reason: str = "") -> Optional[Dict[str, Any]]:
        if not suspect_abs_path or not os.path.isfile(suspect_abs_path):
            return None

        cfg = self.config_mgr.get_edition_config(edition)
        game_path = cfg.get("game_path", "")
        quarantine_dir = self.config_mgr.get_quarantine_path(edition)
        if (
            not game_path
            or not quarantine_dir
            or not is_path_within(suspect_abs_path, game_path)
            or not is_path_within(quarantine_dir, self.config_mgr.base_dir)
        ):
            return None
        os.makedirs(quarantine_dir, exist_ok=True)

        filename = os.path.basename(suspect_abs_path)
        timestamp_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        target_name = f"{timestamp_str}_{filename}"
        quarantine_abs_path = os.path.join(quarantine_dir, target_name)

        rel_path = ""
        if game_path and is_path_within(suspect_abs_path, game_path):
            rel_path = os.path.relpath(suspect_abs_path, game_path)
        else:
            rel_path = filename

        item_id = f"q_{int(time.time())}_{filename}"

        try:
            shutil.move(suspect_abs_path, quarantine_abs_path)
        except (OSError, shutil.Error) as e:
            print(f"Error quarantining file {suspect_abs_path}: {e}")
            return None

        item_record = {
            "id": item_id,
            "edition": edition,
            "filename": filename,
            "original_abs_path": suspect_abs_path,
            "original_rel_path": rel_path,
            "quarantine_abs_path": quarantine_abs_path,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "reason": reason or "Quarantined by GTA V Warden Forensic Analyzer"
        }

        self.config_mgr.quarantine_log.append(item_record)
        self.config_mgr.save_quarantine_log()
        return item_record

    def restore_file(self, item_id: str) -> bool:
        item = None
        for entry in self.config_mgr.quarantine_log:
            if entry.get("id") == item_id:
                item = entry
                break

        if not item:
            return False

        q_path = item.get("quarantine_abs_path", "")
        orig_path = item.get("original_abs_path", "")
        edition = item.get("edition", "")
        cfg = self.config_mgr.get_edition_config(edition)
        game_path = cfg.get("game_path", "")
        quarantine_dir = self.config_mgr.get_quarantine_path(edition)

        if (
            not game_path
            or not quarantine_dir
            or not is_path_within(q_path, quarantine_dir)
            or not is_path_within(orig_path, game_path)
            or not os.path.isfile(q_path)
        ):
            return False

        orig_dir = os.path.dirname(orig_path)
        if orig_dir and not os.path.exists(orig_dir):
            os.makedirs(orig_dir, exist_ok=True)

        try:
            if os.path.exists(orig_path):
                os.remove(orig_path)
            shutil.move(q_path, orig_path)
        except (OSError, shutil.Error) as e:
            print(f"Error restoring file from quarantine: {e}")
            return False

        self.config_mgr.quarantine_log = [e for e in self.config_mgr.quarantine_log if e.get("id") != item_id]
        self.config_mgr.save_quarantine_log()
        return True

    def delete_file(self, item_id: str) -> bool:
        item = None
        for entry in self.config_mgr.quarantine_log:
            if entry.get("id") == item_id:
                item = entry
                break

        if not item:
            return False

        q_path = item.get("quarantine_abs_path", "")
        edition = item.get("edition", "")
        quarantine_dir = self.config_mgr.get_quarantine_path(edition)
        if (
            not quarantine_dir
            or not is_path_within(q_path, quarantine_dir)
            or not os.path.isfile(q_path)
        ):
            return False
        if os.path.isfile(q_path):
            try:
                os.remove(q_path)
            except OSError as e:
                print(f"Error deleting quarantined file: {e}")

        self.config_mgr.quarantine_log = [e for e in self.config_mgr.quarantine_log if e.get("id") != item_id]
        self.config_mgr.save_quarantine_log()
        return True
