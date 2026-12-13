#!/bin/sh
set -eu
dir=$(dirname "$(readlink -f "$0")")
unset ELECTRON_RUN_AS_NODE NODE_OPTIONS NODE_PATH
export GEMINI_ENABLE_LOCAL_FILE_SYSTEM=false GEMINI_ENABLE_SPEAK_TO_WINDOW=false
export ELECTRON_FORCE_IS_PACKAGED=true CHROME_DESKTOP=local.gemini.Linux.desktop
case "${1:-}" in
    --x11) shift; set -- --ozone-platform=x11 --disable-gpu "$@" ;;
esac
exec "$dir/lib/gemini-linux" --lang=ru "$@"
