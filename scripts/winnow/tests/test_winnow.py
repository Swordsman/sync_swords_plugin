"""Unit tests for winnow.py — transcript parsing, form extraction, and the
procedural normalizer (id assignment, remapping, dedup, rejection), plus a
full replay-mode run of the orchestrator loop."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from replay import Graph, parse, tokenize, sx  # noqa: E402
from winnow import (GOAL_KNOBS, Normalizer, EXTRACTOR_SYSTEM,  # noqa: E402
                    NORMALIZER_SYSTEM, extract_forms,
                    extractor_system_for, normalizer_system_for,
                    parse_transcript, render_delta, replay_client,
                    resolve_goal_knobs, run)


def graph_from(src):
    g = Graph()
    for form in parse(tokenize(src)):
        g.apply(form)
    return g


class TestTranscript(unittest.TestCase):
    def test_parse_blocks(self):
        turns = parse_transcript(
            "[t1 user]\nhello\nworld\n\n[t2 assistant]\nreply\n")
        self.assertEqual(turns, [(1, "user", "hello\nworld"),
                                 (2, "assistant", "reply")])

    def test_ignores_preamble(self):
        turns = parse_transcript("junk before\n[t1 user]\nbody")
        self.assertEqual(len(turns), 1)


class TestExtractForms(unittest.TestCase):
    def test_pulls_ops_from_prose(self):
        text = ('Here are my notes:\n'
                '(add (claim x1 (has a b) :by user :src t1))\n'
                'and also\n(term foo :gloss "bar (baz)")\nDone!')
        forms = extract_forms(text)
        self.assertEqual([f[0] for f in forms], ["add", "term"])

    def test_unwraps_delta_wrapper(self):
        text = '(delta :turn 3 (add (claim x1 (has a b))) (del c9))'
        forms = extract_forms(text)
        self.assertEqual([f[0] for f in forms], ["add", "del"])

    def test_drops_unknown_heads_and_garbage(self):
        forms = extract_forms("(hello world) (add (claim x1 (p q))) (broken")
        self.assertEqual(len(forms), 1)


class TestNormalizer(unittest.TestCase):
    def test_serial_ids_continue_from_graph(self):
        g = graph_from("(delta :turn 1 "
                       "(add (claim c4 (has a b) :by user :src t1)))")
        ops, rejects = Normalizer(g).normalize(
            extract_forms('(add (claim x1 (has c d) :by user :src t2))'))
        self.assertEqual(ops[0][1][1], "c5")
        self.assertEqual(rejects, [])

    def test_placeholder_remap_in_edges(self):
        g = Graph()
        ops, rejects = Normalizer(g).normalize(extract_forms(
            '(add (claim x1 (has a b) :by user :src t1))'
            '(add (question x2 (is c d) :by user :src t1))'
            '(add (edge (answers x1 x2)))'))
        self.assertEqual(sx(ops[2]), "(add (edge (answers c1 q1)))")

    def test_r11_dedup_identical_payload(self):
        g = graph_from("(delta :turn 1 "
                       "(add (claim c1 (has a b) :by user :src t1)))")
        ops, _ = Normalizer(g).normalize(
            extract_forms('(add (claim x1 (has a b) :by user :src t3))'))
        self.assertEqual(ops, [])

    def test_r11_status_change_becomes_update(self):
        g = graph_from("(delta :turn 1 "
                       "(add (question q1 (is a b) :by user :src t1)))")
        ops, _ = Normalizer(g).normalize(extract_forms(
            '(add (question x1 (is a b) :status answered :by user :src t2))'))
        self.assertEqual(sx(ops[0]), "(update q1 :status answered)")

    def test_dedup_then_edge_targets_existing_node(self):
        g = graph_from("(delta :turn 1 "
                       "(add (claim c1 (has a b) :by user :src t1))"
                       "(add (question q1 (is c d) :by user :src t1)))")
        ops, _ = Normalizer(g).normalize(extract_forms(
            '(add (claim x9 (has a b) :by user :src t2))'
            '(add (edge (answers x9 q1)))'))
        self.assertEqual(sx(ops[0]), "(add (edge (answers c1 q1)))")

    def test_reject_unknown_refs(self):
        ops, rejects = Normalizer(Graph()).normalize(
            extract_forms('(update zz :status live)'
                          '(add (edge (supports aa bb)))'))
        self.assertEqual(ops, [])
        self.assertEqual(len(rejects), 2)

    def test_about_targets_term_accepted(self):
        g = graph_from(
            '(delta :turn 1 (term alpha :gloss "a")'
            '(add (question q1 (is x y) :by user :src t1)))')
        ops, rejects = Normalizer(g).normalize(
            extract_forms('(add (edge (about q1 alpha)))'))
        self.assertEqual(rejects, [])
        self.assertEqual(sx(ops[0]), "(add (edge (about q1 alpha)))")

    def test_about_targets_new_term_in_same_batch(self):
        g = graph_from(
            '(delta :turn 1 (add (question q1 (is x y) :by user :src t1)))')
        ops, rejects = Normalizer(g).normalize(
            extract_forms('(term beta :gloss "b")'
                          '(add (edge (about q1 beta)))'))
        self.assertEqual(rejects, [])

    def test_non_about_edge_to_term_rejected(self):
        g = graph_from(
            '(delta :turn 1 (term alpha :gloss "a")'
            '(add (question q1 (is x y) :by user :src t1)))')
        ops, rejects = Normalizer(g).normalize(
            extract_forms('(add (edge (supports q1 alpha)))'))
        self.assertEqual(len(rejects), 1)
        self.assertIn("dangling", rejects[0])

    def test_annotation_order_enforced(self):
        ops, _ = Normalizer(Graph()).normalize(extract_forms(
            '(add (claim x1 (has a b) :src t1 :by user :conf 0.7))'))
        self.assertEqual(
            sx(ops[0]),
            "(add (claim c1 (has a b) :conf 0.7 :by user :src t1))")

    def test_term_dedup_against_registry(self):
        g = graph_from('(delta :turn 1 (term foo :gloss "x"))')
        ops, _ = Normalizer(g).normalize(extract_forms(
            '(term foo :gloss "x")(term bar :gloss "y")'))
        self.assertEqual([op[1] for op in ops], ["bar"])

    def test_term_canon_passthrough(self):
        g = Graph()
        ops, _ = Normalizer(g).normalize(extract_forms(
            '(term dbc :gloss "design by contract" :canon "Design_by_contract")'))
        self.assertEqual(ops[0][0], "term")
        self.assertEqual(ops[0][1], "dbc")
        from replay import anns as _anns
        ta = _anns(ops[0][2:])
        self.assertEqual(ta["canon"], "Design_by_contract")
        self.assertEqual(ta["gloss"], "design by contract")

    def test_term_canon_folds_into_graph(self):
        g = Graph()
        g.apply(parse(tokenize(
            '(delta :turn 1 '
            '(term dbc :gloss "design by contract" :canon "Design_by_contract")'
            '(add (claim c1 (uses project dbc) :by user :src t1)))'))[0])
        ta = dict(zip(g.terms["dbc"][::2], g.terms["dbc"][1::2]))
        # replay.py stores raw tail; anns() extracts it
        from replay import anns as _anns
        parsed = _anns(list(g.terms["dbc"]))
        self.assertEqual(parsed["canon"], "Design_by_contract")

    def test_edge_dedup(self):
        g = graph_from("(delta :turn 1 "
                       "(add (claim c1 (has a b) :by user :src t1))"
                       "(add (claim c2 (has c d) :by user :src t1))"
                       "(add (edge (supports c1 c2))))")
        ops, _ = Normalizer(g).normalize(
            extract_forms('(add (edge (supports c1 c2)))'))
        self.assertEqual(ops, [])

    def test_dangling_key_rejected_not_fatal(self):
        # seen live (DeepSeek flash, 2026-10-13): a key with no value after
        # it used to crash the whole run inside anns()
        ops, rejects = Normalizer(Graph()).normalize(extract_forms(
            '(add (claim x1 (has a b) :by))\n'
            '(add (claim x2 (has c d) :by user :src t1))'))
        self.assertEqual([op[1][1] for op in ops], ["c1"])
        self.assertTrue(any("without a value" in r for r in rejects))


FIXTURE = """\
(add (claim x1 (causes thing risk) :by user :src t1))
(add (question x2 (design system) :by user :src t1))
%%%
(term thing :gloss "the thing under discussion")
(add (claim x1 (causes thing risk) :by user :src t1))
(add (question x2 (design system) :by user :src t1))
%%%
(add (decision y1 (implement system approach) :by assistant :src t2))
(add (edge (answers y1 q1)))
(update q1 :status answered)
(add (claim x1 (causes thing risk) :by user :src t1))
%%%
(add (decision y1 (implement system approach) :by assistant :src t2))
(add (edge (answers y1 q1)))
(update q1 :status answered)
(add (claim x1 (causes thing risk) :by user :src t1))
"""

TRANSCRIPT = """\
[t1 user]
The thing causes risk. How should we design the system?

