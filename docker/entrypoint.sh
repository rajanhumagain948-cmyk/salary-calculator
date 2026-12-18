#!/bin/sh
set -e
# SEED_DEMO=1 のときは、DBがまだ無ければデモデータを作成する
if [ "${SEED_DEMO:-0}" = "1" ] && [ ! -f "${PAYROLL_DB:-/app/data/payroll.sqlite3}" ]; then
  python -m scripts.seed_demo --db "${PAYROLL_DB:-/app/data/payroll.sqlite3}" --force
fi
exec "$@"
