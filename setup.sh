#!/bin/bash
set -eu
cd "$(dirname "$0")"
data="${1:-$HOME/Desktop/Testing Folder for AI/Synthetic Medicare Datasets}"
if [ "$#" -eq 0 ] && [ ! -d "$data" ]; then data="$HOME/Desktop/Testing Folder for AI/Synthetic Medicare Data Sets"; fi
if [ ! -d "$data" ]; then echo "Supply your folder of Sample 1 ZIPs as the first argument."; exit 1; fi
if command -v python3.12 >/dev/null; then
  python3.12 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
elif command -v uv >/dev/null; then
  uv venv --allow-existing --python 3.12 .venv
  uv pip install --python .venv/bin/python -r requirements.txt
else
  echo "Install Python 3.12 or uv first."; exit 1
fi
.venv/bin/python prepare.py "$data"
.venv/bin/python screen.py
.venv/bin/python test_client.py
.venv/bin/python - <<'PY'
import json,sys
from pathlib import Path
config=dict(mcpServers={'medicare-synthetic':dict(command=sys.executable,args=[str(Path('server.py').resolve())])})
Path('desktop-entry.json').write_text(json.dumps(config,indent=2))
print(json.dumps(config,indent=2))
PY
