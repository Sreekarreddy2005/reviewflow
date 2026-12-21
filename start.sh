#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [[ ! -x .venv/bin/python ]]; then
    if command -v python3.12 >/dev/null; then
        python3.12 -m venv .venv
    else
        python3 -m venv .venv
    fi
fi
py=.venv/bin/python
"$py" -c 'import sys; assert sys.version_info >= (3,11), "Install Python 3.12 or later"'
if [[ ! -f .venv/installed ]] || ! cmp -s .venv/installed requirements.txt; then
    "$py" -m pip install -r requirements.txt
    cp requirements.txt .venv/installed
fi
case "${1:-demo}" in
    demo) exec "$py" demo.py ;;
    account) exec "$py" storage.py ;;
    worker) exec "$py" remote_worker.py ;;
    serve)
        if ! "$py" -c "import storage; storage.init(); db=storage.sqlite3.connect(storage.DB); exit(0 if db.execute('SELECT 1 FROM users').fetchone() else 1)"; then
            "$py" storage.py
        fi
        exec "$py" -m uvicorn app:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}" ;;
    test) exec "$py" -m unittest discover -s tests -v ;;
    *) echo "Usage: bash start.sh [demo|serve|worker|account|test]"; exit 2 ;;
esac
