#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$DIR/scripts/deploy.py" "$@"
