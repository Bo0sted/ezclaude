"""The things a user can ask for, shared by the window and the commands."""

import shutil

from . import desktop, paths, repo, store, timer


def install(progress):
    """Get the newest version, even one that was rolled back from."""
    with store.locked():
        first_time = store.current() is None
        version = _switch_to(repo.latest(), progress)
        if first_time:
            timer.enable()
    return version


def update(progress):
    """Move to a newer version. Returns None when there is nothing to do."""
    with store.locked():
        installed = store.current()
        if not installed:
            return None
        progress("Checking for updates", None)
        package = repo.latest()
        newest_seen = max(installed, store.held() or installed, key=repo.version_key)
        if repo.version_key(package.version) <= repo.version_key(newest_seen):
            return None
        return _switch_to(package, progress)


def roll_back():
    with store.locked():
        version = store.roll_back()
        desktop.add()
    return version


def uninstall(everything=False):
    """Remove the app. Its settings and sign-in in ~/.config stay."""
    with store.locked():
        store.require_closed()
        timer.disable()
        desktop.remove()
        store.remove()
    if everything:
        (paths.BIN / "ezclaude").unlink(missing_ok=True)
        (paths.APPLICATIONS / "io.github.bo0sted.ezclaude.desktop").unlink(missing_ok=True)
        shutil.rmtree(paths.ROOT)


def _switch_to(package, progress):
    desktop.check()
    store.add(package, progress)
    store.activate(package.version)
    desktop.add()
    store.prune()
    return package.version
