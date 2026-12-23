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
        shutil.copy(REAL / "agents" / "models.toml", self.tmp / "agents" / "models.toml")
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


class Cost(Base):
    def set_budget(self, daily=0, ticket=0):
        f = self.tmp / "agents" / "tiers.toml"
        t = f.read_text().replace("daily_units = 0", f"daily_units = {daily}").replace("ticket_units = 0", f"ticket_units = {ticket}")
        f.write_text(t)

    def test_light_mode_drops_agent_defaults_but_keeps_safety_floors(self):
        self.assertIn("T2 (architect)", self.ok("tier", "--agent", "host-agent"))
        self.ok("mode", "light")
        self.assertIn("T0 (scout) [light mode]", self.ok("tier", "--agent", "host-agent"))
        self.assertIn("T1 (builder)", self.ok("tier", "--agent", "host-agent", "--room", "kitchen"))
        self.assertIn("T2 (architect)", self.ok("tier", "--agent", "host-agent", "--room", "safe-room"))
        self.assertIn("T2 (architect)", self.ok("tier", "--class", "security"))
        self.ok("mode", "auto")
        self.assertIn("T2 (architect)", self.ok("tier", "--agent", "host-agent"))

    def test_env_overrides_the_mode_file(self):
        self.ok("mode", "normal")
        os.environ["MEMCTL_MODE"] = "light"
        self.addCleanup(os.environ.pop, "MEMCTL_MODE", None)
        self.assertIn("light (MEMCTL_MODE)", self.ok("mode"))

    def test_light_mode_allows_only_a_safety_elevation_and_only_one(self):
        tid = self.new_ticket("--class", "search")
        self.ok("mode", "light")
        err = self.bad("ticket", "elevate", tid, "--to", "T1", "--reason", "design-choice: two defensible ways to do it")
        self.assertIn("safety", err)
        self.assertNotIn("design-choice,", err)
        self.ok("ticket", "elevate", tid, "--to", "T1", "--reason", "safety: touches the auth keystore path")
        self.assertIn("light-mode cap", self.bad("ticket", "elevate", tid, "--to", "T2", "--reason", "safety: and the money path too"))

    def test_light_mode_shrinks_recall_and_packets(self):
        tid = self.new_ticket()
        normal = self.ok("packet", tid, "--to", "claude")
        self.ok("mode", "light")
        light = self.ok("packet", tid, "--to", "claude")
        self.assertIn("Mode is **light**", light)
        self.assertIn("Light mode: keep it small", light)
        self.assertNotIn("Light mode: keep it small", normal)
        self.assertIn("exact model id you ran on", light)

    def test_ledger_report_and_savings(self):
        self.ok("cost", "log", "--runtime", "claude", "--tier", "T0", "--tokens-in", "1000", "--tokens-out", "250")
        self.ok("cost", "log", "--runtime", "claude", "--tier", "T2", "--units", "50", "--agent", "x")
        out = self.ok("cost", "report", "--by", "tier")
        self.assertIn("T0", out)
        self.assertIn("total", out)
        self.assertIn("saved by tiering", out)
        import json
        data = json.loads(self.ok("cost", "report", "--json"))
        self.assertEqual(data["units"], 52.0)  # T0: 1 x (1000 + 4 x 250) / 1000 = 2, T2: 50
        self.assertGreater(data["saved_pct"], 0)
        self.assertIn("no such", self.bad("cost", "log", "--runtime", "nope", "--tier", "T0").replace("unknown runtime", "no such"))
        self.assertIn("negative", self.bad("cost", "log", "--runtime", "claude", "--tier", "T0", "--tokens-in", "-5"))

    def test_unpinned_runtime_bills_at_session_tier_and_is_flagged(self):
        out = self.ok("cost", "log", "--runtime", "antigravity", "--tier", "T0", "--units", "1")
        self.assertIn("pin-leak", out)
        self.assertIn("at T2", out)
        self.assertIn("could not pin" if False else "cannot pin a model", self.run_cli("tier", "--runtime", "antigravity", "--class", "search")[2])

    def test_bigger_model_than_the_tier_is_billed_up(self):
        out = self.ok("cost", "log", "--runtime", "gemini", "--tier", "T0", "--model", "gemini-3-pro-preview", "--tokens-in", "1000")
        self.assertIn("model-above-tier", out)
        self.assertIn("at T2", out)
        out = self.ok("cost", "log", "--runtime", "gemini", "--tier", "T0", "--model", "gemini-3-flash-preview", "--tokens-in", "1000")
        self.assertNotIn("[", out)
        self.assertIn("unknown-model", self.ok("cost", "log", "--runtime", "gemini", "--tier", "T0", "--model", "mystery-9"))

    def test_light_mode_refuses_a_leaky_runtime_and_normal_only_warns(self):
        tid = self.new_ticket("--class", "search")
        code, _, err = self.run_cli("ticket", "claim", tid, "--as", "a@antigravity")
        self.assertEqual(code, 0)
        self.assertIn("warn:", err)
        self.ok("ticket", "release", tid, "--as", "a@antigravity")
        self.ok("mode", "light")
        self.assertIn("--allow-leak", self.bad("ticket", "claim", tid, "--as", "a@antigravity"))
        self.assertIn("--allow-leak", self.bad("packet", tid, "--to", "antigravity"))
        self.ok("ticket", "claim", tid, "--as", "a@antigravity", "--allow-leak")
        self.ok("ticket", "release", tid, "--as", "a@antigravity")
        self.ok("ticket", "claim", tid, "--as", "a@gemini")

    def test_daily_budget_forces_light_then_stops_new_work_until_a_human_lifts_it(self):
        self.set_budget(daily=100)
        tid = self.new_ticket()
        self.assertIn("normal", self.ok("mode"))
        self.ok("cost", "log", "--runtime", "claude", "--tier", "T1", "--units", "85")
        self.assertIn("light (auto", self.ok("mode"))
        self.ok("ticket", "claim", tid, "--as", "a@claude")
        self.ok("ticket", "release", tid, "--as", "a@claude")
        self.ok("cost", "log", "--runtime", "claude", "--tier", "T1", "--units", "20")
        self.assertIn("--over-budget", self.bad("ticket", "claim", tid, "--as", "a@claude"))
        self.ok("ticket", "claim", tid, "--as", "a@claude", "--over-budget")

    def test_ticket_budget_stops_a_runaway_ticket(self):
        self.set_budget(ticket=10)
        tid, other = self.new_ticket(), self.new_ticket()
        self.ok("cost", "log", "--runtime", "claude", "--tier", "T1", "--ticket", tid, "--units", "12")
        self.assertIn("spent its 10 units", self.bad("ticket", "claim", tid, "--as", "a@claude"))
        self.assertIn("spent its 10 units", self.bad("ticket", "elevate", tid, "--to", "T2", "--reason", "safety: money path touched"))
        self.ok("ticket", "claim", other, "--as", "a@claude")

    def test_ingest_books_the_cost_and_flags_a_model_that_leaked_up(self):
        tid = self.new_ticket("--class", "search")
        res = self.tmp / "r.md"
        res.write_text(f"---\nkind: memctl-result\nticket: {tid}\nstatus: done\nby: a@gemini\nmodel: gemini-3-pro-preview\n"
                       "tokens_in: 2000\ntokens_out: 500\n---\n## Summary\nfound it\n")
        out = self.ok("ingest", str(res))
        self.assertIn("model-above-tier", out)
        self.assertIn("cost 100 units", out)  # T2: 25 x (2000 + 4 x 500) / 1000
        self.assertIn(tid, self.ok("cost", "report", "--by", "ticket"))

    def test_audit_flags_inheriting_agent_files_and_passes_pinned_ones(self):
        d = self.tmp / ".gemini" / "agents"
        d.mkdir(parents=True)
        (d / "golang-agent.md").write_text("---\nname: golang-agent\nmodel: inherit\n---\nbody\n")
        code, out, _ = self.run_cli("cost", "audit")
        self.assertEqual(code, 1)
        self.assertIn("leak: gemini/golang-agent", out)
        (d / "golang-agent.md").write_text("---\nname: golang-agent\nmodel: gemini-3-flash-preview\n---\nbody\n")
        self.assertIn("0 agent files", self.run_cli("cost", "audit")[1])
        (d / "golang-agent.md").write_text("---\nname: golang-agent\nmodel: gemini-3-pro-preview\n---\nbody\n")
        self.assertIn("above its default T1", self.run_cli("cost", "audit")[1])

    def test_shipped_policy_pins_exported_agents_to_their_tier(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("export_agents", REAL / "scripts" / "export-agents.py")
        ex = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ex)
        self.assertTrue(ex.pins_tiers(self.tmp))
        files = ex.render(REAL, ex.pins_tiers(self.tmp))
        self.assertIn('model: "gemini-3-flash-preview"', files[".gemini/agents/golang-agent.md"])
        self.assertNotIn("inherit", files[".qwen/agents/golang-agent.md"].split("---")[1])
        f = self.tmp / "agents" / "tiers.toml"
        f.write_text(f.read_text().replace("apply_tiers = true", "apply_tiers = false"))
        self.assertFalse(ex.pins_tiers(self.tmp))

    def test_lint_rejects_bad_cost_policy(self):
        (self.tmp / ".claude" / "agent-memory").mkdir(parents=True)
        f = self.tmp / "agents" / "tiers.toml"
        f.write_text(f.read_text().replace('elevation_triggers = ["safety"]', 'elevation_triggers = ["vibes"]').replace('pin = "none"', 'pin = "maybe"'))
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 1)
        self.assertIn("vibes", out)
        self.assertIn("pin must be", out)

    def test_the_real_policy_lints_clean_of_cost_errors(self):
        pol = memctl.tomllib.loads((REAL / "agents" / "tiers.toml").read_text())
        for rt, r in pol["runtimes"].items():
            self.assertIn(r.get("pin", "model"), ("model", "session", "none"), rt)
        self.assertEqual(pol["runtimes"]["antigravity"]["pin"], "none")


