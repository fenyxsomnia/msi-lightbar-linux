"""Unit tests for the wire protocol — pure, no hardware, no dependency.

These lock in the two things that are easy to get subtly wrong and painful to
debug on real hardware: the exact 524-byte frame layout, and the region-wipe
"count byte" avoidance that caused the keyboard-goes-dark bug.

Run:  python3 -m pytest tests/         (or: python3 tests/test_protocol.py)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from msi_lightbar import protocol  # noqa: E402


# --- frame layout ----------------------------------------------------------
def test_packet_is_exactly_524_bytes():
    for n in (0, 1, 5, protocol.SLOTS):
        pkt = protocol.make_matrix_packet([(i, (1, 2, 3)) for i in range(n)])
        assert len(pkt) == protocol.REPORT_LEN == 524


def test_packet_header_and_footer():
    pkt = protocol.make_matrix_packet([(0x87, (10, 20, 30)), (0x88, (40, 50, 60))])
    assert list(pkt[:4]) == [0x0E, 0x00, 2, 0x00]          # header, count = 2
    assert list(pkt[-16:]) == [0] * 14 + [0x08, 0x39]      # footer


def test_entry_encoding_rgb_and_keycode():
    pkt = protocol.make_matrix_packet([(0x91, (0xAA, 0xBB, 0xCC))])
    entry = list(pkt[4:16])                                 # first 12-byte entry
    assert entry == [0xAA, 0xBB, 0xCC, 0, 0, 0, 0, 0, 0, 0x01, 0x00, 0x91]


def test_too_many_entries_rejected():
    try:
        protocol.make_matrix_packet([(i, (0, 0, 0)) for i in range(protocol.SLOTS + 1)])
    except ValueError:
        return
    raise AssertionError("expected ValueError for > SLOTS entries")


# --- the region-wipe gotcha ------------------------------------------------
AVOID = {0x0B, 0x18, 0x24, 0x2A}   # counts that would wipe a keyboard region


def test_batches_never_use_a_region_count():
    codes = list(range(200))                               # forces multiple batches
    for batch in protocol.batches(codes, AVOID):
        assert len(batch) not in AVOID
        assert 1 <= len(batch) <= protocol.MAXB


def test_batches_cover_every_code_once():
    codes = list(range(137))
    out = [c for batch in protocol.batches(codes, AVOID) for c in batch]
    assert out == codes                                    # order preserved, nothing lost


def test_batches_dedupe_input():
    codes = [1, 1, 2, 2, 3, 3]
    out = [c for batch in protocol.batches(codes, AVOID) for c in batch]
    assert out == [1, 2, 3]


# --- keycode spec parsing --------------------------------------------------
def test_parse_codes_ranges_and_singletons():
    assert protocol.parse_codes("3a-3c, f0") == [0x3A, 0x3B, 0x3C, 0xF0]
    assert protocol.parse_codes("53 54  55") == [0x53, 0x54, 0x55]
    assert protocol.parse_codes("") == []


# --- set_codes drives a fake keyboard correctly ----------------------------
class _FakeKB:
    def __init__(self):
        self.features, self.outputs = [], []

    def send_feature_report(self, data):
        self.features.append(bytearray(data))

    def send_output_report(self, data):
        self.outputs.append(bytearray(data))


def test_set_codes_commits_after_each_feature_report():
    kb = _FakeKB()
    n = protocol.set_codes(kb, list(range(100)), (255, 0, 0), AVOID)
    assert n == 100
    # every feature report is followed by a 2-report commit (0x0d then 0x09)
    assert len(kb.outputs) == 2 * len(kb.features)
    assert all(len(f) == 524 for f in kb.features)
    assert kb.outputs[0][0] == 0x0D and kb.outputs[1][0] == 0x09


if __name__ == "__main__":
    import types
    passed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and isinstance(fn, types.FunctionType):
            fn()
            passed += 1
            print("ok  %s" % name)
    print("\n%d tests passed" % passed)
