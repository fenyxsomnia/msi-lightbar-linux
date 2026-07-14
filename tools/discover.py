#!/usr/bin/env python3
"""discover.py — bootstrap tool for adapting this project to YOUR laptop.

If your machine isn't the exact reference model, this walks you through the same
process we used to reverse-engineer it — no prior knowledge of the protocol
needed. Everything device-specific you learn here goes into
``msi_lightbar/device.py``.

Commands
--------
  devices                 list USB HID devices so you can find your controller
  regions                 dump the msi_perkeyrgb keycode/region tables
  paint <code> <color>    light ONE matrix keycode (hex code, name/RRGGBB colour)
  sweep [start] [end]     walk keycodes one-by-one so you can SEE which LED is which
  off                     blank every matrix keycode (handy reset)

``devices`` and ``regions`` need no root and no hardware writes. ``paint`` /
``sweep`` / ``off`` drive the keyboard, so they need root (``sudo``) — or add
``--dry-run`` to print packets instead.

Typical workflow for a new model
--------------------------------
  1. ``python3 tools/discover.py devices``   -> find your VID:PID, put it in device.py
  2. ``sudo python3 tools/discover.py sweep`` -> watch the bar/logo/keys light up in
     turn; note which keycodes light the front bar and the rear logo.
  3. Put those codes in ``BAR_EXTRA_CODES`` (and confirm the "unused" derivation)
     in device.py. Done — ``rgb`` now controls your bar + logo.

See HACKING.md for the full story of how the reference machine was mapped.
"""

from __future__ import annotations

import glob
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from msi_lightbar import controller, device  # noqa: E402
from msi_lightbar.profiles import color_to_hex, hex_to_rgb  # noqa: E402
from msi_lightbar.protocol import set_codes  # noqa: E402


def _read(path: str) -> str:
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def cmd_devices() -> int:
    """List USB HID devices from sysfs (no root, no dependency needed)."""
    entries = sorted(glob.glob("/sys/class/hidraw/hidraw*"))
    if not entries:
        print("no /dev/hidraw* devices found. Is a HID device present? (lsusb)")
        return 1
    print("HID devices (look for VID:PID = your keyboard controller):\n")
    print("  %-10s %-12s %s" % ("node", "VID:PID", "name"))
    print("  " + "-" * 60)
    for e in entries:
        node = "/dev/" + os.path.basename(e)
        uevent = _read(os.path.join(e, "device", "uevent"))
        vidpid, name = "?", "?"
        for line in uevent.splitlines():
            if line.startswith("HID_ID="):
                parts = line.split(":")
                if len(parts) >= 3:
                    vidpid = "%s:%s" % (parts[-2][-4:].lower(), parts[-1][-4:].lower())
            elif line.startswith("HID_NAME="):
                name = line.split("=", 1)[1]
        star = "  <- SteelSeries?" if vidpid.startswith("1038") else ""
        print("  %-10s %-12s %s%s" % (node, vidpid, name, star))
    print("\nReference machine (MSI Raider 16): 1038:1167  ->  put yours in device.py")
    return 0


def cmd_regions() -> int:
    """Show the keycode tables upstream uses for your --model (needs the dep)."""
    _, _, region_id_codes, region_keycodes = device.load_msi_perkeyrgb()
    print("REGION_ID_CODES (name -> firmware id; a packet's COUNT must never equal one):")
    for name, rid in sorted(region_id_codes.items(), key=lambda kv: kv[1]):
        print("  %-12s 0x%02x (%d)" % (name, rid, rid))
    used = set()
    for codes in region_keycodes.values():
        used |= {c for c in codes if c}
    unused = [k for k in range(256) if k not in used]
    print("\nphysical-key codes in use: %d" % len(used))
    print("UNUSED codes (candidate bar/logo LEDs), %d of them:" % len(unused))
    print("  " + " ".join("%02x" % c for c in unused))
    print("\nreference BAR_EXTRA_CODES (right bar): "
          + " ".join("%02x" % c for c in device.BAR_EXTRA_CODES))
    return 0


def _open(dry_run: bool):
    return controller.open_keyboard(dry_run=dry_run)


def cmd_paint(code_hex: str, color: str, dry_run: bool) -> int:
    """Light exactly one matrix keycode — the atom of discovery."""
    code = int(code_hex, 16)
    rgb = tuple(hex_to_rgb(color_to_hex(color)))
    kb = _open(dry_run)
    set_codes(kb, [code], rgb, avoid=device.region_count_codes())
    print("painted keycode 0x%02x -> #%02x%02x%02x  (watch which LED changed)" % ((code,) + rgb))
    return 0


def cmd_sweep(start: int, end: int, dry_run: bool) -> int:
    """Walk codes start..end, lighting each alone for a beat, then blanking it.

    This is exactly how the front bar + rear logo were located: watch the machine
    and note the codes that light LEDs with no physical key. Ctrl-C to stop.
    """
    kb = _open(dry_run)
    avoid = device.region_count_codes()
    bright = (0, 255, 0)
    dark = (0, 0, 0)
    print("sweeping 0x%02x..0x%02x — watch the keyboard, bar, and logo.\n" % (start, end))
    try:
        for code in range(start, end + 1):
            set_codes(kb, [code], bright, avoid)
            print("  lit 0x%02x  (press Ctrl-C when you see the bar/logo)" % code, flush=True)
            time.sleep(0.0 if dry_run else 0.6)
            set_codes(kb, [code], dark, avoid)
    except KeyboardInterrupt:
        print("\nstopped at 0x%02x" % code)
    return 0


def cmd_off(dry_run: bool) -> int:
    """Blank every matrix keycode 0x00..0xff (quick reset while experimenting)."""
    kb = _open(dry_run)
    set_codes(kb, list(range(256)), (0, 0, 0), avoid=device.region_count_codes())
    print("blanked all matrix keycodes 0x00..0xff")
    return 0


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    dry_run = False
    for flag in ("--dry-run", "-n"):
        if flag in args:
            args.remove(flag)
            dry_run = True
    if not args:
        print(__doc__)
        return 0
    cmd = args[0]
    if cmd == "devices":
        return cmd_devices()
    if cmd == "regions":
        return cmd_regions()
    if cmd == "paint":
        if len(args) != 3:
            sys.exit("usage: discover.py paint <keycode-hex> <color>")
        return cmd_paint(args[1], args[2], dry_run)
    if cmd == "sweep":
        start = int(args[1], 16) if len(args) > 1 else 0x00
        end = int(args[2], 16) if len(args) > 2 else 0xFF
        return cmd_sweep(start, end, dry_run)
    if cmd == "off":
        return cmd_off(dry_run)
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
