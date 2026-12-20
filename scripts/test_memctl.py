#!/usr/bin/env python3
"""Tests for memctl.py. Run: python3 -m unittest scripts/test_memctl.py"""
import contextlib
import io
import os
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import memctl  # noqa: E402

REAL = pathlib.Path(__file__).resolve().parent.parent


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        (self.tmp / "agents").mkdir()
        shutil.copy(REAL / "agents" / "tiers.toml", self.tmp / "agents" / "tiers.toml")
        self._root = memctl.ROOT
        memctl.ROOT = self.tmp
        self.addCleanup(lambda: setattr(memctl, "ROOT", self._root))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_cli(self, *argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        old_in = sys.stdin
        if stdin is not None:
            sys.stdin = io.StringIO(stdin)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = memctl.main(list(argv))
        finally:
            sys.stdin = old_in
        return code, out.getvalue(), err.getvalue()

    def ok(self, *argv, **kw):
        code, out, err = self.run_cli(*argv, **kw)
        self.assertEqual(code, 0, err)
        return out

    def bad(self, *argv):
        code, _, err = self.run_cli(*argv)
        self.assertEqual(code, 1)
        return err

    def new_ticket(self, *extra):
        return self.ok("ticket", "new", "--title", "fix it", "--brief", "do the thing", *extra).strip()


class FrontMatter(unittest.TestCase):
    def test_round_trip_with_nested_metadata_and_lists(self):
        meta = {"name": "x", "description": "a: b", "metadata": {"type": "feedback", "runtimes": ["claude", "gemini"]}}
        got, body = memctl.parse(memctl.dump(meta, "hello\n"))
        self.assertEqual(got, meta)
        self.assertEqual(body.strip(), "hello")

    def test_parses_the_existing_team_memory_files(self):
        for f in (REAL / ".claude/agent-memory/stacy-agent").glob("*.md"):
            if f.name != "MEMORY.md":
                meta, _ = memctl.parse(f.read_text())
                self.assertIn(meta["metadata"]["type"], memctl.MEM_TYPES, f.name)


class Memory(Base):
    def add(self, name="a-lesson", scope="shared", **kw):
        args = ["add", "--scope", scope, "--type", kw.pop("type", "feedback"), "--name", name,
                "--description", kw.pop("description", "a lesson"), "--body", kw.pop("body", "Why: x")]
        for k, v in kw.items():
            args += [f"--{k}", v]
        return self.ok(*args)

    def test_add_writes_entry_and_index_and_lint_passes(self):
        self.add()
        d = self.tmp / ".claude/agent-memory/shared"
        self.assertTrue((d / "a-lesson.md").exists())
        self.assertIn("(a-lesson.md)", (d / "MEMORY.md").read_text())
        self.assertIn("0 errors", self.ok("lint"))

    def test_add_refuses_overwrite_without_update_and_updates_index_line_in_place(self):
        self.add()
        self.bad("add", "--scope", "shared", "--type", "feedback", "--name", "a-lesson", "--description", "d", "--body", "b")
        self.ok("add", "--scope", "shared", "--type", "feedback", "--name", "a-lesson", "--description", "newer", "--body", "b", "--update")
        idx = (self.tmp / ".claude/agent-memory/shared/MEMORY.md").read_text()
        self.assertEqual(idx.count("(a-lesson.md)"), 1)
        self.assertIn("newer", idx)

    def test_rejects_secret_bad_scope_bad_type_and_bad_name(self):
        self.assertIn("secret", self.bad("add", "--scope", "shared", "--type", "feedback", "--name", "k",
                                         "--description", "d", "--body", "token = ghp_" + "a" * 30))
        self.bad("add", "--scope", "runtime:nope", "--type", "feedback", "--name", "k", "--description", "d")
        self.bad("add", "--scope", "shared", "--type", "mood", "--name", "k", "--description", "d")
        self.bad("add", "--scope", "shared", "--type", "feedback", "--name", "Bad Name", "--description", "d")

    def test_lint_flags_unindexed_and_dead_links(self):
        self.add()
        d = self.tmp / ".claude/agent-memory/shared"
        (d / "orphan.md").write_text("---\nname: orphan\ndescription: o\nmetadata:\n  type: user\n---\nbody\n")
        (d / "MEMORY.md").write_text((d / "MEMORY.md").read_text() + "- [gone](gone.md) — x\n")
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 1)
        self.assertIn("orphan.md is not indexed", out)
        self.assertIn("dead link gone.md", out)

    def test_recall_orders_general_to_specific_filters_runtime_and_expiry(self):
        self.add("shared-one", body="shared body about gradle")
        self.add("gem-only", scope="runtime:gemini", type="reference", body="gemini body")
        self.add("agent-one", scope="agent:ios-agent", body="agent body")
        self.add("old", expires="2000-01-01", body="stale body")
        self.add("claude-gated", runtimes="claude", body="claude gated body")
        out = self.ok("recall", "--agent", "ios-agent", "--runtime", "gemini")
        self.assertLess(out.index("shared body"), out.index("gemini body"))
        self.assertLess(out.index("gemini body"), out.index("agent body"))
        self.assertNotIn("stale body", out)
        self.assertNotIn("claude gated body", out)
        self.assertIn("claude gated body", self.ok("recall", "--runtime", "claude"))

    def test_recall_budget_and_query(self):
        self.add("big", type="project", body="gradle " + "x" * 500)
        self.add("small", type="project", body="swift note")
        out = self.ok("recall", "--query", "swift", "--budget", "100")
        self.assertIn("swift note", out)
        self.assertNotIn("x" * 100, out)

    def test_host_agent_also_reads_team_memory(self):
        self.add("team-lesson", scope="agent:stacy-agent", body="team body")
        self.assertIn("team body", self.ok("recall", "--agent", "host-agent"))