[t2 assistant]
I'd implement the system with this approach. Also, the thing causes risk.
"""


class TestR14(unittest.TestCase):
    """Suppositions and conditionals."""
    SRC = """(delta :turn 1
      (add (claim c7 (excludes fuse-vfs partial-write) :status assumed :by user :src t1))
      (add (claim c8 (requires fuse-vfs journal) :by user :src t1 :neg true)))"""
    K = "(add (claim x1 (implies c7 c8) :by user :src t2))"

    def norm(self, src, text):
        return Normalizer(graph_from(src)).normalize(extract_forms(text))

    def test_normalizer_conditional_adds_depends(self):
        ops, rej = self.norm(self.SRC, self.K)
        self.assertEqual(rej, [])
        self.assertEqual(ops[0][:2], ["term", "implies"])
        self.assertEqual([sx(o) for o in ops[1:]],
                         ["(add (claim c9 (implies c7 c8) :by user :src t2))",
                          "(add (edge (depends c8 c7)))"])
        # already among the consequent's grounds, directly or through c5
        for grounds in ("(add (edge (depends c8 c7)))",
                        "(add (claim c5 (has a b) :by user :src t1))"
                        "(add (edge (depends c8 c5)))(add (edge (depends c5 c7)))"):
            ops, _ = self.norm(self.SRC[:-1] + grounds + ")", self.K)
            self.assertFalse([o for o in ops if o[0] == "add" and o[1][0] == "edge"])

    def test_normalizer_conditional_rejects_malformed(self):
        ops, rej = self.norm(self.SRC, "(add (claim x1 (implies c7 c7) :by user :src t2))"
                                       "(add (claim x2 (implies c7 c99) :by user :src t2))"
                                       "(add (claim x3 (implies x3 c8) :by user :src t2))")
        self.assertEqual((ops, len(rej)), ([], 3))
        self.assertTrue(all(r.startswith("conditional (implies") for r in rej))

    def test_normalizer_maps_provisional_ids_in_conditional(self):
        ops, rej = self.norm(self.SRC, """
          (add (claim x1 (uses vim rename-write) :status assumed :by user :src t2))
          (add (claim x2 (fits vim fuse-vfs) :by user :src t2))
          (add (claim x3 (implies x1 x2) :by user :src t2))
          (add (claim x4 (implies x5 c8) :by user :src t2))
          (add (claim x5 (uses emacs rename-write) :status assumed :by user :src t2))""")
        self.assertEqual(rej, [])
        lines = [sx(o) for o in ops]
        self.assertEqual(sum(o[0] == "term" for o in ops), 1)
        self.assertIn("(add (claim c11 (implies c9 c10) :by user :src t2))", lines)
        self.assertIn("(add (claim c12 (implies c13 c8) :by user :src t2))", lines)
        self.assertIn("(add (edge (depends c10 c9)))", lines)
        self.assertIn("(add (edge (depends c8 c13)))", lines)
        g = graph_from("(delta :turn 1 " + " ".join(lines) + ")")
        ops, _ = Normalizer(g).normalize(extract_forms(
            "(add (claim x1 (implies c9 c8) :by user :src t3))"))
        self.assertFalse([o for o in ops if o[0] == "term"])

    def test_normalizer_assumed_on_other_frames(self):
        ops, rej = self.norm(self.SRC + "(delta :turn 2 (add (decision d1 (use xz) :by user :src t2)))",
                             "(add (decision x1 (use journal) :status assumed :by user :src t3))"
                             "(add (action x2 (run fsx) :status assumed :by user :src t3))"
                             "(update d1 :status assumed)"
                             "(update c8 :status assumed)")
        self.assertEqual([sx(o) for o in ops],
                         ["(add (decision d2 (use journal) :status proposed :by user :src t3))",
                          "(update d1 :status proposed)",
                          "(update c8 :status assumed)"])
        self.assertEqual(rej, ["assumed is a claim status"])

    def test_prompts_carry_suppositions(self):
        from winnow import EXTRACTOR_SYSTEM, NORMALIZER_SYSTEM
        self.assertIn(":status assumed", EXTRACTOR_SYSTEM)
        self.assertIn("(implies SUPPOSITION CONCLUSION)", EXTRACTOR_SYSTEM)
        self.assertIn("R14", NORMALIZER_SYSTEM)
        self.assertIn("claim live/assumed/", NORMALIZER_SYSTEM)

class TestGoalKnobs(unittest.TestCase):
    """The --goal table: three profiles, explicit flags win."""

    def test_all_goals_resolve(self):
        self.assertEqual(set(GOAL_KNOBS), {"balanced", "lean", "complete"})
        for goal, knob in GOAL_KNOBS.items():
            for key in ("extractor_addendum", "normalizer_addendum",
                        "llm_normalize", "per_turn", "think"):
                self.assertIn(key, knob, goal)

    def test_balanced_keeps_todays_prompts_and_settings(self):
        self.assertEqual(extractor_system_for("balanced"), EXTRACTOR_SYSTEM)
        self.assertEqual(normalizer_system_for("balanced"), NORMALIZER_SYSTEM)
        self.assertTrue(GOAL_KNOBS["balanced"]["llm_normalize"])
        self.assertFalse(GOAL_KNOBS["balanced"]["per_turn"])
        self.assertEqual(GOAL_KNOBS["balanced"]["think"], "max")

    def test_lean_and_complete_addenda_are_in_built_prompts(self):
        lean_extractor = extractor_system_for("lean")
        lean_normalizer = normalizer_system_for("lean")
        complete_extractor = extractor_system_for("complete")
        complete_normalizer = normalizer_system_for("complete")
        self.assertIn("=== goal: lean ===", lean_extractor)
        self.assertIn("=== goal: lean ===", lean_normalizer)
        self.assertIn("=== goal: complete ===", complete_extractor)
        self.assertIn("=== goal: complete ===", complete_normalizer)
        self.assertNotIn("=== goal: lean ===",
                         extractor_system_for("balanced"))
        self.assertFalse(GOAL_KNOBS["lean"]["llm_normalize"])
        self.assertEqual(GOAL_KNOBS["lean"]["think"], "low")
        self.assertTrue(GOAL_KNOBS["complete"]["per_turn"])

    def test_explicit_flags_override_goal_knobs(self):
        from argparse import Namespace
        lean = resolve_goal_knobs(
            Namespace(think="high", per_turn=True, no_llm_normalizer=False),
            "lean")
        self.assertEqual(lean["think"], "high")
        self.assertTrue(lean["per_turn"])
        self.assertFalse(lean["llm_normalize"])
        balanced = resolve_goal_knobs(
            Namespace(think=None, per_turn=None, no_llm_normalizer=True),
            "balanced")
        self.assertFalse(balanced["llm_normalize"])
        self.assertEqual(balanced["think"], "max")
        self.assertFalse(balanced["per_turn"])

    def test_header_carries_goal(self):
        with tempfile.TemporaryDirectory() as d:
            tp = os.path.join(d, "t.txt")
            fp = os.path.join(d, "f.txt")
            op = os.path.join(d, "out.wno")
            open(tp, "w").write(TRANSCRIPT)
            open(fp, "w").write(FIXTURE)
            run(tp, op, replay_client(fp), llm_normalize=False,
                per_turn=True, verbose=False, goal="lean")
            text = open(op).read()
        self.assertIn(":profile (:goal lean)", text)

    def test_balanced_header_has_no_goal_marker(self):
        with tempfile.TemporaryDirectory() as d:
            tp = os.path.join(d, "t.txt")
            fp = os.path.join(d, "f.txt")
            op = os.path.join(d, "out.wno")
            open(tp, "w").write(TRANSCRIPT)
            open(fp, "w").write(FIXTURE)
            run(tp, op, replay_client(fp), llm_normalize=False,
                per_turn=True, verbose=False)
            text = open(op).read()
        self.assertNotIn(":goal", text)

    def test_unknown_goal_is_an_argparse_error(self):
        import subprocess
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory() as d:
            tp = os.path.join(d, "t.txt")
            open(tp, "w").write(TRANSCRIPT)
            r = subprocess.run(
                [sys.executable, os.path.join(here, "winnow.py"), tp,
                 "--out", os.path.join(d, "o.wno"),
                 "--goal", "verbose"],
                capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("invalid choice", r.stderr)


class TestSdkClientRequest(unittest.TestCase):
    """The anthropic-SDK backends: max effort, full output capacity, no cap
    (Joe, 2026-10-13). A stand-in `anthropic` module records the request."""

    def request_for(self, **kw):
        import types
        from winnow import anthropic_client
        seen = {}

        class Stream:
            def __init__(self, **req):
                seen.update(req)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def get_final_message(self):
                return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text="ok")])

        fake = types.ModuleType("anthropic")
        fake.Anthropic = lambda **_: types.SimpleNamespace(
            messages=types.SimpleNamespace(stream=Stream))
        saved = sys.modules.get("anthropic")
        sys.modules["anthropic"] = fake
        try:
            self.assertEqual(anthropic_client("m", **kw)("sys", "hi"), "ok")
        finally:
            if saved is None:
                sys.modules.pop("anthropic")
            else:
                sys.modules["anthropic"] = saved
        return seen

    def test_claude_gets_max_effort_and_full_capacity(self):
        req = self.request_for()
        self.assertEqual(req["output_config"], {"effort": "max"})
        self.assertEqual(req["max_tokens"], 128000)

    def test_deepseek_gets_its_full_capacity(self):
        from winnow import MAX_OUTPUT_TOKENS
        req = self.request_for(max_tokens=MAX_OUTPUT_TOKENS["deepseek"])
        self.assertEqual(req["max_tokens"], 393216)


class TestDeepseekEffort(unittest.TestCase):
    """winnow runs think at max unless told otherwise (Joe, 2026-10-13)."""

    def call(self, system="sys", user="hi", **kw):
        """Run deepseek_client against a fake ds; return what it saw."""
        import json
        from winnow import deepseek_client
        with tempfile.TemporaryDirectory() as d:
            fake, log = os.path.join(d, "ds"), os.path.join(d, "seen")
            with open(fake, "w") as f:
                f.write(
                    f"#!{sys.executable}\nimport json, sys\n"
                    "a = sys.argv[1:]\n"
                    "read = lambda flag: open(a[a.index(flag) + 1]).read()\n"
                    f"json.dump({{'argv': a, 'system': read('--system-file'), "
                    "'task': read('--task-file'), 'stdin': sys.stdin.read()}, "
                    f"open({log!r}, 'w'))\nprint('ok')\n")
            os.chmod(fake, 0o755)
            self.assertEqual(deepseek_client("flash", ds_path=fake, **kw)(system, user), "ok")
            with open(log) as f:
                return json.load(f)

    def argv_for(self, **kw):
        return self.call(**kw)["argv"]

    def test_prompts_go_in_files_not_argv(self):
        # one argument over 128 KiB fails exec with E2BIG; argv shows in ps
        big = "x" * 300000
        seen = self.call(system="SYSTEM PROMPT", user=big)
        self.assertEqual((seen["system"], seen["task"]), ("SYSTEM PROMPT", big))
        self.assertFalse(any("SYSTEM PROMPT" in a or "xxxx" in a for a in seen["argv"]))
        self.assertEqual(seen["stdin"], "")      # never the caller's stdin

    def test_max_by_default(self):
        argv = self.argv_for()
        self.assertEqual(argv[argv.index("--think") + 1], "max")

    def test_re2_sends_no_effort(self):
        argv = self.argv_for(re2=True)
        self.assertNotIn("--think", argv)
        self.assertIn("--re2", argv)


class TestClaudePolicy(unittest.TestCase):
    """Only rule: a haiku extractor needs a checker that isn't haiku;
    everything else is allowed (Joe, 2026-10-13)."""

    def test_allowed(self):
        from winnow import claude_policy_error
        for model, checker in [("haiku", "sonnet"), ("haiku", "opus"),
                               ("sonnet", None), ("sonnet", "sonnet"),
                               ("sonnet", "haiku"), ("sonnet", "opus"),
                               ("opus", None), ("opus", "sonnet"),
                               ("opus", "opus"),
                               ("claude-haiku-5-5", "claude-sonnet-5-5"),
                               ("claude-opus-5-5", None)]:
            self.assertIsNone(claude_policy_error(model, checker),
                              (model, checker))

    def test_refused(self):
        from winnow import claude_policy_error
        for model, checker in [("haiku", None), ("haiku", "haiku"),
                               ("claude-haiku-5-5", None),
                               ("mystery-model", None),
                               ("sonnet", "gpt")]:
            self.assertIsNotNone(claude_policy_error(model, checker),
                                 (model, checker))

    def test_cli_refuses_unchecked_haiku(self):
        import subprocess
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory() as d:
            tp = os.path.join(d, "t.txt")
            open(tp, "w").write(TRANSCRIPT)
            r = subprocess.run(
                [sys.executable, os.path.join(here, "winnow.py"), tp,
                 "--out", os.path.join(d, "o.wno"),
                 "--backend", "claude-code", "--model", "haiku"],
                capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("checker", r.stderr)


class TestClaudeCodeClient(unittest.TestCase):
    """The claude-code backend runs an isolated `claude -p`: no tools, no
    hooks or plugins, max effort, prompt on stdin."""

    def test_isolated_call(self):
        import json
        from winnow import claude_code_client
        with tempfile.TemporaryDirectory() as d:
            fake, log = os.path.join(d, "claude"), os.path.join(d, "seen")
            with open(fake, "w") as f:
                f.write(
                    f"#!{sys.executable}\nimport json, os, sys\n"
                    "a = sys.argv[1:]\n"
                    "system = open(a[a.index('--system-prompt-file') + 1]).read()\n"
                    f"json.dump({{'argv': a, 'stdin': sys.stdin.read(), "
                    "'system': system, 'cwd': os.listdir('.'), "
                    "'raw': os.environ.get('LITTLEWING_RAW'), "
                    "'wno': os.environ.get('LITTLEWING_WNO')}, "
                    f"open({log!r}, 'w'))\nprint('ok')\n")
            os.chmod(fake, 0o755)
            call = claude_code_client("sonnet", claude_path=fake)
            self.assertEqual(call("SYS", "hello"), "ok")
            with open(log) as f:
                seen = json.load(f)
        argv = seen["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "sonnet")
        self.assertEqual(argv[argv.index("--effort") + 1], "max")
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project")
        for flag in ("-p", "--strict-mcp-config", "--disable-slash-commands",
                     "--no-session-persistence"):
            self.assertIn(flag, argv)
        self.assertEqual((seen["stdin"], seen["system"]), ("hello", "SYS"))
        self.assertEqual(seen["cwd"], [])        # nothing for it to load
        self.assertEqual((seen["raw"], seen["wno"]), ("off", "off"))


class TestChecker(unittest.TestCase):
    def test_checker_output_is_what_commits(self):
        extractor = "\n%%%\n".join([
            "(add (claim x1 (causes thing risk) :by user :src t1))\n"
            "(add (claim x9 (causes thing fire) :by user :src t1))",
            "(add (decision y1 (implement system approach) :by assistant :src t2))",
        ])
        checked = "\n%%%\n".join([
            "(add (claim x1 (causes thing risk) :by user :src t1))",
            "(add (decision y1 (implement system approach) :by assistant :src t2))",
        ])
        seen = []
        with tempfile.TemporaryDirectory() as d:
            tp, op = os.path.join(d, "t.txt"), os.path.join(d, "out.wno")
            ep, cp = os.path.join(d, "e.txt"), os.path.join(d, "c.txt")
            open(tp, "w").write(TRANSCRIPT)
            open(ep, "w").write(extractor)
            open(cp, "w").write(checked)
            check = replay_client(cp)
            g = run(tp, op, replay_client(ep), llm_normalize=False,
                    per_turn=True, verbose=False,
                    checker=lambda s, u: seen.append(u) or check(s, u))
        self.assertEqual(set(g.nodes), {"c1", "d1"})
        self.assertIn("(causes thing fire)", seen[0])
        self.assertIn("NEW TURNS:\n[t1 user]", seen[0])
        self.assertIn("CANDIDATE DELTA:", seen[0])


class TestOrchestratorReplay(unittest.TestCase):
    def test_full_loop(self):
        with tempfile.TemporaryDirectory() as d:
            tp = os.path.join(d, "t.txt")
            fp = os.path.join(d, "f.txt")
            op = os.path.join(d, "out.wno")
            open(tp, "w").write(TRANSCRIPT)
            open(fp, "w").write(FIXTURE)
            g = run(tp, op, replay_client(fp), llm_normalize=True,
                    per_turn=True, verbose=False)
            # t1: c1 + q1; t2: d1 + answers edge + q1 update;
            # restated claim deduped both times
            self.assertEqual(set(g.nodes), {"c1", "q1", "d1"})
            self.assertEqual(g.nodes["q1"]["status"], "answered")
            self.assertIn(("answers", "d1", "q1"), g.edges)
            self.assertEqual(g.validate(), [])
            # log itself must replay to the same graph
            g2 = Graph()
            for form in parse(tokenize(open(op).read())):
                if form[0] == "meta":
                    g2.set_meta(form)
                else:
                    g2.apply(form)
            self.assertEqual(set(g2.nodes), set(g.nodes))
            self.assertEqual(sorted(g2.edges), sorted(g.edges))


class TestRenderDelta(unittest.TestCase):
    def test_render_parses_back(self):
        ops = [["term", "foo", ":gloss", "x"],
               ["add", ["claim", "c1", ["has", "a", "b"],
                        ":by", "user", ":src", "t1"]]]
        text = render_delta(4, ops)
        form = parse(tokenize(text))[0]
        self.assertEqual(form[0], "delta")
        self.assertEqual(form[2], "4")


if __name__ == "__main__":
    unittest.main()
