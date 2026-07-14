#!/usr/bin/env python3
"""lightbar.py — drive the FRONT LIGHT BAR + REAR LOGO via ZONE ids.

An alternate route to the same LEDs. Where setleds.py addresses the bar/logo by
the *keycodes* they occupy in the shared matrix, this addresses them by their
*zone ids* in the Gen-B protocol: zone 0 = rear logo, zones 1..54 = the front
bar. Both work; this one is a cleaner mental model of "the bar is 54 segments".

This is the reverse-engineering our project stands on. The zone protocol and the
30/25 packet split were figured out from Wireshark captures on sibling MSI
Raiders (msi-perkeyrgb issue #70 and the omarchy-msi-rgb project) — see CREDITS.md.

Usage (needs root, or add --dry-run):
  sudo python3 tools/lightbar.py 00ff00     # bar + logo -> bright green
  sudo python3 tools/lightbar.py off        # bar + logo OFF
  sudo python3 tools/lightbar.py ff0000     # any RRGGBB

NOTE: a software "off" here is volatile (the firmware re-lights the bar on cold
boot / resume). The main `rgb` tool + its systemd hooks re-apply on wake; this
standalone script does not.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from msi_lightbar import controller  # noqa: E402
from msi_lightbar.profiles import color_to_hex, hex_to_rgb  # noqa: E402
from msi_lightbar.protocol import FOOTER, REPORT_LEN, SLOTS, commit  # noqa: E402

N_ZONES = 55  # zone 0 = logo, 1..54 = bar


def build_zone_packet(blocks) -> bytearray:
    """blocks: list of (zone_id, (r,g,b)), at most SLOTS entries."""
    n = len(blocks)
    if n > SLOTS:
        raise ValueError("too many blocks: %d > %d" % (n, SLOTS))
    p = [0x0E, 0x00, n, 0x00]
    for zid, (r, g, b) in blocks:
        p += [r, g, b, 0, 0, 0, 0, 0, 0, 0x01, 0x00, zid]
    for _ in range(SLOTS - n):
        p += [0] * 12
    p += FOOTER
    assert len(p) == REPORT_LEN, len(p)
    return bytearray(p)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    dry_run = False
    for flag in ("--dry-run", "-n"):
        if flag in args:
            args.remove(flag)
            dry_run = True
    if len(args) != 1:
        sys.exit("usage: sudo python3 lightbar.py <rrggbb|off|name>   [--dry-run]")

    rgb = tuple(hex_to_rgb(color_to_hex(args[0])))

    # Split 30 then 25 zones, so the header count byte = 0x1e / 0x19 — NOT the
    # keyboard region 0x2a (42) that a 42/13 split would produce and mis-route.
    all_blocks = [(z, rgb) for z in range(N_ZONES)]
    chunks = [all_blocks[0:30], all_blocks[30:N_ZONES]]

    kb = controller.open_keyboard(dry_run=dry_run)
    for i, chunk in enumerate(chunks):
        pkt = build_zone_packet(chunk)
        kb.send_feature_report(pkt)
        commit(kb)
        zids = [b[0] for b in chunk]
        print("  packet %d: N=%d zones %d..%d  head=%s"
              % (i + 1, len(chunk), zids[0], zids[-1],
                 " ".join("%02x" % x for x in pkt[:4])))
    print("set %d zones (0=logo, 1..54=bar) to #%02x%02x%02x" % ((N_ZONES,) + rgb))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
