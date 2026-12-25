#!/usr/bin/env bash
set -euo pipefail

VERSION_TAG="${1:-}"
INSTALL_DIR="${2:-"$PWD/AstraAI"}"
REPO="Shvvit/ai-agent"

if [[ -z "$VERSION_TAG" || ! "$VERSION_TAG" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "Usage: $0 <release-tag> [install-directory]" >&2
  exit 2
fi

PYTHON_BIN=""
for candidate in python3.12 python3.13 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    version="$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
    if [[ "$version" == "3.12" || "$version" == "3.13" ]]; then
      PYTHON_BIN="$candidate"
      break
    fi
  fi
done
if [[ -z "$PYTHON_BIN" ]]; then
  echo "Python 3.12 or 3.13 is required." >&2
  exit 1
fi

if command -v shasum >/dev/null 2>&1; then
  sha256_file() { shasum -a 256 "$1" | awk '{print $1}'; }
elif command -v sha256sum >/dev/null 2>&1; then
  sha256_file() { sha256sum "$1" | awk '{print $1}'; }
else
  echo "A SHA-256 utility (shasum or sha256sum) is required." >&2
  exit 1
fi

mkdir -p "$INSTALL_DIR"
INSTALL_DIR="$(cd "$INSTALL_DIR" && pwd)"
venv_dir="$INSTALL_DIR/.venv"
if [[ -e "$venv_dir" ]]; then
  echo "Installation target already contains .venv; refusing to overwrite it." >&2
  exit 1
fi
release_json="$(mktemp)"
checksum_file="$(mktemp)"
venv_created=0
install_complete=0
cleanup() {
  rm -f "$release_json" "$checksum_file"
  if [[ "$venv_created" == "1" && "$install_complete" != "1" ]]; then
    rm -rf -- "$venv_dir"
  fi
}
trap cleanup EXIT

curl --fail --location --silent --show-error --max-time 60 \
  "https://api.github.com/repos/$REPO/releases/tags/$VERSION_TAG" \
  -H "Accept: application/vnd.github+json" -o "$release_json"

asset_json="$("$PYTHON_BIN" - "$release_json" "$VERSION_TAG" <<'PY'
import json, re, sys
from urllib.parse import urlsplit
with open(sys.argv[1], encoding="utf-8") as stream:
    release = json.load(stream)
wheels = [
    asset for asset in release.get("assets", [])
    if re.fullmatch(r"astra_ai-.*-py3-none-any\.whl", asset.get("name", ""))
]
checksums = [asset for asset in release.get("assets", []) if asset.get("name") == "SHA256SUMS"]
if len(wheels) != 1 or len(checksums) != 1:
    raise SystemExit("Release must contain exactly one Astra wheel and SHA256SUMS.")
prefix = f"/Shvvit/ai-agent/releases/download/{sys.argv[2]}/"
for asset in (wheels[0], checksums[0]):
    name = asset.get("name", "")
    url = urlsplit(asset.get("browser_download_url", ""))
    if (url.scheme != "https" or url.hostname != "github.com" or
        url.username is not None or url.password is not None or
        url.query or url.fragment or not url.path.startswith(prefix) or
        url.path[len(prefix):] != name or "/" in name or "\\" in name):
        raise SystemExit("Release asset URL is outside the expected GitHub release.")
print(json.dumps({"wheel": wheels[0], "checksums": checksums[0]}))
PY
)"

wheel_name="$(printf '%s' "$asset_json" | "$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["wheel"]["name"])')"
wheel_url="$(printf '%s' "$asset_json" | "$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["wheel"]["browser_download_url"])')"
checksum_url="$(printf '%s' "$asset_json" | "$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["checksums"]["browser_download_url"])')"
wheel_path="$INSTALL_DIR/$wheel_name"

curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' --max-redirs 5 --max-time 120 "$wheel_url" -o "$wheel_path"
curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' --max-redirs 5 --max-time 120 "$checksum_url" -o "$checksum_file"
test -s "$wheel_path"

expected_hash="$(awk -v file="$wheel_name" '$2 == file || $2 == "*"file {print $1}' "$checksum_file")"
if [[ ! "$expected_hash" =~ ^[0-9a-fA-F]{64}$ ]]; then
  echo "Wheel checksum is missing or invalid." >&2
  exit 1
fi
actual_hash="$(sha256_file "$wheel_path")"
if [[ "$actual_hash" != "$expected_hash" ]]; then
  echo "Wheel SHA-256 verification failed." >&2
  exit 1
fi

venv_created=1
"$PYTHON_BIN" -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install "$wheel_path"
install_complete=1

echo "Astra AI $VERSION_TAG installed in $INSTALL_DIR"
echo "Start it with: $venv_dir/bin/astra"
