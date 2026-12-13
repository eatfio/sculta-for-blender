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
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="sculta-blender-test-") as directory:
        env = {
            **os.environ,
            "BLENDER_USER_RESOURCES": directory,
            "BLENDER_USER_CONFIG": str(Path(directory) / "config"),
            "BLENDER_USER_EXTENSIONS": str(Path(directory) / "extensions"),
            "SCULTA_TEST_DIR": directory,
            "SCULTA_TEST_ZIP": str(args.zip.resolve()),
            "SCULTA_ENGINE": str(args.engine.resolve()),
            "SCULTA_BENCHMARK": str(int(args.benchmark)),
        }
        subprocess.run(
            [args.blender, "-b", "-noaudio", "-t", "2", "--factory-startup", "--python-exit-code", "1",
             "--python", str(ROOT / "tests/blender/headless.py")],
            cwd=ROOT, env=env, check=True, timeout=180,
        )


if __name__ == "__main__":
    main()
