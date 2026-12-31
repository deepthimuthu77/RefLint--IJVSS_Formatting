#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PYTHONPATH="$PWD/src"
exec .venv/bin/python -m reflint.addin_api --web --editor-bridge --port 8767 --no-ml
