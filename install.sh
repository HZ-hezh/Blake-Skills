#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)' >/dev/null 2>&1; then
    exec "$py" "$HERE/tools/install.py" "$@"
  fi
done
printf '%s\n' 'Python 3.9+ is required. Install it yourself or extract the verified skill ZIP manually. No runtime was installed.' >&2
exit 1
