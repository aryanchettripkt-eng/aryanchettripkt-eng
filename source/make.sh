#!/bin/sh
# Rebuild the banner from the artwork: sh make.sh <python with opencv, numpy, pillow> <scratch folder>
set -e; d=$(dirname "$0"); rm -rf "$2/cut" "$2/all"; mkdir -p "$2/cut"
"$1" -B "$d/cut.py" "$2/cut" >/dev/null; "$1" -B "$d/cat.py" "$2/cut"; cp -r "$2/cut" "$2/all"; "$1" -B "$d/live.py" "$2/all" >/dev/null
"$1" -B "$d/build.py" "$2/all" "$2/full.svg"; "$1" -B "$d/tiles.py" "$2/all" "$2/full.svg" "$d/.."; "$1" -B "$d/../update.py"
