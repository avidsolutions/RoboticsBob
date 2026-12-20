"""Print the absolute-path Bob MCP configuration. Does not modify settings."""

import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
slug = json.loads((root / "partner.json").read_text(encoding="utf-8"))["id"]
print(
    json.dumps(
        {
            "mcpServers": {
                slug: {
                    "command": sys.executable,
                    "args": ["-B", str(root / "server.py")],
                    "disabled": False,
                    "alwaysAllow": [],
                }
            }
        },
        indent=2,
    )
)
