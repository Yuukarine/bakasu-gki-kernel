#!/usr/bin/env bash
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
export PYTHONDONTWRITEBYTECODE=1
python3 tests/test_multi_gki.py

python3 tests/test_pixel_consumers.py

python3 tests/test_page_guard.py
python3 tests/test_oplus_enrollment.py
