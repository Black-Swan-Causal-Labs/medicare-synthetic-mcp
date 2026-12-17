"""Build a reproducible local bundle without copying claims or client settings."""
import hashlib
import json
import zipfile
from pathlib import Path

version = json.loads(Path("manifest.json").read_text())["version"]
bundle = Path("medicare-synthetic.mcpb")
with zipfile.ZipFile(bundle, "w") as z:
    for name in ("manifest.json", "pyproject.toml", "server.py", "README.md", "LICENSE"):
        z.writestr(zipfile.ZipInfo(name), Path(name).read_bytes())
repo = "https://github.com/Black-Swan-Causal-Labs/medicare-synthetic-mcp"
metadata = {
    "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
    "name": "io.github.Black-Swan-Causal-Labs/medicare-synthetic-mcp",
    "title": "Synthetic Medicare MCP",
    "description": "Explore synthetic CMS claims, missingness and cohorts. Requires local Sample 1 setup.",
    "version": version,
    "repository": {"url": repo, "source": "github"},
    "packages": [{
        "registryType": "mcpb",
        "identifier": f"{repo}/releases/download/v{version}/{bundle.name}",
        "fileSha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
        "transport": {"type": "stdio"}
    }]
}
Path("server.json").write_text(json.dumps(metadata, indent=2) + "\n")