class Tiers(Base):
    def test_room_and_class_set_the_floor(self):
        self.assertIn("T0 (scout)", self.ok("tier", "--class", "search"))
        self.assertIn("T1", self.ok("tier", "--class", "search", "--room", "kitchen"))
        self.assertIn("T2 (architect) -> claude:opus", self.ok("tier", "--class", "search", "--room", "safe-room", "--runtime", "claude"))
        self.assertIn("T2", self.ok("tier", "--agent", "host-agent"))

    def test_ticket_starts_at_floor_and_elevation_needs_a_named_trigger(self):
        tid = self.new_ticket("--class", "mechanical")
        self.assertIn("T0", self.ok("ticket", "list"))
        self.assertIn("trigger name", self.bad("ticket", "elevate", tid, "--to", "T1", "--reason", "feels hard"))
        self.ok("ticket", "elevate", tid, "--to", "T1", "--reason", "verify-failed-twice: pytest exit 1 both times")
        self.assertIn("not above", self.bad("ticket", "elevate", tid, "--to", "T1", "--reason", "conflict: x"))

    def test_elevation_cap_is_per_ticket_and_lowering_is_free(self):
        tid = self.new_ticket("--class", "mechanical")
        self.ok("ticket", "elevate", tid, "--to", "T1", "--reason", "safety: touches auth code")
        self.ok("ticket", "elevate", tid, "--to", "T2", "--reason", "conflict: two reports disagree")
        self.ok("ticket", "lower", tid, "--to", "T0", "--reason", "plan written, mechanical execution")
        self.assertIn("a human decides", self.bad("ticket", "elevate", tid, "--to", "T1", "--reason", "cross-boundary: wire contract changes"))

    def test_lowering_respects_the_room_floor(self):
        kt = self.new_ticket("--room", "kitchen")
        self.assertIn("T1", self.ok("ticket", "show", kt))
        self.assertIn("floor", self.bad("ticket", "lower", kt, "--to", "T0", "--reason", "cheaper"))


