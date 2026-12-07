#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PREFIX="${CDIG_PREFIX:-$HOME/.local/gnuradio-ieee80211}"
SRC_DIR="${CDIG_SRC_DIR:-$HOME/.local/src/gnuradio-ieee80211}"
JOBS="${JOBS:-$(nproc)}"
BRANCH="${BRANCH:-maint-3.10}"
GR_FOO_COMMIT="${GR_FOO_COMMIT:-4c2a471b0453b9dca669b2d9dfcbfba6278741d7}"
GR_IEEE802_11_COMMIT="${GR_IEEE802_11_COMMIT:-ad0598e4a874f4b8e1f391a1e0323e80df2b34ff}"
GR_FOO_PATCH="${GR_FOO_PATCH:-$ROOT/environment/patches/gr-foo-radiotap.patch}"
GR_IEEE802_11_PATCH="${GR_IEEE802_11_PATCH:-$ROOT/environment/patches/gr-ieee802-11-timestamps.patch}"
ENV_FILE="$ROOT/environment/env.sh"
FISH_ENV_FILE="$ROOT/environment/env.fish"
BUILD=1
VALIDATE=1

NIX_SHELL_PKGS="${CDIG_NIX_SHELL_PKGS:-gnuradio cmake pkg-config swig boost spdlog gmp volk python3Packages.pybind11}"

while (($#)); do
  case "$1" in
    --no-build) BUILD=0 ;;
    --rebuild) BUILD=1 ;;
    --no-validate) VALIDATE=0 ;;
    -h|--help)
      printf 'Usage: %s [--no-build] [--rebuild] [--no-validate]\n' "$0"
      exit 0
      ;;
    *)
      printf 'Unknown argument: %s\n' "$1" >&2
      exit 2
      ;;
  esac
  shift
done

for cmd in nix git grcc gnuradio-config-info; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    printf 'Missing required command: %s\n' "$cmd" >&2
    exit 1
  fi
done

GRCC_REAL="$(readlink -f "$(command -v grcc)")"
GRCC_DIR="$(dirname "$GRCC_REAL")"
if [[ ! -f "$GRCC_DIR/.grcc-wrapped" ]]; then
  printf 'Could not find GNU Radio wrapper next to grcc: %s\n' "$GRCC_DIR" >&2
  exit 1
fi
PYTHON_BIN="${PYTHON_BIN:-$(sed -n '1s/^#!//p' "$GRCC_DIR/.grcc-wrapped")}"
if [[ ! -x "$PYTHON_BIN" ]]; then
  printf 'Could not resolve GNU Radio Python executable: %s\n' "$PYTHON_BIN" >&2
  exit 1
fi
GRC_BIN="${GRC_BIN:-$(readlink -f "$(command -v gnuradio-companion)")}"

GR_VERSION="$(gnuradio-config-info --version)"
case "$GR_VERSION" in
  3.10.*) ;;
  *)
    printf 'Expected GNU Radio 3.10.x, found %s\n' "$GR_VERSION" >&2
    exit 1
    ;;
esac

nix_out() {
  nix eval --raw "nixpkgs#$1.outPath"
}

SPDLOG_DIR="$(nix_out spdlog)"
FMT_DIR="$(nix_out fmt)"
GMP_DIR="$(nix_out gmp)"
VOLK_DIR="$(nix_out volk)"

clone_or_update() {
  local repo_url="$1"
  local repo_branch="$2"
  local repo_commit="$3"
  local repo_dir="$4"

  if [[ ! -d "$repo_dir/.git" ]]; then
    mkdir -p "$(dirname "$repo_dir")"
    git clone --branch "$repo_branch" "$repo_url" "$repo_dir"
  fi

  if ! git -C "$repo_dir" cat-file -e "$repo_commit^{commit}" 2>/dev/null; then
    git -C "$repo_dir" fetch --tags origin "$repo_branch"
  fi
  git -C "$repo_dir" checkout --quiet "$repo_commit"
}

PATCH_APPLIED=0

