"""config.py — where the current zone colours are remembered between runs.

Zone state (``keyboard`` and ``bar``) persists as JSON so that ``rgb keyboard blue``
leaves the bar untouched, and vice-versa.

Subtlety worth knowing: these commands need root (raw HID access), so they run
under ``sudo``. Naively, ``~`` then resolves to ``/root`` and your config would be
written where you'd never find it. We resolve the *invoking* user's home via
``$SUDO_USER`` instead, so config always lands in the real user's
``~/.config/msi-lightbar/``.
"""

from __future__ import annotations

import json
import os
import pwd
from typing import Dict

APP_DIR_NAME = "msi-lightbar"
DEFAULT_ZONES = {"keyboard": "4d1a00", "bar": "000000"}


def _invoking_user_home() -> str:
    """Home directory of the human who launched us, even under sudo."""
    sudo_user = os.environ.get("SUDO_USER")
    if sudo_user:
        try:
            return pwd.getpwnam(sudo_user).pw_dir
        except KeyError:
            pass
    return os.path.expanduser("~")


def user_config_dir() -> str:
    """``$XDG_CONFIG_HOME/msi-lightbar`` (or ``~/.config/msi-lightbar``)."""
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if not xdg:
        xdg = os.path.join(_invoking_user_home(), ".config")
    return os.path.join(xdg, APP_DIR_NAME)


def config_file() -> str:
    return os.path.join(user_config_dir(), "config.json")


def load_config() -> Dict:
    try:
        with open(config_file()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_config(cfg: Dict) -> None:
    d = user_config_dir()
    os.makedirs(d, exist_ok=True)
    with open(config_file(), "w") as f:
        json.dump(cfg, f, indent=2)
    _chown_to_invoker(d)
    _chown_to_invoker(config_file())


def get_zones(cfg: Dict) -> Dict[str, str]:
    z = dict(DEFAULT_ZONES)
    z.update(cfg.get("zones", {}))
    return z


def _chown_to_invoker(path: str) -> None:
    """If we created files as root under sudo, hand them back to the real user."""
    sudo_user = os.environ.get("SUDO_USER")
    if not sudo_user or os.geteuid() != 0:
        return
    try:
        pw = pwd.getpwnam(sudo_user)
        os.chown(path, pw.pw_uid, pw.pw_gid)
    except (KeyError, OSError):
        pass
