#!/usr/bin/env bash
set -euo pipefail
SHARE_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/tryx-panorama"
BIN_DIR="$HOME/.local/bin"
SYSTEMD_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

systemctl --user disable --now tryx-panorama-360.service 2>/dev/null || true
rm -f "$SYSTEMD_DIR/tryx-panorama-360.service" "$BIN_DIR/tryx" "$BIN_DIR"/tryx-*
systemctl --user daemon-reload
rm -rf "$SHARE_DIR" "${XDG_DATA_HOME:-$HOME/.local/share}/bash-completion/completions/tryx" "${XDG_CONFIG_HOME:-$HOME/.config}/fish/completions/tryx.fish"
sudo rm -f /etc/udev/rules.d/70-tryx-panorama*.rules
sudo udevadm control --reload-rules
echo "Uninstalled!"
