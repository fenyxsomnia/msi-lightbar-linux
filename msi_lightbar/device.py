"""device.py — EVERYTHING specific to one laptop lives here.

If your machine is a different MSI (or a different revision of the same one),
this is the ONLY file you should need to touch. Every magic number below was
found empirically on an **MSI Raider 16 HX** whose SteelSeries "KLC" RGB
controller enumerates as USB ``1038:1167``. Yours may differ — the comments
explain what each value *means* and how to re-discover it with
``tools/discover.py`` so you can adapt it instead of guessing.

Nothing here talks to the hardware directly; it just holds the constants and a
small shim that locates the upstream ``msi_perkeyrgb`` package we build on top
of. The actual byte-pushing lives in :mod:`msi_lightbar.protocol` and
:mod:`msi_lightbar.controller`.
"""

from __future__ import annotations

import os
import sys

# ---------------------------------------------------------------------------
# 1. WHICH USB DEVICE IS THE KEYBOARD CONTROLLER?
# ---------------------------------------------------------------------------
# Run ``lsusb`` (or ``python3 tools/discover.py devices``) and find the
# SteelSeries / MSI entry. On the Raider 16 it is:
#
#     Bus 003 Device 005: ID 1038:1167 SteelSeries ApS ...
#
# VENDOR_ID 0x1038 = SteelSeries ApS. If yours is a different PID, change
# PRODUCT_ID. If it is a wholly different vendor you are likely on non-SteelSeries
# hardware and msi-perkeyrgb may not apply at all.
VENDOR_ID = 0x1038
PRODUCT_ID = 0x1167
USB_ID = (VENDOR_ID, PRODUCT_ID)

# The model string that upstream ``msi-perkeyrgb`` expects (``--model``). It maps
# to a keycode table for the *keyboard* keys. "GE75" happens to be a per-key
# layout that matches the Raider 16's alphanumeric block closely enough that the
# whole-keyboard "steady" colour lands correctly. If your keys light up in the
# wrong places, try another supported model (``msi-perkeyrgb --list-models``).
MODEL = "GE75"

# ---------------------------------------------------------------------------
# 2. THE "COUNT BYTE" LAND THE KEYBOARD-WENT-DARK GOTCHA
# ---------------------------------------------------------------------------
# Every matrix packet has a header byte that is the *number* of LED entries in
# that packet. The controller's firmware ALSO uses small integers as internal
# "region ids". If a packet's count byte happens to equal a region id, the
# firmware misreads the write and WIPES that whole keyboard region to black —
# this was the maddening "my keyboard randomly goes dark" bug.
#
# So: never send a packet whose entry-count equals one of these region ids.
# :func:`msi_lightbar.protocol.batches` splits writes to avoid them.
#
# These four values are the region ids from upstream's REGION_ID_CODES
# (alphanum=0x2a, enter=0x0b, modifiers=0x18, numpad=0x24). We derive them from
# the dependency when it is importable so they stay correct per-model, and fall
# back to the Raider 16 values otherwise.
_FALLBACK_REGION_COUNT_CODES = {0x0B, 0x18, 0x24, 0x2A}


def region_count_codes() -> set[int]:
    """Counts a packet header must never equal (or the firmware wipes a region)."""
    try:
        _, _, region_id_codes, _ = load_msi_perkeyrgb()
        return set(region_id_codes.values())
    except Exception:  # noqa: BLE001 — dependency missing / not importable
        return set(_FALLBACK_REGION_COUNT_CODES)


# ---------------------------------------------------------------------------
# 3. THE LIGHT BAR + REAR LOGO — the part msi-perkeyrgb does NOT do
# ---------------------------------------------------------------------------
# The front light bar and the rear lid logo are NOT a separate device or a
# documented zone. They are extra LEDs living in the SAME key matrix, addressed
# by keycodes that no *physical key* uses. We found them by sweeping every code
# 0x00..0xff one at a time and watching what lit up (see tools/discover.py and
# HACKING.md). On the Raider 16 the bar+logo LEDs are:
#
#     every keycode not claimed by a physical key   (the "unused" codes)
#     PLUS these right-hand-bar codes:  0x87 0x88 0x89 0x8a 0x8b 0x90 0x91
#
# Writing these to black turns the bar+logo OFF; a direct matrix write is STEADY,
# so it also defeats the firmware's breathing/pulse animation permanently without
# any polling. If your bar maps to different codes, re-run the sweep and edit
# BAR_EXTRA_CODES (and/or the "unused" derivation) to match.
BAR_EXTRA_CODES = [0x87, 0x88, 0x89, 0x8A, 0x8B, 0x90, 0x91]


