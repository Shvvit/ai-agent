#!/usr/bin/env bash
set -euo pipefail
VERSION_TAG="\${1:-}"
INSTALL_DIR="\${2:-"$PWD/AstraAI"}"
REPO="Shvvit/ai-agent"
if [[ -z "$VERSION_TAG" || ! "$VERSION_TAG" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "Usage: $0 <release-tag> [install-directory]" >&2
  exit 2
fi
PYTHON_BIN=""
for candidate in python3.12 python3.13 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    version="$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
    if [[ "$version" == "3.12" || "$version" == "3.13" ]]; then PYTHON_BIN="$candidate"; break; fi
  fi
done
if [[ -z "$PYTHON_BIN" ]]; then echo "Python 3.12 or 3.13 is required." >&2; exit 1; fi
mkdir -p "$INSTALL_DIR"
INSTALL_DIR="$(cd "$INSTALL_DIR" && pwd)"
release_json="$(mktemp)"
checksum_file="$(mktemp)"
trap 'rm -f "$release_json" "$checksum_file"' EXIT
curl --fail --silent --show-error "https://api.github.com/repos/$REPO/releases/tags/$VERSION_TAG" -H "Accept: application/vnd.github+json" -o "$release_json"
asset_json="$("$PYTHON_BIN" - "$release_json" <<'PY'
import json, re, sys
with open(sys.argv[1], encoding="utf-8") as stream: release = json.load(stream)
wheels = [a for a in release.get("assets", []) if re.fullmatch(r"astra_ai-.*-py3-none-any\.whl", a.get("name", ""))]
checksums = [a for a in release.get("assets", []) if a.get("name") == "SHA256SUMS"]
if len(wheels) != 1 or len(checksums) != 1: raise SystemExit("Release must contain exactly one Astra wheel and SHA256SUMS.")
print(json.dumps({"wheel": wheels[0], "checksums": checksums[0]}))
PY
)"
wheel_name="$(printf '%s' "$asset_json" | "$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["wheel"]["name"])')"
wheel_url="$(printf '%s' "$asset_json" | "$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["wheel"]["browser_download_url"])')"
checksum_url="$(printf '%s' "$asset_json" | "$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["checksums"]["browser_download_url"])')"
wheel_path="$INSTALL_DIR/$wheel_name"
curl --fail --location --silent --show-error "$wheel_url" -o "$wheel_path"
curl --fail --location --silent --show-error "$checksum_url" -o "$checksum_file"
test -s "$wheel_path"
expected_hash="$(awk -v file="$wheel_name" '$2 == file || $2 == "*"file {print $1}' "$checksum_file")"
if [[ ! "$expected_hash" =~ ^[0-9a-fA-F]{64}$ ]]; then echo "Wheel checksum is missing or invalid." >&2; exit 1; fi
actual_hash="$(sha256sum "$wheel_path" | awk '{print $1}')"
if [[ "$actual_hash" != "$expected_hash" ]]; then echo "Wheel SHA-256 verification failed." >&2; exit 1; fi
"$PYTHON_BIN" -m venv "$INSTALL_DIR/.venv"
"$INSTALL_DIR/.venv/bin/python" -m pip install --upgrade pip
"$INSTALL_DIR/.venv/bin/python" -m pip install "$wheel_path"
echo "Astra AI $VERSION_TAG installed in $INSTALL_DIR"
echo "Start it with: $INSTALL_DIR/.venv/bin/astra"
