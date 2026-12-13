"""Tests for resume_reconcile.py with fake git and gh on PATH. Negative controls: no gh, a failing gh, damaged JSON,
a moved HEAD, an open run record, a hold, a slow tool, no repository."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import fakes
from fakes import SHA, entry, gh_scenario, git_scenario

READ_ONLY_GIT = {"rev-parse", "symbolic-ref", "status", "worktree", "cat-file", "merge-base"}
READ_ONLY_GH = {("pr", "list"), ("run", "list")}


class Base(unittest.TestCase):
    def setUp(self):
        self.sb = fakes.Sandbox()
        self.addCleanup(self.sb.close)
        self.store = self.sb.root / "store"          # absent unless a test makes it

    def scenario(self, git=None, gh=None):
        self.sb.scenario({"git": git if git is not None else git_scenario(), "gh": gh if gh is not None else gh_scenario()})

    def go(self, *args, **kw):
        r = self.sb.run(fakes.RESUME, "--repo", str(self.sb.root), "--store", str(self.store), *args, **kw)
        try:
            data = json.loads(r.stdout)
        except ValueError:
            data = None
        return r, data

    def write_resume_point(self, text):
        path = self.sb.root / "RESUME_POINT.md"
        path.write_text(text)
        return str(path)


class Healthy(Base):
    def test_everything_read_and_consistent(self):
        self.scenario(gh=gh_scenario(prs=[{"number": 7, "title": "A change", "headRefName": "feature/x"}],
                                     runs=[{"databaseId": 1, "status": "completed", "conclusion": "success", "workflowName": "validate"}]))
        r, d = self.go()
        self.assertEqual(0, r.returncode, r.stdout)
        self.assertEqual("consistent", d["verdict"])
        self.assertIs(d["self_attested_only"], True)
        self.assertEqual({"sha": SHA, "tree": fakes.TREE}, d["head"])
        self.assertEqual("main", d["branch"])
        self.assertEqual(7, d["pull_requests"]["first"][0]["number"])
        self.assertEqual("success", d["ci_for_head"]["state"])
        self.assertEqual("absent", d["heavy_queue"]["state"])
        self.assertEqual([], d["divergences"])
        self.assertEqual([], d["unknown"])

    def test_it_only_reads(self):
        self.scenario()
        self.go()
        for call in self.sb.calls("git"):
            self.assertIn(call[1], READ_ONLY_GIT, call)
        for call in self.sb.calls("gh"):
            self.assertIn(tuple(call[1:3]), READ_ONLY_GH, call)

    def test_status_is_counted_and_the_first_entries_listed(self):
        status = " M a.py\n?? b.py\nA  c.py\n D d.py\nUU e.py\n"
        self.scenario(git=git_scenario(status=status))
        _, d = self.go("--max-entries", "2")
        s = d["status"]
        self.assertEqual("dirty", s["state"])
        self.assertEqual({"modified": 1, "untracked": 1, "added": 1, "deleted": 1, "conflicted": 1}, {k: v for k, v in s["counts"].items() if v})
        self.assertEqual(5, s["total"])
        self.assertEqual(2, len(s["first"]))

    def test_clean_tree_and_detached_head(self):
        self.scenario(git=git_scenario(branch=None))
        _, d = self.go()
        self.assertEqual("(detached)", d["branch"])
        self.assertEqual("clean", d["status"]["state"])

    def test_answer_stays_short_even_for_a_huge_status(self):
        self.scenario(git=git_scenario(status="".join(f" M file{i}.py\n" for i in range(800))),
                      gh=gh_scenario(prs=[{"number": i, "title": "t", "headRefName": "b"} for i in range(30)]))
        r, d = self.go()
        self.assertLessEqual(len(r.stdout.splitlines()), 60)
        self.assertEqual(800, d["status"]["total"])
        self.assertEqual(5, len(d["status"]["first"]))

    def test_worktrees_are_listed(self):
        self.scenario(git=git_scenario(worktrees=["/tmp/a", "/tmp/b", "/tmp/c"]))
        _, d = self.go()
        self.assertEqual(3, d["worktrees"]["count"])


class UnknownIsNeverClean(Base):
    def test_no_gh_gives_unknown_and_not_an_empty_list(self):
        sb = fakes.Sandbox(tools=("git",))
        self.addCleanup(sb.close)
        sb.scenario({"git": git_scenario()})
        r = sb.run(fakes.RESUME, "--repo", str(sb.root), "--store", str(self.store))
        d = json.loads(r.stdout)
        self.assertEqual(1, r.returncode)
        self.assertEqual("unknown", d["verdict"])
        self.assertEqual("unknown", d["pull_requests"]["state"])
        self.assertNotIn("first", d["pull_requests"])
        self.assertNotIn("count", d["pull_requests"])
        self.assertEqual("unknown", d["ci_for_head"]["state"])
        self.assertIn("not installed", d["pull_requests"]["reason"])
        self.assertEqual(["ci_for_head", "pull_requests"], d["unknown"])

    def test_failing_gh_gives_unknown(self):
        self.scenario(gh={"pr list*": entry(rc=1, err="HTTP 401: bad credentials"), "run list*": entry(rc=4, err="auth")})
        r, d = self.go()
        self.assertEqual(1, r.returncode)
        self.assertEqual("unknown", d["pull_requests"]["state"])
        self.assertIn("failed", d["pull_requests"]["reason"])
        self.assertEqual("unknown", d["verdict"])

    def test_a_slow_gh_is_unknown_not_a_hang(self):
        self.scenario(gh={"pr list*": entry("[]", sleep=15), "run list*": entry("[]", sleep=15)})
        r, d = self.go("--timeout", "3", timeout=60)
        self.assertEqual(1, r.returncode)
        self.assertIn("did not answer", d["pull_requests"]["reason"])

    def test_a_failing_git_status_is_unknown(self):
        self.scenario(git=git_scenario(**{"status --porcelain": entry(rc=128, err="fatal: index file corrupt")}))
        r, d = self.go()
        self.assertEqual("unknown", d["status"]["state"])
        self.assertEqual("unknown", d["verdict"])
        self.assertEqual(1, r.returncode)

    def test_a_run_list_that_answers_empty_is_none_not_success(self):
        self.scenario()
        _, d = self.go()
        self.assertEqual("none", d["ci_for_head"]["state"])


class Errors(Base):
    def test_damaged_gh_json_is_an_error(self):
        self.scenario(gh={"pr list*": entry("{not json"), "run list*": entry("[]")})
        r, d = self.go()
        self.assertEqual(2, r.returncode)
        self.assertEqual("error", d["verdict"])
        self.assertNotIn("heavy_queue", d)

    def test_gh_json_that_is_not_a_list_is_an_error(self):
        self.scenario(gh={"pr list*": entry('{"a": 1}'), "run list*": entry("[]")})
        self.assertEqual(2, self.go()[0].returncode)

    def test_a_pr_entry_without_a_number_is_an_error(self):
        self.scenario(gh=gh_scenario(prs=[{"title": "x"}]))
        self.assertEqual(2, self.go()[0].returncode)

    def test_not_a_git_repository(self):
        self.scenario(git={"rev-parse --show-toplevel": entry(rc=128, err="fatal: not a git repository")})
        r, d = self.go()
        self.assertEqual(2, r.returncode)
        self.assertEqual("error", d["verdict"])

    def test_no_git_at_all(self):
        sb = fakes.Sandbox(tools=())
        self.addCleanup(sb.close)
        r = sb.run(fakes.RESUME, "--repo", str(sb.root), "--store", str(self.store))
        self.assertEqual(2, r.returncode)

    def test_bad_arguments(self):
        for bad in (["--max-entries", "0"], ["--timeout", "0"], ["--timeout", "-1"], ["--max-entries", "99"]):
            with self.subTest(bad):
                self.scenario()
                r, _ = self.go(*bad)
                self.assertEqual(2, r.returncode)


class Divergence(Base):
    def test_resume_point_that_matches_head_is_consistent_also_when_short(self):
        for recorded in (SHA, SHA[:7]):
            with self.subTest(recorded):
                self.scenario()
                path = self.write_resume_point(f"- Last frozen candidate SHA/tree and review state: {recorded} PASS\n")
                r, d = self.go("--resume-point", path)
                self.assertEqual(0, r.returncode, r.stdout)
                self.assertEqual("equal", d["resume_point"]["relation"])

    def test_resume_point_behind_head_is_a_divergence(self):
        old = "c" * 40
        self.scenario(git=git_scenario(**{f"cat-file -e {old}^{{commit}}": entry(), f"merge-base --is-ancestor {old} {SHA}": entry(rc=0)}))
        r, d = self.go("--resume-point", self.write_resume_point(f"- SHA: {old}\n"))
        self.assertEqual(1, r.returncode)
        self.assertEqual("divergent", d["verdict"])
        self.assertEqual("behind_head", d["resume_point"]["relation"])
        self.assertTrue(any("resume point" in x for x in d["divergences"]))

    def test_resume_point_on_another_line_of_history(self):
        other = "d" * 40
        self.scenario(git=git_scenario(**{f"cat-file -e {other}^{{commit}}": entry(), f"merge-base --is-ancestor {other} {SHA}": entry(rc=1)}))
        r, d = self.go("--resume-point", self.write_resume_point(f"- SHA: {other}\n"))
        self.assertEqual(("not_ancestor", 1), (d["resume_point"]["relation"], r.returncode))

    def test_resume_point_naming_a_commit_that_does_not_exist(self):
        gone = "e" * 40
        self.scenario(git=git_scenario(**{f"cat-file -e {gone}^{{commit}}": entry(rc=128)}))
        r, d = self.go("--resume-point", self.write_resume_point(f"- SHA: {gone}\n"))
        self.assertEqual(("missing", 1), (d["resume_point"]["relation"], r.returncode))

    def test_resume_point_without_a_sha_is_unknown_not_consistent(self):
        self.scenario()
        r, d = self.go("--resume-point", self.write_resume_point("- Last frozen candidate SHA/tree and review state: [ ]\n"))
        self.assertEqual(1, r.returncode)
        self.assertEqual("unknown", d["verdict"])
        self.assertIn("resume_point", d["unknown"])

    def test_missing_resume_point_is_reported_as_absent(self):
        self.scenario()
        r, d = self.go("--resume-point", str(self.sb.root / "nope.md"))
        self.assertEqual(0, r.returncode)
        self.assertEqual({"present": False, "path": str(self.sb.root / "nope.md")}, d["resume_point"])

    def test_default_resume_point_is_read_from_the_repository_root(self):
        # git reports the folder made here as the top level; a file there is found without --resume-point
        top = Path(tempfile.mkdtemp(prefix="top-"))
        self.addCleanup(shutil.rmtree, top, True)
        (top / "RESUME_POINT.md").write_text("- SHA: " + "f" * 40 + "\n")
        self.scenario(git=git_scenario(**{"rev-parse --show-toplevel": entry(str(top) + "\n"), f"cat-file -e {'f' * 40}^{{commit}}": entry(rc=1)}))
        r, d = self.go()
        self.assertEqual("missing", d["resume_point"]["relation"])

    def test_failed_ci_for_head_is_a_divergence_and_pending_is_not(self):
        runs = [{"databaseId": 1, "status": "completed", "conclusion": "failure", "workflowName": "validate"}]
        self.scenario(gh=gh_scenario(runs=runs))
        r, d = self.go()
        self.assertEqual((1, "failure", "divergent"), (r.returncode, d["ci_for_head"]["state"], d["verdict"]))
        self.scenario(gh=gh_scenario(runs=[{"databaseId": 2, "status": "in_progress", "conclusion": None, "workflowName": "validate"}]))
        r, d = self.go()
        self.assertEqual((0, "pending"), (r.returncode, d["ci_for_head"]["state"]))

    def test_a_cancelled_run_counts_as_failure_and_skipped_is_not_success(self):
        for conclusion, state in (("cancelled", "failure"), ("skipped", "other")):
            with self.subTest(conclusion):
                self.scenario(gh=gh_scenario(runs=[{"databaseId": 3, "status": "completed", "conclusion": conclusion, "workflowName": "w"}]))
                _, d = self.go()
                self.assertEqual(state, d["ci_for_head"]["state"])


class HeavyStore(Base):
    def make_store(self):
        self.store.mkdir(mode=0o700)

    def test_empty_store_has_no_open_record(self):
        self.make_store()
        self.scenario()
        r, d = self.go()
        self.assertEqual((0, "no_open_record"), (r.returncode, d["heavy_queue"]["state"]))

    def test_a_hold_is_a_divergence(self):
        self.make_store()
        (self.store / "hold").write_text(json.dumps({"when": "2026-12-11T10:00:00Z", "who": "lead", "why": "pause"}))
        self.scenario()
        r, d = self.go()
        self.assertEqual((1, "hold", "lead"), (r.returncode, d["heavy_queue"]["state"], d["heavy_queue"]["hold"]["who"]))

    def test_a_run_record_without_an_end_is_a_divergence(self):
        self.make_store()
        (self.store / "run-0123456789abcdef.json").write_text(json.dumps({"closed": False}))
        self.scenario()
        r, d = self.go()
        self.assertEqual((1, ["run-0123456789abcdef"]), (r.returncode, d["heavy_queue"]["open_runs"]))

    def test_a_run_folder_without_any_record_is_open(self):
        self.make_store()
        (self.store / "run-0123456789abcdef").mkdir()
        self.scenario()
        _, d = self.go()
        self.assertEqual("open_runs", d["heavy_queue"]["state"])

    def test_a_closed_record_is_not_open(self):
        self.make_store()
        (self.store / "run-0123456789abcdef.json").write_text(json.dumps({"closed": True}))
        self.scenario()
        r, d = self.go()
        self.assertEqual((0, "no_open_record"), (r.returncode, d["heavy_queue"]["state"]))

    def test_a_damaged_record_is_unknown(self):
        self.make_store()
        (self.store / "run-0123456789abcdef.json").write_text("{broken")
        self.scenario()
        r, d = self.go()
        self.assertEqual((1, "unknown"), (r.returncode, d["heavy_queue"]["state"]))
        self.assertIn("heavy_queue", d["unknown"])

    def test_a_damaged_hold_is_unknown(self):
        self.make_store()
        (self.store / "hold").write_text("[1, 2]")
        self.scenario()
        self.assertEqual("unknown", self.go()[1]["heavy_queue"]["state"])

    def test_a_store_that_is_a_file_is_unknown(self):
        self.store.write_text("not a folder")
        self.scenario()
        self.assertEqual("unknown", self.go()[1]["heavy_queue"]["state"])

    def test_queue_tickets_of_the_candidate_runner_are_counted(self):
        self.make_store()
        (self.store / "queue").mkdir()
        (self.store / "queue" / "0001").write_text("")
        self.scenario()
        self.assertEqual(1, self.go()[1]["heavy_queue"]["queue_tickets"])

    def test_the_store_is_never_changed(self):
        self.make_store()
        (self.store / "hold").write_text(json.dumps({"when": "w", "who": "x", "why": "y"}))
        before = sorted((p.name, p.stat().st_mtime_ns) for p in self.store.iterdir())
        self.scenario()
        self.go()
        self.assertEqual(before, sorted((p.name, p.stat().st_mtime_ns) for p in self.store.iterdir()))

    def test_an_absent_store_is_not_created(self):
        self.scenario()
        self.go()
        self.assertFalse(self.store.exists())


if __name__ == "__main__":
    unittest.main()
