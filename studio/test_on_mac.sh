#!/bin/bash
# Sibling Story Studio: Mac test run for the three Christmas episodes.
# Prereqs on the Mac: Python 3.10+, Pillow, FFmpeg, and the local Kokoro
# server running on 127.0.0.1:8880 (same setup as the Elge trial reel
# factory) so Adam can narrate. Run from the repo root:
#   bash studio/test_on_mac.sh
# Add --silent to skip Adam and only render silent previews.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m unittest discover -s studio/tests

for ep in grinch santa elsa-anna; do
  echo "== $ep"
  python3 studio/engine/produce.py prepare "studio/episodes/$ep.json" --out "studio/build/$ep"
  if [[ "${1:-}" == "--silent" ]]; then
    python3 studio/engine/produce.py render "studio/episodes/$ep.json" --out "studio/build/$ep" --preview 20
  else
    python3 studio/engine/narrator.py "studio/episodes/$ep.json" --out "studio/build/$ep"
    python3 studio/engine/produce.py render "studio/build/$ep/episode-retimed.json" \
      --out "studio/build/$ep" --audio "studio/build/$ep/adam-narration.wav"
  fi
done

echo
echo "Done. Opening the renders:"
if [[ "${1:-}" == "--silent" ]]; then
  open studio/build/grinch/preview.mp4 studio/build/santa/preview.mp4 studio/build/elsa-anna/preview.mp4
else
  open studio/build/grinch/animatic.mp4 studio/build/santa/animatic.mp4 studio/build/elsa-anna/animatic.mp4
fi
