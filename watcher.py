# -*- coding: utf-8 -*-
import time
import threading
import ctypes
import os
import psutil
import keyboard
import win32gui
import win32con
import win32process
import pywintypes
from typing import Callable, Optional


def set_high_process_priority() -> bool:
    if os.name != "nt":
        return False
    try:
        psutil.Process(os.getpid()).nice(psutil.HIGH_PRIORITY_CLASS)
        return True
    except (psutil.AccessDenied, psutil.Error, OSError):
        return False


class ProcessWatcher:
    def __init__(self, target_exe: str, on_crash_or_kill_callback: Optional[Callable[[str], None]] = None):
        self.target_exe = target_exe.lower()
        self.on_crash_or_kill_callback = on_crash_or_kill_callback
        
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._hung_counter = 0
        self.freeze_threshold_seconds = 4
        self.hotkey_name = "ctrl+alt+k"
        self._hotkey_hooked = False

    def set_target_exe(self, exe_name: str):
        self.target_exe = exe_name.lower()

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._watch_loop, daemon=True)
        self._thread.start()
        self.register_hotkey()

    def stop(self):
        self._running = False
        self.unregister_hotkey()

    def register_hotkey(self):
        if self._hotkey_hooked:
            return
        try:
            keyboard.add_hotkey(self.hotkey_name, self._on_hotkey_pressed)
            self._hotkey_hooked = True
            print(f"Registered emergency hotkey: {self.hotkey_name}")
        except (OSError, RuntimeError, AttributeError) as e:
            print(f"Failed to register hotkey {self.hotkey_name}: {e}")

    def unregister_hotkey(self):
        if not self._hotkey_hooked:
            return
        try:
            keyboard.remove_hotkey(self.hotkey_name)
            self._hotkey_hooked = False
        except (OSError, RuntimeError, AttributeError):
            pass

    def _on_hotkey_pressed(self):
        print("Emergency Hotkey (Ctrl+Alt+K) Pressed!")
        self.force_kill_target_process()
        if self.on_crash_or_kill_callback:
            self.on_crash_or_kill_callback("Emergency Hotkey Force-Close (Ctrl+Alt+K)")

    def _watch_loop(self):
        while self._running:
            try:
                proc = self._find_target_process()
                if proc:
                    is_hung = self._check_process_hung(proc.pid)
                    if is_hung:
                        self._hung_counter += 1
                        print(f"Game process hung warning count: {self._hung_counter}s")
                        if self._hung_counter >= self.freeze_threshold_seconds:
                            print(f"Game freeze detected (> {self.freeze_threshold_seconds}s). Force killing...")
                            killed = False
                            try:
                                proc.kill()
                                killed = True
                            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, KeyError):
                                killed = False
                            self._hung_counter = 0
                            if killed and self.on_crash_or_kill_callback:
                                self.on_crash_or_kill_callback("Game Freeze / Unresponsive (>4s)")
                    else:
                        self._hung_counter = 0
                else:
                    self._hung_counter = 0
            except (psutil.Error, OSError) as e:
                print(f"Watcher loop exception: {e}")

            time.sleep(1.0)

    def _find_target_process(self) -> Optional[psutil.Process]:
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                if proc.info['name'] and proc.info['name'].lower() == self.target_exe:
                    return proc
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, KeyError):
                pass
        return None

    def force_kill_target_process(self) -> bool:
        target_found = False
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                p_name = proc.info['name']
                if p_name and p_name.lower() == self.target_exe:
                    print(f"Force terminating process {p_name} (PID: {proc.pid})")
                    proc.kill()
                    target_found = True
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass
        return target_found

    def _check_process_hung(self, pid: int) -> bool:
        hwnds = []

        def enum_windows_cb(hwnd, extra):
            if win32gui.IsWindowVisible(hwnd):
                _, win_pid = win32process.GetWindowThreadProcessId(hwnd)
                if win_pid == pid:
                    extra.append(hwnd)
            return True

        try:
            win32gui.EnumWindows(enum_windows_cb, hwnds)
        except (pywintypes.error, OSError, AttributeError):
            return False

        for hwnd in hwnds:
            # Check 1: IsHungAppWindow
            try:
                is_hung = ctypes.windll.user32.IsHungAppWindow(hwnd)
                if is_hung:
                    return True
            except (AttributeError, OSError):
                pass

            # Check 2: SendMessageTimeout with SMTO_ABORTIFHUNG
            try:
                res, _ = win32gui.SendMessageTimeout(
                    hwnd, win32con.WM_NULL, 0, 0,
                    win32con.SMTO_ABORTIFHUNG, 1000
                )
                if res == 0:
                    return True
            except (pywintypes.error, OSError, AttributeError):
                pass

        return False
