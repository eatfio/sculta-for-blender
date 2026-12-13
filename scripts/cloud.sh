#!/usr/bin/env bash
# Setup needs network access. The check phase uses only local tools and loopback.
set -euo pipefail
cd "$(dirname "$0")/.."
tools="${SCULTA_TOOLS:-${XDG_CACHE_HOME:-$HOME/.cache}/sculta-for-blender}"
python="$tools/venv/bin/python"
export TIKTOKEN_CACHE_DIR="$tools/tokenizer"
export SCULTA_ENGINE="${SCULTA_ENGINE:-$tools/engine-0.4.6/forma-server}"
export BLENDER_BIN="${BLENDER_BIN:-$tools/blender-5.3/blender}"

libdir="$tools/libs/usr/lib/$(uname -m)-linux-gnu"
export LD_LIBRARY_PATH="$libdir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

case "${1:-}" in
  setup)
    python3 -m venv "$tools/venv"
    "$python" -m pip install pytest==8.4.2 ruff==0.14.10 tiktoken==0.12.0
    "$python" -c 'import tiktoken; tiktoken.get_encoding("o200k_base")'
    if [[ ! -x "$SCULTA_ENGINE" ]]; then
      "$python" scripts/setup_engine.py --directory "$tools/engine-0.4.6"
    fi
    if ! ldconfig -p | grep 'libSM.so.6' > /dev/null && [[ ! -e "$libdir/libSM.so.6" ]]; then
      (
        cd "$tools"
        apt-get download libsm6 libice6
        for file in libsm6_*.deb libice6_*.deb; do
          dpkg-deb -x "$file" libs
        done
      )
    fi
    if [[ ! -x "$BLENDER_BIN" ]]; then
      "$python" scripts/setup_blender.py --version 5.3 --directory "$tools/blender-5.3"
      ln -sfn "$tools"/blender-5.3/blender-*/blender "$tools/blender-5.3/blender"
    fi
    test -x "$SCULTA_ENGINE"
    "$BLENDER_BIN" --version
    ;;
  check)
    "$python" scripts/acceptance.py
    ;;
  *)
    echo 'Usage: bash scripts/cloud.sh setup|check' >&2
    exit 2
    ;;
esac
