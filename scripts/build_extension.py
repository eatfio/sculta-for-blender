"""Build and validate the extension with Blender's official packaging command."""

import argparse
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "sculta_blender"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    manifest = tomllib.loads((EXTENSION / "blender_manifest.toml").read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    archive = (args.output / f"sculta-for-blender-v{manifest['version']}.zip").resolve()
    command = [args.blender, "-b", "-noaudio", "--command", "extension"]
    subprocess.run([*command, "build", "--source-dir", str(EXTENSION), "--output-filepath", str(archive)],
                   cwd=ROOT, check=True, timeout=90)
    subprocess.run([*command, "validate", str(archive)], cwd=ROOT, check=True, timeout=90)
    print(archive)


if __name__ == "__main__":
    main()
