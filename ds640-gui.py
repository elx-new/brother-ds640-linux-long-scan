#!/usr/bin/env python3
import os
import re
import subprocess
import threading
from datetime import datetime
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Pango

SCANS_DIR = os.path.expanduser("~/Scans")
LONG_SCRIPT = os.path.expanduser("~/.local/bin/ds640-long-scan.py")
SANE_FAST_DIR = os.path.expanduser("~/.config/sane-ds640")


def find_sane_device():
    env = os.environ.copy()
    env["SANE_CONFIG_DIR"] = SANE_FAST_DIR
    for use_env in (env, os.environ):
        res = subprocess.run(
            ["scanimage", "-L"],
            env=use_env,
            capture_output=True,
            text=True,
        )
        m = re.search(r"brother5:[^']+", res.stdout)
        if m:
            return m.group(0)
    return None


class DS640Window(Gtk.Window):
    def __init__(self):
        super().__init__(title="Brother DS-640 Scanner")
        self.set_border_width(14)
        self.set_default_size(430, -1)
        self.set_resizable(False)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(vbox)

        header = Gtk.Label()
        header.set_markup("<b>Select scan mode:</b>")
        header.set_xalign(0)
        vbox.pack_start(header, False, False, 0)

        modes = [
            ("receipt", "Long Receipt — 300 DPI, up to 1.83 m, Auto-crop (Native USB)"),
            ("600", "600 DPI — High detail / A4"),
            ("300", "300 DPI — Standard documents (Auto-crop)"),
            ("150", "150 DPI — Fast / Small text files"),
        ]

        self.radios = []
        first_radio = None
        for mode_id, label in modes:
            radio = Gtk.RadioButton.new_with_label_from_widget(first_radio, label)
            if first_radio is None:
                first_radio = radio
            radio.mode_id = mode_id
            vbox.pack_start(radio, False, False, 0)
            self.radios.append(radio)

        vbox.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 4)

        self.status_label = Gtk.Label(label="Ready. Load paper into rollers and press Scan.")
        self.status_label.set_xalign(0)
        self.status_label.set_line_wrap(True)
        self.status_label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.status_label.set_size_request(400, -1)
        self.status_label.set_max_width_chars(55)
        vbox.pack_start(self.status_label, False, False, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        vbox.pack_start(btn_box, False, False, 4)

        self.open_btn = Gtk.Button(label="Open Scans Folder")
        self.open_btn.connect("clicked", self.on_open_folder)
        btn_box.pack_start(self.open_btn, False, False, 0)

        self.close_btn = Gtk.Button(label="Close")
        self.close_btn.connect("clicked", lambda *_: Gtk.main_quit())
        btn_box.pack_end(self.close_btn, False, False, 0)

        self.scan_btn = Gtk.Button(label="Scan")
        self.scan_btn.get_style_context().add_class("suggested-action")
        self.scan_btn.connect("clicked", self.on_scan_clicked)
        btn_box.pack_end(self.scan_btn, False, False, 0)

        self.connect("destroy", Gtk.main_quit)

    def get_selected_mode(self):
        for r in self.radios:
            if r.get_active():
                return r.mode_id
        return "receipt"

    def on_open_folder(self, _widget):
        os.makedirs(SCANS_DIR, exist_ok=True)
        subprocess.Popen(["xdg-open", SCANS_DIR])

    def on_scan_clicked(self, _widget):
        mode = self.get_selected_mode()
        self.scan_btn.set_sensitive(False)
        self.status_label.set_text(f"Scanning ({mode})... please wait.")
        threading.Thread(target=self.run_scan, args=(mode,), daemon=True).start()

    def finish_scan(self, ok, message):
        short_msg = (message[:180] + '...') if len(message) > 180 else message
        self.status_label.set_text(short_msg)
        self.scan_btn.set_sensitive(True)
        title = "Scan Complete" if ok else "Scan Failed"
        try:
            subprocess.Popen(["notify-send", title, message])
        except Exception:
            pass
        return False

    def run_scan(self, mode):
        os.makedirs(SCANS_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        if mode == "receipt":
            filename = os.path.join(SCANS_DIR, f"receipt_300dpi_{ts}.jpg")
            res = subprocess.run(
                ["python3", LONG_SCRIPT, filename],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0:
                GLib.idle_add(self.finish_scan, True, f"Saved: {os.path.basename(filename)}")
            else:
                err = (res.stderr or res.stdout).strip() or "Long receipt scan failed."
                GLib.idle_add(self.finish_scan, False, err)
            return

        device = find_sane_device()
        if not device:
            GLib.idle_add(self.finish_scan, False, "Scanner not found. Check USB cable.")
            return

        filename = os.path.join(SCANS_DIR, f"scan_{mode}dpi_{ts}.jpg")
        if int(mode) >= 600:
            cmd = [
                "scanimage", "-d", device,
                "--format=jpeg", f"--resolution={mode}",
                "-x", "210", "-y", "297", "-B",
                f"--output-file={filename}",
            ]
        else:
            cmd = [
                "scanimage", "-d", device,
                "--format=jpeg", f"--resolution={mode}",
                "--AutoDocumentSize=yes", "--AutoDeskew=yes",
                f"--output-file={filename}",
            ]

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            GLib.idle_add(self.finish_scan, True, f"Saved ({mode} DPI): {os.path.basename(filename)}")
        else:
            err = res.stderr.strip() or "Make sure a page is loaded in the DS-640."
            with open("/tmp/ds640-error.log", "w") as f:
                f.write(err)
            GLib.idle_add(self.finish_scan, False, err)


if __name__ == "__main__":
    win = DS640Window()
    win.show_all()
    Gtk.main()
