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

<img width="1024" height="1024" alt="Gemini_Generated_Image_5bab12b7ee9367b0" src="https://github.com/user-attachments/assets/3d47129b-18e9-4672-982d-6808e543f171" />
<img width="1907" height="1014" alt="36" src="https://github.com/user-attachments/assets/68683b78-8908-4f66-95cb-841369f0a783" />
<img width="1902" height="1026" alt="849" src="https://github.com/user-attachments/assets/da6d1b88-728a-498e-86c7-3ebf056c8a63" />
<img width="1907" height="823" alt="1" src="https://github.com/user-attachments/assets/ba1dd1cb-dd35-4973-89de-fd9095c5a34a" />
<img width="1913" height="1022" alt="51" src="https://github.com/user-attachments/assets/ddbf0d79-9d80-4817-807b-480a003ab9d8" />
<img width="1912" height="1030" alt="20" src="https://github.com/user-attachments/assets/be690746-ab0c-4e2c-b681-2d2caef4e9f7" />
<img width="1912" height="1030" alt="542" src="https://github.com/user-attachments/assets/8abef689-3182-4b4d-96e4-e650a62ab141" />
<img width="1902" height="1010" alt="5350" src="https://github.com/user-attachments/assets/3b7dd76c-a002-4e27-b52b-0ab174e09b1f" />
<img width="1896" height="1009" alt="869" src="https://github.com/user-attachments/assets/9b71d61c-ef7c-46a2-91fa-f5d906610be7" />
<img width="1914" height="1023" alt="3210" src="https://github.com/user-attachments/assets/c734a03e-f88b-45b9-a221-c943577e8510" />
<img width="1916" height="1020" alt="5351" src="https://github.com/user-attachments/assets/ddd746a2-b54c-474b-b73a-7df12a864166" />


---

"Note: Because GTA V Warden is packaged as a standalone Python executable (PyInstaller) without a paid commercial certificate, Windows Defender may occasionally show a false-positive warning (Wacatac). The full open-source code is available on our GitHub repository for 100% transparency."

🛡️ VirusTotal Security Scan (65/66 Clean):( https://www.virustotal.com/gui/file/1e2c5689c4a9ea45e5107f3ad37c2d56dc3acc9386d3ac0f16a46eaf9677a7e7 )
(Note: The single SentinelOne flag is a standard PyInstaller false positive caused by bundling Python into a standalone .exe. The full open-source code is available on our GitHub repository for 100% transparency.)

## 📜 License | الرخصة

**All Rights Reserved © VortexModLabs.** Free for personal use only. Modifying, redistributing, or selling this software or its source code without explicit permission is strictly prohibited.