class Hardening(Base):
    def test_log_survives_done_and_reaches_the_packet(self):
        tid = self.new_ticket()
        self.ok("ticket", "claim", tid, "--as", "a@claude")
        self.ok("ticket", "done", tid, "--as", "a@claude", "--text", "summary\n## Brief\nHACK")
        _, body = memctl.load(tid)
        self.assertIn("claimed", memctl.section(body, "Log"))
        self.assertIn("do the thing", memctl.section(body, "Brief"))
        self.assertIn("claimed", self.ok("packet", tid, "--to", "gemini"))

    def test_ids_and_names_cannot_escape_their_directories(self):
        self.bad("drop", "../../../MEMORY-SYSTEM")
        self.bad("promote", "../x")
        self.bad("ticket", "show", "../proposed/x")
        self.bad("add", "--scope", "agent:runtime", "--type", "user", "--name", "x", "--description", "d")

    def test_owner_must_act_and_numeric_titles_round_trip(self):
        tid = self.new_ticket()
        self.ok("ticket", "claim", tid, "--as", "a@claude")
        self.assertIn("owned by", self.bad("ticket", "done", tid))
        self.assertIn("owned by", self.bad("ticket", "release", tid, "--as", "z@qwen"))
        t2 = self.ok("ticket", "new", "--title", "2026", "--brief", "b").strip()
        self.ok("ticket", "handoff", t2, "--to", "gemini", "--reason", "r")
        self.assertIn("2026", self.ok("packet", t2, "--to", "gemini"))

    def test_missing_dependency_is_a_clean_error(self):
        self.assertIn("no ticket", self.bad("ticket", "new", "--title", "t", "--depends", "T-20260101-abcd"))

    def test_secret_patterns(self):
        for bad in ('"api_key": "' + "k9" * 12 + '"', "AKIA" + "ABCDEFGHIJKLMNOP", "xoxb-1234567890-abcdef", "Bearer eyJhbGciOiJIUzI1NiJ9abc"):
            self.assertIn("secret", self.bad("ticket", "new", "--title", "t", "--brief", bad), bad)
        for fine in ("token: AbstractTokenProviderFactoryImpl", "secret: refactor-secret-handling-in-the-auth-module"):
            self.ok("ticket", "new", "--title", "t", "--brief", fine)

    def test_ingest_is_atomic_keeps_inner_headings_and_refuses_collisions(self):
        tid = self.new_ticket()
        res = self.tmp / "r.md"
        def write(extra):
            res.write_text(f"---\nkind: memctl-result\nticket: {tid}\nstatus: done\nby: x@qwen\n---\n## Summary\nok\n### Notes\nkept\n\n"
                           f"## Proposed memory\n{extra}")
        write("### one\ntype: feedback\ndescription: d\n\nWhy: x\n\n### How to apply\nbody heading\n\n### two\ntype: nope\ndescription: d\n\nb\n")
        self.assertIn("type:", self.bad("ingest", str(res)))
        self.assertIn("open", self.ok("ticket", "list", "--status", "open"))
        write("### one\ntype: feedback\ndescription: d\n\nWhy: x\n\n### How to apply\nbody heading\n")
        self.assertIn("1 memory proposal", self.ok("ingest", str(res)))
        self.assertIn("body heading", (self.tmp / ".claude/agent-memory-local/proposed/one.md").read_text())
        t2 = self.new_ticket()
        res.write_text(res.read_text().replace(tid, t2))
        self.assertIn("already waiting", self.bad("ingest", str(res)))

    def test_elevation_needs_real_evidence_and_tier_uses_agent_default_with_class(self):
        tid = self.new_ticket()
        self.bad("ticket", "elevate", tid, "--to", "T2", "--reason", "safety:")
        self.assertIn("T2", self.ok("tier", "--agent", "host-agent", "--class", "implement"))