apply_patch() {
  local repo_dir="$1"
  local patch_file="$2"

  [[ -f "$patch_file" ]] || return 0

  if git -C "$repo_dir" apply --reverse --check "$patch_file" >/dev/null 2>&1; then
    return 0
  fi
  if ! git -C "$repo_dir" apply --check "$patch_file" >/dev/null 2>&1; then
    printf 'Existing changes in %s do not match %s; restoring tracked files\n' \
      "$repo_dir" "$patch_file" >&2
    git -C "$repo_dir" checkout -- .
    if ! git -C "$repo_dir" apply --check "$patch_file" >/dev/null 2>&1; then
      printf 'Patch does not apply cleanly to %s:\n  %s\n' \
        "$repo_dir" "$patch_file" >&2
      printf 'The pinned commit may have changed; update the patch.\n' >&2
      exit 1
    fi
  fi
  git -C "$repo_dir" apply "$patch_file"
  PATCH_APPLIED=1
}

build_oot() {
  local module_name="$1"
  local module_dir="$2"
  local force="${3:-0}"

  if [[ "$BUILD" -eq 0 && "$force" -eq 0 && -f "$PREFIX/lib/libgnuradio-$module_name.so" ]]; then
    return
  fi
  if [[ "$BUILD" -eq 0 && "$force" -eq 0 ]]; then
    printf 'Missing %s; rerun without --no-build\n' "$module_name" >&2
    exit 1
  fi

  printf 'Building %s at %s\n' "$module_name" "$module_dir"
  nix-shell -p $NIX_SHELL_PKGS --run "
    cmake -S '$module_dir' -B '$module_dir/build' \
      -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX='$PREFIX' \
      -DPYTHON_EXECUTABLE='$PYTHON_BIN' &&
    cmake --build '$module_dir/build' --parallel '$JOBS' &&
    cmake --install '$module_dir/build'
  "
}

if [[ "$BUILD" -eq 1 ]]; then
  clone_or_update https://github.com/bastibl/gr-foo.git "$BRANCH" "$GR_FOO_COMMIT" "$SRC_DIR/gr-foo"
  clone_or_update https://github.com/bastibl/gr-ieee802-11.git "$BRANCH" "$GR_IEEE802_11_COMMIT" "$SRC_DIR/gr-ieee802-11"
fi

FOO_PATCH_APPLIED=0
if [[ -d "$SRC_DIR/gr-foo/.git" ]]; then
  apply_patch "$SRC_DIR/gr-foo" "$GR_FOO_PATCH"
  FOO_PATCH_APPLIED="$PATCH_APPLIED"
elif [[ -f "$GR_FOO_PATCH" ]]; then
  printf 'Warning: %s missing; cannot apply %s (rerun without --no-build)\n' \
    "$SRC_DIR/gr-foo" "$GR_FOO_PATCH" >&2
fi

PATCH_APPLIED=0
IEEE802_11_PATCH_APPLIED=0
if [[ -d "$SRC_DIR/gr-ieee802-11/.git" ]]; then
  apply_patch "$SRC_DIR/gr-ieee802-11" "$GR_IEEE802_11_PATCH"
  IEEE802_11_PATCH_APPLIED="$PATCH_APPLIED"
elif [[ -f "$GR_IEEE802_11_PATCH" ]]; then
  printf 'Warning: %s missing; cannot apply %s (rerun without --no-build)\n' \
    "$SRC_DIR/gr-ieee802-11" "$GR_IEEE802_11_PATCH" >&2
fi

FOO_FORCE=0
IEEE802_11_FORCE=0
if [[ "$BUILD" -eq 0 && "$FOO_PATCH_APPLIED" -eq 1 ]]; then
  printf 'Radiotap patch was applied; rebuilding gr-foo\n'
  FOO_FORCE=1
fi
if [[ "$BUILD" -eq 0 && "$IEEE802_11_PATCH_APPLIED" -eq 1 ]]; then
  printf 'Timestamp patch was applied; rebuilding gr-ieee802-11\n'
  IEEE802_11_FORCE=1
fi

build_oot foo "$SRC_DIR/gr-foo" "$FOO_FORCE"
build_oot ieee802_11 "$SRC_DIR/gr-ieee802-11" "$IEEE802_11_FORCE"

PY_PATHS=""
FISH_PY_PATHS=()
while IFS= read -r py_dir; do
  PY_PATHS="${PY_PATHS}${py_dir}:"
  FISH_PY_PATHS+=("$py_dir")
done < <(find "$PREFIX/lib" -maxdepth 3 -type d \( -name site-packages -o -name dist-packages \) 2>/dev/null | sort)

if [[ -z "$PY_PATHS" ]]; then
  printf 'No Python site-packages found under %s\n' "$PREFIX" >&2
  exit 1
