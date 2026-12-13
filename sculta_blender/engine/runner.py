"""Keep a local Python worker alive and exchange files through a private directory."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic

from .client import EngineError


def python_executable(*resource_dirs):
    # sys.prefix points at Blender's Python in official archives. The
    # versioned LOCAL resource path is useful for relocatable installs.
    major, minor = sys.version_info[:2]
    locations = [Path(sys.prefix), *(Path(directory) / "python" for directory in resource_dirs if directory)]
    for python in locations:
        for path in (python / "bin" / f"python{major}.{minor}", python / "bin" / "python.exe",
                     python / "bin" / "python3", python / "python.exe"):
            if path.is_file():
                return str(path)
    raise EngineError("Bundled Blender Python not found")


class Runner:
    """One outstanding request per process. Closing stdin ends an idle worker."""

    def __init__(self, executable):
        self.executable = executable
        self.temp = None
        self.process = None
        self.log_path = None

    def _ensure_running(self):
        if self.process is not None and self.process.poll() is None:
            return
        self.close()
        self.temp = tempfile.TemporaryDirectory(prefix="sculta-worker-")
        output = Path(self.temp.name)
        self.log_path = output / "stderr.log"
        # Isolated mode ignores user packages and PYTHONPATH. Import only
        # from the installed extension's own parent directory.
        bootstrap = (
            "import runpy,sys;"
            "sys.path.insert(0,sys.argv.pop(1));"
            "runpy.run_module(sys.argv.pop(1),run_name='__main__')"
        )
        package = Path(__file__).resolve().parents[1]
        try:
            with self.log_path.open("wb") as error_log:
                self.process = subprocess.Popen(
                    [self.executable, "-I", "-B", "-c", bootstrap,
                     str(package.parent), f"{package.name}.engine.worker", str(output)],
                    cwd=output, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                    stderr=error_log, close_fds=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except (OSError, ValueError):
            self.close()
            raise

    def submit(self, payload, lifetime=35):
        self._ensure_running()
        directory = Path(self.temp.name) / "work"
        directory.mkdir()
        try:
            (directory / "job.json").write_text(json.dumps(payload), encoding="utf-8")
            self.process.stdin.write(b"\n")
            self.process.stdin.flush()
        except (OSError, ValueError):
            self.close()
            raise
        return Job(self, directory, lifetime)

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait()
            self.process.stdin.close()
            self.process = None
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None


class Job:
    def __init__(self, runner, directory, lifetime):
        self.runner = runner
        self.directory = directory
        self.deadline = monotonic() + lifetime
        self.finished = False

    def poll(self):
        result_path = self.directory / "result.json"
        if result_path.is_file():
            self.finished = True
            result = json.loads(result_path.read_bytes())
            if "error" in result:
                raise EngineError(result["error"])
            return result["data"]
        code = self.runner.process.poll()
        if code is not None:
            with self.runner.log_path.open("rb") as stream:
                detail = stream.read(4096).decode("utf-8", "replace").strip()
            raise EngineError(f"Sculta helper exited with status {code}. {detail[-800:]}")
        if monotonic() > self.deadline:
            raise EngineError("Sculta helper exceeded the time limit")
        return None

    def close(self):
        if self.finished:
            shutil.rmtree(self.directory)
        else:
            self.runner.close()
