"""Anthropic's package repository: find the newest version and download it.

The chain of trust, each step checked before the next one is used:
pinned key -> signed Release file -> package index -> package.
"""

import base64
import hashlib
import platform
import re
import ssl
import subprocess
import tempfile
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from pathlib import Path

from .errors import EzError, NetworkError, VerificationError

BASE = "https://downloads.claude.ai/claude-desktop/apt/stable/"
KEY_FILE = Path(__file__).with_name("anthropic.asc")
# Published at https://code.claude.com/docs/en/desktop-linux
FINGERPRINT = "31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE"

ARCHITECTURES = {"x86_64": "amd64", "aarch64": "arm64"}
SMALL_FILE = 16 * 1024 * 1024
CHUNK = 1024 * 1024
TIMEOUT = 60


@dataclass(frozen=True)
class Package:
    version: str
    path: str
    size: int
    installed_size: int
    sha256: str


def version_key(version):
    """Turn "20.3155.1" into something that sorts correctly."""
    return tuple(int(part) for part in version.split("."))


def latest():
    """Return the newest package for this machine, from a verified index."""
    architecture = ARCHITECTURES.get(platform.machine())
    if not architecture:
        raise EzError(f"There is no build of the app for {platform.machine()}.")

    release = _fetch("dists/stable/Release")
    _check_signature(release, _fetch("dists/stable/Release.gpg"))
    fields = _parse(release.decode())
    _check_age(fields)

    index_path = f"main/binary-{architecture}/Packages"
    index = _fetch(f"dists/stable/{index_path}")
    if hashlib.sha256(index).hexdigest() != _listed_hash(fields, index_path):
        raise VerificationError("The package list does not match its signature.")

    packages = [_package(stanza, architecture)
                for stanza in index.decode().split("\n\n") if stanza.strip()]
    packages = [package for package in packages if package]
    if not packages:
        raise EzError("The repository lists no version for this machine.")
    return max(packages, key=lambda package: version_key(package.version))


def download(package, target, progress):
    """Save the package to `target`, failing unless its hash matches."""
    digest = hashlib.sha256()
    received = 0
    try:
        with _open(package.path) as response, open(target, "wb") as file:
            while chunk := response.read(CHUNK):
                received += len(chunk)
                if received > package.size:
                    raise VerificationError("The download is larger than it should be.")
                digest.update(chunk)
                file.write(chunk)
                progress("Downloading", received / package.size)
    except (HTTPException, ConnectionError, TimeoutError, ssl.SSLError) as error:
        raise NetworkError(f"The download was interrupted: {error}") from error
    if received < package.size:
        raise NetworkError("The download was cut short.")
    if digest.hexdigest() != package.sha256:
        raise VerificationError("The download does not match its signed hash.")


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """Everything comes from one host, so a redirect is treated as an error."""

    def redirect_request(self, *args):
        return None


_opener = urllib.request.build_opener(_NoRedirects)


def _open(path):
    request = urllib.request.Request(BASE + path, headers={"User-Agent": "ezclaude"})
    try:
        return _opener.open(request, timeout=TIMEOUT)
    except OSError as error:
        raise NetworkError(f"Could not reach downloads.claude.ai: {error}") from error


def _fetch(path):
    try:
        with _open(path) as response:
            data = response.read(SMALL_FILE + 1)
    except (OSError, HTTPException) as error:
        raise NetworkError(f"The download was interrupted: {error}") from error
    if len(data) > SMALL_FILE:
        raise VerificationError(f"{path} is larger than it should be.")
    return data


def _check_signature(release, signature):
    # Release.gpg is used rather than InRelease: gpgv rejects the inline
    # signature because it leaves out the last line break of the text.
    with tempfile.TemporaryDirectory() as folder:
        files = {"key": _pinned_key(), "signature": signature, "release": release}
        for name, content in files.items():
            Path(folder, name).write_bytes(content)
        try:
            result = subprocess.run(
                ["gpgv", "--status-fd", "1", "--keyring", f"{folder}/key",
                 f"{folder}/signature", f"{folder}/release"],
                capture_output=True, text=True, errors="replace")
        except FileNotFoundError:
            raise EzError("gpgv is missing. Install it with: "
                          "sudo dnf install /usr/bin/gpgv") from None
    signers = [line.split()[-1] for line in result.stdout.splitlines()
               if line.startswith("[GNUPG:] VALIDSIG ")]
    if result.returncode != 0 or signers != [FINGERPRINT]:
        raise VerificationError("The package list is not signed by Anthropic's key.")


def _pinned_key():
    """gpgv wants the binary form of the key, so undo the text wrapping."""
    body = KEY_FILE.read_text().split("\n\n", 1)[1]
    lines = []
    for line in body.splitlines():
        if line.startswith(("=", "-----END")):
            break
        lines.append(line)
    return base64.b64decode("".join(lines))


def _check_age(fields):
    """An expired list could be an old one replayed to hide an update."""
    try:
        expires = parsedate_to_datetime(fields["Valid-Until"])
    except (KeyError, ValueError):
        raise VerificationError("The package list has no expiry date.") from None
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        raise VerificationError("The package list has expired. "
                                "Check that this computer's clock is right.")


def _parse(stanza):
    fields, name = {}, None
    for line in stanza.splitlines():
        if line.startswith((" ", "\t")):
            if name:
                fields[name] += "\n" + line.strip()
        else:
            name, _, value = line.partition(":")
            fields[name] = value.strip()
    return fields


def _listed_hash(fields, path):
    for line in fields.get("SHA256", "").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == path:
            return parts[0]
    raise VerificationError(f"The signed list does not mention {path}.")


def _package(stanza, architecture):
    """Read one index entry. Anything that isn't a normal release is skipped."""
    fields = _parse(stanza)
    version = fields.get("Version", "")
    path = fields.get("Filename", "")
    if (fields.get("Package") != "claude-desktop"
            or fields.get("Architecture") != architecture
            or not re.fullmatch(r"[0-9]+(\.[0-9]+)+", version)
            or not re.fullmatch(r"pool/[A-Za-z0-9_./+-]+\.deb", path)
            or ".." in path):
        return None
    return Package(version, path, int(fields["Size"]),
                   int(fields.get("Installed-Size", 0)) * 1024,
                   fields["SHA256"].lower())
