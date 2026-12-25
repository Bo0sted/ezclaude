"""Finds what the app needs from Fedora that isn't installed yet."""

import platform
import shlex
import shutil
import subprocess

from . import paths

# Loaded by the app while it runs, so they don't show up as linked libraries.
LOADED_LATER = ("libsecret-1.so.0", "libnotify.so.4", "libpipewire-0.3.so.0")
# bwrap and socat are what Code uses to sandbox the commands it runs.
PROGRAMS = ("xdg-open", "git", "bwrap", "socat")
SYSTEM_PATH = "/usr/bin:/usr/sbin:/bin:/sbin"


def missing():
    """Return the missing pieces, by names dnf can look up."""
    app = paths.CURRENT / paths.APP
    libraries = set()
    for binary in [paths.CURRENT / paths.APP_BINARY, *app.rglob("*.node")]:
        for line in _output("ldd", binary).splitlines():
            if line.endswith("=> not found"):
                libraries.add(line.split()[0])
    known = _output(shutil.which("ldconfig", path=SYSTEM_PATH) or "ldconfig", "-p")
    libraries.update(name for name in LOADED_LATER if name not in known)

    suffix = "()(64bit)" if platform.architecture()[0] == "64bit" else ""
    return ([f"{name}{suffix}" for name in sorted(libraries)]
            + [f"/usr/bin/{name}" for name in PROGRAMS
               if not shutil.which(name, path=SYSTEM_PATH)])


def install_command(names):
    return "sudo dnf install " + " ".join(shlex.quote(name) for name in names)


def _output(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True).stdout
    except FileNotFoundError:
        return ""
