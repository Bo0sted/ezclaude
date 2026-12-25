"""The installed versions, one folder each, and which one is in use."""

import fcntl
import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import deb, paths, repo
from .errors import EzError

STAGING = "staging-"


@contextmanager
def locked():
    """Keep the window and the daily update from working at the same time."""
    paths.ROOT.mkdir(parents=True, exist_ok=True)
    with open(paths.LOCK, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise EzError("ezclaude is already busy with another change.") from None
        yield


def current():
    return _linked(paths.CURRENT)


def previous():
    return _linked(paths.PREVIOUS)


def held():
    """The version the user rolled back from, which updates should skip."""
    try:
        return paths.HELD.read_text().strip() or None
    except FileNotFoundError:
        return None


def folder(version):
    return paths.VERSIONS / version


def add(package, progress):
    """Download and unpack a version. It only appears once it is complete."""
    if folder(package.version).is_dir():
        return
    paths.VERSIONS.mkdir(parents=True, exist_ok=True)
    for leftover in paths.ROOT.glob(f"{STAGING}*"):
        shutil.rmtree(leftover)
    needed = package.size + package.installed_size
    if shutil.disk_usage(paths.ROOT).free < needed:
        raise EzError(f"Not enough disk space: {needed // 1024 ** 2} MB needed.")

    with tempfile.TemporaryDirectory(dir=paths.ROOT, prefix=STAGING) as staging:
        archive = Path(staging, "package.deb")
        files = Path(staging, "files")
        files.mkdir()
        repo.download(package, archive, progress)
        progress("Unpacking", None)
        deb.extract(archive, files)
        if not os.access(files / paths.APP_BINARY, os.X_OK):
            raise EzError("The package does not contain the app where expected.")
        files.rename(folder(package.version))


def activate(version):
    """Switch to a version and remember the one it replaces."""
    replaced = current()
    if replaced and replaced != version:
        _link(paths.PREVIOUS, replaced)
    _link(paths.CURRENT, version)
    paths.HELD.unlink(missing_ok=True)


def roll_back():
    """Go back one version and skip the one being left. Returns the new one."""
    bad, good = current(), previous()
    if not good:
        raise EzError("There is no earlier version to go back to.")
    activate(good)
    paths.HELD.write_text(f"{bad}\n")
    return good


def prune():
    """Delete versions that are not in use, not current and not the previous."""
    keep = {current(), previous()} | running()
    for entry in paths.VERSIONS.iterdir():
        if entry.name not in keep:
            shutil.rmtree(entry)


def running():
    """Versions that have a process open right now."""
    root = paths.VERSIONS.resolve()
    found = set()
    for link in Path("/proc").glob("[0-9]*/exe"):
        try:
            program = link.readlink()
        except OSError:
            continue
        if program.is_relative_to(root):
            found.add(program.relative_to(root).parts[0])
    return found


def require_closed():
    if running():
        raise EzError("Claude is still open. Quit it first, then try again.")


def remove():
    require_closed()
    for link in (paths.CURRENT, paths.PREVIOUS, paths.HELD):
        link.unlink(missing_ok=True)
    if paths.VERSIONS.exists():
        shutil.rmtree(paths.VERSIONS)


def _linked(link):
    return link.readlink().name if link.is_symlink() and link.exists() else None


def _link(link, version):
    """Replace a link in one step, so there is never a moment without it."""
    temporary = link.with_name(f"{link.name}.new")
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(folder(version).relative_to(paths.ROOT))
    temporary.replace(link)
