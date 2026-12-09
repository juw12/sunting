#!/bin/bash
# Opens Sunting in the browser on a Mac. Close this window to stop it.
# Run by automation on GitHub's Macs, not yet by a person (see README, Five versions). Needs Python 3.10+ and ffmpeg (brew install ffmpeg-full).
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Get it from python.org, then open this file again."
  read -r -p "Press Return to close."
  exit 1
fi
python3 -c "import cv2, faster_whisper" >/dev/null 2>&1 || python3 -m pip install --user -r requirements.txt
python3 -m sunting serve || read -r -p "Sunting stopped with an error. Press Return to close."
