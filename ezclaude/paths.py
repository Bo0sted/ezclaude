"""Every place ezclaude writes to, all inside the user's home folder."""

import os
from pathlib import Path


def _xdg(variable, default):
    value = os.environ.get(variable, "")
    return Path(value) if os.path.isabs(value) else Path.home() / default


DATA = _xdg("XDG_DATA_HOME", ".local/share")
CONFIG = _xdg("XDG_CONFIG_HOME", ".config")
BIN = Path.home() / ".local/bin"

ROOT = DATA / "ezclaude"
PROGRAM = ROOT / "program"
VERSIONS = ROOT / "versions"
CURRENT = ROOT / "current"
PREVIOUS = ROOT / "previous"
HELD = ROOT / "held"
LOCK = ROOT / "lock"

APPLICATIONS = DATA / "applications"
ICONS = DATA / "icons/hicolor"
UNITS = CONFIG / "systemd/user"
AUTOSTART = CONFIG / "autostart/claude-desktop.desktop"

# Inside a version folder, laid out the way the package ships it.
APP = Path("usr/lib/claude-desktop")
APP_BINARY = APP / "claude-desktop"
APP_ENTRY = Path("usr/share/applications/com.anthropic.Claude.desktop")
APP_ICONS = Path("usr/share/icons/hicolor")
