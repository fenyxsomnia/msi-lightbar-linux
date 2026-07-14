"""cli.py — the command-line interface behind the ``rgb`` launcher.

    rgb <profile>          apply a named look (night, glow, xmas, ...)
    rgb auto               pick a profile by the time of day
    rgb zone <z> <color>   set one zone (keyboard | bar | all) to a colour
    rgb zones              show current zone colours
    rgb list               list available profiles

Add ``--dry-run`` (or set ``MSI_LIGHTBAR_DRYRUN=1``) to print packets instead of
touching the hardware.
"""

from __future__ import annotations

import sys
from typing import List

from . import config, controller, profiles


def _pop_dry_run(args: List[str]) -> bool:
    dry = False
    for flag in ("--dry-run", "-n"):
        if flag in args:
            args.remove(flag)
            dry = True
    return dry


def _print_help() -> None:
    print("profiles: " + ", ".join(profiles.PROFILES) + ", auto")
    print("zones:    rgb zone <keyboard|bar|all> <color>   (name or RRGGBB)")
    print("          rgb zones                             (show current)")
    print("auto:     %s %02d:00-%02d:00, else %s"
          % (profiles.DAY_PROFILE, profiles.DAY_START,
             profiles.NIGHT_START, profiles.NIGHT_PROFILE))
    print("flags:    --dry-run / -n   print packets, touch no hardware")


def main(argv: List[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    dry_run = _pop_dry_run(args)

    if not args or args[0] in ("list", "help", "-h", "--help"):
        _print_help()
        return 0

    cmd = args[0].lower()

    if cmd in ("zones", "show"):
        z = config.get_zones(config.load_config())
        print("keyboard=#%s  bar=#%s   (bar = front bar + rear logo)"
              % (z["keyboard"], z["bar"]))
        return 0

    if cmd == "zone":
        if len(args) != 3:
            sys.exit("usage: rgb zone <keyboard|bar|all> <color>")
        zone = args[1].lower()
        color = profiles.color_to_hex(args[2])
        if zone in ("keys", "keyboard"):
            targets = ["keyboard"]
        elif zone == "bar":
            targets = ["bar"]
        elif zone == "all":
            targets = ["keyboard", "bar"]
        else:
            sys.exit("zone must be keyboard | bar | all")
        cfg = config.load_config()
        z = config.get_zones(cfg)
        for t in targets:
            z[t] = color
        cfg["zones"] = z
        config.save_config(cfg)
        controller.run_with_retry(lambda: controller.apply_zones(cfg, dry_run=dry_run))
        print("set %s -> #%s   (keyboard=#%s bar=#%s)"
              % ("+".join(targets), color, z["keyboard"], z["bar"]))
        return 0

    # otherwise: a named profile, or `auto`
    name = cmd
    if name == "auto":
        name = profiles.auto_profile_name()
    if name not in profiles.PROFILES:
        sys.exit("unknown '%s' (profiles: %s; or use: zone / zones)"
                 % (name, ", ".join(profiles.PROFILES)))
    msg = controller.run_with_retry(lambda: controller.apply_profile(name, dry_run=dry_run))
    print(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
