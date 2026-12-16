#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f ".venv/bin/activate" ]; then
  echo "Création de l'environnement virtuel (.venv)..."
  rm -rf .venv
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [ ! -f ".venv/.deps_installed" ] || [ "requirements.txt" -nt ".venv/.deps_installed" ]; then
  echo "Installation des dépendances..."
  pip install -q -r requirements.txt
  touch .venv/.deps_installed
fi

if [ "${1:-}" = "--test" ]; then
  pytest -v
else
  streamlit run app.py "$@"
fi
