# TRYX Panorama Series — Linux Controller

Native Linux daemon and CLI controller for the **TRYX Panorama** AIO liquid cooler series (**Panorama 240 / 280 / 360** and **Panorama ARGB 240 / 280 / 360**) — no Windows VM or Kanali software required.

> **Note:** Supports all 1st-gen TRYX Panorama models (`18d1:2d03` USB/AOA serial protocol). *Panorama SE* models with the rotatable magnetic screen may use a different USB VID/PID.

## Features
- **Universal Hardware Telemetry:** Auto-detects AMD, Intel, and NVIDIA CPUs/GPUs (`k10temp`, `zenpower`, `coretemp`, `amdgpu`, `xe`, `i915`, `nvidia-smi`), CPU clock speed, CPU/GPU load, and RAM usage.
- **Drag-and-Drop Media Folder:** Drop any `.gif`, `.mp4`, `.webm`, `.mkv`, or `.mov` file into `~/.local/share/tryx-panorama/media/` to auto-convert (`500x250 @ 20fps`), upload via ADB, and play live.
- **Full Customization:** Live screen brightness, hex text color, raindrops overlay intensity, customizable on-screen stats, and Smart Mode / Fixed Mode pump & fan curves.
- **Multi-Shell Support:** Works in `bash`, `zsh`, and `fish` with automatic tab-completions.

## Install
```bash
git clone https://github.com/vamperie/TRYX-Panorama-Linux-controller.git
cd TRYX-Panorama-Linux-controller && ./install.sh
```

## Commands (`tryx <cmd>` or `tryx-<cmd>`)
- `info` — Show detected CPU/GPU, live temps, USB serial port, and current settings
- `list` / `select <file.gif>` / `delete <file.gif>` — Manage animations stored on the cooler
- `brightness <0-100>` — Set screen brightness
- `color <RRGGBB>` — Set overlay text hex color
- `filter <0-100>` — Set raindrops glass overlay intensity
- `fan <silent|balanced(Default)|perf|fixed|curve>` — Configure pump/fan Smart Mode preset or custom curve
- `stats <cpu-temp|gpu-temp|cpu-load|gpu-load|cpu-freq|gpu-freq|date|none>` — Choose up to 3 on-screen stats
- `backup [dir]` / `restore <archive.tar.gz>` — Snapshot and restore config & media
- `help` — Show full command reference

## Uninstall
```bash
./uninstall.sh
```
## Dependencies
Install these packages before running `./install.sh`:
- **Arch / CachyOS:** `sudo pacman -S python python-pyserial ffmpeg android-tools`
- **Debian / Ubuntu:** `sudo apt install python3 python3-serial ffmpeg adb`
- **Fedora:** `sudo dnf install python3 python3-pyserial ffmpeg android-tools`

