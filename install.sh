#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$HOME/.local/bin" "$HOME/Scans"
cp "$SCRIPT_DIR/ds640-long-scan.py" "$SCRIPT_DIR/ds640-gui.py" "$SCRIPT_DIR/scan-ds640.sh" "$HOME/.local/bin/"
chmod +x "$HOME/.local/bin/ds640-long-scan.py" "$HOME/.local/bin/ds640-gui.py" "$HOME/.local/bin/scan-ds640.sh"
if [ -d "$HOME/Desktop" ]; then
    printf '[Desktop Entry]\nVersion=1.0\nType=Application\nName=Scan (DS-640)\nExec=%s/.local/bin/scan-ds640.sh\nIcon=scanner\nTerminal=false\n' "$HOME" > "$HOME/Desktop/Scan-DS640.desktop"
    chmod +x "$HOME/Desktop/Scan-DS640.desktop"
fi
echo "Installed! Next, install the udev rule:"
echo "  sudo cp \"$SCRIPT_DIR/udev/99-brother-ds640.rules\" /etc/udev/rules.d/ && sudo udevadm control --reload-rules && sudo udevadm trigger"
