"""Discover and own an optional local Sculta server process."""

import os
import platform
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

from .client import EngineError
from .compatibility import ENGINE_NAMES


def platform_key():
    machine = platform.machine().lower()
    return platform.system().lower(), {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)


def find_engine(configured=""):
    if configured:
        path = Path(configured).expanduser().resolve()
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
        raise EngineError(f"Configured engine is missing or is not executable: {path}")
    for name in ENGINE_NAMES:
        path = shutil.which(name)
        if path:
            return path
    raise EngineError("Sculta engine missing. Set the executable in extension preferences.")


class Manager:
    def __init__(self):
        self.process = None
        self.port = None
        self.logs = tempfile.TemporaryDirectory(prefix="sculta-engine-")
        self.log_path = Path(self.logs.name) / "engine.log"

    @property
    def owned(self):
        return self.process is not None and self.process.poll() is None

    def start(self, executable, port):
        if self.owned:
            raise EngineError("Sculta has already started an engine")
        path = find_engine(executable)
        # Bind only for a quick availability check. The spawned process handles
        # any race between this check and its own bind.
        with socket.socket() as probe:
            if os.name != "nt":
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as error:
                raise EngineError(f"Cannot bind local port {port}: {error}") from error
        try:
            with self.log_path.open("wb") as log:
                self.process = subprocess.Popen(
                    [path, "--bind", f"127.0.0.1:{port}"],
                    cwd=self.logs.name, stdin=subprocess.DEVNULL, stdout=log,
                    stderr=subprocess.STDOUT, close_fds=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except OSError as error:
            raise EngineError(f"Engine startup failed: {error}") from error
        self.port = port

    def stop(self):
        if self.owned:
            self.process.terminate()
            try:
                self.process.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process = None
        self.port = None

    def log_tail(self):
        if not self.log_path.exists():
            return ""
        with self.log_path.open("rb") as stream:
            stream.seek(max(0, self.log_path.stat().st_size - 32768))
            return stream.read().decode("utf-8", errors="replace")

    def close(self):
        self.stop()
        self.logs.cleanup()
