#!/bin/sh
# Rebuild the figure from the pinned commit in a new folder and compare hashes with this copy.
# Usage: sh reproduce.sh NEW_DIR [BOOK_REPOSITORY]   (needs git, uv, network; about 230 MB)
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
NEW=$1
BOOK=${2:-$(cd "$HERE/../../.." && pwd)}
[ ! -e "$NEW" ] || { echo "$NEW exists; choose a new folder" >&2; exit 1; }
STUDY=$NEW/data/studies/37-opentitan-milestones
mkdir -p "$STUDY" "$NEW/book"
cp "$HERE/collect.py" "$HERE/analyze.py" "$HERE/plot.py" "$STUDY/"
cp -R "$BOOK/book/_python" "$BOOK/book/_styles" "$NEW/book/"
[ ! -d "$BOOK/book/_fonts" ] || cp -R "$BOOK/book/_fonts" "$NEW/book/"
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
RUN="uv run --no-project --python 3.12 --with hjson==3.1.0 --with numpy==2.5.3 --with matplotlib==3.11.1 python"
$RUN "$STUDY/collect.py" "$NEW/opentitan.git"
$RUN "$STUDY/analyze.py" > "$NEW/analyze.log"
$RUN "$STUDY/plot.py"
status=0
for f in $(cd "$HERE" && find derived figure.svg figure.pdf figure.png -type f | sort); do
  if cmp -s "$HERE/$f" "$STUDY/$f"; then echo "same      $f"; else echo "DIFFERENT $f"; status=1; fi
done
exit $status
