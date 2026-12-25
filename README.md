# EzClaude

Installs the Claude desktop app on Fedora and keeps it updated. The app is only
published for Debian and Ubuntu, so this takes the official package, checks it,
and sets it up in your home folder.

- Downloads only from `downloads.claude.ai`. No COPR, no third-party repository.
- Never runs as root, and never runs the scripts inside the package.
- Checks for a new version once a day.
- Keeps the version before the current one, so you can go back.

This is an unofficial project, and the app itself isn't supported on Fedora by
its makers.

## Install

```bash
git clone https://github.com/Bo0sted/ezclaude.git
cd ezclaude
./install.sh
```

Then open **EzClaude** from the app menu and press Install, or run
`ezclaude install`. If Fedora is missing something the app needs, EzClaude shows
the one `sudo dnf install` command to run.

## Commands

| Command | What it does |
|---|---|
| `ezclaude` | Opens the window |
| `ezclaude install` | Installs the newest version |
| `ezclaude update` | Updates if there is a newer version |
| `ezclaude rollback` | Goes back one version and skips the newer one |
| `ezclaude status` | Shows what is installed |
| `ezclaude auto on` / `off` | Turns the daily update on or off |
| `ezclaude uninstall` | Removes the app and keeps your settings |
| `ezclaude uninstall --all` | Removes EzClaude itself too |

An update never closes the app. Restart it to use the new version.

## What is set up

| Feature | State |
|---|---|
| Code | Works |
| Chat | Not implemented yet |
| Cowork | Not implemented yet |
| Terminal CLI | Not implemented yet |

EzClaude doesn't modify the app, so its Chat and Cowork tabs may still show.

## How a download is checked

Each step has to pass before the next one starts, and nothing is unpacked until
all of them have:

1. The signing key is in this repository, and its fingerprint is pinned in
   `ezclaude/repo.py`: `31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE`. Compare it
   with the [official install page](https://code.claude.com/docs/en/desktop-linux).
2. The repository's `Release` file must be signed by that key and not expired.
3. The package list must match the hash in the `Release` file.
4. The package must match the size and hash in the package list.

An older version is never installed over a newer one.

## Files

| Place | What is there |
|---|---|
| `~/.local/share/ezclaude` | EzClaude and the installed versions |
| `~/.local/bin` | The `ezclaude` and `claude-desktop` commands |
| `~/.local/share/applications` | The two app menu entries |
| `~/.config/systemd/user` | The daily update |

To see what the daily update did: `journalctl --user -u ezclaude-update`

To update EzClaude itself, run `git pull` and then `./install.sh` again.
