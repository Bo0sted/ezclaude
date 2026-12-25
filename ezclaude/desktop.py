"""Makes the app show up in the app menu and open sign-in links."""

import re
import shutil
import subprocess

from . import paths
from .errors import EzError

MARKER = "# Written by ezclaude"
# The app sometimes writes its own copy of the menu entry, marked like this.
GENERATED = "X-Claude-Generated=true"
LAUNCHER = paths.BIN / "claude-desktop"
ENTRY = paths.APPLICATIONS / paths.APP_ENTRY.name

# Stops when there is no version, rather than running some other copy.
LAUNCHER_TEXT = f"""\
#!/bin/sh
{MARKER}
version=$(readlink -e "{paths.CURRENT}") || {{
    echo "Claude isn't installed. Run: ezclaude install" >&2
    exit 1
}}
exec "$version/{paths.APP_BINARY}" "$@"
"""


def check():
    """Fail before a download if someone else's files are in the way."""
    for file in (LAUNCHER, ENTRY):
        if file.exists() and not _is_ours(file):
            raise EzError(f"{file} already exists and isn't from ezclaude. "
                          "Move it away first.")


def add():
    """Point the menu entry, icons and launcher at the current version."""
    _write(LAUNCHER, LAUNCHER_TEXT, mode=0o755)

    entry = _use_launcher((paths.CURRENT / paths.APP_ENTRY).read_text())
    _write(ENTRY, f"{MARKER}\n{entry}")

    shutil.copytree(paths.CURRENT / paths.APP_ICONS, paths.ICONS, dirs_exist_ok=True)
    if _starts_our_app(paths.AUTOSTART):
        _write(paths.AUTOSTART, _use_launcher(paths.AUTOSTART.read_text()))
    _refresh()


def remove():
    icons = paths.CURRENT / paths.APP_ICONS
    for icon in icons.rglob("*.png"):
        (paths.ICONS / icon.relative_to(icons)).unlink(missing_ok=True)
    for file in (LAUNCHER, ENTRY):
        if _is_ours(file):
            file.unlink()
    if _starts_our_app(paths.AUTOSTART):
        paths.AUTOSTART.unlink()
    _refresh()


def open_app():
    subprocess.Popen([LAUNCHER], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def notify(title, body):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--app-name=EzClaude",
                        "--icon=claude-desktop", title, body], check=False)


def _write(file, content, mode=0o644):
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_name(f".{file.name}.new")
    temporary.write_text(content)
    temporary.chmod(mode)
    temporary.replace(file)


def _use_launcher(entry):
    """Replace the program in every Exec line, quoted or not."""
    return re.sub(r'^Exec=("[^"]*"|\S+)', lambda _: f'Exec="{LAUNCHER}"', entry,
                  flags=re.M)


def _starts_our_app(file):
    """The app's "start at login" names one version, which updates outgrow."""
    if not file.is_file():
        return False
    text = file.read_text(errors="replace")
    return str(paths.VERSIONS) in text or str(LAUNCHER) in text


def _is_ours(file):
    if not file.is_file():
        return False
    text = file.read_text(errors="replace")
    return MARKER in text or GENERATED in text


def _refresh():
    """Tell the desktop that claude:// links have a handler, or lost it."""
    if shutil.which("update-desktop-database") and paths.APPLICATIONS.is_dir():
        subprocess.run(["update-desktop-database", "-q", paths.APPLICATIONS],
                       check=False)