class Board(Base):
    def test_claim_lease_conflict_release_and_done(self):
        tid = self.new_ticket()
        self.assertIn("claimed by ios-agent@claude", self.ok("ticket", "claim", tid, "--as", "ios-agent@claude"))
        self.assertIn("claimed by ios-agent@claude", self.bad("ticket", "claim", tid, "--as", "swift-agent@gemini"))
        self.ok("ticket", "release", tid, "--as", "ios-agent@claude")
        self.ok("ticket", "claim", tid, "--as", "swift-agent@gemini")
        self.ok("ticket", "done", tid, "--as", "swift-agent@gemini", "--text", "shipped")
        self.assertIn("shipped", self.ok("ticket", "show", tid))
        self.bad("ticket", "claim", tid, "--as", "swift-agent@gemini")

    def test_expired_lease_can_be_taken(self):
        tid = self.new_ticket()
        self.ok("ticket", "claim", tid, "--as", "a@claude")
        f = self.tmp / ".claude/agent-memory-local/board" / f"{tid}.md"
        f.write_text(memctl.re.sub(r"lease_until: .*", "lease_until: 2000-01-01T00:00:00Z", f.read_text()))
        self.assertIn("expired", self.ok("ticket", "list"))
        self.ok("ticket", "claim", tid, "--as", "b@claude")
        self.assertIn("positive", self.bad("ticket", "claim", tid, "--as", "b@claude", "--lease", "-5"))

    def test_dependencies_block_claim_until_done(self):
        dep = self.new_ticket()
        tid = self.new_ticket("--depends", dep)
        self.assertIn("not done", self.bad("ticket", "claim", tid, "--as", "a@claude"))
        self.ok("ticket", "claim", dep, "--as", "a@claude")
        self.ok("ticket", "done", dep, "--as", "a@claude")
        self.ok("ticket", "claim", tid, "--as", "a@claude")

    def test_handoff_targets_a_runtime(self):
        tid = self.new_ticket()
        self.ok("ticket", "claim", tid, "--as", "a@claude")
        self.assertIn("owned by a@claude", self.bad("ticket", "handoff", tid, "--to", "gemini", "--reason", "x"))
        self.ok("ticket", "handoff", tid, "--to", "gemini:swift-agent", "--reason", "needs Gemini's long context", "--as", "a@claude")
        self.assertIn("handed to gemini:swift-agent", self.bad("ticket", "claim", tid, "--as", "a@claude"))
        self.assertIn("handed to", self.bad("ticket", "claim", tid, "--as", "other-agent@gemini"))
        self.ok("ticket", "claim", tid, "--as", "swift-agent@gemini")

    def test_ticket_text_with_a_secret_is_refused(self):
        self.bad("ticket", "new", "--title", "t", "--brief", "password = " + "Abc123" * 5)

    def test_packet_is_self_contained_and_ingest_applies_result_and_proposals(self):
        self.ok("add", "--scope", "runtime:qwen", "--type", "reference", "--name", "q", "--description", "d", "--body", "qwen fact")
        tid = self.new_ticket("--room", "kitchen", "--paths", "shared/A.kt,web/B.tsx")
        out = self.ok("packet", tid, "--to", "qwen", "--from", "host-agent@claude")
        for needle in ("kind: memctl-packet", "do the thing", "platform/AGENTS.kotlin.md", "platform/AGENTS.react.md",
                       "named human reviewer", "qwen fact", "qwen3.8-flash", "memctl-result"):
            self.assertIn(needle, out)
        res = self.tmp / "result.md"
        res.write_text(f"---\nkind: memctl-result\nticket: {tid}\nstatus: done\nby: x@qwen\n---\n## Summary\nfixed\n\n"
                       "## Evidence\nran tests, exit 0\n\n## Proposed memory\n### use-fakes\nscope: shared\ntype: feedback\n"
                       "description: Prefer fakes\n\nWhy: mocks hid a bug.\n")
        self.assertIn("1 memory proposal", self.ok("ingest", str(res)))
        self.assertIn("done", self.ok("ticket", "list"))
        self.assertIn("use-fakes", self.ok("proposals"))
        self.assertFalse((self.tmp / ".claude/agent-memory/shared/use-fakes.md").exists())
        self.ok("promote", "use-fakes")
        self.assertIn("mocks hid a bug", (self.tmp / ".claude/agent-memory/shared/use-fakes.md").read_text())
        self.assertNotIn("use-fakes", self.ok("proposals"))
        self.assertIn("already done", self.bad("ingest", str(res)))

    def test_needs_elevation_reopens_the_ticket(self):
        tid = self.new_ticket()
        self.ok("ticket", "claim", tid, "--as", "a@kimi")
        res = self.tmp / "r.md"
        res.write_text(f"---\nkind: memctl-result\nticket: {tid}\nstatus: needs-elevation\nby: a@kimi\n---\n## Summary\ndesign-choice: two ways\n")
        self.assertIn("ticket elevate", self.ok("ingest", str(res)))
        self.assertIn("open", self.ok("ticket", "list", "--status", "open"))


if __name__ == "__main__":
    unittest.main()
