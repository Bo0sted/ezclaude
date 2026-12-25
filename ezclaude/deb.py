"""Unpacks a .deb without running any of the scripts inside it."""

import tarfile

from .errors import EzError

MAGIC = b"!<arch>\n"
HEADER = 60


def extract(package, destination):
    """Unpack only the package's usr/ folder into `destination`."""
    with open(package, "rb") as file:
        contents = _data_member(file)
        try:
            with tarfile.open(fileobj=contents, mode="r|*") as archive:
                archive.extractall(destination, filter=_keep)
        except tarfile.TarError as error:
            raise EzError(f"The package could not be unpacked: {error}") from error


def _keep(entry, destination):
    if not entry.name.removeprefix("./").startswith("usr/"):
        return None
    # Refuses paths outside `destination` and drops setuid bits.
    return tarfile.data_filter(entry, destination)


class _Member:
    """One file inside the .deb, readable as a stream."""

    def __init__(self, file, size):
        self._file = file
        self._left = size

    def read(self, count):
        data = self._file.read(min(count, self._left))
        self._left -= len(data)
        return data


def _data_member(file):
    if file.read(len(MAGIC)) != MAGIC:
        raise EzError("The download is not a .deb package.")
    while len(header := file.read(HEADER)) == HEADER:
        name = header[:16].decode("ascii", "replace").strip().rstrip("/")
        size = int(header[48:58])
        if name.startswith("data.tar"):
            return _Member(file, size)
        file.seek(size + size % 2, 1)
    raise EzError("The package has no files in it.")
