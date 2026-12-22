"""The page shows an MCP server as ready only when the Lead's session loaded it at its latest start (run-team.sh writes mcp.loaded.json at each start)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web"))
import config  # noqa: E402


class McpLoaded(unittest.TestCase):
    def test_follows_the_latest_start(self):
        with tempfile.TemporaryDirectory() as d:
            b = Path(d)
            self.assertEqual(config.loaded_servers(b, {"chat"}), {"chat"})                  # no snapshot yet: the page's own start is the fallback
            (b / "mcp.loaded.json").write_text(json.dumps({"mcpServers": {"chat": {}}}), encoding="utf-8")
            self.assertEqual(config.loaded_servers(b), {"chat"})
            (b / "mcp.json").write_text(json.dumps({"mcpServers": {"chat": {}, "blender": {}}}), encoding="utf-8")      # connected on the page, not loaded yet
            self.assertEqual(config.loaded_servers(b), {"chat"})
            (b / "mcp.loaded.json").write_text((b / "mcp.json").read_text(), encoding="utf-8")                            # Claude Code restarted
            self.assertEqual(config.loaded_servers(b), {"chat", "blender"})


if __name__ == "__main__":
    unittest.main()
