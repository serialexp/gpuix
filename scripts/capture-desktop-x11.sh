#!/usr/bin/env bash
set -euo pipefail

# Limit capture to the tested app's client area on the workflow's Xvfb display.
window=$(timeout 10s xdotool search --sync --all --onlyvisible --pid "$1" --name '^GPUIX Solid Workspace$')
# A retained-tree assertion can resolve just before X11 presents its frame.
sleep 0.25
timeout 10s import -window "$window" "png:$2"
