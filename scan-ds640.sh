#!/bin/bash
export DISPLAY=:0
export XAUTHORITY="$HOME/.Xauthority"

# Physical scanner button (brscan-skey) -> direct 600 DPI scan, no window
if [[ "$1" == brother5:* ]]; then
    DEVICE="$1"
    FILENAME="$HOME/Scans/scan_600dpi_$(date +%Y-%m-%d_%H-%M-%S).jpg"
    ERR=$(scanimage -d "$DEVICE" --format=jpeg --resolution=600 -x 210 -y 297 -B --output-file="$FILENAME" 2>&1)
    if [ $? -eq 0 ]; then
        notify-send "Scan Complete" "Saved (600 DPI) to $FILENAME" 2>/dev/null
    else
        echo "$ERR" > /tmp/ds640-error.log
        notify-send "Scan Failed" "$ERR" 2>/dev/null
    fi
    exit 0
fi

# Desktop button -> open persistent scanner window
exec python3 "$HOME/.local/bin/ds640-gui.py"
