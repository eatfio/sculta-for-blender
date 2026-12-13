"""Run functional tests in an isolated Blender profile."""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", required=True)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--zip", type=Path, default=ROOT / "dist/sculta-for-blender-v0.1.0.zip")
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--window", action="store_true", help="Run the real event loop inside Xvfb")
    args = parser.parse_args()
    if args.window and not args.evidence:
        parser.error("--window requires --evidence")
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sculta-blender-test-") as directory:
        env = {
            **os.environ,
            "BLENDER_USER_RESOURCES": directory,
            "BLENDER_USER_CONFIG": str(Path(directory) / "config"),
            "BLENDER_USER_EXTENSIONS": str(Path(directory) / "extensions"),
            "SCULTA_EVIDENCE": str(args.evidence.resolve()) if args.evidence else "",
            "SCULTA_TEST_DIR": directory,
            "SCULTA_TEST_ZIP": str(args.zip.resolve()),
            "SCULTA_ENGINE": str(args.engine.resolve()),
            "SCULTA_BENCHMARK": str(int(args.benchmark)),
        }
        script = "window.py" if args.window else "headless.py"
        command = [args.blender, "-b"]
        if args.window:
            command = ["xvfb-run", "-a", "-s", "-screen 0 1280x960x24", args.blender,
                       "--gpu-backend", "opengl", "-p", "0", "0", "1280", "960"]
            env["LIBGL_ALWAYS_SOFTWARE"] = "1"
        subprocess.run(
            [*command, "-noaudio", "-t", "2", "--factory-startup", "--python-exit-code", "1",
             "--python", str(ROOT / "tests/blender" / script)],
            cwd=ROOT, env=env, check=True, timeout=300,
        )


if __name__ == "__main__":
    main()
