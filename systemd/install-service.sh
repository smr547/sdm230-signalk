#!/bin/sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this installer with sudo:" >&2
    echo "  sudo ./systemd/install-service.sh" >&2
    exit 1
fi

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PROJECT_DIR=$(CDPATH= cd -- "$HERE/.." && pwd)

# When invoked with sudo, install for the user who invoked sudo.
# Fall back to the current user for root shells.
INSTALL_USER=${SUDO_USER:-$(id -un)}

if [ "$INSTALL_USER" = "root" ] && [ -n "${SUDO_USER:-}" ]; then
    INSTALL_USER=$SUDO_USER
fi

INSTALL_GROUP=$(id -gn "$INSTALL_USER")
INSTALL_HOME=$(getent passwd "$INSTALL_USER" | cut -d: -f6)

if [ -z "$INSTALL_HOME" ]; then
    echo "Could not determine home directory for $INSTALL_USER" >&2
    exit 1
fi

escape_sed()
{
    printf '%s' "$1" | sed 's/[\/&]/\\&/g'
}

USER_ESC=$(escape_sed "$INSTALL_USER")
GROUP_ESC=$(escape_sed "$INSTALL_GROUP")
PROJECT_ESC=$(escape_sed "$PROJECT_DIR")

TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT

sed \
    -e "s/@USER@/$USER_ESC/g" \
    -e "s/@GROUP@/$GROUP_ESC/g" \
    -e "s/@PROJECT_DIR@/$PROJECT_ESC/g" \
    "$HERE/sdm230-signalk.service.in" > "$TMP"

install -m 0644 "$TMP" /etc/systemd/system/sdm230-signalk.service

if [ ! -e /etc/default/sdm230-signalk ]; then
    install -m 0644 \
        "$HERE/sdm230-signalk.default" \
        /etc/default/sdm230-signalk
    echo "Installed /etc/default/sdm230-signalk"
else
    echo "Keeping existing /etc/default/sdm230-signalk"
fi

systemctl daemon-reload

echo
echo "Installed sdm230-signalk.service"
echo "  User:       $INSTALL_USER"
echo "  Group:      $INSTALL_GROUP"
echo "  Home:       $INSTALL_HOME"
echo "  Repository: $PROJECT_DIR"
echo
echo "Service installed but not started."
echo "Review /etc/default/sdm230-signalk, then run:"
echo "  sudo systemctl enable --now sdm230-signalk"
echo
echo "Follow logs with:"
echo "  journalctl -u sdm230-signalk -f"
