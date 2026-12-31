import json
import os
import shutil
import subprocess
import tempfile
import unittest

import fixture

DATABASE = fixture.require_database()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "souffle")
APP_SERVER = "/Applications/Soufflé.app/Contents/MacOS/souffle-mcp"
CLAUDE = os.environ.get("CLAUDE") or shutil.which("claude")
SERVERS = json.dumps({"mcpServers": {"souffle": {"command": APP_SERVER}}}, ensure_ascii=False)
TOOL_PREFIX = "mcp__souffle__"
TOOLS = {
    "list_meetings",
    "get_meeting",
    "get_latest_meeting",
    "search_meetings",
    "list_dictations",
}
SKILLS = {
    "souffle:find-decision",
    "souffle:prepare-follow-up",
    "souffle:meeting-to-tickets",
}


def run_claude(case, database, *arguments):
    folder = tempfile.mkdtemp(dir=os.path.dirname(os.path.dirname(DATABASE)))
    case.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    for name in ("home", "config", "work"):
        os.mkdir(os.path.join(folder, name))
    return subprocess.run(
        [CLAUDE, *arguments],
        env=fixture.child_environment(
            database,
            os.path.join(folder, "home"),
            CLAUDE_CONFIG_DIR=os.path.join(folder, "config"),
            DISABLE_AUTOUPDATER="1",
            CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
        ),
        cwd=os.path.join(folder, "work"),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        timeout=120,
    )


@unittest.skipUnless(CLAUDE, "Claude Code was not found: set CLAUDE to its full path")
class Validation(unittest.TestCase):
    def assert_valid(self, *arguments):
        result = run_claude(self, DATABASE, "plugin", "validate", *arguments)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_plugin_for_the_directory(self):
        self.assert_valid(PLUGIN, "--profile", "directory")

    def test_plugin_strict(self):
        self.assert_valid(PLUGIN, "--strict")

    def test_marketplace_strict(self):
        self.assert_valid(ROOT, "--strict")


@unittest.skipUnless(CLAUDE, "Claude Code was not found: set CLAUDE to its full path")
class StartUp(unittest.TestCase):
    def init(self, database, *arguments):
        result = run_claude(
            self, database, "--plugin-dir", PLUGIN, *arguments, "-p", "hello",
            "--output-format", "stream-json", "--verbose", "--max-turns", "1",
        )
        for line in result.stdout.splitlines():
            if line.startswith("{"):
                message = json.loads(line)
                if message.get("subtype") == "init":
                    return message
        self.fail("No init line: " + result.stdout)

    def with_server(self, database):
        init = self.init(database, "--strict-mcp-config", "--mcp-config=" + SERVERS)
        return init, {server["name"]: server["status"] for server in init["mcp_servers"]}

    def test_the_plugin_alone_starts_no_server(self):
        init = self.init(DATABASE)
        self.assertEqual(init["mcp_servers"], [])
        self.assertLessEqual(SKILLS, set(init["skills"]))

    @unittest.skipUnless(os.access(APP_SERVER, os.X_OK), "Soufflé is not installed")
    def test_with_the_server_of_the_app(self):
        init, servers = self.with_server(DATABASE)
        self.assertEqual(servers, {"souffle": "connected"})
        self.assertLessEqual({TOOL_PREFIX + tool for tool in TOOLS}, set(init["tools"]))
        self.assertLessEqual(SKILLS, set(init["skills"]))

    def test_missing_database(self):
        absent = os.path.join(os.path.dirname(os.path.dirname(DATABASE)), "absent", "souffle.db")
        init, servers = self.with_server(absent)
        self.assertEqual(servers, {"souffle": "failed"})
        self.assertLessEqual(SKILLS, set(init["skills"]))


if __name__ == "__main__":
    unittest.main()
