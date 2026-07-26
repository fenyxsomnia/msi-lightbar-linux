#!/usr/bin/env bash
# install.sh — set up msi-lightbar-linux.
#
#   ./install.sh              # deps + launchers into ~/.local/bin
#   ./install.sh --systemd    # also install boot + day/night + resume hooks
#   ./install.sh --help
#
# What it does:
#   1. Checks system packages (libhidapi, python3) and tells you what's missing.
#   2. Fetches the upstream dependency Askannz/msi-perkeyrgb (MIT) — we do NOT
#      bundle it; this clones the official repo to ~/msi-perkeyrgb.
#   3. Installs upstream's udev rule so you don't need sudo for basic colours.
#   4. Symlinks `rgb` and `kbrgb` into ~/.local/bin.
#   5. (--systemd) renders and installs the boot service, day/night timer, and
#      resume hook with the correct absolute paths for THIS checkout.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-$(command -v python3)}"
BIN_DIR="${BIN_DIR:-$HOME/.local/bin}"
MSI_DIR="${MSI_PERKEYRGB_PATH:-$HOME/msi-perkeyrgb}"
DO_SYSTEMD=0
DO_CLONE=1

for arg in "$@"; do
  case "$arg" in
    --systemd)  DO_SYSTEMD=1 ;;
    --no-clone) DO_CLONE=0 ;;
    --help|-h)  sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg (see --help)"; exit 1 ;;
  esac
done

say() { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*"; }

# --- 1. system deps -------------------------------------------------------
say "checking system dependencies"
[ -n "$PY" ] || { echo "python3 not found — install it first"; exit 1; }
if ! ldconfig -p 2>/dev/null | grep -qi 'libhidapi'; then
  warn "libhidapi not found. Install it, e.g.:"
  warn "    Debian/Ubuntu: sudo apt install libhidapi-hidraw0 python3-setuptools"
  warn "    Fedora:        sudo dnf install hidapi python3-setuptools"
  warn "    Arch:          sudo pacman -S hidapi python-setuptools"
fi

# --- 2. upstream dependency (msi-perkeyrgb) -------------------------------
if "$PY" -c 'import msi_perkeyrgb' 2>/dev/null; then
  say "msi_perkeyrgb already importable"
elif [ -d "$MSI_DIR/msi_perkeyrgb" ]; then
  say "msi-perkeyrgb present at $MSI_DIR"
elif [ "$DO_CLONE" = 1 ]; then
  say "cloning upstream dependency Askannz/msi-perkeyrgb -> $MSI_DIR"
  git clone --depth 1 https://github.com/Askannz/msi-perkeyrgb "$MSI_DIR"
else
  warn "msi-perkeyrgb not found and --no-clone set; set MSI_PERKEYRGB_PATH"
fi

# --- 3. udev rule (lets you run without sudo) -----------------------------
# Ships this repo's own rule: upstream's 99-msi-rgb.rules only matches
# 1038:1122, so it never granted anything on 1038:1167 hardware. Ours covers
# both ids and grants via GROUP=plugdev as well as the uaccess seat ACL —
# seat ACLs alone can be stranded on a dead uid by some display managers.
say "installing udev rule (keyboard HID access for plugdev + seat user)"
sudo cp "$REPO/udev/99-msi-lightbar.rules" /etc/udev/rules.d/ || warn "could not install udev rule"
sudo udevadm control --reload-rules 2>/dev/null || true
sudo udevadm trigger --subsystem-match=hidraw 2>/dev/null || warn "replug or reboot for the rule to take effect"
if getent group plugdev >/dev/null 2>&1 && ! id -nG "$USER" | grep -qw plugdev; then
  if sudo usermod -aG plugdev "$USER"; then
    warn "added $USER to the plugdev group — log out and back in once for it to apply"
  else
    warn "could not add $USER to plugdev; do it manually for sudo-free access"
  fi
fi

# --- 4. launchers ---------------------------------------------------------
say "linking launchers into $BIN_DIR"
mkdir -p "$BIN_DIR"
chmod +x "$REPO/bin/rgb" "$REPO/bin/kbrgb" "$REPO/tools/"*.py
ln -sf "$REPO/bin/rgb"   "$BIN_DIR/rgb"
ln -sf "$REPO/bin/kbrgb" "$BIN_DIR/kbrgb"
case ":$PATH:" in *":$BIN_DIR:"*) : ;; *) warn "$BIN_DIR is not on your PATH — add it to use 'rgb' directly" ;; esac

# --- 5. systemd (optional) ------------------------------------------------
if [ "$DO_SYSTEMD" = 1 ]; then
  say "installing systemd boot + day/night + resume hooks"
  render() { sed -e "s#@REPO@#$REPO#g" -e "s#@PYTHON@#$PY#g" "$1"; }
  render "$REPO/systemd/msi-lightbar.service.in" | sudo tee /etc/systemd/system/msi-lightbar.service >/dev/null
  sudo cp "$REPO/systemd/msi-lightbar.timer" /etc/systemd/system/msi-lightbar.timer
  render "$REPO/systemd/msi-lightbar-sleep.sh.in" | sudo tee /usr/lib/systemd/system-sleep/msi-lightbar >/dev/null
  sudo chmod +x /usr/lib/systemd/system-sleep/msi-lightbar
  sudo systemctl daemon-reload
  sudo systemctl enable --now msi-lightbar.service msi-lightbar.timer
  say "systemd hooks installed and enabled"
fi

echo
say "done. Try it (no hardware risk):"
echo "    rgb list"
echo "    rgb glow --dry-run        # see exactly what it would send"
echo "    rgb glow                  # apply for real (asks for sudo)"
echo "    python3 $REPO/tools/discover.py devices"
