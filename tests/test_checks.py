from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class Coverage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        tmp = Path(temp.name)
        skill = Path(__file__).resolve().parents[1] / "skills/adhdao"
        self.copy = tmp / "adhdao"
        shutil.copytree(skill, self.copy)
        self.file = tmp / "results.txt"

    def cli(self, *args, error=None):
        run = subprocess.run([sys.executable, self.copy / "scripts/checks.py", *args],
                             capture_output=True, text=True)
        if error:
            self.assertNotEqual(run.returncode, 0)
            self.assertIn(error, run.stderr)
        else:
            self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def change(self, path, before, after):
        f = self.copy / "references" / path
        old = f.read_text()
        self.assertIn(before, old)
        f.write_text(old.replace(before, after, 1))

    def test_focused_pass(self):
        selectors = self.cli("list", "X")
        self.assertIn("directory imports", selectors)
        self.assertIn("Skip sign-in changes", selectors)
        self.assertNotIn("Drop page two", selectors)
        self.assertNotIn("Partial results", selectors)
        item = self.cli("show", "X02")
        self.assertIn("Drop page two", item)
        self.assertIn("complete in-scope snapshot", item)
        self.assertNotIn("Pat direct", item)
        self.cli("show", "Z999", error="Unknown checks")
        self.cli("list", "unknown", error="Unknown families")

    def test_complete_review(self):
        lines = self.cli("start", "r1").splitlines()
        self.assertGreaterEqual(len(lines) - 1, 276)
        self.file.write_text("\n".join(lines))
        self.cli("verify", "r1", self.file, error="placeholder")
        rows = [s.replace("? ?", "irrelevant isolated example") for s in lines]
        self.file.write_text("\n".join(rows))
        report = self.cli("verify", "r1", self.file)
        self.assertIn(f"irrelevant={len(rows)-1}", report)
        self.file.write_text("\n".join(rows[:-1]))
        self.cli("verify", "r1", self.file, error="Missing")

    def test_empty_duplicate_or_unexplained_results(self):
        stamp = self.cli("start", "r1", "B01").splitlines()[0]
        good = "B01 supported replay A B then C B gave one receipt per ID"
        for bad, message in [("", "Missing"), (good, "duplicate"), ("B02 supported", "needs"),
                             ("B02 open ?", "placeholder"), ("B02 yes fine", "result"),
                             ("B* supported ok", "Unexpected"), ("X01 open no log", "Unexpected")]:
            with self.subTest(row=bad):
                self.file.write_text(f"{stamp}\n{good}\n{bad}\n")
                self.cli("verify", "r1", self.file, "B01", error=message)

    def test_stale_revision_selection_and_evidence(self):
        stamp, *keys = self.cli("start", "r1", "B01", "B02").splitlines()
        self.assertEqual(keys, ["B01 ? ?", "B02 ? ?"])
        self.file.write_text(stamp + "\nB01 contradicted receipt moved to C\nB02 open retry untested\n")
        report = self.cli("verify", "r1", self.file, "B02")
        self.assertIn("contradicted=1 open=1", report)
        self.cli("verify", "r2", self.file, "B01", error="revision")
        self.cli("verify", "r1", self.file, error="selection")
        self.change("batches-guide.md", "Key receipts", "Check receipts")
        self.cli("verify", "r1", self.file, "B01", error="content")

    def test_deleted_exclusion(self):
        self.change("access.md", "Skip sign-in", "Ignore sign-in")
        self.cli("list", error="trigger")

    def test_missing_link(self):
        self.change("access.md", "#x02", "#x01")
        self.cli("list", error="target")

    def test_missing_group_file(self):
        (self.copy / "references/batches-guide.md").unlink()
        self.cli("list", error="Missing or unrouted guide")

    def test_missing_case(self):
        self.change("delivery-guide.md", "## L09", "## L08")
        self.cli("list", error="headings")

    def test_pointing_and_calling_category_skips(self):
        stamp = self.cli("start", "r1").splitlines()[0]
        families = ["G", "T", "C", "A", "P", "R", "D", "X", "L", "S", "N", "U", "E"]
        rows = [stamp, *(f"{f} skip untouched in isolated batch edit" for f in families),
                "B01 supported replayed A B then C B cleanly",
                "B02 skip single-item handler has no mixed rows",
                "B03-B04 skip fixed batch size with no bisection"]
        self.file.write_text("\n".join(rows) + "\n")
        report = self.cli("verify", "r1", self.file)
        self.assertIn("276 accounted for", report)
        self.assertIn("supported=1", report)
        self.assertIn("skip=275", report)

        for bad_reason in ("?", "-", "todo", "pending", "n/a", "n/a.", "none", "skipped."):
            with self.subTest(reason=bad_reason):
                bad = [r if not r.startswith("P skip ") else f"P skip {bad_reason}" for r in rows]
                self.file.write_text("\n".join(bad) + "\n")
                self.cli("verify", "r1", self.file, error="placeholder")

        self.file.write_text("\n".join([*rows, "P01 irrelevant overlap"]) + "\n")
        self.cli("verify", "r1", self.file, error="duplicate")

        self.file.write_text("\n".join(r for r in rows if not r.startswith("P skip ")) + "\n")
        self.cli("verify", "r1", self.file, error="Missing")

        bad_verb = [r if not r.startswith("P skip ") else "P supported bogus" for r in rows]
        self.file.write_text("\n".join(bad_verb) + "\n")
        self.cli("verify", "r1", self.file, error="skip")

    def test_structural_privacy_path_check(self):
        import importlib.util
        check_path = Path(__file__).resolve().parent / "check.py"
        spec = importlib.util.spec_from_file_location("adhdao_check", check_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        clean = "Run scripts/checks.py from ~/.agents/skills/adhdao/ or /var/log/app.log (~10 ms)."
        self.assertEqual(mod.find_private_path_leaks(clean), [])
        self.assertEqual(mod.find_private_path_leaks("Skills live in ~/.agents."), [])

        leaks = [
            "Read /" + "Users/alice/private/notes.md",
            "Read /" + "users/alice/notes.md",
            "Read /private/" + "Users/alice/notes.md",
            "Read /System/Volumes/Data/" + "Users/alice/notes.md",
            "Open file:///" + "Users/alice/notes.md",
            "HOME=/" + "Users/alice",
            "cd /" + "home/bob",
            "Copy /" + "home/bob/secrets.txt",
            "Open C:\\" + "Users\\alice\\Desktop\\draft.md",
            "Open c:\\" + "users\\alice\\draft.md",
            "Open C:/" + "Users/alice/draft.md",
            "Edit ~/" + ".config/tool/config.json",
            "Token at ~/" + ".example/token",
            "Rule at ~/" + ".example",
            "Rule at ~/" + ".agents-private/rules.md",
            "Key at ~/" + ".ssh/id_ed25519",
            "Repo at ~/" + "projects/private-app",
            "File at ~/" + "Downloads/notes.md",
            "Dir at ~" + "alice/notes.md",
        ]
        for sample in leaks:
            with self.subTest(sample=sample):
                self.assertTrue(mod.find_private_path_leaks(sample), sample)

    def test_frontmatter_and_playbook_validators(self):
        import importlib.util
        check_path = Path(__file__).resolve().parent / "check.py"
        spec = importlib.util.spec_from_file_location("adhdao_check", check_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        mod.validate_skill_frontmatter("---\nname: adhdao\ndescription: Good single line.\n---\n# Body\n")
        with self.assertRaises(AssertionError):
            mod.validate_skill_frontmatter("---\nname: adhdao\ndescription: >-\n  Wrapped.\n---\n# Body\n")

        good_pb = (
            "# Demo · Playbook\n\n"
            "Links [Demo](demo.md) and [Demo cases](demo-guide.md).\n\n"
            "## Flow\n\n1. Step one.\n\n"
            "## Prior art\n\n"
            "- **System A:** First reference.\n"
            "- **System B:** Second reference.\n"
        )
        mod.validate_playbook("demo", good_pb)
        with self.assertRaises(AssertionError):
            mod.validate_playbook("demo", good_pb.split("## Prior art")[0] + "## Prior art\n")
        with self.assertRaises(AssertionError):
            mod.validate_playbook("demo", good_pb.replace("1. Step one.", "**Verification.** Copied."))

    def test_direct_session_prompt_validator(self):
        import importlib.util
        check_path = Path(__file__).resolve().parent / "check.py"
        spec = importlib.util.spec_from_file_location("adhdao_check", check_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        skill = Path(__file__).resolve().parents[1] / "skills/adhdao"
        refs = skill / "references"
        core = (skill / "SKILL.md").read_text(encoding="utf-8")
        interactive = (refs / "interactive.md").read_text(encoding="utf-8")
        blind_spots = (refs / "blind-spots.md").read_text(encoding="utf-8")
        memory = (refs / "memory.md").read_text(encoding="utf-8")
        mod.validate_direct_session_prompts(core, interactive, blind_spots, memory)

        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core.replace("(references/blind-spots.md)", "(references/interactive.md)", 1), interactive, blind_spots, memory)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core.replace("[backlog and commitment loop](references/interactive.md)", "backlog and commitment loop", 1), interactive, blind_spots, memory)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core.replace("backlog and commitment loop", "review notes", 1), interactive, blind_spots, memory)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive.replace("subagents", "workers", 1), blind_spots, memory)
        no_carry = "\n".join(line for line in interactive.splitlines() if "carry it forward" not in line)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, no_carry, blind_spots, memory)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive.replace("never run interactive prompts", "run interactive prompts", 1), blind_spots, memory)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, blind_spots.replace("remotely relevant", "rare", 1), memory)
        dropped_row = "\n".join(
            line for line in blind_spots.splitlines() if not line.startswith("| Scale, hot keys & pools |")
        )
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, dropped_row, memory)
        no_link_row = "\n".join(
            "| Scale, hot keys & pools | Traffic spikes? | Measure ceilings without check links. |"
            if line.startswith("| Scale, hot keys & pools |") else line
            for line in blind_spots.splitlines()
        )
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, no_link_row, memory)
        malformed_row = "\n".join(
            "| Scale, hot keys & pools | only two cols |"
            if line.startswith("| Scale, hot keys & pools |") else line
            for line in blind_spots.splitlines()
        )
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, malformed_row, memory)
        no_signals = "\n".join(
            line for line in blind_spots.splitlines() if "Silly question, should we" not in line
        )
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, no_signals, memory)
        no_follow = blind_spots.split("## Follow the answer")[0]
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, no_follow, memory)
        no_backlog = interactive.split("## Work backlog and commitment loop")[0] + "## Handle corrections" + interactive.split("## Handle corrections")[1]
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, no_backlog, blind_spots, memory)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive.replace("never run backlog prompts", "run backlog prompts", 1), blind_spots, memory)
        no_transition = "\n".join(line for line in interactive.splitlines() if "list all work we could or should do next" not in line)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, no_transition, blind_spots, memory)
        for target, repl in (
            ("expand, organize and suggest a prioritized sorting", "write down a list"),
            ("replay that backlog across tangents", "forget that backlog"),
            ("`NOW.md`", "notes"),
            ("`IDEAS.md`", "notes"),
            ("never silently upgrading an idea into a commitment", "silently upgrading an idea into a commitment"),
        ):
            with self.subTest(backlog_mutation=target):
                with self.assertRaises(AssertionError):
                    mod.validate_direct_session_prompts(core, interactive.replace(target, repl, 1), blind_spots, memory)
        for target, repl in (
            ("Gently prod", "Silently wait for"),
            ("until they explicitly commit", "until you pick"),
            ("unless they explicitly ask to pause or stop", "even if they explicitly ask to pause or stop"),
            ("unless they explicitly ask to pause or stop", "without stopping"),
        ):
            with self.subTest(prod_mutation=target + "->" + repl):
                with self.assertRaises(AssertionError):
                    mod.validate_direct_session_prompts(core, interactive.replace(target, repl, 1), blind_spots, memory)
        for repl in ("wait for later", "do not start doing it together immediately"):
            with self.subTest(start_mutation=repl):
                with self.assertRaises(AssertionError):
                    mod.validate_direct_session_prompts(core, interactive.replace("start doing it together immediately", repl, 1), blind_spots, memory)
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, blind_spots, memory.replace("active sorted backlog, current commitment, ", "", 1))
        with self.assertRaises(AssertionError):
            mod.validate_direct_session_prompts(core, interactive, blind_spots, memory.replace(" or parked backlog option", "", 1))


if __name__ == "__main__":
    unittest.main()
