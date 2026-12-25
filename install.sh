#!/bin/sh
# Copies ezclaude into your home folder and adds it to the app menu.
# Run it again after a `git pull` to update ezclaude itself.
set -eu

if [ "$(id -u)" -eq 0 ]; then
    echo "Run this as your normal user, not as root." >&2
    exit 1
fi

source=$(cd "$(dirname "$0")" && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
program=$data/ezclaude/program
command=$HOME/.local/bin/ezclaude

rm -rf "$program"
mkdir -p "$program" "$HOME/.local/bin" "$data/applications"
cp -r "$source/bin" "$source/ezclaude" "$program/"
ln -sfn "$program/bin/ezclaude" "$command"

cat > "$data/applications/io.github.bo0sted.ezclaude.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=EzClaude
Comment=Install and update the Claude desktop app
Exec="$command"
Icon=system-software-install
Categories=Utility;
EOF

echo "ezclaude is ready. Open EzClaude from the app menu, or run: ezclaude install"
