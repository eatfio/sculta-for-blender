"""Opt-in installation of checksum-pinned Linux release artifacts."""

import argparse
import hashlib
import io
import stat
import sys
import tarfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sculta_blender.engine.compatibility import RELEASE_ASSETS, VERSION  # noqa: E402
from sculta_blender.engine.manager import platform_key  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    system, arch = platform_key()
    if system != "linux" or arch not in RELEASE_ASSETS:
        parser.error("Use a source build of the pinned engine on this platform")
    url = (f"https://github.com/wrong-nebula/sculta/releases/download/v{VERSION}/"
           f"forma-server-linux-{arch}-musl.tar.gz")
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = response.read(8 * 1024 * 1024)
    if hashlib.sha256(payload).hexdigest() != RELEASE_ASSETS[arch]:
        parser.error("Official engine archive failed SHA-256 verification")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        member = archive.getmember("forma-server")
        if not member.isfile() or member.size > 12 * 1024 * 1024:
            parser.error("Invalid engine member")
        with archive.extractfile(member) as stream:
            binary = stream.read()
    args.directory.mkdir(parents=True, exist_ok=True)
    path = args.directory / "forma-server"
    with path.open("xb") as stream:
        stream.write(binary)
    path.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
    print(path.resolve())


if __name__ == "__main__":
    main()
