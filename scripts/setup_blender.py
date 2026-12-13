"""Download a matching official Blender stable build and verify its SHA-256."""

import argparse
import hashlib
import platform
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

INDEX = "https://builder.blender.org/download/daily/"
CDN = "cdn.builder.blender.org"
ARCHIVES = {
    ("Linux", "x86_64"): ("linux.x86_64", ".tar.xz"),
    ("Linux", "aarch64"): ("linux.arm64", ".tar.xz"),
    ("Windows", "x86_64"): ("windows.amd64", ".zip"),
    ("Windows", "aarch64"): ("windows.arm64", ".zip"),
    ("Darwin", "aarch64"): ("darwin.arm64", ".dmg"),
}


class Builds(HTMLParser):
    def __init__(self, expression):
        super().__init__()
        self.expression = expression
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        link = dict(attrs).get("href", "")
        url = urlparse(link)
        if url.scheme != "https" or url.netloc != CDN or not url.path.startswith("/download/daily/"):
            return
        match = self.expression.fullmatch(url.path.rsplit("/", 1)[-1])
        if match:
            self.links[(int(match["patch"]), match["build"])] = link


def fetch(url, timeout=90):
    response = urllib.request.urlopen(url, timeout=timeout)
    if urlparse(response.url).netloc not in {CDN, "builder.blender.org"}:
        response.close()
        raise ValueError("Unexpected Blender download redirect")
    return response


def verify(url, path):
    with fetch(url + ".sha256") as response:
        checksum = response.read(2048).decode("ascii").split()[0].lower()
    if not re.fullmatch(r"[a-f0-9]{64}", checksum):
        raise ValueError("Invalid official Blender checksum")
    digest = hashlib.sha256()
    with fetch(url) as response, path.open("wb") as stream:
        while block := response.read(1024 * 1024):
            stream.write(block)
            digest.update(block)
    if digest.hexdigest() != checksum:
        raise ValueError("Blender archive failed SHA-256 verification")
    print(f"Verified SHA-256 {checksum}")


def extract(path, suffix, destination):
    if suffix == ".tar.xz":
        with tarfile.open(path) as archive:
            archive.extractall(destination, filter="data")
        return next(destination.glob("blender-*/blender"))
    if suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                member = Path(name)
                if member.is_absolute() or ".." in member.parts or member.drive:
                    raise ValueError("Unsafe path in Blender archive")
            archive.extractall(destination)
        return next(destination.glob("blender-*/blender.exe"))
    with tempfile.TemporaryDirectory() as mount:
        command = ["hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, str(path)]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        try:
            app = next(Path(mount).glob("*.app"))
            shutil.copytree(app, destination / app.name, symlinks=True)
        finally:
            subprocess.run(["hdiutil", "detach", mount], check=True, stdout=subprocess.DEVNULL)
    folder = destination / app.name / "Contents" / "MacOS"
    return next(binary for binary in (folder / "Blender", folder / "blender") if binary.is_file())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, choices=["5.2", "5.3"])
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    machine = platform.machine().lower()
    arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    key = platform.system(), arch
    if key not in ARCHIVES:
        parser.error(f"No Blender archive configured for {key}")
    spec, suffix = ARCHIVES[key]
    expression = (rf"blender-{re.escape(args.version)}\.(?P<patch>\d+)-stable\+"
                  rf"(?P<build>v\d+\.[0-9a-f]+)-{re.escape(spec)}-release{re.escape(suffix)}")
    builds = Builds(re.compile(expression))
    with fetch(INDEX) as response:
        builds.feed(response.read().decode("utf-8"))
    if not builds.links:
        parser.error(f"No official stable Blender {args.version} build found for {key}")
    url = builds.links[max(builds.links)]
    print(url)
    destination = args.directory.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / f"blender{suffix}"
        verify(url, path)
        executable = extract(path, suffix, destination)
    if not executable.is_file() or (platform.system() != "Windows" and not executable.stat().st_mode & stat.S_IXUSR):
        parser.error(f"Blender executable unavailable at {executable}")
    version = subprocess.run([str(executable), "--version"], check=True, capture_output=True, text=True)
    first_line = version.stdout.splitlines()[0]
    if not first_line.startswith(f"Blender {args.version}."):
        parser.error(f"Unexpected Blender version: {first_line}")
    if args.github_output:
        with args.github_output.open("a", encoding="utf-8") as output:
            output.write(f"executable={executable}\n")
    print(first_line)
    print(executable)


if __name__ == "__main__":
    main()
