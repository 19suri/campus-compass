"""Build a local Codex/Claude Code plugin with this interpreter's absolute MCP paths."""
import argparse
import json
from pathlib import Path
import shutil
import sys


def build(destination, api_url="http://127.0.0.1:8000"):
    root = Path(__file__).resolve().parents[1]
    # Validate independently of the optional MCP dependency.
    from urllib.parse import urlparse
    p = urlparse(api_url)
    if p.scheme != "http" or p.hostname not in ("127.0.0.1", "localhost", "::1") or p.username or p.password or p.path not in ("", "/") or p.query or p.fragment:
        raise ValueError("Only a loopback API origin is supported")
    destination = Path(destination).resolve()
    plugin = destination / "plugins/campus-compass"
    if plugin.exists():
        raise FileExistsError("Plugin output already exists. Use a fresh --output directory; no local files were replaced.")
    shutil.copytree(root / "plugins/campus-compass", plugin)
    shutil.copy2(root / "integrations/mcp_server.py", plugin / "server.py")
    config = {"mcpServers": {"campus-compass": {"command": sys.executable,
              "args": [str(plugin / "server.py"), "--api-url", api_url]}}}
    (plugin / ".mcp.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    codex = destination / ".agents/plugins"
    codex.mkdir(parents=True)
    (codex / "marketplace.json").write_text(json.dumps({"name": "campus-compass-local", "plugins": [
        {"name": "campus-compass", "source": {"source": "local", "path": "./plugins/campus-compass"},
         "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, "category": "Productivity"}
    ]}, indent=2), encoding="utf-8")
    claude = destination / ".claude-plugin"
    claude.mkdir()
    (claude / "marketplace.json").write_text(json.dumps({"name": "campus-compass-local",
        "owner": {"name": "Campus Compass contributors"}, "plugins": [
            {"name": "campus-compass", "source": "./plugins/campus-compass", "description": "Personal local career workspace"}
        ]}, indent=2), encoding="utf-8")
    return plugin


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=".local/campus-compass-plugin")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    print(build(args.output, args.api_url))
