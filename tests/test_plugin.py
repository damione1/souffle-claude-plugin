import os
import re
import stat
import subprocess
import unittest

import fixture

fixture.require_database()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "souffle")
EM_DASH = chr(0x2014)
SKILLS = ("find-decision", "prepare-follow-up", "meeting-to-tickets")
PLUGIN_FILES = {
    ".claude-plugin/icon.png",
    ".claude-plugin/plugin.json",
    ".mcp.json",
    "LICENSE",
    "README.md",
    "server/souffle-mcp.sh",
    "skills/find-decision/SKILL.md",
    "skills/prepare-follow-up/SKILL.md",
    "skills/meeting-to-tickets/SKILL.md",
}


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8", newline="") as source:
        return source.read()


def block_after(text, heading):
    match = re.search(r"```\w+\n(.*?\n)```\n", text[text.index(heading):], re.DOTALL)
    return match.group(1)


def git_files(*options):
    output = subprocess.run(
        ["git", "-C", ROOT, "ls-files", "-z", *options],
        stdout=subprocess.PIPE,
        check=True,
        encoding="utf-8",
    ).stdout
    return [entry for entry in output.split("\0") if entry]


def skill(name):
    return read("souffle", "skills", name, "SKILL.md")


class SpecifiedFiles(unittest.TestCase):
    def test_files_match_the_specification(self):
        section = read("docs", "SPEC.md").split("## 4. Exact files")[1]
        for path in (
            "souffle/.claude-plugin/plugin.json",
            "souffle/.mcp.json",
            "souffle/server/souffle-mcp.sh",
            ".claude-plugin/marketplace.json",
        ):
            with self.subTest(path=path):
                self.assertEqual(read(path), block_after(section, f"`{path}`"))

    def test_the_launcher_is_plain_and_executable(self):
        script = read("souffle", "server", "souffle-mcp.sh")
        for forbidden in ("$", "`", "*", ".."):
            self.assertNotIn(forbidden, script)
        entry = git_files("--stage", "souffle/server/souffle-mcp.sh")
        self.assertEqual([line.split()[0] for line in entry], ["100755"])

    def test_the_plugin_folder_holds_only_the_listed_files(self):
        found = set()
        for folder, folders, files in os.walk(PLUGIN):
            for name in folders + files:
                path = os.path.join(folder, name)
                self.assertFalse(stat.S_ISLNK(os.lstat(path).st_mode), path)
            found.update(os.path.relpath(os.path.join(folder, name), PLUGIN) for name in files)
        self.assertEqual(found, PLUGIN_FILES)


class Skills(unittest.TestCase):
    def test_the_shared_rules_are_identical(self):
        rules = block_after(read("docs", "SPEC.md"), "### 6.1 Shared rules")
        self.assertTrue(rules.startswith("## Rules for reading Soufflé\n"))
        for name in SKILLS:
            with self.subTest(skill=name):
                text = skill(name)
                start = text.index("## Rules for reading Soufflé")
                self.assertEqual(text[start:text.index("\n## Steps")], rules)

    def test_the_front_matter_has_only_a_name_and_the_description(self):
        spec = read("docs", "SPEC.md")
        for name in SKILLS:
            with self.subTest(skill=name):
                section = spec[re.search(rf"### 6\.\d {name}\n", spec).end():]
                description = re.search(r'\*\*Description:\*\* (".*")', section).group(1)
                self.assertTrue(
                    skill(name).startswith(f"---\nname: {name}\ndescription: {description}\n---\n")
                )

    def test_no_skill_names_a_tool_prefix_or_allows_tools(self):
        for name in SKILLS:
            with self.subTest(skill=name):
                self.assertNotIn("mcp__", skill(name))
                self.assertNotIn("allowed-tools", skill(name))

    def test_the_skills_only_write_text(self):
        self.assertIn("Do not send it", skill("prepare-follow-up"))
        self.assertIn("Do not call an issue tracker", skill("meeting-to-tickets"))


class Texts(unittest.TestCase):
    def test_the_licenses_are_identical(self):
        self.assertEqual(read("LICENSE"), read("souffle", "LICENSE"))

    def test_the_root_readme_is_short_and_links_to_the_plugin(self):
        text = read("README.md")
        self.assertLessEqual(len(text.splitlines()), 20)
        self.assertIn("(souffle/README.md)", text)

    def test_the_plugin_readme_has_the_privacy_text_and_three_examples(self):
        readme = read("souffle", "README.md")
        section = read("docs", "SPEC.md").split("## 8. Privacy")[1].split("The plugin README also")[0]
        paragraphs = re.findall(r"^> (.+)$", section, re.MULTILINE)
        self.assertEqual(len(paragraphs), 3)
        for paragraph in paragraphs:
            self.assertIn(paragraph, readme)
        examples = readme.split("## Use")[1].split("## ")[0]
        self.assertEqual(len(re.findall(r'^- ".+"$', examples, re.MULTILINE)), 3)

    def test_no_em_dash_and_the_accent_is_there(self):
        for path in git_files("--cached", "--others", "--exclude-standard"):
            if not os.path.exists(os.path.join(ROOT, path)) or path.endswith(".png"):
                continue
            with self.subTest(path=path):
                text = read(path)
                self.assertNotIn(EM_DASH, text)
                without_server_message = text.replace("Launch Souffle at least once", "")
                self.assertNotRegex(without_server_message, r"\bSouffl[e]\b")


class Guard(unittest.TestCase):
    def test_no_database_or_the_real_one_is_refused(self):
        for path in (
            None,
            "",
            "  ",
            "souffle.db",
            "/tmp/com.souffle.desktop/souffle.db",
            "/tmp/com.souffle.desktop.nightly/souffle.db",
            "/tmp/COM.SOUFFLE.DESKTOP/souffle.db",
        ):
            with self.subTest(path=path):
                environ = {} if path is None else {"SOUFFLE_DB": path}
                with self.assertRaises(RuntimeError):
                    fixture.require_database(environ)
                with self.assertRaises(RuntimeError):
                    fixture.child_environment(path or "", "/tmp")

    def test_an_invented_database_is_accepted(self):
        path = "/tmp/invented/souffle.db"
        self.assertEqual(fixture.require_database({"SOUFFLE_DB": path}), path)


if __name__ == "__main__":
    unittest.main()
