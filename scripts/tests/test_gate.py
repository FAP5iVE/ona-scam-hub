import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import gate, status


class SharedCases(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        shutil.copytree(gate.ROOT / "shared", self.root / "shared")
        spec = Path("docs/spec/09-FRONTEND-SPEC.md")
        (self.root / spec.parent).mkdir(parents=True)
        shutil.copyfile(gate.ROOT / spec, self.root / spec)
        self.enterContext(patch.object(gate, "ROOT", self.root))
        self.assertTrue(gate.shared_files_valid())

    def test_nonempty_but_changed_wording_fails(self):
        path = self.root / "shared/public-copy.json"
        copy = json.loads(path.read_text(encoding="utf-8"))
        copy["UNKNOWN"] = "Changed wording"
        path.write_text(json.dumps(copy), encoding="utf-8")
        self.assertFalse(gate.shared_files_valid())

    def test_an_identifier_type_needs_both_acceptance_and_rejection_examples(self):
        path = self.root / "shared/normalization-cases.json"
        cases = json.loads(path.read_text(encoding="utf-8"))
        for case in cases:
            if case["type"] == "social":
                case.pop("expected", None)
                case["error"] = "invalid_social"
        path.write_text(json.dumps(cases), encoding="utf-8")
        self.assertFalse(gate.shared_files_valid())

    def test_canonical_contact_values_stay_in_the_fixture_namespace(self):
        for kind, value in (
            ("phone", "+26500000"), ("website", "other.test"), ("email", "user@other.test"),
            ("email", "example.test"), ("social", " "),
        ):
            with self.subTest(kind=kind):
                self.assertFalse(gate.synthetic_value(kind, value))


class GroundHistory(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Local reviewer")
        self.git("config", "user.email", "review@example.test")
        self.git("config", "commit.gpgsign", "false")
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True)

    def record(self, *trailers):
        self.git("commit", "-q", "--allow-empty", "-m", "review", "-m", "\n".join(trailers))

    def test_gate_must_follow_all_task_trailers_on_main(self):
        self.record("Gate: G0")
        self.record(*(f"Task: {name}" for name in sorted(status.GROUND - {"ARC-09"})))
        self.assertFalse(gate.acceptance_ready(self.root))
        self.record("Task: ARC-09", "Task: G0")
        self.assertTrue(gate.acceptance_ready(self.root))
        self.assertNotIn("G0", status.completed_on_main(self.root))
        self.record("Gate: G0")
        self.assertIn("G0", status.completed_on_main(self.root))
        (self.root / "unreviewed").touch()
        self.assertFalse(gate.acceptance_ready(self.root))

    def test_owner_input_cannot_replace_a_missing_task(self):
        card, = status.parse_cards("## Wave 0\n| ARC-08 | ARC-02, I-1 | Shared | Done |")
        self.assertEqual(status.classify(card, set(), set(), {"ARC-02", "I-1"}), ("blocked", "ARC-02"))

    def test_g2_must_follow_all_wave_two_tasks(self):
        self.record(*(f"Task: {name}" for name in sorted(status.GROUND)), "Gate: G0")
        self.record(*(f"Task: {name}" for name in sorted(status.FOUNDATIONS)), "Gate: G1")
        self.record(*(f"Task: {name}" for name in sorted(status.WAVE_TWO - {"ARC-11"})), "Gate: G2")
        self.record("Task: ARC-11")
        self.assertNotIn("G2", status.completed_on_main(self.root))
        self.record("Gate: G2")
        self.assertIn("G2", status.completed_on_main(self.root))

    def test_g3_requires_both_deployment_cards(self):
        self.record(*(f"Task: {name}" for name in sorted(status.GROUND)), "Gate: G0")
        self.record(*(f"Task: {name}" for name in sorted(status.FOUNDATIONS)), "Gate: G1")
        self.record(*(f"Task: {name}" for name in sorted(status.WAVE_TWO)), "Gate: G2")
        self.record(*(f"Task: {name}" for name in sorted(status.WAVE_THREE - {"QA-02"})), "Gate: G3")
        self.record("Task: QA-02")
        self.assertNotIn("G3", status.completed_on_main(self.root))
        self.record("Gate: G3")
        self.assertIn("G3", status.completed_on_main(self.root))

    def test_branch_claims_and_gate_control_the_ready_list(self):
        plan = self.root / "docs/plan/03-IMPLEMENTATION-PLAN.md"
        plan.parent.mkdir(parents=True)
        plan.write_text("## Wave 1\n| BP-01 | G0 | API | Done |\n| DB-01 | G0 | SQL | Done |\n", encoding="utf-8")
        self.git("add", ".")
        self.record(*(f"Task: {name}" for name in sorted(status.GROUND)))
        self.git("branch", "feat/db-01-extensions")
        with patch.object(status, "ROOT", self.root), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(status.main(["--ready"]), 0)
            self.assertEqual(output.getvalue(), "")
            self.record("Gate: G0")
            self.assertEqual(status.main(["--ready"]), 0)
            self.assertEqual(output.getvalue(), "BP-01  wave 1  ready\n")


class GateCommand(unittest.TestCase):
    def test_frontend_gate_checks_unrounded_totals_and_each_credential_module(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            frontend = Path(folder)
            module = frontend / "src/lib/auth/exchange.ts"
            module.parent.mkdir(parents=True)
            module.touch()
            report = frontend / "coverage-summary.json"

            def metrics(statements, branches):
                return {
                    "statements": {"total": 1000, "covered": statements},
                    "branches": {"total": 1000, "covered": branches},
                }

            report.write_text(json.dumps({"total": metrics(800, 700), str(module): metrics(900, 850)}))
            self.assertTrue(gate.frontend_coverage(report, frontend))
            report.write_text(json.dumps({"total": metrics(800, 700), str(module): metrics(900, 849)}))
            self.assertFalse(gate.frontend_coverage(report, frontend))

    def test_failed_checks_cannot_be_overridden_by_owner_confirmation(self):
        args = ["0", "--scratch-db", "ona_test", "--confirm-owner-checks"]
        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(gate, "shared_files_valid", return_value=True),
            patch.object(gate, "acceptance_ready", return_value=True) as approval,
            patch.object(gate, "run", side_effect=[True, False, False, True, True, True]),
        ):
            self.assertEqual(gate.main(args), 1)
            self.assertEqual(gate.main(args), 1)
            approval.assert_not_called()
            self.assertEqual(gate.main(args), 0)
            approval.assert_called_once()


class FoundationsGate(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.run_step = self.enterContext(patch.object(gate, "run", return_value=True))
        self.args = ["1", "--scratch-db", "ona_test"]

    def test_task_register_matches_every_wave_one_card(self):
        path = gate.ROOT / "docs/plan/03-IMPLEMENTATION-PLAN.md"
        cards = status.parse_cards(path.read_text(encoding="utf-8"))
        self.assertEqual({card.name for card in cards if card.wave == 1}, status.FOUNDATIONS)

    def test_an_early_gate_does_not_open_the_next_wave(self):
        history = "".join(f"Task: {card}\n" for card in sorted(status.GROUND))
        history += "Gate: G0\nGate: G1\n"
        history += "".join(f"Task: {card}\n" for card in sorted(status.FOUNDATIONS))
        with patch.object(status, "git", return_value=history):
            self.assertNotIn("G1", status.completed_on_main(gate.ROOT))
        with patch.object(status, "git", return_value=history + "Gate: G1\n"):
            self.assertIn("G1", status.completed_on_main(gate.ROOT))

    def test_unfinished_or_missing_application_blocks_before_rebuild(self):
        with patch.object(gate, "git", side_effect=["main", ""]), patch.object(
            gate, "completed_on_main", return_value={"G0"} | (status.FOUNDATIONS - {"FP-07"})
        ):
            self.assertEqual(gate.main(self.args), 1)
        with patch.object(gate, "acceptance_ready", return_value=True), patch.object(
            Path, "is_file", return_value=False
        ):
            self.assertEqual(gate.main(self.args), 1)
        self.run_step.assert_not_called()

    def test_both_rebuilds_and_final_clean_tree_are_required(self):
        with (
            patch.object(gate, "acceptance_ready", return_value=True) as ready,
            patch.object(Path, "is_file", return_value=True),
            patch.object(gate, "shared_files_valid", return_value=True),
        ):
            self.run_step.side_effect = [False, True, False, True, True, True, True]
            self.assertEqual(gate.main(self.args), 1)
            self.assertEqual(gate.main(self.args), 1)
            ready.side_effect = [True, False, True, True]
            self.assertEqual(gate.main(self.args), 1)
            self.assertEqual(gate.main(self.args), 0)
            first, second = self.run_step.call_args_list[-2:]
            self.assertEqual(first.args[1:], ("scripts/local_checks.py", "--group", "database",
                                               "--scratch-db", "ona_test"))
            self.assertEqual(second.args[1:], ("scripts/check", "--scratch-db", "ona_test"))
