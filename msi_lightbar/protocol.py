"""protocol.py — the wire format for the SteelSeries "KLC" matrix.

This is the reverse-engineered "Gen-B" 0x0e protocol: a 524-byte HID *feature*
report that carries up to 42 twelve-byte LED entries, followed by a short
*output* report that latches ("commits") the change. It is deliberately pure —
no hardware, no dependency, no I/O beyond the ``kb`` object you pass in — so the
byte layout can be unit-tested on any machine (see tests/). The device-specific
numbers it needs come from :mod:`msi_lightbar.device`.

Frame layout of one feature report (all values are bytes)::

    [0x0e, 0x00, N, 0x00]                         # header: N = number of entries
    N × [R, G, B, 0,0,0,0,0,0, 0x01, 0x00, code]  # one 12-byte entry per LED
    (42 - N) × [0]*12                             # pad to 42 entry slots
    [0]*14, 0x08, 0x39                            # 16-byte footer
    -------------------------------------------------------------------
    total = 4 + 42*12 + 16 = 524 bytes
"""

from __future__ import annotations

from typing import Iterable, Iterator, List, Sequence, Tuple

REPORT_LEN = 524          # total feature-report length
SLOTS = 42                # entry slots per report (padded to this)
MAXB = 40                 # max entries we actually fill per report (< SLOTS, safe margin)
FOOTER = [0] * 14 + [0x08, 0x39]

RGB = Tuple[int, int, int]


def make_matrix_packet(entries: Sequence[Tuple[int, RGB]]) -> bytearray:
    """Build one 524-byte feature report from ``(keycode, (r, g, b))`` entries.

    ``len(entries)`` must be <= :data:`SLOTS`. The caller is responsible for
    keeping that count out of the region-wipe set (see :func:`batches`).
    """
    n = len(entries)
    if n > SLOTS:
        raise ValueError("too many entries for one packet: %d > %d" % (n, SLOTS))
    p: List[int] = [0x0E, 0x00, n & 0xFF, 0x00]
    for code, (r, g, b) in entries:
        p += [r & 0xFF, g & 0xFF, b & 0xFF, 0, 0, 0, 0, 0, 0, 0x01, 0x00, code & 0xFF]
    for _ in range(SLOTS - n):
        p += [0] * 12
    p += FOOTER
    assert len(p) == REPORT_LEN, "packet is %d bytes, expected %d" % (len(p), REPORT_LEN)
    return bytearray(p)


def dedupe(codes: Iterable[int]) -> List[int]:
    """Order-preserving de-duplication of keycodes."""
    return list(dict.fromkeys(codes))


def batches(codes: Sequence[int], avoid: Iterable[int]) -> Iterator[List[int]]:
    """Yield keycode chunks of size <= :data:`MAXB`, never a size in ``avoid``.

    ``avoid`` is the set of firmware region ids that, if used as a packet's
    entry-count, would wipe a whole keyboard region (see device.region_count_codes).
    """
    avoid = set(avoid)
    codes = dedupe(codes)
    i = 0
    n = len(codes)
    while i < n:
        size = min(MAXB, n - i)
        while size in avoid and size > 1:
            size -= 1
        yield list(codes[i:i + size])
        i += size


def commit(kb) -> None:
    """Latch whatever feature reports were just sent.

    Two output reports, captured from the SteelSeries engine: a ``0d 00 02 00``
    commit and a ``09`` refresh. Both are 64 bytes. ``kb`` is any object with a
    ``send_output_report(bytearray)`` method (the real HID keyboard, or the
    dry-run recorder).
    """
    c = bytearray(64)
    c[0] = 0x0D
    c[2] = 0x02
    kb.send_output_report(c)
    kb.send_output_report(bytearray([0x09] + [0] * 63))


def set_codes(kb, codes: Sequence[int], rgb: RGB, avoid: Iterable[int]) -> int:
    """Set an arbitrary list of matrix keycodes to one colour, safely batched.

    Returns the number of distinct codes written. ``kb`` must expose
    ``send_feature_report`` and ``send_output_report``.
    """
    written = 0
    for batch in batches(codes, avoid):
        kb.send_feature_report(make_matrix_packet([(c, rgb) for c in batch]))
        commit(kb)
        written += len(batch)
    return written


def parse_codes(spec: str) -> List[int]:
    """Parse a keycode spec: hex codes, ``HH-HH`` ranges, comma/space separated.

    e.g. ``"3a-45, 53-63, f0"`` -> the F-row, numpad, and Fn keycodes.
    """
    out: List[int] = []
    for tok in spec.replace(",", " ").split():
        t = tok.strip().lower()
        if not t:
            continue
        if "-" in t:
            a, b = t.split("-", 1)
            out += list(range(int(a, 16), int(b, 16) + 1))
        else:
            out.append(int(t, 16))
    return out