def bar_codes() -> list[int]:
    """Keycodes that address the front bar + rear logo (matrix LEDs, no key).

    = every code no physical key uses, plus :data:`BAR_EXTRA_CODES`.
    Requires the msi_perkeyrgb keycode table to know which codes are "used".
    """
    _, _, _, region_keycodes = load_msi_perkeyrgb()
    used: set[int] = set()
    for codes in region_keycodes.values():
        used |= set(codes)
    return [k for k in range(256) if k not in used] + list(BAR_EXTRA_CODES)


# ---------------------------------------------------------------------------
# 4. HANDY KEYCODE GROUPS (for building accent looks; reference only)
# ---------------------------------------------------------------------------
# These are the physical-key ranges we use for accent colours in profiles. They
# are documentation as much as data — a starting map for your own experiments.
# Ranges are written as hex "start-end" strings; see protocol.parse_codes.
KEY_GROUPS = {
    "f_row": "3a-45",   # F1..F12
    "numpad": "53-63",  # numeric keypad
    "mods": "e0-e6",    # Ctrl / Shift / Alt (both sides) + friends
    "fn": "f0",         # the Fn key
}

# ---------------------------------------------------------------------------
# 5. LOCATING THE UPSTREAM msi_perkeyrgb DEPENDENCY
# ---------------------------------------------------------------------------
# We build ON TOP OF Askannz/msi-perkeyrgb (MIT). We do not vendor it; install.sh
# clones it. It provides the HID wrapper, the per-region keyboard packet builder,
# and the keycode tables. We import it the normal way, but also look in a few
# common spots and an env override so a plain ``git clone`` (no pip install) works.
_MSI_SEARCH_PATHS = [
    os.environ.get("MSI_PERKEYRGB_PATH", ""),
    os.path.expanduser("~/msi-perkeyrgb"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "msi-perkeyrgb"),
    "/opt/msi-perkeyrgb",
]

_INSTALL_HINT = (
    "Could not import the 'msi_perkeyrgb' dependency.\n"
    "  This tool builds on top of Askannz/msi-perkeyrgb. Install it with:\n"
    "      ./install.sh            (does everything)\n"
    "  or manually:\n"
    "      git clone https://github.com/Askannz/msi-perkeyrgb ~/msi-perkeyrgb\n"
    "  or point us at an existing checkout:\n"
    "      export MSI_PERKEYRGB_PATH=/path/to/msi-perkeyrgb"
)

_cached = None


def load_msi_perkeyrgb():
    """Import and return the four upstream symbols we depend on.

    Returns ``(HID_Keyboard, make_key_colors_packet, REGION_ID_CODES,
    REGION_KEYCODES)``. Raises :class:`SystemExit` with an actionable message if
    the dependency cannot be found — never a bare ImportError.
    """
    global _cached
    if _cached is not None:
        return _cached

    for path in _MSI_SEARCH_PATHS:
        if path and os.path.isdir(path) and path not in sys.path:
            sys.path.insert(0, path)

    try:
        from msi_perkeyrgb.hidapi_wrapping import HID_Keyboard
        from msi_perkeyrgb.msiprotocol import make_key_colors_packet, REGION_ID_CODES
        from msi_perkeyrgb.protocol_data.keycodes import REGION_KEYCODES
    except ImportError as exc:  # pragma: no cover — environment-dependent
        raise SystemExit("%s\n\n(import error: %s)" % (_INSTALL_HINT, exc))

    _cached = (HID_Keyboard, make_key_colors_packet, REGION_ID_CODES, REGION_KEYCODES)
    return _cached
