# ⚡ TTL-Chaos

A powerful, automatic TTL (Time To Live) rotation tool designed to bypass **Deep Packet Inspection (DPI)** and network restrictions on Windows.

## 🎯 The Goal

The primary goal of this project is to enhance network privacy and bypass ISP/firewall detection mechanisms that rely on packet TTL analysis. Many networks use TTL values to:
1. **Detect Tethering:** Identifying if a device is sharing its mobile data by checking for TTL decrements.
2. **OS Fingerprinting:** Determining the source operating system based on default TTL values (e.g., Linux uses 64, Windows uses 128).
3. **DPI Filtering:** Applying specific traffic rules based on packet origins.

By **rotating the TTL value every second (or faster)**, this tool makes it significantly harder for DPI systems to consistently identify and throttle your traffic, effectively "confusing" the inspection layer and maintaining a "mobile-like" or "stealth" signature.

## ✨ Features

- **🚀 Live TTL Rotation:** Continuously changes the Windows registry TTL value at high frequency.
- **🎨 Modern GUI:** Built with `customtkinter` for a sleek, dark-themed user experience.
- **📋 Smart Presets:** Includes presets for Linux, Windows, Stealth modes, and common OS mixes.
- **📊 Real-time Monitoring:** Live log of changes and current system status.
- **⚙️ Dynamic Controls:** Adjustable rotation intervals (down to 0.1s) and custom TTL ranges.
- **🛡️ Safety First:** Easy "Reset" button to restore system defaults and automatic cleanup on exit.

## 🚀 Getting Started

### Prerequisites
- **Windows OS** (Requires Registry access)
- **Python 3.10+**
- **Administrator Privileges** (The app will automatically request elevation)

### Installation
1. Clone this repository or download the source code.
2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Usage
Run the main script with administrator privileges:
```bash
python dpi_ttl_changer.py
```

## 🛠️ How it Works
The application interacts directly with the Windows Registry at:
`HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\DefaultTTL`

When you click **START**, a background thread begins picking random values from your selected range and updating this registry key at the specified interval. New network connections initiated by the system will then use the updated TTL value.

## ⚠️ Disclaimer
This tool is for educational and privacy-enhancement purposes. Please ensure you comply with your local laws and ISP Terms of Service when using network modification tools.

---
*Created with focus on privacy and network freedom.*
