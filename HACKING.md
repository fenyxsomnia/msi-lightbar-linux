# HACKING.md — how this works, how we found it, and how to adapt it

This is the companion to the [README](README.md). The README is "how to use it";
this is "how it actually works, how it was reverse-engineered, and how to point
it at hardware we've never seen." If you have a different MSI laptop, read the
[Adapting to your machine](#adapting-to-your-machine) section — the discovery
tool automates most of the poking we did by hand.

---

## 1. The problem

On the MSI Raider 16, three separate things light up:

1. the **per-key keyboard backlight**,
2. a **front light bar** across the front edge of the chassis, and
3. the **rear lid logo**.

Existing Linux tools (notably the excellent
[msi-perkeyrgb](https://github.com/Askannz/msi-perkeyrgb)) handle the **keyboard**
beautifully but leave the **bar and logo** running their factory breathing
animation with no way to change or turn them off. There was also a maddening
intermittent bug: certain writes would make a whole block of the keyboard
suddenly **go dark**. Both mysteries turned out to have the same root — the wire
protocol — so understanding it solved everything.

---

## 2. The hardware picture

The keyboard, bar, and logo are all driven by a single **SteelSeries "KLC"**
lighting controller that shows up as **one USB HID device, `1038:1167`**
(`1038` = SteelSeries ApS). Confirm yours with `lsusb` or
`python3 tools/discover.py devices`.

Crucially: **the bar and the logo are not a separate device or a documented
"zone."** They are just **more LEDs wired into the same key matrix** as the keys,
addressed by matrix positions that happen not to correspond to any physical key.
That single realisation is what made controlling them possible.

The controller speaks two independent interfaces (this is standard for these MSI
machines, and documented by the upstream project):

- a **PS/2** interface that carries keypresses, and
- a **USB HID** interface that *receives RGB commands*.

We only ever talk to the HID interface. We never read key input.

---

## 3. What we stood on, and what was missing

[msi-perkeyrgb](https://github.com/Askannz/msi-perkeyrgb) (MIT) gave us three
things we reuse directly (we depend on it; we don't copy it):

- `HID_Keyboard` — a thin wrapper over `hidapi` that opens `1038:1167` and sends
  feature/output reports.
- `make_key_colors_packet()` + `REGION_ID_CODES` — build a correct
  **per-region** packet to colour the *keyboard keys*.
- `REGION_KEYCODES` — the table of which keycodes belong to which keyboard region
  (and therefore, by elimination, which keycodes are **not** keys).

What it did **not** do, and what this project adds:

- address the **front bar + rear logo**,
- turn the bar/logo **off** and keep them off,
- avoid the **region-wipe bug**,
- kill the white **lock-status LEDs**, and
- **persist** a look across reboot and resume.

---

## 4. The wire protocol (the "Gen-B" 0x0e format)

Every lighting change is one **524-byte HID _feature_ report**, followed by a
short **_output_ report** that latches it. The feature report:

```
offset  bytes                     meaning
------  ------------------------  --------------------------------------------
0       0e 00 N 00                header — N = number of LED entries in packet
4       R G B 00 00 00 00 00 00   entry 0: colour ...
        01 00 CODE                          ... fixed 01 00, then the target CODE
16      (entry 1) ...             up to 42 entries, 12 bytes each
...     00 × 12                   unused entry slots are zero-padded
4+42*12 00×14 08 39               16-byte footer
------  ------------------------  --------------------------------------------
total = 4 + 42*12 + 16 = 524 bytes
```

`CODE` can be interpreted two ways, and both reach the same LEDs:

- **matrix keycode** — the position in the shared key matrix (what
  `setleds.py`, the profiles, and the bar-via-unused-codes approach use), or
- **zone id** — 0 = rear logo, 1..54 = the 54 segments of the front bar (what
  `tools/lightbar.py` uses).

After the feature report, commit with two 64-byte output reports captured from
the SteelSeries engine: `0d 00 02 00…` then `09…`. See
[`msi_lightbar/protocol.py`](msi_lightbar/protocol.py) — it's pure and unit-tested
(`tests/test_protocol.py`), so you can read the exact byte layout there and trust it.

---

## 5. Brute-force: finding the bar and logo

We knew the bar/logo were somewhere in the matrix but not *where*. So we did the
obvious thing: **light one matrix code at a time and watch what happens.**

That sweep is now a reusable command:

```
sudo python3 tools/discover.py sweep      # walks 0x00..0xff, 0.6s each
```

For each code it lights that single LED bright green, waits, then blanks it. You
sit and watch the keyboard, the front bar, and the rear logo. What we learned on
the Raider 16:

- Codes claimed by physical keys light **keys** (expected).
- A block of codes that **no physical key uses** light the **front bar** and the
  **rear logo** — these are the "unused" codes.
- Plus a handful of specific right-hand-bar codes: **`87 88 89 8a 8b 90 91`**.

So the full set of "bar + logo" codes is:

```
every keycode not used by a physical key   +   87 88 89 8a 8b 90 91
```

which is exactly what [`device.bar_codes()`](msi_lightbar/device.py) computes.
Write them all to `000000` and the bar + logo go dark; write a colour and they
glow it. Because a direct matrix write is **steady**, it also overrides the
firmware's breathing animation with no polling loop.

`discover.py regions` prints the used/unused split for your model so you can see
the candidate list without sweeping.

### The zone route (cross-check)

Independently, the bar/logo can be driven by **zone id** rather than keycode.
That path was reverse-engineered from Wireshark captures on sibling MSI Raiders
(msi-perkeyrgb issue #70 and the `omarchy-msi-rgb` project — see
[CREDITS.md](CREDITS.md)): zone 0 is the logo, zones 1..54 are the bar segments,
sent as two packets of 30 and 25 zones. `tools/lightbar.py` implements it and is
a good sanity check that you're addressing the right LEDs.

---

## 6. The "keyboard goes dark" bug (the count-byte trap)

This one cost hours. Occasionally a write would blank an entire keyboard region.
The cause: the header's **`N` (entry count) byte** and the firmware's internal
**region ids** share the same small-integer space. The keyboard regions are:

| region | id (`N` to avoid) |
|---|---|
| enter | `0x0b` (11) |
| modifiers | `0x18` (24) |
| numpad | `0x24` (36) |
| alphanum | `0x2a` (42) |

If a packet's entry count *happens to equal* one of those ids, the firmware
misroutes the write and **wipes that whole region to black**. The fix is simple
once you know it: **never send a packet whose entry count is a region id.**
[`protocol.batches()`](msi_lightbar/protocol.py) splits arbitrary writes so the
count is never one of these (it steps the batch size down by one if it lands on a
bad value). This is enforced by a unit test so it can't silently regress.

> Note the per-*keyboard* packets from `make_key_colors_packet()` legitimately
> use a count equal to a region id — that's the intended per-region write and it
> works. The trap only bites **arbitrary** matrix writes (accents, bar, logo),
> which is exactly what our batching guards.

---

## 7. The other two loose ends

**White lock LEDs.** The Num/Caps/Scroll-lock indicator lights are *not* part of
the RGB matrix — they're kernel **status LEDs** at
`/sys/class/leds/*::numlock` (etc.), on/off only. We turn them off by detaching
their trigger and zeroing brightness
([`controller.disable_lock_leds()`](msi_lightbar/controller.py)).

**Persistence.** The bar's firmware animation returns on **cold power** and on
**resume from sleep**. A one-shot systemd service re-applies at boot, a timer
handles the day/night switch, and a `systemd-sleep` hook re-applies on wake. The
templates are in [`systemd/`](systemd/); `install.sh --systemd` renders them with
the right absolute paths.

---

## 8. Adapting to your machine

If you're on a different MSI per-key-RGB laptop, here's the path we'd take:

1. **Find your controller.**
   ```
   python3 tools/discover.py devices
   ```
   Note the `VID:PID`. If it isn't `1038:1167`, set `PRODUCT_ID` (and maybe
   `VENDOR_ID`) in [`msi_lightbar/device.py`](msi_lightbar/device.py).

2. **Get the keyboard working first.** Try `kbrgb ff0000`. If the keys light but
   land in the wrong spots, try a different upstream model string
   (`kbrgb -- --list-models`) and set `MODEL` in `device.py`.

3. **Map your bar + logo.**
   ```
   sudo python3 tools/discover.py sweep
   ```
   Watch which codes light the front bar and the rear logo. Put any codes that
   aren't already in the "unused" set into `BAR_EXTRA_CODES` in `device.py`. Use
   `discover.py regions` to see what "unused" already covers.

4. **Confirm the region-wipe ids.** `discover.py regions` prints your model's
   `REGION_ID_CODES`. `device.region_count_codes()` derives the avoid-set from
   them automatically, so this usually just works — but it's good to eyeball.

5. **Test safely.** Everything accepts `--dry-run` to print packets without
   touching hardware. When you go live and something looks off: full power-off,
   boot, `kbrgb ff0000`.

6. **Share it.** A PR with your model's numbers (or an issue with your
   `discover.py devices` / `regions` output) helps the next person with your
   laptop.

---

## 9. Repo map

```
msi_lightbar/
  device.py      ← ALL device-specific magic numbers. Edit this for new hardware.
  protocol.py    ← the 0x0e wire format + region-wipe-safe batching (pure, tested)
  config.py      ← per-user zone state (sudo-aware: lands in the real user's home)
  profiles.py    ← the named looks + named colours + day/night rule
  controller.py  ← high-level ops + the dry-run recorder
  cli.py         ← the `rgb` command
bin/
  rgb, kbrgb     ← launchers (path-independent; resolve the repo via symlink)
tools/
  discover.py    ← the bootstrap/reverse-engineering tool
  setleds.py     ← set arbitrary keycodes (bar/logo via matrix codes)
  lightbar.py    ← bar/logo via ZONE ids (the alternate route)
systemd/         ← boot service, day/night timer, resume hook (templated)
tests/           ← protocol unit tests (no hardware needed)
```

Design intent: everything that could differ between machines is isolated in
`device.py`; the protocol is pure and testable; nothing touches hardware without
an explicit call, so the whole thing can be inspected safely in `--dry-run`.
