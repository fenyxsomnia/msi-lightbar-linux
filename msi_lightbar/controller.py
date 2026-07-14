"""controller.py — high-level operations that actually change the lighting.

Ties the pieces together: open the keyboard (or a dry-run recorder), set the
whole-keyboard base colour, paint accent/bar keycodes, kill the white lock LEDs,
and apply a whole profile or a zone change.

DRY RUN: set the env var ``MSI_LIGHTBAR_DRYRUN=1`` (or pass ``dry_run=True``) and
nothing touches the hardware — every packet is printed instead. This needs no MSI
hardware, no root, and not even the msi_perkeyrgb dependency, so you can inspect
exactly what *would* be sent before trusting it on your machine.
"""

from __future__ import annotations

import glob
import os
import time
from typing import Dict, List

from . import config, device, profiles
from .protocol import RGB, make_matrix_packet, set_codes


# ---------------------------------------------------------------------------
# The dry-run stand-in for a real HID keyboard
# ---------------------------------------------------------------------------
class RecordingKeyboard:
    """Looks like an HID_Keyboard but records packets instead of sending them."""

    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.feature_reports: List[bytearray] = []
        self.output_reports: List[bytearray] = []

    def send_feature_report(self, data: bytearray) -> None:
        self.feature_reports.append(bytearray(data))
        if self.verbose:
            n = data[2] if len(data) > 2 else 0
            print("  [dry-run] feature report: %d bytes, %d LED entries, head=%s"
                  % (len(data), n, " ".join("%02x" % b for b in data[:4])))

    def send_output_report(self, data: bytearray) -> None:
        self.output_reports.append(bytearray(data))
        if self.verbose:
            print("  [dry-run] output  report: %d bytes, head=%02x" % (len(data), data[0]))


def _dry_run_requested(dry_run: bool) -> bool:
    return dry_run or os.environ.get("MSI_LIGHTBAR_DRYRUN", "") not in ("", "0", "false")


def open_keyboard(dry_run: bool = False):
    """Open the HID keyboard, or return a :class:`RecordingKeyboard` in dry-run."""
    if _dry_run_requested(dry_run):
        return RecordingKeyboard()
    hid_keyboard_cls, _, _, _ = device.load_msi_perkeyrgb()
    return hid_keyboard_cls(device.USB_ID)


# ---------------------------------------------------------------------------
# Primitive operations
# ---------------------------------------------------------------------------
def set_keyboard_base(kb, rgb: RGB, dry_run: bool = False) -> None:
    """Colour every physical key one colour via upstream's per-region packets.

    In dry-run without the dependency installed we just announce the intent
    rather than fail — the interesting, testable byte-building is in set_codes.
    """
    if _dry_run_requested(dry_run) and not _dependency_available():
        print("  [dry-run] would set keyboard base -> #%02x%02x%02x "
              "(per-region packets; needs msi_perkeyrgb to build exact bytes)" % tuple(rgb))
        return
    _, make_key_colors_packet, region_id_codes, region_keycodes = device.load_msi_perkeyrgb()
    for region in region_id_codes:
        codes = sorted({c for c in region_keycodes[region] if c != 0})
        colors_map = {c: list(rgb) for c in codes}
        kb.send_feature_report(bytearray(make_key_colors_packet(region, colors_map)))


def set_matrix_codes(kb, codes, rgb: RGB) -> int:
    """Paint an arbitrary keycode list one colour (accents, bar/logo)."""
    return set_codes(kb, codes, rgb, avoid=device.region_count_codes())


def set_bar_and_logo(kb, rgb: RGB, dry_run: bool = False) -> None:
    """Paint the front bar + rear logo. Degrades to a note in dep-free dry-run.

    The bar/logo keycodes are derived from the msi_perkeyrgb keycode table (they
    are the codes no physical key uses). Without that dependency we can't know
    them, so in a dry run we just announce the intent instead of failing.
    """
    if _dry_run_requested(dry_run) and not _dependency_available():
        print("  [dry-run] would set bar + logo -> #%02x%02x%02x "
              "(matrix LEDs at unused keycodes; needs msi_perkeyrgb to enumerate)" % tuple(rgb))
        return
    set_matrix_codes(kb, device.bar_codes(), rgb)


def disable_lock_leds() -> None:
    """Turn off the fixed-white Num/Caps/Scroll-lock status LEDs.

    These are kernel status LEDs (``/sys/class/leds/*::numlock`` etc.), on/off
    only — not part of the RGB matrix — so we detach their trigger and zero their
    brightness. Silently ignores machines that don't expose them.
    """
    for f in (glob.glob("/sys/class/leds/*::numlock")
              + glob.glob("/sys/class/leds/*::capslock")
              + glob.glob("/sys/class/leds/*::scrolllock")):
        for attr, val in (("trigger", "none"), ("brightness", "0")):
            try:
                with open(os.path.join(f, attr), "w") as fh:
                    fh.write(val)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Whole-look operations
# ---------------------------------------------------------------------------
def apply_profile(name: str, dry_run: bool = False) -> str:
    """Apply a named profile: keyboard base, accents, bar/logo, lock LEDs off."""
    prof = profiles.PROFILES[name]
    base = profiles.hex_to_rgb(prof["base"])
    kb = open_keyboard(dry_run)

    # 1) keyboard base
    set_keyboard_base(kb, base, dry_run=dry_run)
    # 2) accent keys
    accents = prof.get("accents", {})
    for spec, color in accents.items():
        from .protocol import parse_codes
        set_matrix_codes(kb, parse_codes(spec), profiles.hex_to_rgb(color))
    # 3) bar + logo -- last, so a base/accent write can't leave bar codes lit
    bar_hex = prof.get("bar", "000000")
    set_bar_and_logo(kb, profiles.hex_to_rgb(bar_hex), dry_run=dry_run)
    # 4) kill the white lock status LEDs
    disable_lock_leds()
    # 5) seed zone state so later `zone` tweaks compose from this look
    try:
        cfg = config.load_config()
        cfg["zones"] = {"keyboard": prof["base"], "bar": bar_hex}
        config.save_config(cfg)
    except Exception:  # noqa: BLE001
        pass

    barstate = "off" if bar_hex == "000000" else "#" + bar_hex
    msg = ("applied profile '%s' (base #%s, %d accents, bar+logo %s, lock-LEDs off)"
           % (name, prof["base"], len(accents), barstate))
    return msg


def apply_zones(cfg: Dict, dry_run: bool = False) -> Dict[str, str]:
    """Apply just the freeform zone colours (keyboard + bar)."""
    zones = config.get_zones(cfg)
    kb = open_keyboard(dry_run)
    set_keyboard_base(kb, profiles.hex_to_rgb(zones["keyboard"]), dry_run=dry_run)
    set_bar_and_logo(kb, profiles.hex_to_rgb(zones["bar"]), dry_run=dry_run)
    disable_lock_leds()
    return zones


def run_with_retry(fn, attempts: int = 12, delay: float = 2.0):
    """At boot/resume the USB device may not be enumerated yet — retry a while."""
    last = None
    for _ in range(attempts):
        try:
            return fn()
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(delay)
    raise SystemExit("failed after %d retries: %s: %s"
                     % (attempts, type(last).__name__, last))


def _dependency_available() -> bool:
    try:
        device.load_msi_perkeyrgb()
        return True
    except SystemExit:
        return False