fi

RUNTIME_LIB_DIRS=(
  "$PREFIX/lib"
  "$SPDLOG_DIR/lib"
  "$FMT_DIR/lib"
  "$GMP_DIR/lib"
  "$VOLK_DIR/lib"
)
LD_PATH="$(IFS=:; printf '%s' "${RUNTIME_LIB_DIRS[*]}")"
GRC_PATH="$PREFIX/share/gnuradio/grc/blocks:$PREFIX/share/grc/blocks"

cat > "$ENV_FILE" <<EOF
# Generated by environment/setup.sh. Do not edit by hand.
export CDIG_ROOT="$ROOT"
export PYTHON_BIN="$PYTHON_BIN"
export GRC_BIN="$GRC_BIN"
export GNURADIO_80211_PREFIX="$PREFIX"
python3() { "$PYTHON_BIN" "\$@"; }
python() { "$PYTHON_BIN" "\$@"; }
gnuradio-companion() { "$GRC_BIN" "\$@"; }
export CMAKE_PREFIX_PATH="$PREFIX\${CMAKE_PREFIX_PATH:+:\$CMAKE_PREFIX_PATH}"
export LD_LIBRARY_PATH="$LD_PATH\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig\${PKG_CONFIG_PATH:+:\$PKG_CONFIG_PATH}"
export GRC_BLOCKS_PATH="$GRC_PATH\${GRC_BLOCKS_PATH:+:\$GRC_BLOCKS_PATH}"
export PYTHONPATH="$PY_PATHS\${PYTHONPATH:+:\$PYTHONPATH}"
EOF

{
  printf '# Generated by environment/setup.sh. Do not edit by hand.\n'
  printf 'set -gx CDIG_ROOT "%s"\n' "$ROOT"
  printf 'set -gx PYTHON_BIN "%s"\n' "$PYTHON_BIN"
  printf 'set -gx GRC_BIN "%s"\n' "$GRC_BIN"
  printf 'set -gx GNURADIO_80211_PREFIX "%s"\n' "$PREFIX"
  printf 'function python3\n    "%s" $argv\nend\n' "$PYTHON_BIN"
  printf 'function python\n    "%s" $argv\nend\n' "$PYTHON_BIN"
  printf 'function gnuradio-companion\n    "%s" $argv\nend\n' "$GRC_BIN"
  printf 'set -gx CMAKE_PREFIX_PATH "%s" $CMAKE_PREFIX_PATH\n' "$PREFIX"
  printf 'set -gx LD_LIBRARY_PATH'
  for lib_dir in "${RUNTIME_LIB_DIRS[@]}"; do printf ' "%s"' "$lib_dir"; done
  printf ' $LD_LIBRARY_PATH\n'
  printf 'set -gx PKG_CONFIG_PATH "%s" $PKG_CONFIG_PATH\n' "$PREFIX/lib/pkgconfig"
  printf 'set -gx GRC_BLOCKS_PATH "%s" "%s" $GRC_BLOCKS_PATH\n' \
    "$PREFIX/share/gnuradio/grc/blocks" "$PREFIX/share/grc/blocks"
  printf 'set -gx PYTHONPATH'
  for py_dir in "${FISH_PY_PATHS[@]}"; do printf ' "%s"' "$py_dir"; done
  printf ' $PYTHONPATH\n'
} > "$FISH_ENV_FILE"

printf 'Wrote %s\nWrote %s\n' "$ENV_FILE" "$FISH_ENV_FILE"

if [[ "$VALIDATE" -eq 1 ]]; then
  env \
    PYTHON_BIN="$PYTHON_BIN" \
    LD_LIBRARY_PATH="$LD_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
    PYTHONPATH="$PY_PATHS${PYTHONPATH:+:$PYTHONPATH}" \
    GRC_BLOCKS_PATH="$GRC_PATH${GRC_BLOCKS_PATH:+:$GRC_BLOCKS_PATH}" \
    "$PYTHON_BIN" - <<'PY'
from gnuradio import iio
import foo
import ieee802_11

print("iio_ok")
print("foo_ok")
print("ieee802_11_ok")
PY
fi

printf 'Launch GRC with: bash scripts/run_grc.sh\n'
printf 'Fish users: source environment/env.fish\n'
printf 'setup_ok\n'
