#!/usr/bin/env bash
# Run one of these scripts on a real bench server, the same way ./run.sh does locally.
# Copy this file and the script to the server, then from the frappe-bench folder:
#   ./live_run.sh <your-site> path/to/script.py
set -euo pipefail
site="${1:?usage: ./live_run.sh <site> <script.py>}"; f="$(cd "$(dirname "${2:?}")" && pwd)/$(basename "$2")"
cd "$(dirname "$0")/sites"
../env/bin/python - "$site" "$f" <<'PY'
import sys, frappe
frappe.init(site=sys.argv[1]); frappe.connect(); frappe.set_user("Administrator")
try:
    try:
        exec(compile(open(sys.argv[2]).read(), sys.argv[2], "exec"), {"__name__": "__main__"})
    except SystemExit:
        pass
finally:
    frappe.destroy()
PY
