"""Unit tests for wno.py, the front door; check.py; and the deprecated
fold.py / mega-fold.py names with their forwarded view flags (kept one release)."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, "demo-deltas.wno")


def run(*args):
    return subprocess.run([sys.executable, *args], capture_output=True,
                          text=True, cwd=ROOT, timeout=60)


class TestWno(unittest.TestCase):
    def test_help_lists_every_command(self):
        r = run("wno.py", "--help")
        self.assertEqual(r.returncode, 0)
        for cmd in ("replay", "check", "render", "frontier", "digest", "basis", "query",
                    "trouble", "extract", "merge", "split", "mega-replay",
                    "term-table"):
            self.assertIn(f"wno.py {cmd}", r.stdout)

    def test_unknown_command(self):
        r = run("wno.py", "frobnicate")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown command", r.stderr)

    def test_dispatch_matches_the_script(self):
        for cmd, script, extra in (("frontier", "frontier.py", ["--upto", "4"]),
                                   ("digest", "digest.py", []),
                                   ("replay", "replay.py", ["--snapshot"]),
                                   ("check", "check.py", []),
                                   ("query", "query.py", ["frame=constraint"]),
                                   ("trouble", "trouble.py", [])):
            via = run("wno.py", cmd, DEMO, *extra)
            direct = run(script, DEMO, *extra)
            self.assertEqual(via.returncode, 0, via.stderr)
            self.assertEqual(via.stdout, direct.stdout, cmd)


class TestCheck(unittest.TestCase):
    def test_clean_log_exits_zero(self):
        r = run("check.py", DEMO)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("validation     : OK", r.stdout)

    def test_problems_exit_one_through_the_front_door_too(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".wno", delete=False) as f:
            f.write("(delta :turn 1 (add (edge (supports zz yy))))")
        try:
            for r in (run("check.py", f.name), run("wno.py", "check", f.name)):
                self.assertEqual(r.returncode, 1)
                self.assertIn("dangling ref zz", r.stdout)
        finally:
            os.unlink(f.name)

    def test_replay_output_has_no_validation(self):
        r = run("replay.py", DEMO)
        self.assertNotIn("validation", r.stdout)
        self.assertIn("nodes          :", r.stdout)


class TestDeprecatedNames(unittest.TestCase):
    def test_fold_prints_the_old_combined_output_with_a_note(self):
        old = run("fold.py", DEMO, "--snapshot")
        stats = run("replay.py", DEMO).stdout
        check = run("check.py", DEMO).stdout
        snap = run("replay.py", DEMO, "--snapshot").stdout[len(stats):]
        self.assertEqual(old.stdout, stats + check + snap)
        self.assertIn("deprecated", old.stderr)

    def test_wno_fold_and_mega_fold_still_dispatch(self):
        self.assertEqual(run("wno.py", "fold", DEMO).stdout, run("fold.py", DEMO).stdout)
        r = run("mega-fold.py", "--help")
        self.assertIn("deprecated", r.stderr)
        self.assertIn("mega-replay", r.stdout + r.stderr)

    def test_fold_module_keeps_fold_as_replay(self):
        sys.path.insert(0, ROOT)
        import fold
        import replay
        self.assertIs(fold.fold, replay.replay)
        self.assertIs(fold.Graph, replay.Graph)


class TestForwardedFlags(unittest.TestCase):
    def test_old_flags_still_answer_with_a_note(self):
        for flag, script in (("--frontier", "frontier.py"), ("--digest", "digest.py")):
            old = run("fold.py", DEMO, "--upto", "3", flag)
            new = run(script, DEMO, "--upto", "3")
            self.assertEqual(old.stdout, new.stdout, flag)
            self.assertIn("deprecated", old.stderr)

    def test_old_query_flags(self):
        self.assertEqual(run("fold.py", DEMO, "--query", "frame=claim").stdout,
                         run("query.py", DEMO, "frame=claim").stdout)
        self.assertEqual(run("fold.py", DEMO, "--stale", "2").stdout,
                         run("query.py", DEMO, "--stale", "2").stdout)


if __name__ == "__main__":
    unittest.main()
