# Credits

This project builds directly on work by others. It would not exist without them.

## Upstream dependency

- **[Askannz/msi-perkeyrgb](https://github.com/Askannz/msi-perkeyrgb)** (MIT) —
  the foundation. It provides the HID device wrapper, the per-region keyboard
  colour packets, and the keycode tables this project reuses. We **depend on** it
  (the installer clones the official repo); we do not copy or redistribute its
  code. Original protocol reverse-engineering by **Askannz**, with the effect
  protocol worked out and documented by **[TauAkiou](https://github.com/TauAkiou)**,
  and preset packet dumps from **[tbh1](https://github.com/tbh1)**.

## Light bar / logo reverse-engineering

The insight that the front light bar and rear lid logo are extra LEDs in the same
matrix, and the zone-addressed protocol for them, draws on:

- **msi-perkeyrgb issue #70** — community Wireshark captures and discussion of the
  bar/logo zones on MSI Raider machines.
- **the `omarchy-msi-rgb` project** — prior work driving the bar/logo via the
  Gen-B zone protocol, which cross-checked our keycode-based approach.

## Lineage

- **[MSIKLM](https://github.com/Gibtnix/MSIKLM)** — earlier-generation MSI
  lighting tool that inspired the HID communication approach upstream.

## This project

- The **keycode sweep** discovery of the bar/logo matrix codes (including the
  `87–8b, 90, 91` right-bar codes), the **region-wipe count-byte** fix, the
  lock-LED handling, the profile/zone/day-night layer, the systemd persistence,
  the discovery tooling, and the documentation are original work by **fenyx**.

Unofficial and **not affiliated with MSI or SteelSeries**. All trademarks belong
to their respective owners.
