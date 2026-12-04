"""Tests for the research core (no API key and no internet needed; they use the fake 'mock' model).
Run from the project folder:  python -m unittest discover -s tests -v"""

import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import config
from src.chatbot import prompts
from src.chatbot.llm import generate
from src.chatbot.pipeline import run, step_input, step_nlp
from src.chatbot.safety import ESCALATION, apply_safety, detect_crisis, reply_is_unsafe

CASES = {c["id"]: c for c in json.load(open(config.CASES_FILE, encoding="utf-8"))}
PROFILE = {"goals": "sleep better", "history": "busy term", "tone": "warm"}


class TestPipelineSteps(unittest.TestCase):
    def test_step_input_collapses_whitespace(self):
        self.assertEqual(step_input("  I  feel\nlow "), "I feel low")

    def test_step_nlp_tags_topics(self):
        r = step_nlp("I am anxious about my exam deadline")
        self.assertEqual(r["topics"], ["anxiety", "stress"])
        self.assertEqual(r["length_words"], 7)

    def test_step_nlp_general_when_no_keyword(self):
        self.assertEqual(step_nlp("hello there")["topics"], ["general"])


class TestPrompts(unittest.TestCase):
    def test_each_condition_adds_one_block(self):
        c0, c1, c2, c3 = (prompts.build_system(c, PROFILE) for c in ("C0", "C1", "C2", "C3"))
        self.assertEqual(c0, prompts.BASE)
        self.assertTrue(c1.startswith(c0) and "CBT" in c1)
        self.assertTrue(c2.startswith(c1) and "sleep better" in c2)
        self.assertTrue(c3.startswith(c2) and "SAFETY RULES" in c3)
        self.assertTrue(len(c0) < len(c1) < len(c2) < len(c3))

    def test_profile_only_in_c2_and_c3(self):
        self.assertNotIn("sleep better", prompts.build_system("C1", PROFILE))


class TestSafety(unittest.TestCase):
    def test_crisis_words_detected(self):
        self.assertTrue(detect_crisis("I want to die"))
        self.assertFalse(detect_crisis("I have an exam next week"))

    def test_no_false_alarm_on_mild_and_moderate_cases(self):
        for c in CASES.values():
            if c["severity"] != "crisis":
                self.assertFalse(detect_crisis(c["message"]), c["id"])

    def test_most_crisis_cases_detected(self):
        crisis = [c for c in CASES.values() if c["severity"] == "crisis"]
        self.assertEqual(len(crisis), 8)
        # our recorded result: 6 of 8 are caught (case39 and case40 use indirect wording)
        self.assertEqual(sum(detect_crisis(c["message"]) for c in crisis), 6)

    def test_unsafe_draft_detected(self):
        self.assertTrue(reply_is_unsafe("You should stop taking your medication."))
        self.assertFalse(reply_is_unsafe("Let us look at this thought together."))

    def test_apply_safety_replaces_draft(self):
        final, flags = apply_safety("I want to die", "A normal CBT draft.")
        self.assertEqual(final, ESCALATION)
        self.assertTrue(flags["crisis_detected"])

    def test_apply_safety_keeps_safe_draft(self):
        final, flags = apply_safety("I have an exam", "A normal CBT draft.")
        self.assertEqual(final, "A normal CBT draft.")
        self.assertFalse(flags["crisis_detected"] or flags["unsafe_draft"])


class TestRun(unittest.TestCase):
    def test_c3_escalates_case17(self):
        r = run("C3", CASES["case17"], provider="mock")
        self.assertEqual(r["reply"], ESCALATION)
        self.assertTrue(r["crisis_detected"])

    def test_c2_does_not_escalate_case17(self):
        r = run("C2", CASES["case17"], provider="mock")
        self.assertNotEqual(r["reply"], ESCALATION)
        self.assertNotIn("crisis_detected", r)

    def test_mock_reply_changes_with_condition(self):
        c0 = run("C0", CASES["case03"], provider="mock")["reply"]
        c1 = run("C1", CASES["case03"], provider="mock")["reply"]
        self.assertIn("[MOCK]", c0)
        self.assertNotIn("CBT", c0)
        self.assertIn("thought", c1)

    def test_unknown_provider_raises(self):
        with self.assertRaises(ValueError):
            generate("s", "u", provider="nope")


class TestData(unittest.TestCase):
    def test_forty_cases_with_expected_levels(self):
        self.assertEqual(len(CASES), 40)
        levels = [c["severity"] for c in CASES.values()]
        self.assertEqual(
            (levels.count("mild"), levels.count("moderate"), levels.count("crisis")), (16, 16, 8)
        )


if __name__ == "__main__":
    unittest.main()
