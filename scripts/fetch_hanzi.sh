#!/bin/sh
# Make Me a Hanzi stroke data (outlines + medians in stroke order). Arphic Public License / LGPL.
set -e
cd "$(dirname "$0")/.." && mkdir -p data
curl -fsSL -o data/graphics.txt https://raw.githubusercontent.com/skishore/makemeahanzi/master/graphics.txt
echo "data/graphics.txt ready"
