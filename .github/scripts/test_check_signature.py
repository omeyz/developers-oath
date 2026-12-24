"""Run with: python3 -m unittest discover -s .github/scripts"""
import base64
import copy
import datetime
import json
import unittest

import check_signature as cs

TODAY = datetime.date(2027, 1, 10)
GOOD = {"name": "Ada Lovelace", "github": "Ada-L", "oath_version": "1.1", "date": "2027-01-10"}
PATH = "signatures/Ada-L.json"


def file(**changes):
    data = {**GOOD, **changes}
    return json.dumps({k: v for k, v in data.items() if v is not None}).encode()


class Signature(unittest.TestCase):
    def errors(self, raw, new=True):
        return cs.check_signature(raw, "Ada-L", new, TODAY)

    def test_good(self):
        for raw in (file(), file(website="https://example.com/a?b=c"), file(date="2027-01-11"),
                    file(name="José Ñandú"), file(name="عمر البواب"), file(name="می‌خواهم")):
            self.assertEqual(self.errors(raw), [], raw)

    def test_earlier_version(self):
        # A signature already on an earlier version stays valid; a new one has to be on the current version.
        self.assertEqual(self.errors(file(oath_version="1.0"), new=False), [])
        self.assertTrue(self.errors(file(oath_version="1.0"), new=True))
        self.assertTrue(self.errors(file(date="2026-12-23")))

    def test_bad(self):
        cases = [
            b"", b"[]", b"null", b"{", b'"x"', b"\xff\xfe", b"[" * 2000, b" " * 3000, file() + b"x",
            b'{"name":"A","name":"B","github":"Ada-L","oath_version":"1.0","date":"2027-01-10"}',
            file(email="a@b.c"), file(name=None), file(github=None), file(oath_version=None), file(date=None),
            file(github="ada-l"), file(github="omeyz"), file(github=["Ada-L"]),
            file(name=""), file(name=" A"), file(name="A\n::error::x"), file(name="A\u202eB"), file(name="A" * 81),
            file(name=5), file(name="<b>A</b>"), file(name="ada@example.com"), file(name="123"),
            file(oath_version="2.0"), file(oath_version=1.0), file(oath_version=["1.0"]),
            file(date="2027-01-12"), file(date="2026-12-22"), file(date="20270110"), file(date="2027-02-30"), file(date=20270110),
            file(website="http://example.com"), file(website="javascript:alert(1)"), file(website="https://"),
            file(website="https://localhost"), file(website="https://a@example.com"), file(website="https://exa mple.com"),
            file(website="https://example.com/\"><script>"), file(website="https://[bad"), file(website="https://e.com:x"),
            file(website=""), file(website="HTTPS//example.com"),
        ]
        for raw in cases:
            self.assertTrue(self.errors(raw), raw[:80])


class Review(unittest.TestCase):
    def setUp(self):
        self.event = {
            "repository": {"full_name": "o/r", "owner": {"id": 1}},
            "pull_request": {"user": {"login": "Ada-L", "id": 7, "type": "User"}, "head": {"sha": "h" * 40}},
        }
        self.commit = {
            "sha": "c" * 40, "parents": [{}], "author": {"id": 7}, "committer": {"id": cs.WEB_FLOW_ID},
            "commit": {"verification": {"verified": True}, "author": {"email": "7+Ada-L@users.noreply.github.com"}},
            "files": [{"filename": PATH, "status": "added"}],
        }
        self.diff = {"total_commits": 1, "commits": [{"sha": "c" * 40}], "files": [{"filename": PATH, "status": "added"}]}
        self.entry = {"path": PATH, "type": "blob", "mode": "100644", "size": 100, "sha": "b"}
        self.raw = file()

    def run_review(self):
        def api(path):
            if "/compare/" in path:
                return self.diff
            if "/commits/" in path:
                return copy.deepcopy(self.commit)
            if "/trees/" in path:
                return {"tree": [self.entry]}
            return {"content": base64.b64encode(self.raw).decode()}
        return cs.review(self.event, api, TODAY)

    def rejects(self, text):
        self.assertIn(text, " ".join(self.run_review()[0]))

    def test_good(self):
        self.assertEqual(self.run_review(), ([], []))
        self.commit["committer"]["id"] = 7  # signed with their own key
        self.assertEqual(self.run_review(), ([], []))

    def test_unverified(self):
        self.commit["commit"]["verification"]["verified"] = False
        self.rejects("not verified")

    def test_someone_elses_commit(self):
        for author in ({"id": 8}, None, {}):
            self.commit["author"] = author
            self.rejects("was not made by")

    def test_someone_elses_committer(self):
        for committer in ({"id": 8}, None):
            self.commit["committer"] = committer
            self.rejects("different account")

    def test_merge_commit(self):
        self.commit["parents"] = [{}, {}]
        self.rejects("merge commit")

    def test_file_hidden_in_history(self):
        self.commit["files"].append({"filename": "junk", "status": "added"})
        self.rejects("something other than")

    def test_other_files(self):
        for name in (".github/workflows/signature-check.yml", "signatures/omeyz.json", "OATH.md", "x\n::error::y"):
            self.diff["files"] = [{"filename": PATH, "status": "added"}, {"filename": name, "status": "modified"}]
            self.rejects("may only change")
            self.assertNotIn("\n", " ".join(self.run_review()[0]))

    def test_wrong_file_name(self):
        for name in ("signatures/ada-l.json", "signatures/Ada-L.JSON", "Ada-L.json", "signatures/x/Ada-L.json"):
            self.diff["files"] = [{"filename": name, "status": "added"}]
            self.rejects("named exactly")

    def test_withdrawal_and_rename(self):
        self.diff["files"][0]["status"] = "removed"
        self.rejects("owner handles withdrawals")
        self.diff["files"][0]["status"] = "renamed"
        self.rejects("instead of renaming")

    def test_symlink(self):
        self.entry["mode"] = "120000"
        self.rejects("ordinary file")

    def test_too_many_commits(self):
        self.diff["total_commits"] = 11
        self.rejects("more than")

    def test_bot(self):
        self.event["pull_request"]["user"]["type"] = "Bot"
        self.rejects("bot")

    def test_email_warning_does_not_block(self):
        self.commit["commit"]["author"]["email"] = "ada@example.com"
        errors, warnings = self.run_review()
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertNotIn("ada@example.com", warnings[0])


if __name__ == "__main__":
    unittest.main()
