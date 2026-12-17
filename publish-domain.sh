#!/usr/bin/env bash
# Run locally on the Black Swan publishing Mac. No private key leaves the Mac.
set +x
set -euo pipefail
umask 077
cd "$(dirname "$0")"
command -v mcp-publisher >/dev/null || { echo "Install the official mcp-publisher CLI first." >&2; exit 1; }
pem="$HOME/.config/mcp-publisher/bscl-mcp-dns-key.pem"
test -r "$pem" || { echo "Missing local Black Swan domain key." >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp server.json "$tmp/"
cd "$tmp"
url=$(python3 - <<'PY'
import json
s=json.load(open('server.json'))
if s['name']!='com.blackswancausallabs/medicare-synthetic-mcp': raise SystemExit('Wrong server')
url='https://github.com/Black-Swan-Causal-Labs/medicare-synthetic-mcp/releases/download/v'+s['version']+'/medicare-synthetic.mcpb'
if s['packages'][0]['identifier']!=url: raise SystemExit('Wrong release')
print(url)
PY
)
curl --proto '=https' --proto-redir '=https' -fsSL "$url" -o bundle.mcpb
python3 - <<'PY'
import hashlib, json
if hashlib.sha256(open('bundle.mcpb','rb').read()).hexdigest()!=json.load(open('server.json'))['packages'][0]['fileSha256']:
    raise SystemExit('Release checksum mismatch')
PY
(
  MCP_PRIVATE_KEY=$(openssl ec -in "$pem" -text -noout 2>/dev/null |
    awk '/priv:/{p=1;next}/pub:/{exit}p' | tr -d '[:space:]:' | sed -E 's/^00([[:xdigit:]]{96})$/\1/')
  [[ "$MCP_PRIVATE_KEY" =~ ^[[:xdigit:]]{96}$ ]] || { echo 'Expected a P-384 key.' >&2; exit 1; }
  export MCP_PRIVATE_KEY
  mcp-publisher login dns --domain blackswancausallabs.com --algorithm ecdsap384
)
mcp-publisher publish
