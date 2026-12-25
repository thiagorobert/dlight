#!/bin/sh
# Installs for the current user, without sudo: the command `lamp` and the (not yet started) timer for the schedule.
set -eu
here=$(dirname "$(readlink -f "$0")")
units=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
mkdir -p "$HOME/.local/bin" "$units" "$HOME/.config/lamp"
ln -sfn "$here/lamp" "$HOME/.local/bin/lamp"
install -m 644 "$here/systemd/lamp.service" "$here/systemd/lamp.timer" "$units/"
systemctl --user daemon-reload
echo "Installed. Next: lamp find; write ~/.config/lamp/schedule.txt (see schedule.example.txt); then"
echo "  systemctl --user enable --now lamp.timer"