class Models(Base):
    def pick(self, *argv):
        import json
        return json.loads(self.ok("model", "pick", *argv, "--json"))

    def test_constraint_sets_effort_and_prefers_by_its_rule(self):
        self.assertEqual(self.pick("--runtime", "claude", "--class", "search")["effort"], "medium")
        r = self.pick("--runtime", "claude", "--class", "search", "--constraint", "cost")
        self.assertEqual((r["model"], r["effort"], r["tier"]), ("claude-haiku-5-5", "low", "T0"))
        self.assertEqual(self.pick("--runtime", "claude", "--class", "implement", "--constraint", "quality")["effort"], "high")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "design", "--constraint", "quality")["model"], "claude-fable-5-1")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "design", "--constraint", "cost")["model"], "claude-opus-5-5")

    def test_floors_beat_the_constraint_and_light_mode(self):
        self.assertEqual(self.pick("--runtime", "claude", "--class", "security", "--constraint", "cost")["effort"], "high")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "implement", "--room", "safe-room", "--effort", "low")["effort"], "high")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "implement", "--room", "kitchen", "--constraint", "cost")["effort"], "medium")
        self.ok("mode", "light")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "implement", "--constraint", "quality")["effort"], "medium")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "design", "--constraint", "quality")["effort"], "high")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "design", "--effort", "max")["effort"], "max")
        self.assertEqual(self.pick("--runtime", "claude", "--class", "search")["effort"], "low")

    def test_effort_is_clamped_to_what_the_model_supports(self):
        r = self.pick("--runtime", "gemini", "--class", "implement", "--effort", "medium")
        self.assertEqual((r["effort"], r["native"]), ("low", "thinking_level=low"))
        self.assertTrue(any("supports" in n for n in r["notes"]))

    def test_need_filters_on_tags_and_a_higher_tier_is_flagged_as_an_elevation(self):
        self.assertEqual(self.pick("--runtime", "gemini", "--class", "design", "--need", "multimodal")["model"], "gemini-3-pro-preview")
        self.assertIn("no model on claude", self.bad("model", "pick", "--runtime", "claude", "--class", "search", "--need", "nope"))
        self.ok("model", "add", "--id", "q-vision", "--runtime", "qwen", "--tiers", "T2", "--tags", "vision")
        r = self.pick("--runtime", "qwen", "--class", "implement", "--need", "vision")
        self.assertEqual((r["model"], r["tier"], r["raised"]), ("q-vision", "T2", True))
        tid = self.new_ticket()
        self.assertIn("elevation", self.bad("packet", tid, "--to", "qwen", "--need", "vision"))

    def test_user_models_override_disable_and_load_from_an_env_path(self):
        self.ok("model", "add", "--id", "mine", "--runtime", "qwen", "--tiers", "T1", "--tags", "coding,fast", "--cost", "0.5",
                "--efforts", "low,high", "--directive", "Prefer small diffs.")
        self.assertIn("mine", self.ok("model", "list", "--runtime", "qwen"))
        r = self.pick("--runtime", "qwen", "--class", "implement", "--constraint", "cost")
        self.assertEqual(r["model"], "mine")
        self.assertIn("Prefer small diffs.", r["directive"])
        self.ok("model", "remove", "qwen3.8-flash")
        self.assertIn("(disabled)", self.ok("model", "list", "--runtime", "qwen"))
        self.ok("model", "remove", "mine")
        self.assertNotIn("mine", self.ok("model", "list", "--runtime", "qwen"))
        self.assertNotEqual(self.pick("--runtime", "qwen", "--class", "implement")["model"], "qwen3.8-flash")
        alt = self.tmp / "elsewhere.toml"
        alt.write_text('[models."env-model"]\nruntime = "kimi"\ntiers = ["T0"]\ncost = 0.1\n')
        os.environ["MEMCTL_MODELS"] = str(alt)
        self.addCleanup(os.environ.pop, "MEMCTL_MODELS", None)
        self.assertEqual(self.pick("--runtime", "kimi", "--class", "search", "--constraint", "cost")["model"], "env-model")

    def test_bad_input_is_refused(self):
        self.assertIn("unknown runtime", self.bad("model", "add", "--id", "x", "--runtime", "nope", "--tiers", "T1"))
        self.assertIn("unknown tier", self.bad("model", "add", "--id", "x", "--runtime", "qwen", "--tiers", "T9"))
        self.assertIn("unknown effort", self.bad("model", "add", "--id", "x", "--runtime", "qwen", "--tiers", "T1", "--efforts", "turbo"))
        self.assertIn("--cost", self.bad("model", "add", "--id", "x", "--runtime", "qwen", "--tiers", "T1", "--cost", "0"))
        self.assertIn("model ids", self.bad("model", "add", "--id", "a b", "--runtime", "qwen", "--tiers", "T1"))
        self.assertIn("unknown constraint", self.bad("model", "pick", "--runtime", "claude", "--constraint", "vibes"))
        self.assertIn("unknown effort", self.bad("model", "pick", "--runtime", "claude", "--effort", "turbo"))
        self.assertIn("no model", self.bad("model", "remove", "ghost"))

    def test_packet_carries_effort_and_directive_and_ingest_scales_cost_by_effort(self):
        tid = self.new_ticket("--class", "review")
        out = self.ok("packet", tid, "--to", "claude", "--effort", "high")
        self.assertIn("Effort **high**", out)
        self.assertIn("Findings first, ranked", out)
        self.assertIn("effort: high", out)
        base = self.ok("cost", "log", "--runtime", "claude", "--tier", "T1", "--tokens-in", "1000")
        high = self.ok("cost", "log", "--runtime", "claude", "--tier", "T1", "--tokens-in", "1000", "--effort", "max")
        self.assertIn("logged 5 units", base)
        self.assertIn("logged 20 units", high)

    def test_lint_rejects_a_bad_catalog(self):
        (self.tmp / ".claude" / "agent-memory").mkdir(parents=True)
        f = self.tmp / "agents" / "models.toml"
        f.write_text(f.read_text().replace('prefer = "best"', 'prefer = "bestest"').replace('tiers = ["T0"]\ntags = ["fast", "cheap", "triage"', 'tiers = ["T7"]\ntags = ["fast", "cheap", "triage"', 1))
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 1)
        self.assertIn("prefer must be", out)
        self.assertIn("unknown tier 'T7'", out)

    def test_lint_warns_on_an_oversized_platform_file_only(self):
        (self.tmp / ".claude" / "agent-memory").mkdir(parents=True)
        (self.tmp / "platform").mkdir()
        (self.tmp / "platform" / "AGENTS.big.md").write_text("x" * (memctl.PLATFORM_WARN + 1))
        (self.tmp / "platform" / "AGENTS.small.md").write_text("x")
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 0)
        self.assertIn("AGENTS.big.md is", out)
        self.assertNotIn("AGENTS.small.md", out)

    def test_every_shipped_model_matches_the_policy(self):
        pol = memctl.tomllib.loads((REAL / "agents" / "tiers.toml").read_text())
        cat = memctl.tomllib.loads((REAL / "agents" / "models.toml").read_text())
        names = {n for r in pol["runtimes"].values() for n in r.values() if isinstance(n, str) and n.startswith(("gemini", "qwen", "kimi"))}
        self.assertLessEqual(names, set(cat["models"]), "tiers.toml names a model the catalog lacks")


