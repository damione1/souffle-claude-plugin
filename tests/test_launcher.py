import json
import os
import shutil
import subprocess
import tempfile
import unittest

import fixture

DATABASE = fixture.require_database()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER = os.path.join(ROOT, "souffle", "server", "souffle-mcp.sh")
APP_SERVER = "/Applications/Soufflé.app/Contents/MacOS/souffle-mcp"
TOOLS = {
    "list_meetings",
    "get_meeting",
    "get_latest_meeting",
    "search_meetings",
    "list_dictations",
}
needs_app = unittest.skipUnless(os.access(APP_SERVER, os.X_OK), "Soufflé is not installed")


def temporary_folder(case):
    folder = tempfile.mkdtemp(dir=os.path.dirname(os.path.dirname(DATABASE)))
    case.addCleanup(shutil.rmtree, folder)
    return folder


class Server:
    def __init__(self, database, home):
        self.process = subprocess.Popen(
            [LAUNCHER],
            env=fixture.child_environment(database, home),
            cwd=home,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
        )
        self.last_id = 0
        self.request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "tests", "version": "1"},
            },
        )
        self.send({"method": "notifications/initialized"})

    def send(self, message):
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        self.process.stdin.flush()

    def request(self, method, params):
        self.last_id += 1
        self.send({"id": self.last_id, "method": method, "params": params})
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise AssertionError("The server stopped before it answered " + method)
            message = json.loads(line)
            if message.get("id") == self.last_id:
                return message

    def call(self, tool, **arguments):
        return self.request("tools/call", {"name": tool, "arguments": arguments})["result"]

    def read(self, tool, **arguments):
        result = self.call(tool, **arguments)
        if result.get("isError"):
            raise AssertionError(result["content"][0]["text"])
        return result["structuredContent"]

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()


def start(case, database):
    server = Server(database, temporary_folder(case))
    case.addCleanup(server.close)
    return server


@needs_app
class InventedDatabase(unittest.TestCase):
    def setUp(self):
        self.server = start(self, DATABASE)

    def search(self, query):
        found = self.server.read("search_meetings", query=query)["results"]
        return [meeting["id"] for meeting in found]

    def test_the_five_tools_are_listed(self):
        tools = self.server.request("tools/list", {})["result"]["tools"]
        self.assertLessEqual(TOOLS, {tool["name"] for tool in tools})

    def test_summary_alone_leaves_the_transcript_out(self):
        meeting = self.server.read("get_meeting", id="launch-first", include=["summary"])
        self.assertIsNone(meeting["transcript"])
        self.assertEqual(
            meeting["structured_summary"]["decisions"],
            ["Launch the booking page on November 17."],
        )

    def test_quoted_terms_find_their_meeting(self):
        self.assertEqual(self.search('content : ("l\'équipe")'), ["team-french"])
        self.assertEqual(self.search('content : ("follow-up")'), ["team-french"])

    def test_the_content_prefix_ignores_the_type_of_the_text(self):
        self.assertEqual(self.search('content : ("meeting")'), [])
        self.assertEqual(len(self.search("meeting")), len(fixture.MEETINGS))

    def test_a_word_start_finds_other_endings(self):
        self.assertEqual(self.search('content : ("badge")'), [])
        self.assertEqual(self.search('content : ("badge"*)'), ["office-order"])

    def test_unquoted_punctuation_is_an_error(self):
        for query in ("l'équipe", "follow-up", "friday?"):
            with self.subTest(query=query):
                result = self.server.call("search_meetings", query=query)
                self.assertTrue(result["isError"])
                self.assertIn("Query failed", result["content"][0]["text"])

    def test_an_end_date_alone_excludes_that_day(self):
        def ids(**dates):
            found = self.server.read("list_meetings", **dates)["meetings"]
            return [meeting["id"] for meeting in found]

        self.assertEqual(ids(**{"from": "2026-11-03", "to": "2026-11-03"}), [])
        self.assertEqual(ids(**{"from": "2026-11-03", "to": "2026-11-04"}), ["launch-first"])

    def test_an_invalid_date_gives_an_empty_list(self):
        self.assertEqual(self.server.read("list_meetings", **{"from": "yesterday"})["meetings"], [])

    def test_the_latest_meeting_is_still_recording(self):
        meeting = self.server.read("get_latest_meeting", include=["summary"])
        self.assertEqual(meeting["id"], "budget-ongoing")
        self.assertTrue(meeting["is_ongoing"])

    def test_dictations_are_newest_first(self):
        entries = self.server.read("list_dictations", limit=20)["entries"]
        self.assertEqual(
            [entry["id"] for entry in entries],
            [f"dictation-{number:02}" for number in range(25, 5, -1)],
        )

    def test_a_text_summary_can_have_no_structured_part(self):
        meeting = self.server.read("get_meeting", id="lease-prose", include=["summary"])
        self.assertIn("Paul will sign the lease", meeting["summary"])
        self.assertIsNone(meeting["structured_summary"])


class Failures(unittest.TestCase):
    def run_to_the_end(self, launcher, database):
        home = temporary_folder(self)
        return subprocess.run(
            [launcher],
            env=fixture.child_environment(database, home),
            cwd=home,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            timeout=20,
        )

    def test_missing_app(self):
        with open(LAUNCHER, encoding="utf-8") as source:
            script = source.read()
        self.assertEqual(script.count(APP_SERVER), 2)
        copy = os.path.join(temporary_folder(self), "souffle-mcp.sh")
        with open(copy, "w", encoding="utf-8") as target:
            target.write(script.replace(APP_SERVER, "/Applications/Absent.app/souffle-mcp"))
        os.chmod(copy, 0o755)
        result = self.run_to_the_end(copy, DATABASE)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(
            result.stderr,
            "Soufflé was not found in /Applications. Install it from https://usesouffle.app"
            " or move it there, open it once, then start a new Claude session.\n",
        )

    @needs_app
    def test_missing_database(self):
        absent = os.path.join(temporary_folder(self), "souffle.db")
        result = self.run_to_the_end(LAUNCHER, absent)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Launch Souffle at least once", result.stderr)

    @needs_app
    def test_database_newer_than_the_server(self):
        database = fixture.build(os.path.join(temporary_folder(self), "newer"), version=9999)
        server = start(self, database)
        calls = {
            "list_meetings": {},
            "get_meeting": {"id": "launch-first", "include": ["summary"]},
            "get_latest_meeting": {"include": ["summary"]},
            "search_meetings": {"query": "launch"},
            "list_dictations": {},
        }
        for tool, arguments in calls.items():
            with self.subTest(tool=tool):
                result = server.call(tool, **arguments)
                self.assertTrue(result["isError"])
                self.assertIn("9999", result["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
