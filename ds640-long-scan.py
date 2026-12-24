#!/usr/bin/env python3
import io
import os
import sys
import time
from datetime import datetime
import usb.core
import usb.util
from PIL import Image, ImageFile, ImageFilter

ImageFile.LOAD_TRUNCATED_IMAGES = True
Image.MAX_IMAGE_PIXELS = None

VENDOR_ID = 0x04F9
PRODUCT_ID = 0x0468
EP_OUT_ADDR = 0x04
EP_IN_ADDR = 0x83

OUT_FILE = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser(
    f"~/Scans/receipt_300dpi_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.jpg"
)
WIDTH_PX = int(round(float(sys.argv[2]) / 25.4 * 300)) if len(sys.argv) > 2 else 2480
HEIGHT_PX = 21600


def lock(dev):
    dev.ctrl_transfer(0xC0, 1, 0x0002, 0, 255, timeout=3000)


def unlock(dev):
    try:
        dev.ctrl_transfer(0xC0, 2, 0x0002, 0, 255, timeout=3000)
    except Exception:
        pass


def autocrop_receipt(raw_jpeg: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(raw_jpeg))
    scale = 8
    small = img.convert("L").resize(
        (max(1, img.width // scale), max(1, img.height // scale)),
        Image.Resampling.BILINEAR,
    )
    small = small.filter(ImageFilter.MedianFilter(size=3))
    bbox = small.point(lambda p: 255 if p > 205 else 0).getbbox()
    if not bbox:
        return img
    pad = 20
    l = max(0, bbox[0] * scale - pad)
    t = max(0, bbox[1] * scale - pad)
    r = min(img.width, bbox[2] * scale + pad)
    b = min(img.height, bbox[3] * scale + pad)
    return img.crop((l, t, r, b))


def main():
    dev = usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID)
    if dev is None:
        sys.exit("Brother DS-640 not found. Check USB cable.")

    cfg = dev.get_active_configuration()
    ep_out = ep_in = intf_num = None
    for intf in cfg:
        o = usb.util.find_descriptor(intf, bEndpointAddress=EP_OUT_ADDR)
        i = usb.util.find_descriptor(intf, bEndpointAddress=EP_IN_ADDR)
        if o and i:
            ep_out, ep_in, intf_num = o, i, intf.bInterfaceNumber
            break

    if not ep_out or not ep_in:
        sys.exit("Could not locate DS-640 bulk endpoints.")

    if dev.is_kernel_driver_active(intf_num):
        dev.detach_kernel_driver(intf_num)
    usb.util.claim_interface(dev, intf_num)

    jpeg_data = bytearray()
    try:
        # Drain any stale packets left in the USB IN buffer
        while True:
            try:
                ep_in.read(65536, timeout=100)
            except usb.core.USBTimeoutError:
                break

        # Session 1: Query & check paper sensor
        lock(dev)
        for cmd in (b"\x1bQ\n\x80", b"\x1bQDI\n\x80"):
            ep_out.write(cmd, timeout=5000)
            ep_in.read(4096, timeout=3000)

        ep_out.write(b"\x1bCKD\nPSRC=ADF\n\x80", timeout=5000)
        ckd = bytes(ep_in.read(4096, timeout=3000))
        unlock(dev)

        if ckd != b"\x00\x01":
            sys.exit(f"No document detected in feeder (status: {ckd[:8].hex()}). Seat paper in rollers and retry.")

        time.sleep(0.05)

        # Session 2: Configure LONG=ON and stream JPEG
        ssp = (
            b"\x1bSSP\nOS=LNX\nPSRC=ADF\nRESO=300,300\nCLR=C24BIT\nAREA=NORMAL\n"
            b"MRGN=0,0,0,0\nDPLX=OFF\nBRIT=50\nCONT=50\nCOMP=JPEG\nJSF=420\n"
            b"IPRC=NORMAL\nPTYPE=NORMAL\nPAGE=0\nLONG=ON\nCARR=OFF\nRMGC=OFF\n"
            b"DTDF=OFF\nDT4V=OFF\nDSKW=OFF\nLSMD=OFF\nRMBP=OFF\nRMMR=OFF\n"
            b"GMMA=OFF\nTONE=ON\nQTFD=OFF\nATCN=OFF\nATCRP=OFF\nUSER=\n\x80"
        )
        xsc = f"\x1bXSC\nRESO=300,300\nAREA=0,0,{WIDTH_PX},{HEIGHT_PX}\nMODE=NORMAL\n\x80".encode()

        lock(dev)
        ep_out.write(ssp, timeout=5000)
        ep_in.read(4096, timeout=3000)
        ep_out.write(xsc, timeout=5000)

        first = True
        while True:
            try:
                data = bytes(ep_in.read(65536, timeout=10000 if first else 5000))
                first = False
                if not data:
                    continue
                if data.startswith(b"\x00\x21\x01\x00"):
                    break
                if len(data) == 2 and data == b"\x90\x00":
                    sys.exit("Scanner rejected scan (9000). Re-seat paper and retry.")
                if len(data) == 14 and data[:4] == b"\x00\x02\x01\x00":
                    continue
                jpeg_data.extend(data)
            except usb.core.USBTimeoutError:
                break
        unlock(dev)
    finally:
        usb.util.release_interface(dev, intf_num)
        usb.util.dispose_resources(dev)

    start = jpeg_data.find(b"\xff\xd8\xff")
    end = jpeg_data.rfind(b"\xff\xd9")
    if start == -1 or end == -1 or end <= start:
        sys.exit("Scan finished, but no valid JPEG was found in the USB stream.")

    cropped = autocrop_receipt(bytes(jpeg_data[start : end + 2]))
    os.makedirs(os.path.dirname(os.path.abspath(OUT_FILE)), exist_ok=True)
    cropped.save(OUT_FILE, quality=92)
    print(f"Saved ({cropped.width}x{cropped.height}): {OUT_FILE}")


if __name__ == "__main__":
    main()
