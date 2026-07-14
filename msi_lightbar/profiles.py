"""profiles.py — the palette: named looks, named colours, and the day/night rule.

A *profile* is a whole-machine look: a ``base`` colour for every key, optional
``accents`` that recolour specific keycode groups, and an optional ``bar`` colour
for the front bar + rear logo (absent or ``000000`` = bar/logo OFF).

Add your own by dropping another entry into :data:`PROFILES`. The accent keys are
hex ``"start-end"`` keycode ranges — see :data:`msi_lightbar.device.KEY_GROUPS`
for the map on the reference machine.
"""

from __future__ import annotations

import sys
from typing import Dict, List

# --- profiles: base colour for all keys, optional accents + bar ------------
PROFILES: Dict[str, Dict] = {
    # -- calm / default --
    "night": {"base": "4d1a00",   # dim amber, easy on late-night eyes
              "accents": {"3a-45": "701c00", "53-63": "4d1a00",
                          "e0-e6": "5a0a00", "f0": "8a2e00"}},
    "amber": {"base": "4d1a00", "accents": {}},
    "red":   {"base": "ff0000", "accents": {}},
    "off":   {"base": "000000", "accents": {}},

    # -- festive --
    "xmas":  {"base": "ff0000",
              "accents": {"3a-45": "00ff00", "53-63": "00ff00",
                          "e0-e6": "00ff00", "f0": "0000ff"}},

    # -- warm glow with the BAR + LOGO lit amber (steady, no pulse) --
    "glow":  {"base": "4d1a00",
              "accents": {"3a-45": "701c00", "53-63": "4d1a00",
                          "e0-e6": "5a0a00", "f0": "8a2e00"},
              "bar": "b34a00"},

    # -- fun --
    "matrix":    {"base": "004d00",
                  "accents": {"3a-45": "00ff00", "53-63": "00ff00",
                              "e0-e6": "00ff00", "f0": "00ff66"}},
    "ocean":     {"base": "00354f",
                  "accents": {"3a-45": "00b4d8", "53-63": "0096c7",
                              "e0-e6": "0077b6", "f0": "48cae4"}},
    "lava":      {"base": "7a1200",
                  "accents": {"3a-45": "ff4400", "53-63": "ff2a00",
                              "e0-e6": "ff6600", "f0": "ffaa00"}},
    "synthwave": {"base": "ff1493",
                  "accents": {"3a-45": "00e5ff", "53-63": "00e5ff",
                              "e0-e6": "9d00ff", "f0": "00e5ff"}},
    "grape":     {"base": "3a015c",
                  "accents": {"3a-45": "9400d3", "53-63": "8a2be2",
                              "e0-e6": "c154ff", "f0": "ff70e0"}},
    "rainbow":   {"base": "ff0000",
                  "accents": {"3a-45": "ff8800", "53-63": "00cc22",
                              "e0-e6": "0066ff", "f0": "aa00ff"}},
}

# --- named colours (for `rgb keyboard <name>` / `rgb bar <name>`) -----------
NAMED = {
    "off": "000000", "black": "000000", "white": "ffffff", "warmwhite": "ff9944",
    "red": "ff0000", "green": "00ff00", "blue": "0000ff", "cyan": "00ffff",
    "magenta": "ff00ff", "yellow": "ffff00", "orange": "ff6600", "amber": "b34a00",
    "gold": "ffaa00", "purple": "9400d3", "violet": "8a2be2", "pink": "ff1493",
    "teal": "008080", "lime": "88ff00", "dimamber": "4d1a00", "dimred": "550000",
}

# --- time-of-day auto mode: `auto` picks a profile by the clock ------------
DAY_START = 7        # 07:00 -> DAY_PROFILE
NIGHT_START = 19     # 19:00 -> NIGHT_PROFILE
DAY_PROFILE = "glow"
NIGHT_PROFILE = "amber"


def auto_profile_name() -> str:
    from datetime import datetime
    h = datetime.now().hour
    return DAY_PROFILE if DAY_START <= h < NIGHT_START else NIGHT_PROFILE


def hex_to_rgb(h: str) -> List[int]:
    h = h.lstrip("#")
    return [int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)]


def color_to_hex(s: str) -> str:
    """Accept a colour NAME or ``RRGGBB`` hex; return a 6-char hex string."""
    s = s.strip().lower().lstrip("#")
    if s in NAMED:
        return NAMED[s]
    if len(s) == 6 and all(c in "0123456789abcdef" for c in s):
        return s
    sys.exit("color must be a name (%s ...) or RRGGBB hex"
             % ", ".join(list(NAMED)[:6]))
