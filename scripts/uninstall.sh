#!/usr/bin/env bash
set -euo pipefail

INSTALL_DIR="${1:-"$PWD/AstraAI"}"
if [[ ! -d "$INSTALL_DIR" ]]; then
  echo "Installation directory does not exist: $INSTALL_DIR" >&2
  exit 1
fi
INSTALL_DIR="$(cd "$INSTALL_DIR" && pwd)"
venv_dir="$INSTALL_DIR/.venv"
if [[ ! -d "$venv_dir" ]]; then
  echo "Astra virtual environment not found; no files changed."
  exit 0
fi
printf 'This removes only %s and leaves workspace/data files untouched. Type REMOVE to continue: ' "$venv_dir"
read -r confirmation
if [[ "$confirmation" != "REMOVE" ]]; then
  echo "Cancelled; no files changed."
  exit 0
fi
rm -rf -- "$venv_dir"
echo "Astra virtual environment removed. User data was preserved."
