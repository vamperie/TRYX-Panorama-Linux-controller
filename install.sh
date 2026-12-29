#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARE_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/tryx-panorama"
CFG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/tryx-panorama"
BIN_DIR="$HOME/.local/bin"
SYSTEMD_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

missing=()
for cmd in python3 ffmpeg adb; do command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd"); done
python3 -c "import serial" 2>/dev/null || missing+=("python3-pyserial")
if [ ${#missing[@]} -gt 0 ]; then
    echo "Missing dependencies: ${missing[*]}"
    echo "  Arch/CachyOS:  sudo pacman -S python python-pyserial ffmpeg android-tools"
    echo "  Debian/Ubuntu: sudo apt install python3 python3-serial ffmpeg adb"
    echo "  Fedora:        sudo dnf install python3 python3-pyserial ffmpeg android-tools"
    exit 1
fi

sudo install -Dm644 "$REPO_DIR/udev/70-tryx-panorama.rules" /etc/udev/rules.d/70-tryx-panorama.rules
sudo udevadm control --reload-rules && sudo udevadm trigger

mkdir -p "$SHARE_DIR/media" "$SHARE_DIR/backups" "$CFG_DIR" "$BIN_DIR" "$SYSTEMD_DIR"
install -m644 "$REPO_DIR/src/tryx_common.py" "$SHARE_DIR/tryx_common.py"
install -m755 "$REPO_DIR/src/tryx-panorama-daemon.py" "$SHARE_DIR/tryx-panorama-daemon.py"
install -m755 "$REPO_DIR/src/tryx-ctl.py" "$SHARE_DIR/tryx-ctl.py"

ln -sf "$SHARE_DIR/tryx-ctl.py" "$BIN_DIR/tryx"
for sub in list select delete push brightness color filter fan stats info backup restore help; do
    ln -sf "$SHARE_DIR/tryx-ctl.py" "$BIN_DIR/tryx-$sub"
done

install -m644 "$REPO_DIR/systemd/tryx-panorama-360.service" "$SYSTEMD_DIR/tryx-panorama-360.service"
systemctl --user daemon-reload
systemctl --user enable --now tryx-panorama-360.service
systemctl --user restart tryx-panorama-360.service
mkdir -p "${XDG_DATA_HOME:-$HOME/.local/share}/bash-completion/completions" "${XDG_CONFIG_HOME:-$HOME/.config}/fish/completions"
install -m644 "$REPO_DIR/completions/tryx.bash" "${XDG_DATA_HOME:-$HOME/.local/share}/bash-completion/completions/tryx"
install -m644 "$REPO_DIR/completions/tryx.fish" "${XDG_CONFIG_HOME:-$HOME/.config}/fish/completions/tryx.fish"

echo "Installed! Run: tryx info (or tryx-info) | Drop media into: $SHARE_DIR/media"
