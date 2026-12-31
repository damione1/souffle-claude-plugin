#!/bin/sh
if [ -x "/Applications/Soufflé.app/Contents/MacOS/souffle-mcp" ]; then
  exec "/Applications/Soufflé.app/Contents/MacOS/souffle-mcp"
fi
echo "Soufflé was not found in /Applications. Install it from https://usesouffle.app or move it there, open it once, then start a new Claude session." >&2
exit 1
