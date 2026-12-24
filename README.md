# Brother DS-640 Linux Long-Paper Scanner

Native Linux USB utility and persistent GTK3 desktop app for scanning **long receipts (up to 1,828.8 mm / 72 inches)** in a single pass on the **Brother DS-640**, bypassing the 355.6 mm brscan5 SANE limit.

> Unofficial community project, not affiliated with Brother Industries, Ltd.

<img width="436" height="301" alt="image" src="https://github.com/user-attachments/assets/97baf8d0-9c3f-4bc8-945e-82fb7187f71a" />


## Requirements (Ubuntu / Debian / Linux Mint)

```bash
sudo apt install -y python3-usb python3-pil python3-gi gir1.2-gtk-3.0 sane-utils
```

## Installation

1. Make the installer executable and run it:
   ```bash
   chmod +x install.sh && ./install.sh
   ```
2. Install the udev rule for non-root USB access, then replug the scanner:
   ```bash
   sudo cp udev/99-brother-ds640.rules /etc/udev/rules.d/
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```

## Protocol Notes (04f9:0468)

* Endpoints: 0x04 (Bulk OUT), 0x83 (Bulk IN)
* Two-session control lock (bmRequestType=0xC0, wValue=0x0002, bRequest=1 lock / bRequest=2 unlock)
* Session 1: Q, QDI, CKD (00 01 = paper loaded, 00 02 = empty)
* Session 2: SSP with LONG=ON (unlocks 22,200 px / ~1.88 m at 300 DPI), XSC, stream JFIF JPEG (skipping 14-byte 00 02 01 00 header, ending at 00 21 01 00).
