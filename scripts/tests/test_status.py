import unittest

from scripts.status import classify, parse_cards


class StatusTests(unittest.TestCase):
    def test_needs_local_completion_and_previous_gate(self):
        cards = parse_cards(
            "## Wave 0 · Ground\n"
            "| ARC-02 | ARC-01 | Specs | Ready |\n"
            "## Wave 1 · Foundations\n"
            "| DB-01 | ARC-02 | SQL | Ready |\n"
        )
        arc, database = cards
        self.assertEqual(classify(arc, {"ARC-01"}, set(), set()), ("ready", ""))
        self.assertEqual(classify(arc, {"ARC-01"}, {arc.name}, set()), ("claimed", "local branch"))
        self.assertEqual(classify(database, {"ARC-02"}, set(), set()), ("blocked", "G0"))
        self.assertEqual(classify(database, {"ARC-02", "G0"}, set(), set()), ("ready", ""))
        self.assertEqual(classify(database, {database.name}, set(), set()), ("done", ""))

    def test_honours_owner_input_and_inclusive_task_range(self):
        card, = parse_cards("## Wave 2 · Tests\n| QA-13 | QA-09 .. QA-12, I-1 | Tests | Ready |\n")
        complete = {"G1", "QA-09", "QA-11", "QA-12"}
        self.assertEqual(classify(card, complete, set(), set()), ("blocked", "I-1, QA-10"))
        self.assertEqual(classify(card, complete | {"QA-10"}, set(), {"I-1"}), ("ready", ""))
