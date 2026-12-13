#!/usr/bin/env bash
# Install dwinui on the Klipper host: venv, config, udev rule, systemd unit,
# and Moonraker service permission. Safe to re-run.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
VENV="${VENV:-$HOME/dwinui-env}"
PRINTER_DATA="${PRINTER_DATA:-$HOME/printer_data}"
CONFIG="$PRINTER_DATA/config/dwinui.conf"

python_supported() {
    "$1" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null
}

# Keep an environment left by an earlier install on an older Python.
if [ -f "$VENV/pyvenv.cfg" ] && ! python_supported "$VENV/bin/python"; then
    echo "==> Keeping the old virtualenv at $VENV"
    VENV="$VENV-py311"
fi

echo "==> virtualenv at $VENV"
if ! python_supported "$VENV/bin/python"; then
    PYTHON=python3
    if ! python_supported "$PYTHON"; then
        RUNTIME_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/dwinui"
        BOOTSTRAP="$RUNTIME_DIR/bootstrap"
        UV="$BOOTSTRAP/bin/uv"
        export UV_PYTHON_INSTALL_DIR="$RUNTIME_DIR/python"

        echo "==> Installing private Python 3.11 under $UV_PYTHON_INSTALL_DIR"
        if [ ! -x "$UV" ]; then
            python3 -m venv "$BOOTSTRAP"
            "$BOOTSTRAP/bin/python" -m pip install -q 'uv>=0.8'
        fi
        "$UV" --no-config python install --no-bin 3.11
        PYTHON="$("$UV" --no-config python find --managed-python 3.11)"
    fi
    "$PYTHON" -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r "$REPO/requirements.txt"
"$VENV/bin/python" -m pip install -q -e "$REPO" --no-deps

if [ ! -f "$CONFIG" ]; then
    echo "==> config at $CONFIG"
    cp "$REPO/config/dwinui.example.conf" "$CONFIG"
fi

echo "==> udev rule"
sudo cp "$REPO/install/99-dwinui.rules" /etc/udev/rules.d/99-dwinui.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=tty

echo "==> systemd unit"
sed -e "s|@USER@|$(id -un)|" -e "s|@VENV@|$VENV|" -e "s|@CONFIG@|$CONFIG|" \
    "$REPO/install/dwinui.service" | sudo tee /etc/systemd/system/dwinui.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable dwinui.service

ASVC="$PRINTER_DATA/moonraker.asvc"
ASVC_ADDED=0
if [ -f "$ASVC" ] && ! grep -qx dwinui "$ASVC"; then
    echo "==> allowing Moonraker to manage the service"
    echo dwinui >> "$ASVC"
    ASVC_ADDED=1
fi

sudo systemctl restart dwinui.service
echo "Done. Logs: journalctl -u dwinui -f"
if [ "$ASVC_ADDED" = 1 ]; then
    echo
    echo "Restart Moonraker once (when not printing) so Mainsail/Fluidd and the"
    echo "update manager can control dwinui:  sudo systemctl restart moonraker"
fi
