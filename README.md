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

---

## 🚀 Installation & How to Use | طريقة التشغيل

1. Download **`GTA_V_Warden_v1.0.0.zip`** from the [Releases](https://github.com) page (or via [5mod](https://gta5-mods.com)).
2. Extract the archive into a dedicated folder (recommended: on the same drive where GTA V is installed, e.g., `D:\GTA V Warden` or `C:\GTA V Warden`).
3. Double-click **`GTA_V_Warden.exe`** to launch. All storage folders (`Warden_Storage`) and `settings.json` are created automatically right inside that same folder.

---

## 📜 License | الرخصة

**All Rights Reserved © VortexModLabs.** Free for personal use only. Modifying, redistributing, or selling this software or its source code without explicit permission is strictly prohibited.
