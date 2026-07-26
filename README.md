# msi-lightbar-linux

**Control the keyboard, the front light bar, *and* the rear lid logo on MSI
Raider laptops from Linux — including turning the light bar and logo fully off.**

Most Linux RGB tools for these machines only handle the keyboard keys. They leave
the **front light bar** and the **rear lid logo** stuck on their factory
breathing animation, with no way to change or disable them. This project drives
all of it — keyboard, bar, and logo — as one steady, scriptable look, and it
survives reboots and sleep.

Built and tested on an **MSI Raider 16 HX** (SteelSeries "KLC" controller, USB
`1038:1167`). It very likely adapts to other MSI per-key-RGB laptops — there's a
[bootstrap guide](HACKING.md) for pointing it at different hardware.

> Unofficial and **not affiliated with MSI or SteelSeries**. Use at your own
> risk (there's a foolproof recovery step below). Built on top of the excellent
> [Askannz/msi-perkeyrgb](https://github.com/Askannz/msi-perkeyrgb).

---

## What you can do

```
rgb night           # warm dim amber — easy on late-night eyes
rgb glow            # amber keys with the front bar + logo glowing amber
rgb xmas            # red keys, green F-row/numpad/modifiers, blue Fn
rgb red             # solid red keys
rgb off             # everything dark (keyboard, bar, and logo)
rgb list            # show all the built-in looks
```

Set one area to any colour and leave the rest alone:

```
rgb keyboard blue   # all keys blue
rgb bar amber       # front bar + rear logo amber (they move together)
rgb bar off         # bar + logo off, keyboard untouched
rgb all 00ff88      # keyboard + bar the same colour (name or RRGGBB hex)
rgb show            # print the current colours
```

Make a look stick across reboots and sleep:

```
rgb default glow    # apply now AND load it on every boot + wake
```

Every profile also turns off the fixed-white **Num/Caps/Scroll-lock** status
LEDs, so no stray white light remains.

### Try it with zero risk first

Any command accepts `--dry-run` (no hardware touched, no root needed) — it prints
exactly what it *would* send:

```
rgb glow --dry-run
```

---

## Install

You need a recent Linux, Python 3, and `libhidapi`. Then:

```
git clone https://github.com/fenyxsomnia/msi-lightbar-linux
cd msi-lightbar-linux
./install.sh              # fetches the upstream dependency, links the `rgb` command
./install.sh --systemd    # ALSO load your look on boot, at day/night, and on wake
```

`install.sh` will tell you if a system package is missing and how to install it
for your distro. After it finishes:

```
rgb list
rgb glow --dry-run        # preview
rgb glow                  # apply for real (asks for your sudo password)
```

> **Why sudo?** Changing the lighting means writing to a raw USB HID device,
> which needs root by default. The installer adds a udev rule
> (`udev/99-msi-lightbar.rules`) that grants access to members of the
> `plugdev` group (it offers to add you) plus the active seat user, and
> applies it immediately — no reboot needed, `kbrgb` works without sudo.
> The rule deliberately doesn't rely on seat ACLs (`uaccess`) alone: some
> display managers can strand that ACL on a vanished greeter uid, which
> shows up as `EACCES` on every open even though `ls -l` looks right.

---

## The looks

| Profile | Keyboard | Bar + logo |
|---|---|---|
| `night` | dim amber, subtle accents | off |
| `amber` | uniform dim amber (most restful) | off |
| `glow` | dim amber + accents | amber glow |
| `xmas` | red + green + blue Fn | off |
| `red` | solid red | off |
| `matrix` `ocean` `lava` `synthwave` `grape` `rainbow` | themed | off |
| `off` | dark | off |

Want your own? Add an entry to `PROFILES` in
[`msi_lightbar/profiles.py`](msi_lightbar/profiles.py) — it's a plain dictionary
with comments. Colours are `RRGGBB` hex; accent keys are keycode ranges.

---

## Day / night automatic mode

`rgb auto` picks a profile by the clock — `glow` during the day, `amber` at
night. With `./install.sh --systemd` this runs automatically:

- on **boot**,
- at the **07:00 and 19:00** switch times, and
- every time the laptop **wakes from sleep** (the bar's firmware animation comes
  back on cold power, so it's re-applied on wake).

See the schedule: `systemctl list-timers msi-lightbar.timer`
Check it's healthy: `systemctl status msi-lightbar.service`
Edit the times/profiles: the top of
[`msi_lightbar/profiles.py`](msi_lightbar/profiles.py).

---

## If the lighting ever looks wrong

Nothing here can permanently harm your keyboard, but if experimenting leaves it
in a weird state, the guaranteed reset is a **full power-off** (shut down, not
reboot), boot back up, then:

```
kbrgb ff0000        # or: rgb night
```

A cold power cycle clears any confused controller state; re-applying a profile
puts it right.

---

## Different MSI model? Help it work on your machine

If you have a different MSI per-key-RGB laptop, the keyboard part may already
work, and the bar/logo can usually be mapped with a bit of poking. This repo
ships a discovery tool that walks you through it:

```
python3 tools/discover.py devices     # find your USB controller id
sudo python3 tools/discover.py sweep  # light LEDs one-by-one to map your bar/logo
```

The full story of how this was reverse-engineered — and a step-by-step guide to
adapting it — is in **[HACKING.md](HACKING.md)**. If you get it working on
another model, a pull request adding your numbers (or just an issue) would help
the next person.

---

## Credits & licence

Stands on the shoulders of [Askannz/msi-perkeyrgb](https://github.com/Askannz/msi-perkeyrgb)
and the reverse-engineering work credited in [CREDITS.md](CREDITS.md).

MIT licensed — see [LICENSE](LICENSE). Author: **fenyx**.
