import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import fixture

DATABASE = fixture.require_database()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "souffle")
FAKE_SERVER = os.path.join(ROOT, "tests", "fake_server.py")
APP_SERVER = "/Applications/Soufflé.app/Contents/MacOS/souffle-mcp"
CLAUDE = os.environ.get("CLAUDE") or shutil.which("claude")
SERVER = "plugin:souffle:souffle"
TOOL_PREFIX = "mcp__plugin_souffle_souffle__"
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
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp(dir=os.path.dirname(os.path.dirname(DATABASE)))
        cls.addClassCleanup(shutil.rmtree, cls.folder)
        cls.log = os.path.join(cls.folder, "fake.log")
        fake = os.path.join(cls.folder, "fake-plugin")
        shutil.copytree(PLUGIN, fake)
        launcher = os.path.join(fake, "server", "souffle-mcp.sh")
        with open(launcher, "w", encoding="utf-8") as script:
            script.write(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_SERVER}" "{cls.log}"\n')
        cls.fake_plugin = fake

    def init(self, plugin, database):
        result = run_claude(
            self, database, "--plugin-dir", plugin, "-p", "hello",
            "--output-format", "stream-json", "--verbose", "--max-turns", "1",
        )
        for line in result.stdout.splitlines():
            if line.startswith("{"):
                message = json.loads(line)
                if message.get("subtype") == "init":
                    return message
        self.fail("No init line: " + result.stdout)

    def received_database(self):
        if os.path.exists(self.log):
            os.remove(self.log)
        self.init(self.fake_plugin, DATABASE)
        with open(self.log, encoding="utf-8") as log:
            return json.loads(log.readline())["SOUFFLE_DB"]

    def plugin_for(self, database):
        if self.received_database() == DATABASE:
            return PLUGIN
        copy = os.path.join(tempfile.mkdtemp(dir=self.folder), "plugin")
        shutil.copytree(PLUGIN, copy)
        path = os.path.join(copy, ".mcp.json")
        with open(path, encoding="utf-8") as source:
            config = json.load(source)
        config["mcpServers"]["souffle"]["env"] = {"SOUFFLE_DB": database}
        with open(path, "w", encoding="utf-8") as target:
            json.dump(config, target)
        return copy

    def server_status(self, init):
        return {server["name"]: server["status"] for server in init["mcp_servers"]}.get(SERVER)

    def test_the_server_inherits_the_database(self):
        self.assertEqual(self.received_database(), DATABASE)

    @unittest.skipUnless(os.access(APP_SERVER, os.X_OK), "Soufflé is not installed")
    def test_real_launcher(self):
        init = self.init(self.plugin_for(DATABASE), DATABASE)
        self.assertEqual(self.server_status(init), "connected")
        self.assertLessEqual({TOOL_PREFIX + tool for tool in TOOLS}, set(init["tools"]))
        self.assertLessEqual(SKILLS, set(init["skills"]))

    def test_missing_database(self):
        absent = os.path.join(self.folder, "absent", "souffle.db")
        init = self.init(self.plugin_for(absent), absent)
        self.assertEqual(self.server_status(init), "failed")
        self.assertLessEqual(SKILLS, set(init["skills"]))


if __name__ == "__main__":
    unittest.main()
