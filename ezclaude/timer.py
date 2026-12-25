"""The daily update check, run by the user's own systemd (never root)."""

import subprocess

from . import paths
from .errors import EzError

NAME = "ezclaude-update"
TIMER = paths.UNITS / f"{NAME}.timer"
SERVICE = paths.UNITS / f"{NAME}.service"

# The exit status that means "no network, try again soon".
RETRY = 75

SERVICE_TEXT = f"""\
[Unit]
Description=Update the Claude desktop app
StartLimitIntervalSec=6h
StartLimitBurst=8

[Service]
Type=oneshot
ExecStart="{paths.PROGRAM}/bin/ezclaude" update --background
NoNewPrivileges=yes
Nice=10
RestartForceExitStatus={RETRY}
RestartSec=15min
"""

TIMER_TEXT = """\
[Unit]
Description=Check for Claude desktop app updates every day

[Timer]
OnCalendar=daily
RandomizedDelaySec=30min
Persistent=true

[Install]
WantedBy=timers.target
"""


def enable():
    if not paths.PROGRAM.is_dir():
        raise EzError("Automatic updates need ezclaude installed: run ./install.sh")
    paths.UNITS.mkdir(parents=True, exist_ok=True)
    SERVICE.write_text(SERVICE_TEXT)
    TIMER.write_text(TIMER_TEXT)
    _systemctl("daemon-reload")
    _systemctl("enable", "--now", TIMER.name)


def disable():
    if TIMER.exists():
        _systemctl("disable", "--now", TIMER.name)
    TIMER.unlink(missing_ok=True)
    SERVICE.unlink(missing_ok=True)
    _systemctl("daemon-reload")


def enabled():
    return TIMER.exists()


def _systemctl(*arguments):
    result = subprocess.run(["systemctl", "--user", *arguments],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise EzError(f"systemd refused: {result.stderr.strip()}")
