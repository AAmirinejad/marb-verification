#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python_bin="${MARB_PYTHON:-python3.12}"
if ! command -v "$python_bin" >/dev/null 2>&1; then
    printf 'Install Python 3.12 with venv support or set MARB_PYTHON to its executable.\n' >&2
    exit 1
fi

"$python_bin" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
printf '\nActivate from the repository root with: source .venv/bin/activate\n'
