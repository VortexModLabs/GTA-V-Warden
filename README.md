# 🛡️ GTA V Warden
**Developed by [VortexModLabs](https://github.com)**

The ultimate all-in-one safety shield, crash forensics engine, and smart mod manager built for **GTA V Legacy** (`GTA5.exe`) and **GTA V Enhanced** (`GTA5_Enhanced.exe`).

---

## ✨ Key Features | المميزات الرئيسية

* **🔄 Instant Mode Switcher & Zero-Copy Mod Isolation:**
  * Switch seamlessly between **Story Mode (Mods)**, **GTA Online (Clean Vanilla)**, and **FiveM** (auto-launches FiveM + Discord) in under 1 second with zero extra disk usage.
  * Supports up to **8 Custom Mod Profiles / Loadouts** (e.g., *LSPDFR Pack*, *OpenIV Graphics*, *Add-On Cars*).
* **⚡ Anti-Freeze Watchdog:**
  * High-priority Windows process monitor that detects game freezes within 4 seconds—even when mouse/keyboard input locks up—and force-closes only the game safely.
* **🔍 Deep Crash Forensics & Optional AI Assistant (BYOK):**
  * Recursively scans all `.log` files and OpenIV `mods\` folders (supporting long paths >260 chars), ranks suspect mods by crash probability (`%`), traces full mod file branches, and offers one-click **Auto-Repair**, **Clean Reinstall**, or **Surgical Removal**.
  * Optionally connect your own API key (**Google Gemini**, **Groq**, **OpenAI**, or **OpenRouter**) for deep AI stack-trace explanations.
* **🧰 Smart Mod Installer & Essential Checker:**
  * Auto-installs `.oiv` packages, Add-On `dlcpacks` (with `dlclist.xml` registration), and scripts.
  * Audits missing core stability files (`OpenRPF.asi` for Enhanced, `OpenIV.asi` for Legacy, `HeapAdjuster`, `PackfileLimitAdjuster`, `ScriptHookV.dll`) and automatically backs up your `Profiles` save games before modding.
* **🌍 7 Languages Supported:**
  * **Arabic, English, Hindi, Spanish, French, Russian, and Portuguese**.
  * ## 🚀 GTA V Warden v1.1.0 — Major Feature & Stability Update

### ✨ What's New in v1.1.0:
* **Dual Smart Mod Installers (OpenIV & General Scripts):** Dedicated installers for OpenIV/RPF/Add-On packages (with automatic `dlclist.xml` registration inside `mods\update\update.rpf`, 3-tier path detection via 5mod/README/RPF comparison, and mandatory `mods\` isolation) plus full support for `.asi`, `.cs`, `.lua`, and **PyLoader `.py`** scripts across all archive formats (`.zip`, `.rar`, `.7z`, `.oiv`, `.tar`, `.gz`).
* **Surgical Reverse Mod Uninstaller:** Select any mod archive or folder to cleanly remove only its unique files and `dlclist.xml` entries across all GTA V/OpenIV branches without touching other mods or shared core dependencies.
* **Built-In App-Aware AI Crash Assistant (`BYOK`):** Updated to `gemini-3.5-flash-lite` (alongside Groq, OpenAI, and OpenRouter) with native app awareness to diagnose crash logs and guide you directly to isolate or auto-repair problematic mod files.
* **5mod Watchlist & Update Tracker:** Track your favorite mods and creators on `gta5-mods.com` with automatic update notifications, mod titles, authors, and thumbnail previews.
* **Up to 10 Custom Mod Profiles & Clean Fingerprint Status:** Expanded profile slots from 8 to 10 with confirmation dialogs, plus automatic & manual Clean Fingerprint verification and a live BattlEye reminder indicator.
* **Separate Quick-Launchers & Auto-Path Detection:** Auto-detects or lets you manually browse for **OpenIV**, **FiveM**, **Discord**, and **Blender**, plus an **Essential Mods & Stability Guide** translated into all **7 languages**.

---
**Developed by VortexModLabs** | [GitHub Repository](https://github.com/VortexModLabs)

---

## 🚀 Installation & How to Use | طريقة التشغيل

1. Download **`GTA_V_Warden_v1.0.0.zip`** from the [Releases](https://github.com) page (or via [5mod](https://gta5-mods.com)).
2. Extract the archive into a dedicated folder (recommended: on the same drive where GTA V is installed, e.g., `D:\GTA V Warden` or `C:\GTA V Warden`).
3. Double-click **`GTA_V_Warden.exe`** to launch. All storage folders (`Warden_Storage`) and `settings.json` are created automatically right inside that same folder.


<img width="1915" height="1030" alt="140006" src="https://github.com/user-attachments/assets/7e8adfa6-528c-4aa1-b8d5-ee8fdd0d2379" />
<img width="1912" height="1027" alt="0122" src="https://github.com/user-attachments/assets/a6886a52-5332-44bf-9df0-9acb8039fd97" />
<img width="1880" height="972" alt="19140135" src="https://github.com/user-attachments/assets/798c195d-047e-465b-93cb-f0ce6df4dd04" />
<img width="1030" height="481" alt="40211" src="https://github.com/user-attachments/assets/83963240-fa11-437e-8ea1-22b1eb050483" />
<img width="1914" height="1026" alt="140250" src="https://github.com/user-attachments/assets/c88efdac-7ce8-4fc0-b0fb-61421a7bbefd" />
<img width="1911" height="1027" alt="42724" src="https://github.com/user-attachments/assets/99fd50c5-8578-4184-a505-77dec952de17" />
<img width="1915" height="1033" alt="imeg" src="https://github.com/user-attachments/assets/329898a9-bff0-4865-b3c5-f5109f428bb9" />

---

"Note: Because GTA V Warden is packaged as a standalone Python executable (PyInstaller) without a paid commercial certificate, Windows Defender may occasionally show a false-positive warning (Wacatac). The full open-source code is available on our GitHub repository for 100% transparency."

## 📜 License | الرخصة

**All Rights Reserved © VortexModLabs.** Free for personal use only. Modifying, redistributing, or selling this software or its source code without explicit permission is strictly prohibited.
