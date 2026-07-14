#!/usr/bin/env python3
"""setleds.py — set an arbitrary set of matrix keycodes to a colour (steady).

The low-level primitive: name the exact keycodes you want and a colour, and only
those LEDs change. Used to map / turn off the bar+logo LEDs (which live at
keycodes no physical key uses) and to tint specific keys.

Usage (needs root, or add --dry-run):
  sudo python3 tools/setleds.py off  unused,87-8b,90,91,f0   # bar + logo OFF
  sudo python3 tools/setleds.py green 3a-45,53-63            # F-row + numpad green
  sudo python3 tools/setleds.py 00b4d8 e0-e6                 # modifiers cyan

codespec: comma/space list of hex codes, HH-HH ranges, and/or the word "unused"
          (every code no physical key uses — the bar/logo candidates).

The count-byte gotcha (a packet count equal to a region id wipes that region) is
handled for you by the batching in msi_lightbar.protocol. Recovery if lighting
ever looks wrong: full power-off, boot, then `kbrgb ff0000`.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from msi_lightbar import controller, device  # noqa: E402
from msi_lightbar.profiles import color_to_hex, hex_to_rgb  # noqa: E402
from msi_lightbar.protocol import parse_codes, set_codes  # noqa: E402


def parse_codes_with_unused(spec: str) -> list:
    """Like protocol.parse_codes, but also understands the word ``unused``."""
    out = []
    for tok in spec.replace(",", " ").split():
        t = tok.strip().lower()
        if t == "unused":
            out += [c for c in device.bar_codes() if c not in device.BAR_EXTRA_CODES]
        elif t:
            out += parse_codes(t)
    return list(dict.fromkeys(out))


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    dry_run = False
    for flag in ("--dry-run", "-n"):
        if flag in args:
            args.remove(flag)
            dry_run = True
    if len(args) < 2:
        sys.exit("usage: sudo python3 setleds.py <color> <codespec>   [--dry-run]")

    rgb = tuple(hex_to_rgb(color_to_hex(args[0])))
    codes = parse_codes_with_unused(" ".join(args[1:]))
    if not codes:
        sys.exit("no codes parsed")

    kb = controller.open_keyboard(dry_run=dry_run)
    n = set_codes(kb, codes, rgb, avoid=device.region_count_codes())
    print("set %d codes to #%02x%02x%02x" % ((n,) + rgb))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
