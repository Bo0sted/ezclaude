"""The ezclaude command. Without arguments it opens the window."""

import argparse
import os
import sys

from . import actions, desktop, features, store, system, timer
from .errors import EzError, NetworkError, VerificationError


def main():
    arguments = _parser().parse_args()
    if os.geteuid() == 0:
        print("Run ezclaude as your normal user, not as root.", file=sys.stderr)
        return 1
    try:
        return arguments.run(arguments) or 0
    except EzError as error:
        print(f"ezclaude: {error}", file=sys.stderr)
        if getattr(arguments, "background", False):
            if isinstance(error, VerificationError):
                desktop.notify("Claude was not updated", str(error))
            if isinstance(error, NetworkError):
                return timer.RETRY
        return 1


def _parser():
    parser = argparse.ArgumentParser(
        prog="ezclaude", description="Installs the Claude desktop app and keeps it updated.")
    parser.set_defaults(run=_window)
    commands = parser.add_subparsers(title="commands", metavar="")

    def command(name, run, summary):
        added = commands.add_parser(name, help=summary, description=summary)
        added.set_defaults(run=run)
        return added

    command("install", _install, "install the newest version")
    command("update", _update, "update if there is a newer version").add_argument(
        "--background", action="store_true", help="used by the daily check")
    command("rollback", _rollback, "go back to the version before this one")
    command("status", _status, "show what is installed")
    command("auto", _auto, "turn the daily update on or off").add_argument(
        "state", choices=("on", "off"))
    command("uninstall", _uninstall, "remove the app").add_argument(
        "--all", action="store_true", help="remove ezclaude itself too")
    return parser


def _window(_):
    try:
        from . import window
    except (ImportError, ValueError):
        raise EzError("The window needs a few packages: sudo dnf install "
                      "python3-gobject gtk4 libadwaita\n"
                      "The commands work without them, see: ezclaude --help") from None
    return window.run()


def _install(_):
    print(f"Claude {actions.install(_progress())} is installed.")
    _show_missing()


def _update(arguments):
    if not store.current():
        raise EzError("Claude isn't installed yet. Run: ezclaude install")
    version = actions.update(_progress())
    if not version:
        print("Claude is up to date.")
        return
    print(f"Claude {version} is installed. Restart it to use the new version.")
    if arguments.background:
        desktop.notify(f"Claude {version} is installed",
                       "Restart Claude to use the new version.")


def _rollback(_):
    print(f"Went back to Claude {actions.roll_back()}. "
          "The newer version will be skipped.")


def _status(_):
    version = store.current()
    print("Claude desktop app")
    _row(features.CODE.name, f"{version} installed" if version else "not installed")
    if version:
        _row("Previous", store.previous() or "none")
        _row("Skipped", store.held() or "none")
        _row("Auto update", "on" if timer.enabled() else "off")
    print("\nNot implemented yet")
    for feature in features.NOT_IMPLEMENTED:
        _row(feature.name, feature.summary, dim=True)
    if version:
        _show_missing()


def _auto(arguments):
    if arguments.state == "off":
        timer.disable()
    elif store.current():
        timer.enable()
    else:
        raise EzError("Claude isn't installed yet. Run: ezclaude install")
    print(f"Automatic updates are {arguments.state}.")


def _uninstall(arguments):
    actions.uninstall(everything=arguments.all)
    print("Claude is removed. Your settings are still in ~/.config/Claude.")


def _row(name, value, dim=False):
    line = f"  {name:<14}{value}"
    print(f"\033[2m{line}\033[0m" if dim and sys.stdout.isatty() else line)


def _show_missing():
    names = system.missing()
    if names:
        print(f"\nThe app needs a few things from Fedora first:\n"
              f"  {system.install_command(names)}")


def _progress():
    """Show progress on one line, or nothing when there is no terminal."""
    if not sys.stderr.isatty():
        return lambda text, fraction: None

    def show(text, fraction):
        amount = "" if fraction is None else f" {fraction:4.0%}"
        end = "\n" if fraction == 1 else ""
        print(f"\r\033[K{text}{amount}", end=end, file=sys.stderr, flush=True)
        if fraction is None:
            print(file=sys.stderr)

    return show
