import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "skills/agent-taxi/scripts"), str(ROOT / "tests")]
import make_zip
import taxi


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = taxi.main([str(a) for a in args])
    return code, out.getvalue()


class TaxiTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "taxi"
        run("init", self.folder)

    def edit(self, name, change):
        path = self.folder / name
        value = json.loads(path.read_text(encoding="utf-8"))
        change(value)
        path.write_text(json.dumps(value), encoding="utf-8")

    def edit_message(self, **fields):
        self.edit("threads.json", lambda d: d["threads"][0]["messages"][0].update(fields))

    def assert_refused(self, expected):
        code, out = run("build", self.folder)
        self.assertEqual(code, 1, out)
        self.assertIn(expected, out)
        self.assertFalse((self.folder / "site").exists())

    def built(self):
        code, out = run("build", self.folder)
        self.assertEqual(code, 0, out)
        text = (self.folder / "site/data.js").read_text(encoding="utf-8")
        return text, json.loads(text[len("window.TAXI = "):].rstrip().rstrip(";"))

    def test_example_builds_with_only_the_used_files(self):
        _, data = self.built()
        self.assertEqual(len(data["threads"]), 4)
        files = {p.relative_to(self.folder / "site").as_posix() for p in (self.folder / "site").rglob("*") if p.is_file()}
        self.assertEqual(files, {"index.html", "data.js", "images/sunday-special.svg"})

    def test_registry_notes_stay_out_of_the_page(self):
        text, data = self.built()
        self.assertEqual(set(data["people"]["pip"]), {"name", "emoji", "color", "role"})
        self.assertNotIn("Never spends money", text)

    def test_markup_cannot_close_the_script(self):
        self.edit_message(text="</script><b>hi")
        text, data = self.built()
        self.assertNotIn("<", text)
        self.assertEqual(data["threads"][0]["messages"][0]["text"], "</script><b>hi")

    def test_rebuild_drops_old_files(self):
        self.built()
        (self.folder / "site/old.txt").write_text("x")
        self.built()
        self.assertFalse((self.folder / "site/old.txt").exists())

    def test_leaves_a_foreign_site_folder_alone(self):
        (self.folder / "site").mkdir()
        (self.folder / "site/mine.txt").write_text("x")
        with self.assertRaises(SystemExit):
            run("build", self.folder)
        self.assertTrue((self.folder / "site/mine.txt").exists())

    def test_refuses_bad_messages(self):
        cases = [
            ({"from": "stranger"}, "not a registered id"),
            ({"at": "09:30"}, "must be a time with a zone"),
            ({"at": "2026-01-01T09:30:00"}, "must be a time with a zone"),
            ({"text": "x" * 281}, "over 280"),
            ({"aside": "x" * 81}, "aside must be"),
            ({"image": "../config.json", "imageAlt": "x"}, "existing picture"),
            ({"image": "images/missing.png", "imageAlt": "x"}, "existing picture"),
            ({"details": [{"label": "a", "value": 5}]}, "both text"),
            ({"details": [{"label": "a", "value": "b", "url": "javascript:alert(1)"}]}, "https://"),
            ({"text": "123456789:" + "A" * 35}, "Telegram bot token"),
        ]
        original = (self.folder / "threads.json").read_bytes()
        for fields, expected in cases:
            with self.subTest(expected=expected, fields=fields):
                (self.folder / "threads.json").write_bytes(original)
                self.edit_message(**fields)
                self.assert_refused(expected)

    def test_refuses_bad_approvals(self):
        cases = [
            ({"id": "Flower Shop"}, "id must be lowercase"),
            ({"id": "book-corner"}, "id is used twice"),
            ({"to": ""}, "to must say"),
            ({"text": None}, "text must be the full text"),
            ({"url": "javascript:alert(1)"}, "https link"),
            ({"image": "images/missing.png"}, "existing picture"),
        ]
        original = (self.folder / "threads.json").read_bytes()
        for fields, expected in cases:
            with self.subTest(expected=expected):
                (self.folder / "threads.json").write_bytes(original)
                self.edit("threads.json", lambda d: d["threads"][1]["approvals"][0].update(fields))
                self.assert_refused(expected)

    def test_a_picture_used_only_in_an_approval_is_copied(self):
        (self.folder / "images/note.png").write_bytes(b"x")
        self.edit("threads.json", lambda d: d["threads"][1]["approvals"][1].update(image="images/note.png", imageAlt="A note"))
        self.built()
        self.assertTrue((self.folder / "site/images/note.png").exists())

    def test_refuses_bad_registry(self):
        self.edit("agents/pip.json", lambda a: a.update(owner="otto", emoji="🦉"))
        code, out = run("check", self.folder)
        self.assertEqual(code, 1)
        self.assertIn("owner must be the id of a registered human", out)
        self.assertIn("already used", out)

    def test_refuses_bad_ids_and_settings(self):
        self.edit("threads.json", lambda d: d["threads"][0].update(id="settings", priority=True))
        self.edit("config.json", lambda c: c.update(owner="pip", dir="up"))
        _, out = run("check", self.folder)
        for expected in ("reserved word", "priority must be 1 to 4", "registered human", "dir must be"):
            self.assertIn(expected, out)

    def test_broken_files_are_reported_not_raised(self):
        (self.folder / "threads.json").write_text("{")
        (self.folder / "config.json").write_text("[]")
        _, out = run("check", self.folder)
        self.assertIn("not valid JSON", out)
        self.assertIn("must hold one JSON object", out)

    def test_zip_matches_the_skill(self):
        with zipfile.ZipFile(ROOT / "agent-taxi.zip") as archive:
            packed = {name: archive.read(name) for name in archive.namelist()}
        self.assertEqual(packed, make_zip.skill_files(), "run python3 tests/make_zip.py")


if __name__ == "__main__":
    unittest.main()