if __name__ == "__main__":
    unittest.main()


class Specializations(Base):
    def pick(self, *argv):
        import json
        return json.loads(self.ok("model", "pick", *argv, "--json"))

    def test_agent_tier_comes_from_its_specialization(self):
        pol = memctl.policy()
        self.assertEqual(memctl.specialization(pol, "golang-agent")[0], "language")
        self.assertEqual(memctl.resolve_tier(pol, "market-research-agent"), "T0")
        self.assertEqual(memctl.resolve_tier(pol, "career-eng-agent"), "T1")
        self.assertEqual(memctl.resolve_tier(pol, "host-agent"), "T2")
        self.assertEqual(memctl.resolve_tier(pol, "market-research-agent", room="kitchen"), "T1")  # floors still win

    def test_category_picks_the_model_best_for_the_work(self):
        self.assertEqual(self.pick("--runtime", "qwen", "--agent", "golang-agent")["model"], "qwen3-coder-plus")
        self.assertEqual(self.pick("--runtime", "qwen", "--agent", "customer-product-agent")["model"], "qwen3.8-flash")
        self.assertEqual(self.pick("--runtime", "claude", "--tier", "T2", "--category", "design")["model"], "claude-fable-5-1")
        self.assertEqual(self.pick("--runtime", "claude", "--tier", "T2", "--category", "coding")["model"], "claude-opus-5-5")
        # cost constraint: price decides, the category only breaks ties
        self.assertEqual(self.pick("--runtime", "qwen", "--agent", "golang-agent", "--constraint", "cost")["model"], "qwen3.8-flash")
        self.assertIn("unknown category", self.bad("model", "pick", "--runtime", "claude", "--category", "poetry"))

    def test_elevation_stops_at_the_owners_ceiling(self):
        tid = self.new_ticket("--class", "search")
        self.ok("ticket", "claim", tid, "--as", "market-research-agent@claude")
        self.ok("ticket", "elevate", tid, "--to", "T1", "--reason", "design-choice: two sources disagree on market size")
        err = self.bad("ticket", "elevate", tid, "--to", "T2", "--reason", "conflict: two reports disagree on it")
        self.assertIn("ceiling", err)
        self.ok("ticket", "elevate", tid, "--to", "T2", "--reason", "safety: the brief now touches billing data")

    def test_lint_requires_every_agent_in_exactly_one_specialization(self):
        (self.tmp / ".claude" / "agent-memory").mkdir(parents=True)
        d = self.tmp / "agents" / "misc"
        d.mkdir()
        (d / "stray-agent.md").write_text("---\nname: stray-agent\n---\n")
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 1)
        self.assertIn("stray-agent is in no specialization", out)
        f = self.tmp / "agents" / "tiers.toml"
        f.write_text(f.read_text().replace('agents = ["career-eng-agent"]', 'agents = ["career-eng-agent", "golang-agent"]'))
        self.assertIn("golang-agent is in both", self.run_cli("lint")[1])
