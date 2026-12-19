# -*- coding: utf-8 -*-
import os
import re
import datetime
from typing import Dict, Any, List, Optional
import win32evtlog
import win32api
import pywintypes
import json
import urllib.request
import urllib.error
from config_manager import is_safe_game_path, is_safe_documents_path, is_path_within


class DeepCrashAnalyzer:
    def __init__(self, game_path: str, documents_path: str):
        self.game_path = game_path if is_safe_game_path(game_path) else ""
        self.documents_path = (
            documents_path if is_safe_documents_path(documents_path) else ""
        )

    def analyze_crash(self) -> Dict[str, Any]:
        """Runs deep forensic scan across script logs, launcher logs, event viewer, and mods folder."""
        report = {
            "suspect_file_path": "",
            "suspect_filename": "",
            "root_cause": "",
            "log_evidence": [],
            "recent_mods": [],
            "script_hook_warning": "",
            "mod_tree": [],
            "recommended_solution": "",
            "solution_action": "",
            "crash_probability": 0,
            "missing_essentials": [],
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        # 1. Scan Script Logs in Game Path
        script_findings = self._scan_script_logs()
        if script_findings:
            report["suspect_file_path"] = script_findings.get("file_path", "")
            report["suspect_filename"] = script_findings.get("filename", "")
            report["root_cause"] = script_findings.get("reason", "Script Crash Detected")
            report["log_evidence"].extend(script_findings.get("lines", []))

        # 2. Scan Engine & Launcher Logs in Documents Path
        launcher_findings = self._scan_launcher_log()
        if launcher_findings:
            if not report["root_cause"]:
                report["root_cause"] = launcher_findings.get("reason", "Engine / Launcher Error Detected")
            report["log_evidence"].extend(launcher_findings.get("lines", []))

        # 3. Scan Windows Event Logs
        event_findings = self._scan_windows_event_logs()
        if event_findings:
            if not report["root_cause"]:
                report["root_cause"] = event_findings.get("reason", "Windows Application Exception Code")
            report["log_evidence"].extend(event_findings.get("lines", []))

        # 4. Scan mods folder for recently modified files
        recent_mods = self._scan_recent_mods_folder()
        report["recent_mods"] = recent_mods

        report["script_hook_warning"] = self.check_script_hook_mismatch()
        report["missing_essentials"] = self.check_missing_essentials()
        report["mod_tree"] = self.build_mod_tree(report["suspect_file_path"])
        report["recommended_solution"], report["solution_action"] = self.recommend_solution(
            report["root_cause"], report["suspect_filename"]
        )
        report["crash_probability"] = self.calculate_crash_probability(report)

        if not report["suspect_file_path"] and recent_mods:
            report["suspect_file_path"] = recent_mods[0]["path"]
            report["suspect_filename"] = recent_mods[0]["name"]
            if not report["root_cause"]:
                report["root_cause"] = "Recently Added / Modified Mod File in mods folder"

        if not report["root_cause"]:
            report["root_cause"] = "Game non-responsive or crash detected, no explicit script error logged."
            report["log_evidence"].append("Process hung or forced closed via emergency hotkey (Ctrl+Alt+K).")

        return report

    def extended_path(self, path: str) -> str:
        if os.name != "nt" or path.startswith("\\\\?\\"):
            return path
        absolute = os.path.abspath(path)
        if absolute.startswith("\\\\"):
            return "\\\\?\\UNC\\" + absolute[2:]
        return "\\\\?\\" + absolute

    def build_mod_tree(self, suspect_path: str) -> List[str]:
        if not suspect_path or not os.path.exists(suspect_path):
            return []
        root = os.path.abspath(suspect_path)
        if os.path.isfile(root):
            root = os.path.dirname(root)
        stem = os.path.splitext(os.path.basename(suspect_path))[0].lower()
        candidates = [
            root,
            os.path.join(self.game_path, "scripts"),
            os.path.join(self.game_path, "plugins"),
            os.path.join(self.game_path, "mods"),
        ]
        found = set()
        for candidate in candidates:
            if not os.path.isdir(candidate):
                continue
            for current, dirs, files in os.walk(self.extended_path(candidate)):
                current_normal = current.replace("\\\\?\\", "")
                if stem and stem not in current_normal.lower():
                    dirs[:] = [
                        d for d in dirs
                        if stem in d.lower() or d.lower() in {"scripts", "plugins", "mods"}
                    ]
                for name in files:
                    lower = name.lower()
                    if (
                        stem in lower
                        or lower.endswith((".ini", ".log", ".xml", ".meta", ".cfg"))
                    ):
                        found.add(os.path.join(current_normal, name))
        return sorted(found)

    def recommend_solution(self, root_cause: str, suspect_name: str) -> tuple:
        lower = (root_cause + " " + suspect_name).lower()
        if any(token in lower for token in ("xml", "meta", "ini", "gameconfig", "pool")):
            return "Repair the specific config or pool branch with a timestamped backup.", "repair"
        if any(token in lower for token in ("missing", "corrupt", "failed", "script log")):
            return "Cleanly reinstall the broken mod and all companion branches.", "reinstall"
        if any(token in lower for token in ("incompatible", "outdated", "openiv", "enhanced")):
            return "Remove the incompatible mod and all branches permanently.", "isolate"
        return "Keep the mod for now, review the log branch, and run the risk scanner.", "keep"

    def calculate_crash_probability(self, report: Dict[str, Any]) -> int:
        score = 20
        if report.get("suspect_file_path"):
            score += 35
        if report.get("script_hook_warning"):
            score += 25
        if report.get("log_evidence"):
            score += 20
        return min(100, score)

    def check_missing_essentials(self) -> List[str]:
        if not self.game_path:
            return []
        essentials = ["OpenIV.asi", "OpenRPF.asi", "HeapAdjuster.asi",
                      "PackfileLimitAdjuster.asi", "ScriptHookV.dll", "dinput8.dll"]
        return [name for name in essentials if not os.path.isfile(os.path.join(self.game_path, name))]

    def scan_mod_risk(self, target_path: str) -> Dict[str, Any]:
        target_path = os.path.abspath(target_path)
        if not is_path_within(target_path, self.game_path):
            return {"risk": 0, "tree": [], "issues": ["Path is outside the selected game directory."]}
        tree = self.build_mod_tree(target_path)
        risk = 15
        issues = []
        if not os.path.exists(target_path):
            risk = 100
            issues.append("Target file or folder does not exist.")
        else:
            for path in tree:
                lower = path.lower()
                if lower.endswith(".log") and "error" in lower:
                    risk += 20
                if lower.endswith((".ini", ".xml", ".meta")):
                    risk += 10
        return {"risk": min(100, risk), "tree": tree, "issues": issues}

    def scan_deep_logs(self, latest_timestamp: Optional[datetime.datetime] = None) -> List[Dict[str, Any]]:
        roots = [self.game_path, self.documents_path]
        findings = []
        keywords = ("error", "exception", "failed", "crash", "0xc0000005", "embeddedalloc")
        for root in roots:
            if not root or not os.path.isdir(root):
                continue
            for current, _, files in os.walk(self.extended_path(root)):
                for name in files:
                    if not name.lower().endswith(".log"):
                        continue
                    path = os.path.join(current.replace("\\\\?\\", ""), name)
                    try:
                        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                            lines = handle.readlines()[-80:]
                        evidence = [line.strip() for line in lines if any(k in line.lower() for k in keywords)]
                        if evidence:
                            findings.append({"path": path, "evidence": evidence[:10], "exists": os.path.exists(path)})
                    except (OSError, UnicodeError):
                        pass
        return findings

    def ai_deep_diagnosis(self, provider: str, model: str, api_key: str,
                          sanitized_snippet: str, language: str) -> str:
        if not api_key:
            return "AI diagnosis requires your own API key."
        system_prompt = (
            "You are the exclusive built-in AI assistant inside GTA V Warden, "
            "officially created by VortexModLabs. You are not a generic external chatbot. "
            "Help the user through GTA V Warden's own tools: Story/Online/FiveM Mode Switcher, "
            "10 Mod Profiles/loadouts, Quarantine, Isolate Single File, Isolate Entire Mod, "
            "Auto-Repair File, Smart Mod Installer, Clean Fingerprint, and GTA V Legacy/Enhanced support. "
            "For detected crash or mod problems, guide the user directly to the matching GTA V Warden button "
            "and explain what to do. Reply in the selected app language."
        )
        headers = {"Content-Type": "application/json"}
        payload = {}
        url = ""
        if provider == "Google Gemini":
            model_name = model or "gemini-3.5-flash-lite"
            if not model_name.startswith("models/"):
                model_name = f"models/{model_name}"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name.removeprefix('models/')}:generateContent?key={api_key}"
            payload = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": f"Reply in {language}. {sanitized_snippet}"}]}],
            }
        elif provider == "Groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers["Authorization"] = f"Bearer {api_key}"
            payload = {"model": model, "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Reply in {language}. {sanitized_snippet}"},
            ]}
        elif provider == "OpenRouter":
            url = "https://openrouter.ai/api/v1/chat/completions"
            headers["Authorization"] = f"Bearer {api_key}"
            payload = {"model": model, "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Reply in {language}. {sanitized_snippet}"},
            ]}
        else:
            url = "https://api.openai.com/v1/chat/completions"
            headers["Authorization"] = f"Bearer {api_key}"
            payload = {"model": model, "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Reply in {language}. {sanitized_snippet}"},
            ]}
        try:
            request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                             headers=headers, method="POST")
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
            if provider == "Google Gemini":
                return data["candidates"][0]["content"]["parts"][0]["text"]
            return data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", errors="replace")
            except OSError:
                detail = ""
            return f"AI request failed: HTTP {exc.code} {exc.reason}" + (f" - {detail}" if detail else "")
        except (urllib.error.URLError, OSError, KeyError, IndexError, json.JSONDecodeError) as exc:
            return f"AI request failed: {exc}"

    def check_script_hook_mismatch(self) -> str:
        if not self.game_path:
            return ""
        game_exe = os.path.join(self.game_path, "GTA5.exe")
        if not os.path.isfile(game_exe):
            game_exe = os.path.join(self.game_path, "GTA5_Enhanced.exe")
        script_hook = os.path.join(self.game_path, "ScriptHookV.dll")
        if not os.path.isfile(game_exe) or not os.path.isfile(script_hook):
            return ""
        game_version = self._get_file_version(game_exe)
        script_version = self._get_file_version(script_hook)
        if game_version and script_version and game_version != script_version:
            return (
                "ScriptHookV.dll version mismatch: the game was updated "
                "while ScriptHookV.dll is outdated."
            )
        return ""

    def _get_file_version(self, path: str) -> Optional[tuple]:
        try:
            info = win32api.GetFileVersionInfo(path, "\\")
            return (
                info.get("FileVersionMS"),
                info.get("FileVersionLS"),
                info.get("ProductVersionMS"),
                info.get("ProductVersionLS"),
            )
        except (pywintypes.error, OSError, AttributeError, TypeError):
            return None

    def _scan_script_logs(self) -> Optional[Dict[str, Any]]:
        if not self.game_path:
            return None
        log_names = [
            "ScriptHookV.log", "asiloader.log", "ScriptHookVDotNet.log",
            "RagePluginHook.log", "OpenIV.log", "LSPDFR.log", "scripthook.log"
        ]

        keywords = ["error", "exception", "crash", "failed", "unhandled", "accessviolation", "fatal", "critical"]

        for root, _, files in os.walk(self.game_path):
            rel_dir = os.path.relpath(root, self.game_path)
            if rel_dir != "." and rel_dir.lower() not in ["scripts", "plugins"]:
                continue

            for f in files:
                if f.endswith(".log") or f in log_names:
                    log_file_path = os.path.join(root, f)
                    if not is_path_within(log_file_path, self.game_path):
                        continue
                    try:
                        with open(log_file_path, "r", encoding="utf-8", errors="ignore") as file:
                            lines = file.readlines()
                            last_lines = lines[-35:] if len(lines) > 35 else lines

                            found_evidence = []
                            suspect_mod = ""
                            suspect_path = ""

                            for line in last_lines:
                                line_clean = line.strip()
                                if any(kw in line_clean.lower() for kw in keywords):
                                    found_evidence.append(f"[{f}] {line_clean}")

                                    match = re.search(r'([\w\-\.\\]+\.(?:asi|dll|cs|net\.dll|lua))', line_clean, re.IGNORECASE)
                                    if match:
                                        suspect_mod = os.path.basename(match.group(1))
                                        candidate_full = os.path.join(self.game_path, suspect_mod)
                                        if (
                                            is_path_within(candidate_full, self.game_path)
                                            and os.path.exists(candidate_full)
                                        ):
                                            suspect_path = candidate_full
                                        else:
                                            cand_scripts = os.path.join(self.game_path, "scripts", suspect_mod)
                                            if (
                                                is_path_within(cand_scripts, self.game_path)
                                                and os.path.exists(cand_scripts)
                                            ):
                                                suspect_path = cand_scripts

                            if found_evidence:
                                return {
                                    "filename": suspect_mod or f,
                                    "file_path": suspect_path or log_file_path,
                                    "reason": f"Script Log Error in {f}",
                                    "lines": found_evidence
                                }
                    except (OSError, UnicodeError):
                        pass
        return None

    def _scan_launcher_log(self) -> Optional[Dict[str, Any]]:
        if not self.documents_path or not os.path.isdir(self.documents_path):
            return None

        launcher_log = os.path.join(self.documents_path, "launcher.log")
        if (
            not is_path_within(launcher_log, self.documents_path)
            or not os.path.isfile(launcher_log)
        ):
            return None

        try:
            with open(launcher_log, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
                last_lines = lines[-40:] if len(lines) > 40 else lines
                error_lines = []
                reason = ""
                for line in last_lines:
                    line_clean = line.strip()
                    if any(kw in line_clean.lower() for kw in ["error", "exit code", "failed", "crash", "0xc0000"]):
                        error_lines.append(f"[launcher.log] {line_clean}")
                        if "0xc0000005" in line_clean:
                            reason = "Memory Access Violation (0xc0000005)"
                        elif "ERR_MEM_EMBEDDEDALLOC" in line_clean:
                            reason = "Game Memory Heap Limit Reached (ERR_MEM_EMBEDDEDALLOC)"
                        elif "ERR_GFX_D3D_INIT" in line_clean:
                            reason = "DirectX Initialization Failed (ERR_GFX_D3D_INIT)"

                if error_lines:
                    return {
                        "reason": reason or "Game Launcher Engine Error",
                        "lines": error_lines
                    }
        except (OSError, UnicodeError):
            pass
        return None

    def _scan_windows_event_logs(self) -> Optional[Dict[str, Any]]:
        try:
            server = 'localhost'
            logtype = 'Application'
            hand = win32evtlog.OpenEventLog(server, logtype)
            flags = win32evtlog.EVENTLOG_BACKWARDS_READ | win32evtlog.EVENTLOG_SEQUENTIAL_READ
            events = win32evtlog.ReadEventLog(hand, flags, 0)

            lines = []
            reason = ""

            for ev in events[:20]:
                if ev.SourceName in ['Application Error', 'Windows Error Reporting']:
                    strings = ev.StringInserts
                    if strings:
                        str_data = " ".join([str(s) for s in strings if s])
                        if "gta5" in str_data.lower():
                            lines.append(f"[EventViewer] {ev.SourceName}: {str_data[:200]}")
                            if "0xc0000005" in str_data:
                                reason = "Access Violation Crash (0xc0000005)"
                            elif "0xc00001d" in str_data:
                                reason = "Illegal Instruction Crash (0xc000001d)"
            win32evtlog.CloseEventLog(hand)

            if lines:
                return {
                    "reason": reason or "Windows Application Crash Event",
                    "lines": lines
                }
        except (pywintypes.error, OSError, AttributeError, TypeError):
            pass
        return None

    def _scan_recent_mods_folder(self) -> List[Dict[str, str]]:
        if not self.game_path:
            return []
        mods_dir = os.path.join(self.game_path, "mods")
        if not os.path.isdir(mods_dir) or not is_path_within(mods_dir, self.game_path):
            return []

        recent_files = []
        try:
            for root, _, files in os.walk(mods_dir):
                for f in files:
                    full_p = os.path.join(root, f)
                    if not is_path_within(full_p, mods_dir):
                        continue
                    try:
                        mtime = os.path.getmtime(full_p)
                        recent_files.append({
                            "name": f,
                            "path": full_p,
                            "mtime": mtime,
                            "mtime_str": datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                        })
                    except OSError:
                        pass
        except OSError:
            pass

        recent_files.sort(key=lambda x: x["mtime"], reverse=True)
        return recent_files[:5]
