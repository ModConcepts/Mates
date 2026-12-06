#!/usr/bin/env bash
# Build Mates.
#   ./build.sh            # MPC plugin folder (Akai's MPC Plugin SDK): parameters, skin, arm32 + arm64, validation
#   ./build.sh skin       # only the parameters and the skin (skins/), then previews in build/previews/
#   ./build.sh preview    # PNG previews of the skin's pages (extra key=value args set parameters)
#   ./build.sh test       # the SDK host simulator at block sizes 32, 128 and 512
#
# This folder is the SDK project (plugin.json, src/Mates.cpp and src/plaits_*.cpp and src/palette_*.cpp).
# gen_params.py writes the parameter table; design/build_skin.py draws the skin into skins/,
# which the SDK copies into the plugin folder as it is. Extra arguments for the SDK's
# build.py (for example --toolchain gcc) can be given in MATES_BUILD_ARGS.
# (Mates is MPC-only.)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
MPC_SDK="${MPC_SDK:-$HOME/Documents/mpc-plugin-builder-sdk-main}"
need_sdk() {
  if [ ! -f "$MPC_SDK/tools/build.py" ]; then
    echo "Akai's MPC Plugin SDK not found at $MPC_SDK. Set MPC_SDK to where it is." >&2
    exit 1
  fi
}

want="${1:-all}"
[ $# -gt 0 ] && shift

build_skin() {
  python3 "$ROOT/gen_params.py"
  python3 "$ROOT/design/build_skin.py"
}

preview() {
  python3 "$ROOT/design/preview_skin.py" "$ROOT/build/previews" "$@"
}

build_mpc() {
  need_sdk
  build_skin
  # shellcheck disable=SC2086
  python3 "$MPC_SDK/tools/build.py" "$ROOT" ${MATES_BUILD_ARGS:-}
}

test_mpc() {
  need_sdk
  local sim="$MPC_SDK/.sdk-tools/host_sim"
  local lib="$ROOT/build/native/mates.dylib"
  [ -f "$lib" ] || lib="$ROOT/build/native/mates.so"
  if [ ! -x "$sim" ] || [ ! -f "$lib" ]; then
    echo "build.sh: run ./build.sh first (it builds the host simulator and the native library)." >&2
    exit 1
  fi
  local block
  for block in 32 128 512; do
    echo "== host_sim, block $block"
    "$sim" "$lib" test --notes 48,55,60,64 --seconds 6 --block "$block" --wav "$ROOT/build/test-$block.wav"
  done
}

case "$want" in
  all|mpc) build_mpc ;;
  skin) build_skin; preview ;;
  preview) preview "$@" ;;
  test) test_mpc ;;
  *) echo "usage: ./build.sh [mpc|skin|preview|test]" >&2; exit 1 ;;
esac
