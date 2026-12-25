"""The ezclaude window."""

import threading

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from . import actions, desktop, features, store, system, timer  # noqa: E402
from .errors import EzError  # noqa: E402

APP_ID = "io.github.bo0sted.ezclaude"


def run():
    app = Adw.Application(application_id=APP_ID)
    app.connect("activate", lambda _: (app.get_active_window() or Window(app)).present())
    return app.run([])


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="EzClaude",
                         default_width=560, default_height=680)
        page = Adw.PreferencesPage()
        page.add(self._app_group())
        page.add(self._missing_group())
        page.add(_not_implemented_group())

        self._toasts = Adw.ToastOverlay(child=page)
        view = Adw.ToolbarView(content=self._toasts)
        view.add_top_bar(Adw.HeaderBar())
        self.set_content(view)
        self._refresh()

    def _app_group(self):
        group = Adw.PreferencesGroup(title="Claude desktop app")

        self._code = Adw.ActionRow(title=features.CODE.name)
        self._open = _button("Open", lambda: desktop.open_app())
        self._change = _button("", self._install_or_update)
        self._code.add_suffix(self._change)
        self._code.add_suffix(self._open)
        group.add(self._code)

        self._progress = Gtk.ProgressBar(show_text=True, visible=False,
                                         margin_top=12, margin_bottom=12)
        group.add(self._progress)

        self._auto = Adw.SwitchRow(title="Automatic updates",
                                   subtitle="Checks once a day")
        self._auto_changed = self._auto.connect("notify::active", self._set_auto)
        group.add(self._auto)

        self._previous = Adw.ActionRow(title="Previous version")
        self._previous.add_suffix(_button("Roll back", self._roll_back))
        group.add(self._previous)
        return group

    def _missing_group(self):
        self._missing = Adw.PreferencesGroup(
            title="Needed from Fedora", visible=False,
            description="Run this once in a terminal, then open Claude.")
        self._command = Adw.ActionRow(subtitle_selectable=True)
        self._command.add_suffix(_button("Copy", self._copy_command))
        self._missing.add(self._command)
        return self._missing

    def _refresh(self):
        """Make every row match what is really installed."""
        version, previous = store.current(), store.previous()
        self._code.set_subtitle(f"Version {version}" if version else "Not installed")
        self._open.set_visible(bool(version))
        self._change.set_label("Check for updates" if version else "Install")
        if version:
            self._change.remove_css_class("suggested-action")
        else:
            self._change.add_css_class("suggested-action")

        self._auto.set_sensitive(bool(version))
        with self._auto.handler_block(self._auto_changed):
            self._auto.set_active(timer.enabled())
        self._previous.set_visible(bool(previous))
        self._previous.set_subtitle(previous or "")

        names = system.missing() if version else []
        self._missing.set_visible(bool(names))
        self._command.set_subtitle(
            GLib.markup_escape_text(system.install_command(names)))

    def _install_or_update(self):
        if store.current():
            self._work(actions.update, lambda version: (
                f"Updated to {version}. Restart Claude to use it."
                if version else "Claude is up to date."))
        else:
            self._work(actions.install, lambda version: f"Claude {version} is installed.")

    def _roll_back(self):
        self._work(lambda _: actions.roll_back(), lambda version: (
            f"Went back to {version}. The other version will be skipped."))

    def _set_auto(self, *_):
        change = timer.enable if self._auto.get_active() else timer.disable
        self._work(lambda _: change(), lambda _: None)

    def _copy_command(self):
        self.get_clipboard().set(system.install_command(system.missing()))
        self._say("Copied")

    def _work(self, action, message):
        """Run something slow in the background and report how it went."""
        def progress(text, fraction):
            GLib.idle_add(self._show_progress, text, fraction)

        def run():
            try:
                result = message(action(progress))
            except (EzError, OSError) as error:
                result = str(error)
            GLib.idle_add(self._finish, result)

        self._set_busy(True)
        threading.Thread(target=run, daemon=True).start()

    def _show_progress(self, text, fraction):
        self._progress.set_visible(True)
        self._progress.set_text(text if fraction is None else f"{text} {fraction:.0%}")
        self._progress.set_fraction(fraction or 0)

    def _finish(self, message):
        self._progress.set_visible(False)
        self._set_busy(False)
        self._refresh()
        if message:
            self._say(message)

    def _set_busy(self, busy):
        for row in (self._code, self._auto, self._previous):
            row.set_sensitive(not busy)

    def _say(self, message):
        self._toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(message)))


def _not_implemented_group():
    group = Adw.PreferencesGroup(
        title="Not implemented yet",
        description="ezclaude doesn't set these up yet. The app's own Chat and "
                    "Cowork tabs may still show, since the app isn't modified.")
    for feature in features.NOT_IMPLEMENTED:
        row = Adw.ActionRow(title=feature.name, subtitle=feature.summary, sensitive=False)
        row.add_suffix(Gtk.Label(label="Not implemented yet"))
        group.add(row)
    return group


def _button(label, action):
    button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
    button.connect("clicked", lambda _: action())
    return button
